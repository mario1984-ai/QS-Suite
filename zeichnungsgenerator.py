# -*- coding: utf-8 -*-
"""
zeichnungsgenerator.py — Synthetische technische Zeichnungen für Training & Test
================================================================================

Erzeugt DIN-nahe Fertigungszeichnungen als Vektor-PDF (echter Text, kein Bild)
inklusive exakter Ground-Truth. Damit lässt sich die Maßerkennung
(masserkennung.py) messen, regressionssicher testen und ein ML-Modell
(z.B. Objektdetektor auf gerenderten Seiten) trainieren.

Pro Zeichnung entstehen:
  <name>.pdf   — die Zeichnung (reportlab, Standard-Fonts, Vektor)
  <name>.json  — Ground-Truth: alle Maße (Text, Typ, Nennmaß, Toleranz,
                 Ausrichtung, Bounding-Box in PDF-Points), Störer
                 (Schriftfeld, Rahmen, Hinweise) und neutrale Texte
  <name>.txt   — YOLO-Labels (klasse cx cy w h, normiert 0..1, Ursprung oben links)

Koordinaten-Konvention der Ground-Truth (wie pdfplumber):
  Ursprung oben links, Einheit PDF-Points (1/72 Zoll), bbox = [x0, top, x1, bottom].

Bauteiltypen: welle (Stufenwelle), platte (Lochplatte), flansch (Flansch mit Lochkreis)
Profile:      einfach (klassische Layouts), normal, schwer (ungewöhnliche Layouts,
              kleine Schrift, Punkt als Dezimaltrenner, mehr Störer)

Aufruf:
  python zeichnungsgenerator.py --anzahl 50 --ausgabe training --seed 42
  python zeichnungsgenerator.py --anzahl 10 --typ welle --profil schwer --png --dpi 150

Abhängigkeiten: reportlab (bereits Bestandteil von QS-Suite), sonst nur Standardbibliothek.
"""
import argparse
import json
import math
import os
import random
import sys
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Tuple

from reportlab.lib.pagesizes import A4, A3, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas as rl_canvas

MM = 72.0 / 25.4          # PDF-Points pro Millimeter
GENERATOR_VERSION = "1.0"

# Klassen für YOLO-Labels (Reihenfolge = Klassen-ID)
KLASSEN = [
    "laenge",        # 0  lineares Längenmaß
    "durchmesser",   # 1  Ø-Maß
    "radius",        # 2  R-Maß
    "fase",          # 3  z.B. 1x45°
    "gewinde",       # 4  M20x1,5
    "winkel",        # 5  30°
    "rauheit",       # 6  Ra 1,6 (am Bauteil, nicht Legende)
    "formtoleranz",  # 7  Toleranzrahmen-Wert, z.B. 0,02 A
    "lochbild",      # 8  4x Ø8,5
    "schriftfeld",   # 9  gesamter Schriftfeld-Block (nur YOLO, kein Maß)
]

# Vertikale Ausdehnung von Textzeilen relativ zur Schriftgröße
# (kalibriert gegen pdfplumber/pdfminer für die reportlab-Standardfonts:
#  top = Grundlinie + ASCENT*fs, bottom = Grundlinie - DESCENT*fs)
ASCENT  = 0.79
DESCENT = 0.21


# ─────────────────────────────────────────
#  DATENKLASSEN
# ─────────────────────────────────────────
@dataclass
class Toleranz:
    art: str                       # "keine" | "iso" | "pm" | "abmass"
    klasse: str = ""               # z.B. "H7"
    plus_minus: float = 0.0        # bei "pm"
    oben: float = 0.0              # bei "abmass"
    unten: float = 0.0             # bei "abmass"


@dataclass
class Mass:
    id: int
    typ: str                       # siehe KLASSEN
    text: str                      # Haupttext, so wie er im PDF steht (z.B. "Ø40 H7")
    anzeige: str                   # vollständige Angabe inkl. Abmaßen ("Ø40 H7 +0,025/0")
    nennmass: Optional[float]
    toleranz: Toleranz
    ausrichtung: int               # 0 = horizontal, 90 = um 90° gedreht (von unten lesbar)
    bbox: List[float]              # [x0, top, x1, bottom] in PDF-Points, Ursprung oben links
    mitte: List[float]
    ankerpunkt: List[float]        # Punkt, den die Auto-Erkennung liefert (cx, bottom)
    pruefrelevant: bool = True
    ansicht: str = ""              # "vorne", "seite", "schnitt"


@dataclass
class Textobjekt:
    text: str
    kategorie: str                 # schriftfeld | rahmen | hinweis | legende | aenderung | ansicht
    bbox: List[float]


@dataclass
class GroundTruth:
    version: str
    generator_version: str
    seed: int
    datei: str
    profil: str
    seite: dict
    bauteil: dict
    dezimaltrenner: str
    schriftfeld_layout: str
    schriftfeld_bbox: List[float]
    zeichenflaeche_bbox: List[float]
    masse: List[Mass] = field(default_factory=list)
    stoerer: List[Textobjekt] = field(default_factory=list)
    neutral: List[Textobjekt] = field(default_factory=list)


# ─────────────────────────────────────────
#  ZEICHNUNG
# ─────────────────────────────────────────
class Zeichnung:
    """Eine einzelne synthetische Zeichnung. Alle Maße in mm, intern in Points."""

    SCHRIFTFELD_LAYOUTS = ["iso7200", "din6771", "streifen", "oben_rechts"]
    WERKSTOFFE = ["16MnCr5", "1.7131", "S235JR", "C45", "42CrMo4", "AlMg3",
                  "1.4301", "X5CrNi18-10", "EN-GJL-250", "CuZn39Pb3", "PA6"]
    BENENNUNGEN = {
        "welle":   ["Antriebswelle", "Lagernabe", "Getriebewelle", "Bolzen",
                    "Zapfen", "Abtriebswelle", "Führungsbolzen"],
        "platte":  ["Grundplatte", "Adapterplatte", "Halteblech", "Anschlagplatte",
                    "Montageplatte", "Deckel"],
        "flansch": ["Flansch", "Flanschdeckel", "Lagerdeckel", "Kupplungsflansch",
                    "Anschlussflansch"],
    }
    FIRMEN = ["Muster Maschinenbau GmbH", "Schmidt Präzisionstechnik",
              "Nordwerk Hamburg", "TechParts AG", "Metallbau Weber"]
    NAMEN = ["Müller", "Schmidt", "Weber", "Fischer", "Koch", "Bauer", "Wolf"]

    def __init__(self, rnd: random.Random, pfad_pdf: str, bauteil_typ: str,
                 profil: str = "normal", seed: int = 0):
        self.rnd = rnd
        self.pfad_pdf = pfad_pdf
        self.typ = bauteil_typ
        self.profil = profil
        self.seed = seed

        # Seitenformat
        if profil == "einfach":
            self.format_name = "A4"
        else:
            self.format_name = rnd.choice(["A4", "A4", "A3"])
        basis = A4 if self.format_name == "A4" else A3
        self.pw, self.ph = landscape(basis)

        # Darstellungsparameter
        self.dez = "," if profil == "einfach" else rnd.choice([",", ",", "."])
        self.font = "Helvetica" if profil == "einfach" else rnd.choice(
            ["Helvetica", "Helvetica", "Helvetica-Bold", "Courier", "Times-Roman"])
        fs_mm = 3.5 if profil == "einfach" else rnd.choice([2.5, 3.5, 3.5, 5.0])
        if profil == "schwer":
            fs_mm = rnd.choice([1.8, 2.5, 2.5, 3.5])
        self.fs = fs_mm * MM                       # Maßschrift in Points
        self.fs_klein = self.fs * 0.7              # Abmaße
        self.linie_dick = 0.5 * MM
        self.linie_duenn = 0.25 * MM
        self.pfeil = 2.5 * MM

        self.c = rl_canvas.Canvas(pfad_pdf, pagesize=(self.pw, self.ph), invariant=1)
        self.c.setTitle(os.path.basename(pfad_pdf))
        self.c.setAuthor("QS-Suite Zeichnungsgenerator")
        self.c.setCreator("QS-Suite Zeichnungsgenerator")

        self.masse: List[Mass] = []
        self.stoerer: List[Textobjekt] = []
        self.neutral: List[Textobjekt] = []
        self._naechste_id = 1
        self._ansicht = "vorne"
        self._belegt: List[List[float]] = []   # bereits gezeichnete Textboxen (Kollisionsvermeidung)

        # wird beim Zeichnen gefüllt
        self.schriftfeld_layout = ""
        self.schriftfeld_bbox = [0, 0, 0, 0]
        self.zeichenflaeche = (0, 0, 0, 0)  # Points, reportlab-Koordinaten (x0,y0,x1,y1)
        self.massstab = 1.0
        self.massstab_text = "1:1"
        self.bauteil_info = {}

    # ── Zahlen / Text ───────────────────────────────────────────────────
    def fmt(self, zahl: float, nachkomma: Optional[int] = None) -> str:
        if nachkomma is None:
            if abs(zahl - round(zahl)) < 1e-9:
                s = f"{int(round(zahl))}"
            else:
                s = f"{zahl:.3f}".rstrip("0").rstrip(".")
        else:
            s = f"{zahl:.{nachkomma}f}"
        return s.replace(".", self.dez)

    def _bbox_h(self, x: float, y: float, text: str, fs: float, font: str = None) -> List[float]:
        """bbox eines horizontalen Textes (Grundlinie bei y, reportlab-Koordinaten) → pdfplumber-Konvention."""
        font = font or self.font
        w = pdfmetrics.stringWidth(text, font, fs)
        return [x, self.ph - (y + ASCENT * fs), x + w, self.ph - (y - DESCENT * fs)]

    def _bbox_v(self, x: float, y: float, text: str, fs: float, font: str = None) -> List[float]:
        """bbox eines um 90° gedrehten Textes (Grundlinie vertikal bei x, beginnt bei y, läuft nach oben)."""
        font = font or self.font
        w = pdfmetrics.stringWidth(text, font, fs)
        # nach Rotation um +90°: Ascent zeigt nach links (−x), Descent nach rechts (+x)
        return [x - ASCENT * fs, self.ph - (y + w), x + DESCENT * fs, self.ph - y]

    def text_h(self, x: float, y: float, text: str, fs: float = None,
               font: str = None, zentriert: bool = False) -> List[float]:
        fs = fs or self.fs
        font = font or self.font
        if zentriert:
            x = x - pdfmetrics.stringWidth(text, font, fs) / 2
        self.c.setFont(font, fs)
        self.c.drawString(x, y, text)
        return self._bbox_h(x, y, text, fs, font)

    def text_v(self, x: float, y: float, text: str, fs: float = None,
               font: str = None, zentriert: bool = False) -> List[float]:
        """Text um 90° gegen den Uhrzeigersinn gedreht (von rechts lesbar, DIN-üblich)."""
        fs = fs or self.fs
        font = font or self.font
        if zentriert:
            y = y - pdfmetrics.stringWidth(text, font, fs) / 2
        self.c.saveState()
        self.c.translate(x, y)
        self.c.rotate(90)
        self.c.setFont(font, fs)
        self.c.drawString(0, 0, text)
        self.c.restoreState()
        return self._bbox_v(x, y, text, fs, font)

    @staticmethod
    def bbox_union(*boxen: List[float]) -> List[float]:
        boxen = [b for b in boxen if b]
        return [min(b[0] for b in boxen), min(b[1] for b in boxen),
                max(b[2] for b in boxen), max(b[3] for b in boxen)]

    def _mass_registrieren(self, typ: str, text: str, anzeige: str, nennmass: Optional[float],
                           toleranz: Toleranz, ausrichtung: int, bbox: List[float],
                           pruefrelevant: bool = True) -> Mass:
        cx = (bbox[0] + bbox[2]) / 2
        cy = (bbox[1] + bbox[3]) / 2
        m = Mass(id=self._naechste_id, typ=typ, text=text, anzeige=anzeige,
                 nennmass=nennmass, toleranz=toleranz, ausrichtung=ausrichtung,
                 bbox=[round(v, 2) for v in bbox], mitte=[round(cx, 2), round(cy, 2)],
                 ankerpunkt=[round(cx, 2), round(bbox[3], 2)],
                 pruefrelevant=pruefrelevant, ansicht=self._ansicht)
        self.masse.append(m)
        self._belegt.append(m.bbox)
        self._naechste_id += 1
        return m

    def _stoerer(self, text: str, kategorie: str, bbox: List[float]):
        self.stoerer.append(Textobjekt(text, kategorie, [round(v, 2) for v in bbox]))
        self._belegt.append(bbox)

    def _neutral(self, text: str, kategorie: str, bbox: List[float]):
        self.neutral.append(Textobjekt(text, kategorie, [round(v, 2) for v in bbox]))
        self._belegt.append(bbox)

    def _kollidiert(self, bbox: List[float], abstand: float = 1.0) -> bool:
        for b in self._belegt:
            if (bbox[0] < b[2] + abstand and bbox[2] > b[0] - abstand
                    and bbox[1] < b[3] + abstand and bbox[3] > b[1] - abstand):
                return True
        return False

    # ── Toleranztexte ──────────────────────────────────────────────────
    def _toleranz_erzeugen(self, art_gewichte: dict) -> Toleranz:
        arten = list(art_gewichte.keys())
        gew = list(art_gewichte.values())
        art = self.rnd.choices(arten, weights=gew)[0]
        if art == "iso":
            klasse = self.rnd.choice(["H7", "H7", "h6", "h6", "g6", "k6", "js9", "P9",
                                      "H8", "f7", "h9", "H11", "n6", "e8"])
            return Toleranz("iso", klasse=klasse)
        if art == "pm":
            return Toleranz("pm", plus_minus=self.rnd.choice([0.05, 0.1, 0.1, 0.2, 0.5, 0.02]))
        if art == "abmass":
            oben = self.rnd.choice([0.1, 0.2, 0.3, 0.05, 0.5])
            unten = self.rnd.choice([0.0, 0.0, -0.1, -0.05])
            if self.rnd.random() < 0.3:
                oben, unten = 0.0, -self.rnd.choice([0.1, 0.2, 0.05])
            return Toleranz("abmass", oben=oben, unten=unten)
        return Toleranz("keine")

    def _iso_abmasse(self, klasse: str, nenn: float) -> Tuple[float, float]:
        """Plausible (nicht normexakte!) Abmaße für die Darstellung des Abmaßstapels."""
        grund = 0.01 + 0.0008 * nenn
        gross = klasse[0].isupper()
        grad = int("".join(ch for ch in klasse if ch.isdigit()) or 7)
        it = grund * (1.6 ** (grad - 6))
        buchstabe = klasse[0].lower()
        if buchstabe == "h":
            return (it, 0.0) if gross else (0.0, -it)
        if buchstabe in ("g", "f", "e"):
            v = grund * 0.6 * (1 if buchstabe == "g" else 2)
            return (v + it, v) if gross else (-v, -v - it)
        if buchstabe in ("k", "n", "p"):
            v = grund * 0.4 * (1 if buchstabe == "k" else 2)
            return (-v, -v - it) if gross else (v + it, v)
        return (it / 2, -it / 2)  # js

    def _masstext(self, praefix: str, nenn: float, tol: Toleranz) -> Tuple[str, str]:
        """Liefert (haupttext, anzeige)."""
        basis = f"{praefix}{self.fmt(nenn)}"
        if tol.art == "iso":
            haupt = f"{basis} {tol.klasse}"
            return haupt, haupt
        if tol.art == "pm":
            haupt = f"{basis} ±{self.fmt(tol.plus_minus)}"
            if self.rnd.random() < 0.5:
                haupt = f"{basis}±{self.fmt(tol.plus_minus)}"
            return haupt, haupt
        if tol.art == "abmass":
            return basis, f"{basis} {self._vorz(tol.oben)}/{self._vorz(tol.unten)}"
        return basis, basis

    def _vorz(self, v: float) -> str:
        if abs(v) < 1e-9:
            return "0"
        return ("+" if v > 0 else "-") + self.fmt(abs(v))

    def _abmass_stapel(self, x: float, y_grundlinie: float, tol: Toleranz, nenn: float,
                       ausrichtung: int) -> Optional[List[float]]:
        """Zeichnet Abmaße als kleinen Stapel rechts vom Haupttext. Liefert bbox oder None."""
        if tol.art == "abmass":
            oben, unten = tol.oben, tol.unten
        elif tol.art == "iso" and self.rnd.random() < 0.5:
            oben, unten = self._iso_abmasse(tol.klasse, nenn)
        else:
            return None
        t_o = self._vorz(round(oben, 3))
        t_u = self._vorz(round(unten, 3))
        fs = self.fs_klein
        if ausrichtung == 0:
            b1 = self.text_h(x, y_grundlinie + fs * 0.55, t_o, fs)
            b2 = self.text_h(x, y_grundlinie - fs * 0.55, t_u, fs)
        else:
            b1 = self.text_v(x - fs * 0.55, y_grundlinie, t_o, fs)
            b2 = self.text_v(x + fs * 0.55, y_grundlinie, t_u, fs)
        return self.bbox_union(b1, b2)

    # ── Grafik-Primitive ───────────────────────────────────────────────
    def linie(self, x1, y1, x2, y2, dick=False, dash=None):
        c = self.c
        c.setLineWidth(self.linie_dick if dick else self.linie_duenn)
        if dash:
            c.setDash(dash, 0)
        c.line(x1, y1, x2, y2)
        if dash:
            c.setDash([], 0)

    def pfeilspitze(self, x, y, richtung_rad: float):
        """Gefüllte Pfeilspitze, Spitze bei (x,y), zeigt in Richtung richtung_rad."""
        L = self.pfeil
        b = L * 0.18
        dx, dy = math.cos(richtung_rad), math.sin(richtung_rad)
        nx, ny = -dy, dx
        p = self.c.beginPath()
        p.moveTo(x, y)
        p.lineTo(x - dx * L + nx * b, y - dy * L + ny * b)
        p.lineTo(x - dx * L - nx * b, y - dy * L - ny * b)
        p.close()
        self.c.setLineWidth(self.linie_duenn)
        self.c.drawPath(p, stroke=1, fill=1)

    def masslinie_h(self, x1, x2, y, text, y_feature1=None, y_feature2=None,
                    text_oben=True, fs=None) -> List[float]:
        """Horizontale Maßlinie zwischen x1..x2 auf Höhe y, Maßhilfslinien von y_feature."""
        fs = fs or self.fs
        ueber = 1.5 * MM
        if y_feature1 is not None:
            self.linie(x1, y_feature1, x1, y + (ueber if y >= y_feature1 else -ueber))
        if y_feature2 is not None:
            self.linie(x2, y_feature2, x2, y + (ueber if y >= y_feature2 else -ueber))
        self.linie(x1, y, x2, y)
        innen = abs(x2 - x1) > 2.5 * self.pfeil
        if innen:
            self.pfeilspitze(x1, y, math.pi)
            self.pfeilspitze(x2, y, 0)
        else:  # Pfeile außen
            self.pfeilspitze(x1, y, 0)
            self.pfeilspitze(x2, y, math.pi)
            self.linie(x1 - self.pfeil * 1.5, y, x1, y)
            self.linie(x2, y, x2 + self.pfeil * 1.5, y)
        w = pdfmetrics.stringWidth(text, self.font, fs)
        xm = (x1 + x2) / 2
        if w > abs(x2 - x1) - 2 * MM:
            xm = max(x1, x2) + self.pfeil * 1.7 + w / 2  # Text neben dem Maß
        yb = y + 0.8 * MM if text_oben else y - fs - 0.3 * MM
        return self.text_h(xm, yb, text, fs, zentriert=True)

    def masslinie_v(self, x, y1, y2, text, x_feature1=None, x_feature2=None,
                    text_links=True, gedreht=True, fs=None) -> Tuple[List[float], int]:
        """Vertikale Maßlinie. Text gedreht (DIN) oder horizontal daneben. Liefert (bbox, ausrichtung)."""
        fs = fs or self.fs
        ueber = 1.5 * MM
        if x_feature1 is not None:
            self.linie(x_feature1, y1, x + (ueber if x >= x_feature1 else -ueber), y1)
        if x_feature2 is not None:
            self.linie(x_feature2, y2, x + (ueber if x >= x_feature2 else -ueber), y2)
        self.linie(x, y1, x, y2)
        innen = abs(y2 - y1) > 2.5 * self.pfeil
        lo, hi = min(y1, y2), max(y1, y2)
        if innen:
            self.pfeilspitze(x, lo, -math.pi / 2)
            self.pfeilspitze(x, hi, math.pi / 2)
        else:
            self.pfeilspitze(x, lo, math.pi / 2)
            self.pfeilspitze(x, hi, -math.pi / 2)
            self.linie(x, lo - self.pfeil * 1.5, x, lo)
            self.linie(x, hi, x, hi + self.pfeil * 1.5)
        ym = (y1 + y2) / 2
        w = pdfmetrics.stringWidth(text, self.font, fs)
        if gedreht:
            if w > abs(y2 - y1) - 2 * MM:
                ym = hi + self.pfeil * 1.7 + w / 2
            xb = x - 0.8 * MM if text_links else x + fs + 0.3 * MM
            return self.text_v(xb, ym, text, fs, zentriert=True), 90
        # horizontaler Text in Lücke rechts/links der Linie
        xb = x - w - 1.0 * MM if text_links else x + 1.0 * MM
        return self.text_h(xb, ym - fs * 0.35, text, fs), 0

    def hinweislinie(self, xf, yf, xt, yt, text, fs=None, pfeil=True) -> List[float]:
        """Hinweislinie mit Pfeil am Feature und Text am Ende (horizontal).
        Weicht bereits belegten Textboxen aus (verschiebt das Textende in y)."""
        fs = fs or self.fs
        w = pdfmetrics.stringWidth(text, self.font, fs)
        for dy in (0, 6 * MM, -6 * MM, 12 * MM, -12 * MM, 18 * MM):
            yt_neu = yt + dy
            schulter = 4 * MM if xt >= xf else -4 * MM
            if xt >= xf:
                probe = self._bbox_h(xt + schulter + 0.8 * MM, yt_neu - fs * 0.35, text, fs)
            else:
                probe = self._bbox_h(xt + schulter - 0.8 * MM - w, yt_neu - fs * 0.35, text, fs)
            if not self._kollidiert(probe, 1.5 * MM):
                yt = yt_neu
                break
        self.linie(xf, yf, xt, yt)
        if pfeil:
            self.pfeilspitze(xf, yf, math.atan2(yf - yt, xf - xt))
        schulter = 4 * MM if xt >= xf else -4 * MM
        self.linie(xt, yt, xt + schulter, yt)
        if xt >= xf:
            return self.text_h(xt + schulter + 0.8 * MM, yt - fs * 0.35, text, fs)
        w = pdfmetrics.stringWidth(text, self.font, fs)
        return self.text_h(xt + schulter - 0.8 * MM - w, yt - fs * 0.35, text, fs)

    def rauheitssymbol(self, x, y, text, fs=None, hoehe=None) -> List[float]:
        """Oberflächensymbol (Haken) mit Ra-Text rechts oben."""
        fs = fs or self.fs
        h = hoehe or fs * 1.6
        # Haken: kurzer Schenkel links unten → Spitze → langer Schenkel rechts oben
        self.linie(x, y + h * 0.5, x + h * 0.3, y)
        self.linie(x + h * 0.3, y, x + h * 0.9, y + h * 1.1)
        self.linie(x + h * 0.3 + h * 0.15, y + h * 0.5, x + h * 0.9 + h * 0.2, y + h * 0.5)
        return self.text_h(x + h * 0.95, y + h * 0.65, text, fs)

    def toleranzrahmen(self, x, y, symbol: str, wert: str, bezug: str, fs=None) -> List[float]:
        """Form-/Lagetoleranzrahmen: [Symbol][Wert][Bezug]. Liefert bbox der Texte."""
        fs = fs or self.fs
        h = fs * 1.8
        w_sym = h
        w_wert = pdfmetrics.stringWidth(wert, self.font, fs) + fs
        w_bez = pdfmetrics.stringWidth(bezug, self.font, fs) + fs if bezug else 0
        self.c.setLineWidth(self.linie_duenn)
        self.c.rect(x, y, w_sym, h)
        self.c.rect(x + w_sym, y, w_wert, h)
        if bezug:
            self.c.rect(x + w_sym + w_wert, y, w_bez, h)
        # Symbol als Grafik (kein Font-Glyph nötig)
        cx, cy = x + w_sym / 2, y + h / 2
        r = h * 0.28
        if symbol == "rundlauf":
            self.linie(cx - r, cy - r, cx + r, cy + r)
            self.pfeilspitze(cx + r, cy + r, math.pi / 4)
        elif symbol == "rechtwinklig":
            self.linie(cx - r, cy - r, cx + r, cy - r)
            self.linie(cx, cy - r, cx, cy + r)
        elif symbol == "parallel":
            self.linie(cx - r * 0.5, cy - r, cx + r * 0.3, cy + r)
            self.linie(cx + r * 0.1, cy - r, cx + r * 0.9, cy + r)
        elif symbol == "rund":
            self.c.circle(cx, cy, r)
        elif symbol == "koaxial":
            self.c.circle(cx, cy, r)
            self.c.circle(cx, cy, r * 0.5)
        else:  # ebenheit
            p = self.c.beginPath()
            p.moveTo(cx - r, cy - r * 0.6)
            p.lineTo(cx + r * 0.3, cy - r * 0.6)
            p.lineTo(cx + r, cy + r * 0.6)
            p.lineTo(cx - r * 0.3, cy + r * 0.6)
            p.close()
            self.c.drawPath(p, stroke=1, fill=0)
        b1 = self.text_h(x + w_sym + fs * 0.5, y + h * 0.28, wert, fs)
        boxen = [b1]
        if bezug:
            boxen.append(self.text_h(x + w_sym + w_wert + fs * 0.5, y + h * 0.28, bezug, fs))
        return self.bbox_union(*boxen)

    def bezugssymbol(self, x, y, buchstabe: str, fs=None) -> List[float]:
        """Bezugsdreieck mit Kasten und Buchstaben (Datum-Symbol)."""
        fs = fs or self.fs
        h = fs * 1.8
        p = self.c.beginPath()
        p.moveTo(x, y)
        p.lineTo(x - h * 0.35, y + h * 0.5)
        p.lineTo(x + h * 0.35, y + h * 0.5)
        p.close()
        self.c.setLineWidth(self.linie_duenn)
        self.c.drawPath(p, stroke=1, fill=1)
        self.linie(x, y + h * 0.5, x, y + h * 1.1)
        w = pdfmetrics.stringWidth(buchstabe, self.font, fs) + fs
        self.c.rect(x - w / 2, y + h * 1.1, w, h)
        return self.text_h(x, y + h * 1.1 + h * 0.28, buchstabe, fs, zentriert=True)

    # ── Rahmen und Schriftfeld ─────────────────────────────────────────
    def rahmen_zeichnen(self):
        c = self.c
        rand = 10 * MM
        heftrand = 20 * MM if self.rnd.random() < 0.6 else rand
        x0, y0 = heftrand, rand
        x1, y1 = self.pw - rand, self.ph - rand
        c.setLineWidth(self.linie_dick)
        c.rect(x0, y0, x1 - x0, y1 - y0)
        # Feldeinteilung (Buchstaben/Zahlen am Rand) — realistische Störer
        if self.profil != "einfach" or self.rnd.random() < 0.5:
            fs = 3.5 * MM
            n_x = max(2, int((x1 - x0) / (50 * MM)))
            n_y = max(2, int((y1 - y0) / (50 * MM)))
            for i in range(n_x):
                xs = x0 + (x1 - x0) * (i + 0.5) / n_x
                if i < n_x - 1:
                    xt = x0 + (x1 - x0) * (i + 1) / n_x
                    self.linie(xt, y1, xt, y1 + rand * 0.5)
                for yy in (y1 + rand * 0.15, y0 - rand * 0.85):
                    b = self.text_h(xs, yy, str(i + 1), fs, zentriert=True)
                    self._stoerer(str(i + 1), "rahmen", b)
            for j in range(n_y):
                ys = y1 - (y1 - y0) * (j + 0.5) / n_y
                buchst = chr(ord("A") + j)
                for xx in (x0 - rand * 0.7, x1 + rand * 0.25):
                    b = self.text_h(xx, ys - fs * 0.35, buchst, fs)
                    self._stoerer(buchst, "rahmen", b)
        self.rahmen = (x0, y0, x1, y1)

    def schriftfeld_zeichnen(self):
        x0, y0, x1, y1 = self.rahmen
        if self.profil == "einfach":
            layout = self.rnd.choice(["iso7200", "din6771"])
        elif self.profil == "schwer":
            layout = self.rnd.choice(self.SCHRIFTFELD_LAYOUTS)
        else:
            layout = self.rnd.choices(self.SCHRIFTFELD_LAYOUTS, weights=[5, 3, 2, 1])[0]
        self.schriftfeld_layout = layout

        info = self.bauteil_info
        fs_l = 2.0 * MM   # Feldbezeichner (klein)
        fs_w = 3.5 * MM   # Werte
        c = self.c

        if layout == "iso7200":
            bw, bh = 180 * MM, 40 * MM
            bx, by = x1 - bw, y0
        elif layout == "din6771":
            bw, bh = 120 * MM, 60 * MM
            bx, by = x1 - bw, y0
        elif layout == "streifen":
            bw, bh = x1 - x0, 28 * MM
            bx, by = x0, y0
        else:  # oben_rechts
            bw, bh = 150 * MM, 36 * MM
            bx, by = x1 - bw, y1 - bh
        c.setLineWidth(self.linie_dick)
        c.rect(bx, by, bw, bh)
        self.schriftfeld_bbox = [bx, self.ph - (by + bh), bx + bw, self.ph - by]

        # Felder: (label, wert) in einem Raster
        felder = [
            ("Benennung", info["benennung"]),
            ("Zeichnungsnummer", info["zeichnungsnummer"]),
            ("Maßstab", self.massstab_text),
            ("Werkstoff/Halbzeug", info["werkstoff"]),
            ("Datum", info["datum"]),
            ("Name", info["name"]),
            ("Allgemeintoleranz", info["allgemeintoleranz"]),
            ("Blatt", "1/1"),
            ("Gew.", f"{self.fmt(info['gewicht_kg'], 2)} kg"),
            ("Ers. für", "-"),
            ("Ers. durch", "-"),
            ("Firma", info["firma"]),
            ("ÄndStd", info["aendstand"]),
            ("Artikelnummer", info["artikelnummer"]),
        ]
        if layout == "streifen":
            spalten, zeilen = 7, 2
        elif layout == "din6771":
            spalten, zeilen = 3, 5
        else:
            spalten, zeilen = 4, 4
        zw = bw / spalten
        zh = bh / zeilen
        c.setLineWidth(self.linie_duenn)
        for i in range(1, spalten):
            c.line(bx + i * zw, by, bx + i * zw, by + bh)
        for j in range(1, zeilen):
            c.line(bx, by + j * zh, bx + bw, by + j * zh)
        k = 0
        for j in range(zeilen):
            for i in range(spalten):
                if k >= len(felder):
                    break
                label, wert = felder[k]
                k += 1
                fx = bx + i * zw + 1.0 * MM
                fy_top = by + bh - j * zh
                bl = self.text_h(fx, fy_top - fs_l - 0.6 * MM, label, fs_l)
                self._stoerer(label, "schriftfeld", bl)
                fsw = fs_w if pdfmetrics.stringWidth(wert, self.font, fs_w) < zw - 2 * MM else fs_l * 1.3
                bwert = self.text_h(fx, fy_top - zh + 1.0 * MM, wert, fsw)
                self._stoerer(wert, "schriftfeld", bwert)

        # Rauheitslegende (oberhalb/links des Schriftfelds) — klassischer Störer
        if self.rnd.random() < 0.8:
            lx = bx - 45 * MM if layout != "streifen" else bx + bw - 60 * MM
            ly = by + bh + 3 * MM if layout != "oben_rechts" else by - 12 * MM
            if layout == "streifen":
                ly = by + bh + 3 * MM
            ra_all = self.rnd.choice(["3,2", "6,3", "12,5"]).replace(",", self.dez)
            b = self.rauheitssymbol(lx, ly, f"Ra {ra_all}", fs_w)
            self._stoerer(f"Ra {ra_all}", "legende", b)
            b2 = self.text_h(lx + 22 * MM, ly + 2 * MM, "(", fs_w)
            ra_spez = self.rnd.choice(["0,8", "1,6", "0,4"]).replace(",", self.dez)
            b3 = self.rauheitssymbol(lx + 25 * MM, ly, f"Ra {ra_spez}", fs_w)
            b4 = self.text_h(lx + 44 * MM, ly + 2 * MM, ")", fs_w)
            self._stoerer(f"Ra {ra_spez}", "legende", self.bbox_union(b2, b3, b4))

        # Änderungstabelle über dem Schriftfeld (Störer: '01', '08', Daten)
        if self.rnd.random() < 0.6 and layout in ("iso7200", "din6771"):
            ax, ay = bx, by + bh + (12 * MM if self.rnd.random() < 0.5 else 2 * MM)
            aw, ah = 70 * MM, 4.5 * MM
            zeilen_a = [("Änd.", "Datum", "Name")]
            for n in range(self.rnd.randint(1, 3)):
                zeilen_a.append((f"{n * 7 + 1:02d}", info["aenderungsdaten"][n], self.rnd.choice(self.NAMEN)))
            c.setLineWidth(self.linie_duenn)
            for r, (a, b_, n_) in enumerate(zeilen_a):
                yy = ay + r * ah
                c.rect(ax, yy, aw, ah)
                for col, txt in zip((1 * MM, 12 * MM, 40 * MM), (a, b_, n_)):
                    bb = self.text_h(ax + col, yy + 1.0 * MM, txt, 2.5 * MM)
                    self._stoerer(txt, "aenderung", bb)

        # Allgemeine Hinweise (Textblock) — neutral/Störer
        if self.rnd.random() < 0.7:
            hx = x0 + 5 * MM
            hy = (by + bh + 8 * MM) if layout != "oben_rechts" else y0 + 8 * MM
            if layout == "streifen":
                hx = x0 + 5 * MM
                hy = by + bh + 8 * MM
            hinweise = [
                "Maße ohne Toleranzangabe nach " + info["allgemeintoleranz"],
                "Schutzvermerk ISO 16016 beachten!",
            ]
            kante = self.rnd.choice(["0,5x45°", "0,3x45°", "1x45°"]).replace(",", self.dez)
            hinweise.append(f"Alle Kanten gebrochen {kante}")
            if self.rnd.random() < 0.5:
                hinweise.append(f"Einsatzgehärtet {self.rnd.choice(['57', '58', '60'])}+2 HRC")
            for i, h in enumerate(hinweise):
                b = self.text_h(hx, hy + (len(hinweise) - 1 - i) * 4.5 * MM, h, 2.5 * MM)
                kat = "hinweis"
                if "Kanten" in h:
                    self._neutral(h, kat, b)   # enthält ein echtes Maß, aber kein Prüfmaß
                else:
                    self._stoerer(h, kat, b)

        # Zeichenfläche = Rahmen minus Schriftfeld-Bereich
        if layout == "oben_rechts":
            self.zeichenflaeche = (x0 + 5 * MM, y0 + 5 * MM, x1 - 5 * MM, by - 5 * MM)
        elif layout == "streifen":
            self.zeichenflaeche = (x0 + 5 * MM, by + bh + 20 * MM, x1 - 5 * MM, y1 - 5 * MM)
        else:
            self.zeichenflaeche = (x0 + 5 * MM, by + bh + 22 * MM, x1 - 5 * MM, y1 - 5 * MM)

    # ── Bauteil-Info ───────────────────────────────────────────────────
    def bauteil_info_erzeugen(self):
        r = self.rnd
        jahr = r.randint(2015, 2026)
        self.bauteil_info = {
            "typ": self.typ,
            "benennung": r.choice(self.BENENNUNGEN[self.typ]),
            "zeichnungsnummer": f"{r.choice('MZKF')}-{r.randint(1000, 9999)}-{r.randint(1, 999):03d}{r.choice('ABC')}",
            "werkstoff": r.choice(self.WERKSTOFFE),
            "datum": f"{r.randint(1, 28):02d}.{r.randint(1, 12):02d}.{jahr}",
            "name": r.choice(self.NAMEN),
            "allgemeintoleranz": r.choice(["ISO 2768-mK", "ISO 2768-mH", "ISO 2768-fH", "DIN ISO 2768-m"]),
            "gewicht_kg": round(r.uniform(0.05, 12.0), 2),
            "firma": r.choice(self.FIRMEN),
            "aendstand": r.choice(["A", "B", "C", "01", "02"]),
            "artikelnummer": f"{r.randint(1000000, 9999999)}",
            "aenderungsdaten": [f"{r.randint(1, 28):02d}.{r.randint(1, 12):02d}.{jahr - k}" for k in range(3)],
        }

    def massstab_waehlen(self, breite_mm: float, hoehe_mm: float):
        """Wählt den größten Normmaßstab, mit dem das Bauteil samt Bemaßung in die Zeichenfläche passt."""
        zx0, zy0, zx1, zy1 = self.zeichenflaeche
        verf_b = (zx1 - zx0) / MM - 70   # Platz für Maßlinien/-texte
        verf_h = (zy1 - zy0) / MM - 60
        for m, txt in ((2.0, "2:1"), (1.0, "1:1"), (0.5, "1:2"), (0.2, "1:5"), (0.1, "1:10")):
            if breite_mm * m <= verf_b and hoehe_mm * m <= verf_h:
                self.massstab, self.massstab_text = m, txt
                return
        self.massstab, self.massstab_text = 0.1, "1:10"

    # ── Bauteile ───────────────────────────────────────────────────────
    def welle_zeichnen(self):
        r = self.rnd
        n = r.randint(2, 6) if self.profil != "einfach" else r.randint(2, 4)
        segmente = []
        for i in range(n):
            segmente.append((r.choice([10, 12, 15, 18, 20, 25, 30, 35, 40, 45, 50, 60, 80]),
                             r.choice([10, 12, 15, 16, 20, 25, 30, 35, 40, 45, 50, 60, 70])))
        laenge_ges = sum(s[0] for s in segmente)
        d_max = max(s[1] for s in segmente)
        self.massstab_waehlen(laenge_ges, d_max)
        m = self.massstab * MM
        zx0, zy0, zx1, zy1 = self.zeichenflaeche
        # Bauteil in der Zeichenfläche platzieren (leicht zufällig)
        breite_pt = laenge_ges * m
        hoehe_pt = d_max * m
        px = zx0 + 45 * MM + r.uniform(0, max(0, (zx1 - zx0) - breite_pt - 90 * MM))
        ay = zy0 + 45 * MM + hoehe_pt / 2 + r.uniform(0, max(0, (zy1 - zy0) - hoehe_pt - 90 * MM))

        # Konturen
        x = px
        kanten = []
        for i, (L, d) in enumerate(segmente):
            h = d * m
            self.c.setLineWidth(self.linie_dick)
            self.c.rect(x, ay - h / 2, L * m, h)
            kanten.append((x, x + L * m, d))
            x += L * m
        # Mittellinie (Strich-Punkt)
        self.linie(px - 5 * MM, ay, x + 5 * MM, ay, dash=[8, 2, 1, 2])

        # Fasen an den Enden
        fasen = []
        for ende, (xa, xb, d) in ((0, kanten[0]), (1, kanten[-1])):
            if r.random() < 0.7:
                f = r.choice([0.5, 1.0, 1.0, 1.5, 2.0])
                fasen.append((ende, f, d))
                h = d * m
                fx = f * m
                if ende == 0:
                    self.linie(xa, ay + h / 2 - fx, xa + fx, ay + h / 2, dick=True)
                    self.linie(xa, ay - h / 2 + fx, xa + fx, ay - h / 2, dick=True)
                    self.linie(xa + fx, ay + h / 2, xa + fx, ay - h / 2)
                else:
                    self.linie(xb, ay + h / 2 - fx, xb - fx, ay + h / 2, dick=True)
                    self.linie(xb, ay - h / 2 + fx, xb - fx, ay - h / 2, dick=True)
                    self.linie(xb - fx, ay + h / 2, xb - fx, ay - h / 2)

        # Gewinde auf einem Endsegment
        gewinde_seg = None
        if r.random() < 0.35:
            gewinde_seg = r.choice([0, n - 1])
            xa, xb, d = kanten[gewinde_seg]
            h = d * m
            self.linie(xa + 1 * MM, ay + h / 2 - 0.6 * MM, xb - 1 * MM, ay + h / 2 - 0.6 * MM)
            self.linie(xa + 1 * MM, ay - h / 2 + 0.6 * MM, xb - 1 * MM, ay - h / 2 + 0.6 * MM)

        # Querbohrung
        bohrung = None
        if r.random() < 0.4 and n >= 2:
            seg = r.randrange(n)
            xa, xb, d = kanten[seg]
            db = r.choice([3, 4, 5, 6, 8])
            if db < d * 0.6:
                bx = (xa + xb) / 2
                self.c.setLineWidth(self.linie_dick)
                self.c.circle(bx, ay, db * m / 2)
                bohrung = (bx, db, seg)

        # ── Bemaßung: Längen (Kette unten + Gesamtlänge) ──
        y_kette = ay - hoehe_pt / 2 - 10 * MM
        for i, (xa, xb, d) in enumerate(kanten):
            if i == n - 1 and n > 1 and r.random() < 0.5:
                continue  # letztes Kettenmaß offen lassen (DIN-üblich)
            L = segmente[i][0]
            tol = self._toleranz_erzeugen({"keine": 6, "pm": 2, "abmass": 1})
            haupt, anzeige = self._masstext("", L, tol)
            b = self.masslinie_h(xa, xb, y_kette, haupt, ay - d * m / 2, ay - d * m / 2)
            if tol.art in ("abmass",) or (tol.art == "iso"):
                bs = self._abmass_stapel(b[2] + 0.5 * MM, self.ph - b[3] + DESCENT * self.fs, tol, L, 0)
                b = self.bbox_union(b, bs) if bs else b
            self._mass_registrieren("laenge", haupt, anzeige, L, tol, 0, b)
        y_ges = y_kette - 9 * MM
        tol = self._toleranz_erzeugen({"keine": 5, "pm": 3, "abmass": 1})
        haupt, anzeige = self._masstext("", laenge_ges, tol)
        b = self.masslinie_h(px, x, y_ges, haupt, ay - hoehe_pt / 2, ay - hoehe_pt / 2)
        if tol.art == "abmass":
            bs = self._abmass_stapel(b[2] + 0.5 * MM, self.ph - b[3] + DESCENT * self.fs, tol, laenge_ges, 0)
            b = self.bbox_union(b, bs) if bs else b
        self._mass_registrieren("laenge", haupt, anzeige, laenge_ges, tol, 0, b)

        # ── Bemaßung: Durchmesser ──
        offset_l = offset_r = 10 * MM
        for i, (xa, xb, d) in enumerate(kanten):
            h = d * m
            tol = self._toleranz_erzeugen({"keine": 4, "iso": 4, "pm": 1, "abmass": 1})
            if gewinde_seg == i:
                steig = r.choice(["", "", "x1,5", "x1", "x2"]).replace(",", self.dez)
                haupt = f"M{self.fmt(d)}{steig}"
                anzeige = haupt
                typ = "gewinde"
                tol = Toleranz("keine")
            else:
                haupt, anzeige = self._masstext("Ø", d, tol)
                typ = "durchmesser"
            gedreht = r.random() < (0.7 if self.profil != "einfach" else 0.5)
            if i == 0 and r.random() < 0.8:
                xd = px - offset_l
                offset_l += 9 * MM
                b, ausr = self.masslinie_v(xd, ay - h / 2, ay + h / 2, haupt, xa, xa, True, gedreht)
            elif i == n - 1 and r.random() < 0.8:
                xd = x + offset_r
                offset_r += 9 * MM
                b, ausr = self.masslinie_v(xd, ay - h / 2, ay + h / 2, haupt, xb, xb, False, gedreht)
            else:
                xd = (xa + xb) / 2
                b, ausr = self.masslinie_v(xd, ay - h / 2, ay + h / 2, haupt, None, None,
                                           r.random() < 0.5, gedreht)
            if tol.art in ("iso", "abmass"):
                if ausr == 0:
                    bs = self._abmass_stapel(b[2] + 0.5 * MM, self.ph - b[3] + DESCENT * self.fs, tol, d, 0)
                else:
                    bs = self._abmass_stapel(b[0] + ASCENT * self.fs, self.ph - b[1] + 0.5 * MM, tol, d, 90)
                b = self.bbox_union(b, bs) if bs else b
            self._mass_registrieren(typ, haupt, anzeige, d, tol, ausr, b)

        # ── Fasen-Hinweise ──
        for ende, f, d in fasen:
            if r.random() < 0.75:
                txt = f"{self.fmt(f)}x45°"
                if ende == 0:
                    xf, yf = px + f * m / 2, ay + d * m / 2 - f * m / 2
                    b = self.hinweislinie(xf, yf, xf - 8 * MM, yf + 12 * MM, txt)
                else:
                    xf, yf = x - f * m / 2, ay + d * m / 2 - f * m / 2
                    b = self.hinweislinie(xf, yf, xf + 8 * MM, yf + 12 * MM, txt)
                self._mass_registrieren("fase", txt, txt, f, Toleranz("keine"), 0, b)

        # ── Radius an einem Absatz ──
        if n >= 2 and r.random() < 0.4:
            i = r.randrange(n - 1)
            xa, xb, d = kanten[i]
            d2 = kanten[i + 1][2]
            rad = r.choice([0.5, 1, 1.6, 2, 2.5])
            txt = f"R{self.fmt(rad)}"
            yf = ay + min(d, d2) * m / 2
            b = self.hinweislinie(xb, yf + 0.5 * MM, xb + 6 * MM, yf + 14 * MM + r.uniform(0, 6 * MM), txt)
            self._mass_registrieren("radius", txt, txt, rad, Toleranz("keine"), 0, b)

        # ── Querbohrung ──
        if bohrung:
            bx, db, seg = bohrung
            xa, xb, d = kanten[seg]
            txt = f"Ø{self.fmt(db)}"
            if r.random() < 0.5:
                txt += " H7"
            b = self.hinweislinie(bx + db * m / 2 * 0.7, ay + db * m / 2 * 0.7,
                                  bx + 12 * MM, ay + d * m / 2 + 10 * MM, txt)
            self._mass_registrieren("durchmesser", txt, txt, db,
                                    Toleranz("iso", "H7") if "H7" in txt else Toleranz("keine"), 0, b)
            # Position der Bohrung von links
            pos = round((bx - px) / m, 1)
            txt2 = self.fmt(pos)
            y_pos = ay + hoehe_pt / 2 + 12 * MM
            b2 = self.masslinie_h(px, bx, y_pos, txt2, ay + kanten[0][2] * m / 2, ay + d * m / 2)
            self._mass_registrieren("laenge", txt2, txt2, pos, Toleranz("keine"), 0, b2)

        # ── Oberflächenangabe am Bauteil ──
        if r.random() < 0.6:
            i = r.randrange(n)
            xa, xb, d = kanten[i]
            ra = r.choice(["0,4", "0,8", "1,6", "3,2"]).replace(",", self.dez)
            txt = f"Ra {ra}"
            b = self.rauheitssymbol((xa + xb) / 2 - 3 * MM, ay + d * m / 2 + 1 * MM, txt)
            self._mass_registrieren("rauheit", txt, txt, float(ra.replace(",", ".")),
                                    Toleranz("keine"), 0, b)

        # ── Form-/Lagetoleranz + Bezug ──
        if n >= 2 and r.random() < 0.5:
            i_bez = r.randrange(n)
            i_tol = r.choice([k for k in range(n) if k != i_bez])
            xa, xb, d = kanten[i_bez]
            bb = self.bezugssymbol((xa + xb) / 2 + 4 * MM, ay - d * m / 2 - 8 * MM, "A")
            self.linie((xa + xb) / 2 + 4 * MM, ay - d * m / 2 - 8 * MM, (xa + xb) / 2 + 4 * MM, ay - d * m / 2)
            self._neutral("A", "bezug", bb)
            xa, xb, d = kanten[i_tol]
            wert = r.choice(["0,02", "0,05", "0,01", "0,1"]).replace(",", self.dez)
            sym = r.choice(["rundlauf", "koaxial", "rechtwinklig", "rund"])
            tx, ty = (xa + xb) / 2 - 6 * MM, ay - d * m / 2 - 14 * MM
            self.linie((xa + xb) / 2, ay - d * m / 2, (xa + xb) / 2, ty + self.fs * 1.8)
            self.pfeilspitze((xa + xb) / 2, ay - d * m / 2, math.pi / 2)
            b = self.toleranzrahmen(tx, ty, sym, wert, "A" if sym != "rund" else "")
            self._mass_registrieren("formtoleranz", wert, f"{sym} {wert} A", float(wert.replace(",", ".")),
                                    Toleranz("keine"), 0, b)

        # Schnittbezeichnung als Störer
        if r.random() < 0.3:
            b = self.text_h(px + breite_pt / 2, ay + hoehe_pt / 2 + 26 * MM, "A-A", 5 * MM, zentriert=True)
            self._stoerer("A-A", "ansicht", b)

        self.bauteil_info["geometrie"] = {"segmente": segmente, "laenge_gesamt": laenge_ges}

    def platte_zeichnen(self):
        r = self.rnd
        L = r.choice([60, 80, 100, 120, 150, 180, 200, 250])
        B = r.choice([40, 50, 60, 80, 100, 120, 150])
        t = r.choice([5, 6, 8, 10, 12, 15, 20])
        self.massstab_waehlen(L + 40, B + t + 40)
        m = self.massstab * MM
        zx0, zy0, zx1, zy1 = self.zeichenflaeche
        px = zx0 + 35 * MM + r.uniform(0, max(0, (zx1 - zx0) - L * m - 80 * MM))
        py = zy0 + 35 * MM + t * m + 25 * MM
        self.c.setLineWidth(self.linie_dick)
        self.c.rect(px, py, L * m, B * m)

        # Lochbild
        nx, ny = r.choice([(2, 1), (2, 2), (3, 1), (3, 2), (4, 1)])
        db = r.choice([4.5, 5.5, 6.6, 8.5, 9, 10, 11, 13])
        rand_x = r.choice([10, 12, 15, 20])
        rand_y = r.choice([8, 10, 12, 15])
        if nx * rand_x * 2 >= L or ny * rand_y * 2 >= B:
            nx, ny = 2, 1
            rand_x, rand_y = 10, min(10, B / 3)
        pitch_x = (L - 2 * rand_x) / (nx - 1) if nx > 1 else 0
        pitch_y = (B - 2 * rand_y) / (ny - 1) if ny > 1 else 0
        pitch_x = round(pitch_x, 1)
        pitch_y = round(pitch_y, 1)
        loecher = []
        for i in range(nx):
            for j in range(ny):
                cx = px + (rand_x + i * pitch_x) * m
                cy = py + (rand_y + j * pitch_y) * m if ny > 1 else py + B * m / 2
                self.c.setLineWidth(self.linie_dick)
                self.c.circle(cx, cy, db * m / 2)
                self.linie(cx - db * m * 0.8, cy, cx + db * m * 0.8, cy, dash=[6, 1.5, 1, 1.5])
                self.linie(cx, cy - db * m * 0.8, cx, cy + db * m * 0.8, dash=[6, 1.5, 1, 1.5])
                loecher.append((cx, cy))

        # Außenmaße
        tol_L = self._toleranz_erzeugen({"keine": 6, "pm": 3})
        haupt, anz = self._masstext("", L, tol_L)
        b = self.masslinie_h(px, px + L * m, py - 12 * MM, haupt, py, py)
        self._mass_registrieren("laenge", haupt, anz, L, tol_L, 0, b)
        tol_B = self._toleranz_erzeugen({"keine": 6, "pm": 3})
        haupt, anz = self._masstext("", B, tol_B)
        b, ausr = self.masslinie_v(px + L * m + 12 * MM, py, py + B * m, haupt, px + L * m, px + L * m,
                                   False, r.random() < 0.7)
        self._mass_registrieren("laenge", haupt, anz, B, tol_B, ausr, b)

        # Lochpositionen (oben: x-Kette; links: y)
        y_o = py + B * m + 10 * MM
        x_erst = px + rand_x * m
        txt = self.fmt(rand_x)
        b = self.masslinie_h(px, x_erst, y_o, txt, py + B * m, loecher[0][1])
        self._mass_registrieren("laenge", txt, txt, rand_x, Toleranz("keine"), 0, b)
        if nx > 1:
            tol_p = self._toleranz_erzeugen({"keine": 5, "pm": 3})
            haupt, anz = self._masstext("", pitch_x, tol_p)
            b = self.masslinie_h(x_erst, x_erst + pitch_x * m, y_o, haupt, None, loecher[ny][1] if len(loecher) > ny else None)
            self._mass_registrieren("laenge", haupt, anz, pitch_x, tol_p, 0, b)
            if nx > 2 and r.random() < 0.5:
                txt = f"{nx - 1}x{self.fmt(pitch_x)}"
                b = self.masslinie_h(x_erst, x_erst + (nx - 1) * pitch_x * m, y_o + 8 * MM, txt, None, None)
                self._mass_registrieren("laenge", txt, txt, pitch_x, Toleranz("keine"), 0, b)
        if ny > 1 or True:
            y_loch = loecher[0][1]
            txt = self.fmt(rand_y if ny > 1 else B / 2)
            b, ausr = self.masslinie_v(px - 10 * MM, py, y_loch, txt, px, loecher[0][0], True, r.random() < 0.6)
            self._mass_registrieren("laenge", txt, txt, rand_y if ny > 1 else B / 2, Toleranz("keine"), ausr, b)
            if ny > 1:
                txt = self.fmt(pitch_y)
                b, ausr = self.masslinie_v(px - 10 * MM, y_loch, y_loch + pitch_y * m, txt, None, loecher[1][0],
                                           True, r.random() < 0.6)
                self._mass_registrieren("laenge", txt, txt, pitch_y, Toleranz("keine"), ausr, b)

        # Lochbild-Angabe
        n_l = nx * ny
        tol_b = self._toleranz_erzeugen({"keine": 6, "iso": 3})
        haupt, anz = self._masstext("Ø", db, tol_b)
        txt = f"{n_l}x {haupt}" if r.random() < 0.7 else f"{n_l}x{haupt}"
        cx, cy = loecher[-1]
        b = self.hinweislinie(cx + db * m / 2 * 0.7, cy + db * m / 2 * 0.7, cx + 15 * MM, cy + 14 * MM, txt)
        self._mass_registrieren("lochbild", txt, f"{n_l}x {anz}", db, tol_b, 0, b)

        # Eckfase mit Winkel
        if r.random() < 0.4:
            fl = r.choice([5, 8, 10, 15])
            wink = r.choice([30, 45, 60])
            fh = fl * math.tan(math.radians(wink))
            if fh < B * 0.5:
                self.c.setFillColorRGB(1, 1, 1)
                p = self.c.beginPath()
                p.moveTo(px + L * m - fl * m, py + B * m)
                p.lineTo(px + L * m, py + B * m)
                p.lineTo(px + L * m, py + B * m - fh * m)
                p.close()
                self.c.drawPath(p, stroke=0, fill=1)
                self.c.setFillColorRGB(0, 0, 0)
                self.linie(px + L * m - fl * m, py + B * m, px + L * m, py + B * m - fh * m, dick=True)
                txt = f"{self.fmt(wink)}°"
                b = self.hinweislinie(px + L * m - fl * m / 2, py + B * m - fh * m / 2 + 1 * MM,
                                      px + L * m + 6 * MM, py + B * m + 8 * MM, txt)
                self._mass_registrieren("winkel", txt, txt, wink, Toleranz("keine"), 0, b)
                txt = self.fmt(fl)
                b = self.masslinie_h(px + L * m - fl * m, px + L * m, py + B * m + 22 * MM, txt,
                                     py + B * m, py + B * m - fh * m)
                self._mass_registrieren("laenge", txt, txt, fl, Toleranz("keine"), 0, b)

        # Seitenansicht (Dicke)
        self._ansicht = "seite"
        sy = py - 30 * MM - t * m
        self.c.setLineWidth(self.linie_dick)
        self.c.rect(px, sy, L * m, t * m)
        for cx, _ in loecher[:nx]:
            self.linie(cx - db * m / 2, sy, cx - db * m / 2, sy + t * m, dash=[3, 1.5])
            self.linie(cx + db * m / 2, sy, cx + db * m / 2, sy + t * m, dash=[3, 1.5])
        tol_t = self._toleranz_erzeugen({"keine": 5, "pm": 3, "iso": 1})
        haupt, anz = self._masstext("", t, tol_t)
        b, ausr = self.masslinie_v(px + L * m + 10 * MM, sy, sy + t * m, haupt, px + L * m, px + L * m,
                                   False, r.random() < 0.5)
        self._mass_registrieren("laenge", haupt, anz, t, tol_t, ausr, b)
        if r.random() < 0.5:
            ra = r.choice(["1,6", "3,2", "0,8"]).replace(",", self.dez)
            txt = f"Ra {ra}"
            b = self.rauheitssymbol(px + L * m * 0.3, sy + t * m + 1 * MM, txt)
            self._mass_registrieren("rauheit", txt, txt, float(ra.replace(",", ".")), Toleranz("keine"), 0, b)
        if r.random() < 0.4:
            wert = r.choice(["0,05", "0,1", "0,02"]).replace(",", self.dez)
            b = self.toleranzrahmen(px + L * m * 0.6, sy - 12 * MM, "ebenheit", wert, "")
            self.linie(px + L * m * 0.6 + 4 * MM, sy - 12 * MM + self.fs * 1.8, px + L * m * 0.6 + 4 * MM, sy)
            self.pfeilspitze(px + L * m * 0.6 + 4 * MM, sy, math.pi / 2)
            self._mass_registrieren("formtoleranz", wert, f"ebenheit {wert}", float(wert.replace(",", ".")),
                                    Toleranz("keine"), 0, b)
        self._ansicht = "vorne"
        self.bauteil_info["geometrie"] = {"L": L, "B": B, "t": t, "lochbild": [nx, ny, db]}

    def flansch_zeichnen(self):
        r = self.rnd
        D = r.choice([60, 80, 100, 120, 140, 160, 200])
        d = r.choice([15, 20, 25, 30, 35, 40, 50])
        if d > D * 0.5:
            d = round(D * 0.3)
        LK = round((D + d) / 2 / 5) * 5
        n_l = r.choice([3, 4, 6, 8])
        db = r.choice([5.5, 6.6, 9, 11, 13.5])
        t = r.choice([8, 10, 12, 15, 20])
        nabe_L = r.choice([0, 0, 15, 20, 25])
        nabe_D = round(d * 1.8 / 5) * 5 if nabe_L else 0
        self.massstab_waehlen(D + 20 + (t + nabe_L) + 40, D + 30)
        m = self.massstab * MM
        zx0, zy0, zx1, zy1 = self.zeichenflaeche
        cx = zx0 + 40 * MM + D * m / 2 + r.uniform(0, 10 * MM)
        cy = zy0 + 35 * MM + D * m / 2 + r.uniform(0, max(0, (zy1 - zy0) - D * m - 80 * MM))

        # Vorderansicht
        self.c.setLineWidth(self.linie_dick)
        self.c.circle(cx, cy, D * m / 2)
        self.c.circle(cx, cy, d * m / 2)
        if nabe_L:
            self.c.circle(cx, cy, nabe_D * m / 2)
        self.c.setLineWidth(self.linie_duenn)
        self.c.setDash([8, 2, 1, 2], 0)
        self.c.circle(cx, cy, LK * m / 2)
        self.c.setDash([], 0)
        self.linie(cx - D * m / 2 - 4 * MM, cy, cx + D * m / 2 + 4 * MM, cy, dash=[8, 2, 1, 2])
        self.linie(cx, cy - D * m / 2 - 4 * MM, cx, cy + D * m / 2 + 4 * MM, dash=[8, 2, 1, 2])
        start = r.choice([0, 90.0 / n_l, 45]) if n_l != 4 else r.choice([0, 45])
        for k in range(n_l):
            a = math.radians(start + 360.0 * k / n_l)
            lx, ly = cx + LK * m / 2 * math.cos(a), cy + LK * m / 2 * math.sin(a)
            self.c.setLineWidth(self.linie_dick)
            self.c.circle(lx, ly, db * m / 2)

        # Durchmesser in der Vorderansicht (durch den Mittelpunkt, schräg = horizontal gezeichnet)
        for wert, praefix, gewichte, y_off in ((D, "Ø", {"keine": 6, "pm": 2}, -D * m / 2 - 12 * MM),
                                                (LK, "Ø", {"keine": 8, "pm": 2}, -D * m / 2 - 21 * MM)):
            tol = self._toleranz_erzeugen(gewichte)
            haupt, anz = self._masstext(praefix, wert, tol)
            b = self.masslinie_h(cx - wert * m / 2, cx + wert * m / 2, cy + y_off, haupt,
                                 cy - (wert * m / 2) * 0.0 if wert == D else None,
                                 None)
            self._mass_registrieren("durchmesser", haupt, anz, wert, tol, 0, b)
        # Bohrung d mit ISO-Toleranz (Hinweislinie)
        tol_d = self._toleranz_erzeugen({"iso": 6, "keine": 2, "pm": 1})
        haupt, anz = self._masstext("Ø", d, tol_d)
        b = self.hinweislinie(cx + d * m / 2 * 0.7, cy + d * m / 2 * 0.7, cx + D * m / 2 + 8 * MM, cy + 8 * MM, haupt)
        if tol_d.art in ("iso", "abmass"):
            bs = self._abmass_stapel(b[2] + 0.5 * MM, self.ph - b[3] + DESCENT * self.fs, tol_d, d, 0)
            b = self.bbox_union(b, bs) if bs else b
        self._mass_registrieren("durchmesser", haupt, anz, d, tol_d, 0, b)
        # Lochbild
        a0 = math.radians(start)
        lx, ly = cx + LK * m / 2 * math.cos(a0), cy + LK * m / 2 * math.sin(a0)
        txt = f"{n_l}x Ø{self.fmt(db)}"
        b = self.hinweislinie(lx + db * m / 2 * 0.7, ly + db * m / 2 * 0.7, cx + D * m / 2 + 8 * MM, cy + D * m / 2 + 4 * MM, txt)
        self._mass_registrieren("lochbild", txt, txt, db, Toleranz("keine"), 0, b)
        # Teilungswinkel als Bogenmaß
        wink = 360.0 / n_l
        rb = LK * m / 2 + 6 * MM
        a1, a2 = start, start + wink
        self.c.setLineWidth(self.linie_duenn)
        self.c.arc(cx - rb, cy - rb, cx + rb, cy + rb, a1, wink)
        for a in (a1, a2):
            ar = math.radians(a)
            self.linie(cx + LK * m / 2 * math.cos(ar), cy + LK * m / 2 * math.sin(ar),
                       cx + (rb + 1.5 * MM) * math.cos(ar), cy + (rb + 1.5 * MM) * math.sin(ar))
        am = math.radians((a1 + a2) / 2)
        txt = f"{self.fmt(wink)}°"
        b = self.text_h(cx + (rb + 3 * MM) * math.cos(am) - (0 if math.cos(am) > 0 else pdfmetrics.stringWidth(txt, self.font, self.fs)),
                        cy + (rb + 3 * MM) * math.sin(am), txt)
        self._mass_registrieren("winkel", txt, txt, wink, Toleranz("keine"), 0, b)
        if r.random() < 0.5:
            txt = f"{n_l}x{self.fmt(wink)}°"
            b = self.text_h(cx - D * m / 2 - 2 * MM, cy + D * m / 2 + 6 * MM, txt)
            self._mass_registrieren("winkel", txt, txt, wink, Toleranz("keine"), 0, b)

        # Schnittansicht rechts
        self._ansicht = "schnitt"
        sx = cx + D * m / 2 + 45 * MM
        self.c.setLineWidth(self.linie_dick)
        # Flanschscheibe
        self.c.rect(sx, cy - D * m / 2, t * m, D * m)
        # Bohrung (weiß überdecken → Linien)
        self.c.setFillColorRGB(1, 1, 1)
        self.c.rect(sx, cy - d * m / 2, t * m + (nabe_L * m), d * m, stroke=0, fill=1)
        self.c.setFillColorRGB(0, 0, 0)
        self.linie(sx, cy - d * m / 2, sx + t * m + nabe_L * m, cy - d * m / 2, dick=True)
        self.linie(sx, cy + d * m / 2, sx + t * m + nabe_L * m, cy + d * m / 2, dick=True)
        if nabe_L:
            self.c.rect(sx + t * m, cy - nabe_D * m / 2, nabe_L * m, nabe_D * m)
        # Schraffur
        self.c.setLineWidth(self.linie_duenn)
        for k in range(int(D * m / (3 * MM))):
            yy = cy - D * m / 2 + k * 3 * MM
            if abs(yy - cy) > d * m / 2:
                self.linie(sx, yy, sx + t * m, yy + t * m)
        self.linie(sx - 4 * MM, cy, sx + t * m + nabe_L * m + 4 * MM, cy, dash=[8, 2, 1, 2])
        # Dicke, Nabenlänge
        tol_t = self._toleranz_erzeugen({"keine": 5, "pm": 3, "abmass": 1})
        haupt, anz = self._masstext("", t, tol_t)
        b = self.masslinie_h(sx, sx + t * m, cy - D * m / 2 - 12 * MM, haupt, cy - D * m / 2, cy - D * m / 2)
        self._mass_registrieren("laenge", haupt, anz, t, tol_t, 0, b)
        if nabe_L:
            txt = self.fmt(nabe_L + t)
            b = self.masslinie_h(sx, sx + (t + nabe_L) * m, cy - D * m / 2 - 21 * MM, txt, None,
                                 cy - nabe_D * m / 2)
            self._mass_registrieren("laenge", txt, txt, nabe_L + t, Toleranz("keine"), 0, b)
            tol_n = self._toleranz_erzeugen({"keine": 5, "iso": 3})
            haupt, anz = self._masstext("Ø", nabe_D, tol_n)
            b, ausr = self.masslinie_v(sx + (t + nabe_L) * m + 10 * MM, cy - nabe_D * m / 2, cy + nabe_D * m / 2,
                                       haupt, sx + (t + nabe_L) * m, sx + (t + nabe_L) * m, False, r.random() < 0.7)
            self._mass_registrieren("durchmesser", haupt, anz, nabe_D, tol_n, ausr, b)
        # Fase an der Bohrung
        if r.random() < 0.6:
            f = r.choice([0.5, 1, 1.5])
            txt = f"{self.fmt(f)}x45°"
            self.linie(sx, cy + d * m / 2 + f * m, sx + f * m, cy + d * m / 2, dick=True)
            b = self.hinweislinie(sx + f * m / 2, cy + d * m / 2 + f * m / 2, sx - 6 * MM, cy + d * m / 2 + 12 * MM, txt)
            self._mass_registrieren("fase", txt, txt, f, Toleranz("keine"), 0, b)
        # Rauheit Planfläche
        if r.random() < 0.6:
            ra = r.choice(["0,8", "1,6", "3,2"]).replace(",", self.dez)
            txt = f"Ra {ra}"
            b = self.rauheitssymbol(sx + t * m + 2 * MM, cy + D * m / 2 - 12 * MM, txt)
            self._mass_registrieren("rauheit", txt, txt, float(ra.replace(",", ".")), Toleranz("keine"), 0, b)
        # Lauftoleranz mit Bezug
        if r.random() < 0.5:
            bb = self.bezugssymbol(sx + t * m + nabe_L * m + 2 * MM, cy + d * m / 2 + 1 * MM, "A")
            self._neutral("A", "bezug", bb)
            wert = r.choice(["0,02", "0,05", "0,03"]).replace(",", self.dez)
            b = self.toleranzrahmen(sx - 2 * MM, cy + D * m / 2 + 8 * MM, "rechtwinklig", wert, "A")
            self.linie(sx + 4 * MM, cy + D * m / 2 + 8 * MM, sx + 4 * MM, cy + D * m / 2)
            self.pfeilspitze(sx + 4 * MM, cy + D * m / 2, -math.pi / 2)
            self._mass_registrieren("formtoleranz", wert, f"rechtwinklig {wert} A", float(wert.replace(",", ".")),
                                    Toleranz("keine"), 0, b)
        # Schnittkennzeichnung
        b = self.text_h(sx + t * m / 2, cy + D * m / 2 + 20 * MM, "A-A", 5 * MM, zentriert=True)
        self._stoerer("A-A", "ansicht", b)
        self._ansicht = "vorne"
        self.bauteil_info["geometrie"] = {"D": D, "d": d, "LK": LK, "n_loecher": n_l, "db": db, "t": t}

    # ── Ablauf ─────────────────────────────────────────────────────────
    def erzeugen(self) -> GroundTruth:
        self.bauteil_info_erzeugen()
        self.rahmen_zeichnen()
        # Schriftfeld braucht Maßstab-Text → Maßstab wird nach Zeichenflächen-Bestimmung gesetzt.
        # Daher: Zeichenfläche/Schriftfeld zuerst mit Platzhalter, Maßstab-Text nachträglich.
        self.massstab_text = "1:1"
        # Zeichenfläche vorab bestimmen (gleiche Logik wie in schriftfeld_zeichnen)
        x0, y0, x1, y1 = self.rahmen
        self.zeichenflaeche = (x0 + 5 * MM, y0 + 62 * MM, x1 - 5 * MM, y1 - 5 * MM)
        if self.typ == "welle":
            self.welle_zeichnen()
        elif self.typ == "platte":
            self.platte_zeichnen()
        else:
            self.flansch_zeichnen()
        self.schriftfeld_zeichnen()
        self.c.showPage()
        self.c.save()

        gt = GroundTruth(
            version="1", generator_version=GENERATOR_VERSION, seed=self.seed,
            datei=os.path.basename(self.pfad_pdf), profil=self.profil,
            seite={"breite_pt": round(self.pw, 2), "hoehe_pt": round(self.ph, 2),
                   "format": self.format_name, "ausrichtung": "quer",
                   "font": self.font, "schriftgroesse_pt": round(self.fs, 2)},
            bauteil={**self.bauteil_info, "massstab": self.massstab_text},
            dezimaltrenner=self.dez,
            schriftfeld_layout=self.schriftfeld_layout,
            schriftfeld_bbox=[round(v, 2) for v in self.schriftfeld_bbox],
            zeichenflaeche_bbox=[round(self.zeichenflaeche[0], 2), round(self.ph - self.zeichenflaeche[3], 2),
                                 round(self.zeichenflaeche[2], 2), round(self.ph - self.zeichenflaeche[1], 2)],
            masse=self.masse, stoerer=self.stoerer, neutral=self.neutral,
        )
        return gt


# ─────────────────────────────────────────
#  EXPORT
# ─────────────────────────────────────────
def yolo_labels(gt: GroundTruth) -> str:
    """YOLO-Format: <klasse> <cx> <cy> <w> <h>, normiert auf Seitenbreite/-höhe, Ursprung oben links."""
    pw, ph = gt.seite["breite_pt"], gt.seite["hoehe_pt"]
    zeilen = []
    for m in gt.masse:
        x0, top, x1, bottom = m.bbox
        zeilen.append(f"{KLASSEN.index(m.typ)} {(x0 + x1) / 2 / pw:.6f} {(top + bottom) / 2 / ph:.6f} "
                      f"{(x1 - x0) / pw:.6f} {(bottom - top) / ph:.6f}")
    x0, top, x1, bottom = gt.schriftfeld_bbox
    zeilen.append(f"{KLASSEN.index('schriftfeld')} {(x0 + x1) / 2 / pw:.6f} {(top + bottom) / 2 / ph:.6f} "
                  f"{(x1 - x0) / pw:.6f} {(bottom - top) / ph:.6f}")
    return "\n".join(zeilen) + "\n"


def ground_truth_speichern(gt: GroundTruth, pfad_json: str):
    with open(pfad_json, "w", encoding="utf-8") as f:
        json.dump(asdict(gt), f, ensure_ascii=False, indent=2)


def zeichnung_erzeugen(pfad_pdf: str, seed: int, typ: str = "zufall", profil: str = "normal") -> GroundTruth:
    """Erzeugt eine Zeichnung samt JSON/TXT. Gleicher Seed ⇒ identische Ausgabe."""
    rnd = random.Random(seed)
    if typ == "zufall":
        typ = rnd.choice(["welle", "welle", "platte", "flansch"])
    z = Zeichnung(rnd, pfad_pdf, typ, profil, seed)
    gt = z.erzeugen()
    basis = os.path.splitext(pfad_pdf)[0]
    ground_truth_speichern(gt, basis + ".json")
    with open(basis + ".txt", "w", encoding="utf-8") as f:
        f.write(yolo_labels(gt))
    return gt


def png_rendern(pfad_pdf: str, dpi: int) -> Optional[str]:
    """Optional: PDF → PNG über pdf2image/Poppler (wie in QS-Suite). Gibt Pfad oder None."""
    try:
        from pdf2image import convert_from_path
    except ImportError:
        return None
    poppler = os.environ.get("POPPLER_PATH")
    try:
        bilder = convert_from_path(pfad_pdf, dpi=dpi, poppler_path=poppler) if poppler \
            else convert_from_path(pfad_pdf, dpi=dpi)
    except Exception as e:  # Poppler fehlt o.ä.
        print(f"PNG-Rendering fehlgeschlagen: {e}")
        return None
    if not bilder:
        return None
    pfad_png = os.path.splitext(pfad_pdf)[0] + ".png"
    bilder[0].save(pfad_png, "PNG")
    return pfad_png


def main(argv=None):
    p = argparse.ArgumentParser(description="Synthetische technische Zeichnungen für Training/Test erzeugen.")
    p.add_argument("--anzahl", type=int, default=10, help="Anzahl Zeichnungen (Standard 10)")
    p.add_argument("--ausgabe", default="training", help="Ausgabeordner (Standard: training)")
    p.add_argument("--seed", type=int, default=42, help="Basis-Seed (Zeichnung i nutzt seed+i)")
    p.add_argument("--typ", choices=["zufall", "welle", "platte", "flansch"], default="zufall")
    p.add_argument("--profil", choices=["einfach", "normal", "schwer", "gemischt"], default="gemischt")
    p.add_argument("--png", action="store_true", help="zusätzlich PNG rendern (benötigt pdf2image + Poppler)")
    p.add_argument("--dpi", type=int, default=150)
    p.add_argument("--praefix", default="zeichnung")
    args = p.parse_args(argv)

    os.makedirs(args.ausgabe, exist_ok=True)
    manifest = []
    profile = ["einfach", "normal", "normal", "schwer"]
    for i in range(args.anzahl):
        seed = args.seed + i
        profil = args.profil if args.profil != "gemischt" else profile[i % len(profile)]
        pfad_pdf = os.path.join(args.ausgabe, f"{args.praefix}_{i + 1:04d}.pdf")
        gt = zeichnung_erzeugen(pfad_pdf, seed, args.typ, profil)
        eintrag = {"datei": gt.datei, "seed": seed, "typ": gt.bauteil["typ"], "profil": profil,
                   "schriftfeld_layout": gt.schriftfeld_layout, "anzahl_masse": len(gt.masse),
                   "anzahl_stoerer": len(gt.stoerer)}
        if args.png:
            png = png_rendern(pfad_pdf, args.dpi)
            eintrag["png"] = os.path.basename(png) if png else None
        manifest.append(eintrag)
        print(f"{gt.datei}: {gt.bauteil['typ']:<8} {profil:<8} {gt.schriftfeld_layout:<12} "
              f"{len(gt.masse):3d} Maße, {len(gt.stoerer):3d} Störer")
    with open(os.path.join(args.ausgabe, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"generator_version": GENERATOR_VERSION, "klassen": KLASSEN, "zeichnungen": manifest},
                  f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.ausgabe, "klassen.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(KLASSEN) + "\n")
    gesamt = sum(e["anzahl_masse"] for e in manifest)
    print(f"\n{len(manifest)} Zeichnungen, {gesamt} Maße → {os.path.abspath(args.ausgabe)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
