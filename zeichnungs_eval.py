# -*- coding: utf-8 -*-
"""
zeichnungs_eval.py — Auswertung der Maßerkennung gegen Ground-Truth
====================================================================

Misst, wie gut ein Erkenner (Standard: masserkennung.stempel_automatisch_erkennen)
die Maße synthetischer Zeichnungen (zeichnungsgenerator.py) findet.

Für jedes Paar <name>.pdf / <name>.json im Ordner:
  - Erkenner ausführen → Liste von Stempeln (x_pdf, y_pdf in PDF-Points, Ursprung oben links)
  - Zuordnung: ein Stempel trifft ein Maß, wenn sein Ankerpunkt in der um
    --toleranz Points erweiterten Ground-Truth-Box liegt (nächste Box gewinnt)
  - Kennzahlen: Treffer (TP), verpasst (FN), Fehlalarm auf Störer (FP_stoerer),
    Fehlalarm sonstige (FP_sonstig), Doppelstempel (doppelt), Präzision, Recall, F1
    — gesamt und aufgeschlüsselt nach Maßtyp, Ausrichtung, Bauteil, Profil, Schriftfeld

Aufruf:
  python zeichnungs_eval.py training
  python zeichnungs_eval.py training --details --json ergebnis.json --min-f1 0.6
  python zeichnungs_eval.py training --erkenner mein_modul:meine_funktion

Ein alternativer Erkenner muss dieselbe Signatur haben:
  funktion(pdf_pfad) -> Liste von Objekten mit Attributen x_pdf, y_pdf (und optional text)

Exit-Code 1, wenn --min-f1 unterschritten wird (für CI geeignet).
Nur Standardbibliothek + die Abhängigkeiten des Erkenners (pdfplumber).
"""
import argparse
import contextlib
import glob
import importlib
import io
import json
import os
import sys
from collections import defaultdict
from typing import Callable, Dict, List, Optional


# ─────────────────────────────────────────
#  ZUORDNUNG
# ─────────────────────────────────────────
def _in_bbox(px: float, py: float, bbox: List[float], tol: float) -> bool:
    x0, top, x1, bottom = bbox
    return (x0 - tol) <= px <= (x1 + tol) and (top - tol) <= py <= (bottom + tol)


def _abstand_mitte(px: float, py: float, bbox: List[float]) -> float:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5


def stempel_zuordnen(stempel: list, gt: dict, toleranz: float = 6.0) -> dict:
    """
    Ordnet erkannte Stempel den Ground-Truth-Objekten zu.

    stempel: Objekte mit .x_pdf/.y_pdf (oder dicts mit 'x_pdf'/'y_pdf'), optional .text
    gt:      geladenes Ground-Truth-JSON des Generators
    Liefert dict mit Listen 'treffer', 'verpasst', 'fp_stoerer', 'fp_sonstig', 'doppelt', 'neutral'.
    """
    def xy(s):
        if isinstance(s, dict):
            return float(s["x_pdf"]), float(s["y_pdf"]), s.get("text")
        return float(s.x_pdf), float(s.y_pdf), getattr(s, "text", None)

    masse = gt["masse"]
    stoerer = gt.get("stoerer", [])
    neutral = gt.get("neutral", [])
    getroffen: Dict[int, dict] = {}
    erg = {"treffer": [], "verpasst": [], "fp_stoerer": [], "fp_sonstig": [], "doppelt": [], "neutral": []}

    for s in stempel:
        px, py, text = xy(s)
        # Kandidaten unter den Maßen
        kand = [m for m in masse if _in_bbox(px, py, m["bbox"], toleranz)]
        if kand:
            m = min(kand, key=lambda m: _abstand_mitte(px, py, m["bbox"]))
            eintrag = {"id": m["id"], "typ": m["typ"], "text_gt": m["text"], "text_erkannt": text,
                       "ausrichtung": m["ausrichtung"], "x": px, "y": py}
            if m["id"] in getroffen:
                erg["doppelt"].append(eintrag)
            else:
                getroffen[m["id"]] = eintrag
                erg["treffer"].append(eintrag)
            continue
        kand_n = [n for n in neutral if _in_bbox(px, py, n["bbox"], toleranz)]
        if kand_n:
            erg["neutral"].append({"text_gt": kand_n[0]["text"], "text_erkannt": text, "x": px, "y": py})
            continue
        kand_s = [t for t in stoerer if _in_bbox(px, py, t["bbox"], toleranz)]
        if kand_s:
            t = min(kand_s, key=lambda t: _abstand_mitte(px, py, t["bbox"]))
            erg["fp_stoerer"].append({"text_gt": t["text"], "kategorie": t["kategorie"],
                                      "text_erkannt": text, "x": px, "y": py})
            continue
        erg["fp_sonstig"].append({"text_erkannt": text, "x": px, "y": py})

    for m in masse:
        if m["id"] not in getroffen:
            erg["verpasst"].append({"id": m["id"], "typ": m["typ"], "text_gt": m["text"],
                                    "ausrichtung": m["ausrichtung"], "anzeige": m.get("anzeige"),
                                    "bbox": m["bbox"]})
    return erg


# ─────────────────────────────────────────
#  KENNZAHLEN
# ─────────────────────────────────────────
class Zaehler:
    def __init__(self):
        self.tp = self.fn = self.fp_stoerer = self.fp_sonstig = self.doppelt = 0

    def add(self, erg: dict):
        self.tp += len(erg["treffer"])
        self.fn += len(erg["verpasst"])
        self.fp_stoerer += len(erg["fp_stoerer"])
        self.fp_sonstig += len(erg["fp_sonstig"])
        self.doppelt += len(erg["doppelt"])

    @property
    def fp(self):
        return self.fp_stoerer + self.fp_sonstig + self.doppelt

    @property
    def praezision(self):
        n = self.tp + self.fp
        return self.tp / n if n else 0.0

    @property
    def recall(self):
        n = self.tp + self.fn
        return self.tp / n if n else 0.0

    @property
    def f1(self):
        p, r = self.praezision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    def as_dict(self):
        return {"tp": self.tp, "fn": self.fn, "fp_stoerer": self.fp_stoerer, "fp_sonstig": self.fp_sonstig,
                "doppelt": self.doppelt, "praezision": round(self.praezision, 4),
                "recall": round(self.recall, 4), "f1": round(self.f1, 4)}


def _zaehler_pro(schluessel: str, ergebnisse: List[dict]) -> Dict[str, Zaehler]:
    gruppen: Dict[str, Zaehler] = defaultdict(Zaehler)
    for e in ergebnisse:
        gruppen[str(e[schluessel])].add(e["zuordnung"])
    return gruppen


def _zaehler_pro_mass(schluessel: str, ergebnisse: List[dict]) -> Dict[str, Zaehler]:
    """Recall aufgeschlüsselt nach Maß-Eigenschaft (typ, ausrichtung). FP werden nicht zugeordnet."""
    gruppen: Dict[str, Zaehler] = defaultdict(Zaehler)
    for e in ergebnisse:
        for t in e["zuordnung"]["treffer"]:
            gruppen[str(t[schluessel])].tp += 1
        for v in e["zuordnung"]["verpasst"]:
            gruppen[str(v[schluessel])].fn += 1
    return gruppen


# ─────────────────────────────────────────
#  ERKENNER
# ─────────────────────────────────────────
def erkenner_laden(spez: Optional[str]) -> Callable:
    if not spez:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from masserkennung import stempel_automatisch_erkennen
        return stempel_automatisch_erkennen
    modul, _, funktion = spez.partition(":")
    if not funktion:
        raise SystemExit("--erkenner erwartet das Format modul:funktion")
    sys.path.insert(0, os.getcwd())
    return getattr(importlib.import_module(modul), funktion)


def ordner_auswerten(ordner: str, erkenner: Callable, toleranz: float = 6.0,
                     leise: bool = True) -> dict:
    pdfs = sorted(glob.glob(os.path.join(ordner, "*.pdf")))
    ergebnisse = []
    for pdf in pdfs:
        js = os.path.splitext(pdf)[0] + ".json"
        if not os.path.exists(js):
            continue
        with open(js, encoding="utf-8") as f:
            gt = json.load(f)
        if leise:
            with contextlib.redirect_stdout(io.StringIO()):
                stempel = erkenner(pdf) or []
        else:
            stempel = erkenner(pdf) or []
        zu = stempel_zuordnen(stempel, gt, toleranz)
        ergebnisse.append({
            "datei": os.path.basename(pdf),
            "bauteil": gt["bauteil"]["typ"],
            "profil": gt.get("profil", "?"),
            "schriftfeld": gt.get("schriftfeld_layout", "?"),
            "font": gt["seite"].get("font", "?"),
            "anzahl_stempel": len(stempel),
            "anzahl_masse": len(gt["masse"]),
            "zuordnung": zu,
        })
    gesamt = Zaehler()
    for e in ergebnisse:
        gesamt.add(e["zuordnung"])
    return {
        "ordner": os.path.abspath(ordner),
        "anzahl_zeichnungen": len(ergebnisse),
        "toleranz_pt": toleranz,
        "gesamt": gesamt.as_dict(),
        "pro_typ": {k: v.as_dict() for k, v in sorted(_zaehler_pro_mass("typ", ergebnisse).items())},
        "pro_ausrichtung": {k: v.as_dict() for k, v in sorted(_zaehler_pro_mass("ausrichtung", ergebnisse).items())},
        "pro_bauteil": {k: v.as_dict() for k, v in sorted(_zaehler_pro("bauteil", ergebnisse).items())},
        "pro_profil": {k: v.as_dict() for k, v in sorted(_zaehler_pro("profil", ergebnisse).items())},
        "pro_schriftfeld": {k: v.as_dict() for k, v in sorted(_zaehler_pro("schriftfeld", ergebnisse).items())},
        "pro_font": {k: v.as_dict() for k, v in sorted(_zaehler_pro("font", ergebnisse).items())},
        "fp_stoerer_pro_kategorie": _fp_kategorien(ergebnisse),
        "zeichnungen": ergebnisse,
    }


def _fp_kategorien(ergebnisse: List[dict]) -> Dict[str, int]:
    z: Dict[str, int] = defaultdict(int)
    for e in ergebnisse:
        for fp in e["zuordnung"]["fp_stoerer"]:
            z[fp["kategorie"]] += 1
    return dict(sorted(z.items(), key=lambda kv: -kv[1]))


# ─────────────────────────────────────────
#  AUSGABE
# ─────────────────────────────────────────
def _tabelle(titel: str, gruppen: Dict[str, dict], nur_recall: bool = False) -> str:
    zeilen = [f"\n{titel}"]
    if nur_recall:
        zeilen.append(f"  {'Gruppe':<16}{'TP':>6}{'FN':>6}{'Recall':>9}")
        for k, v in gruppen.items():
            zeilen.append(f"  {k:<16}{v['tp']:>6}{v['fn']:>6}{v['recall']:>9.3f}")
    else:
        zeilen.append(f"  {'Gruppe':<16}{'TP':>6}{'FN':>6}{'FP':>6}{'Präz.':>8}{'Recall':>8}{'F1':>7}")
        for k, v in gruppen.items():
            fp = v["fp_stoerer"] + v["fp_sonstig"] + v["doppelt"]
            zeilen.append(f"  {k:<16}{v['tp']:>6}{v['fn']:>6}{fp:>6}"
                          f"{v['praezision']:>8.3f}{v['recall']:>8.3f}{v['f1']:>7.3f}")
    return "\n".join(zeilen)


def bericht(erg: dict, details: bool = False) -> str:
    g = erg["gesamt"]
    out = [
        f"Auswertung: {erg['ordner']}",
        f"Zeichnungen: {erg['anzahl_zeichnungen']}   Toleranz: {erg['toleranz_pt']} pt",
        "",
        f"GESAMT   Treffer {g['tp']}   verpasst {g['fn']}   Fehlalarm Störer {g['fp_stoerer']}   "
        f"Fehlalarm sonstige {g['fp_sonstig']}   doppelt {g['doppelt']}",
        f"         Präzision {g['praezision']:.3f}   Recall {g['recall']:.3f}   F1 {g['f1']:.3f}",
    ]
    out.append(_tabelle("Recall nach Maßtyp", erg["pro_typ"], nur_recall=True))
    out.append(_tabelle("Recall nach Ausrichtung (0 = horizontal, 90 = gedreht)", erg["pro_ausrichtung"], True))
    out.append(_tabelle("Nach Bauteil", erg["pro_bauteil"]))
    out.append(_tabelle("Nach Profil", erg["pro_profil"]))
    out.append(_tabelle("Nach Schriftfeld-Layout", erg["pro_schriftfeld"]))
    out.append(_tabelle("Nach Font", erg["pro_font"]))
    if erg["fp_stoerer_pro_kategorie"]:
        out.append("\nFehlalarme auf Störern nach Kategorie")
        for k, v in erg["fp_stoerer_pro_kategorie"].items():
            out.append(f"  {k:<16}{v:>6}")
    if details:
        out.append("\nDETAILS")
        for e in erg["zeichnungen"]:
            z = e["zuordnung"]
            out.append(f"\n{e['datei']}  ({e['bauteil']}, {e['profil']}, {e['schriftfeld']}, {e['font']})  "
                       f"Stempel {e['anzahl_stempel']} / Maße {e['anzahl_masse']}  "
                       f"TP {len(z['treffer'])}  FN {len(z['verpasst'])}  "
                       f"FP {len(z['fp_stoerer']) + len(z['fp_sonstig']) + len(z['doppelt'])}")
            for v in z["verpasst"]:
                out.append(f"    verpasst   {v['typ']:<12} {v['ausrichtung']:>3}°  {v['text_gt']!r}")
            for fp in z["fp_stoerer"]:
                out.append(f"    FP-Störer  {fp['kategorie']:<12}      {fp['text_gt']!r}  erkannt als {fp['text_erkannt']!r}")
            for fp in z["fp_sonstig"]:
                out.append(f"    FP-sonstig ({fp['x']:.0f},{fp['y']:.0f})  erkannt als {fp['text_erkannt']!r}")
            for d in z["doppelt"]:
                out.append(f"    doppelt    {d['typ']:<12}      {d['text_gt']!r}  erkannt als {d['text_erkannt']!r}")
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description="Maßerkennung gegen Generator-Ground-Truth auswerten.")
    p.add_argument("ordner", help="Ordner mit <name>.pdf + <name>.json (Ausgabe von zeichnungsgenerator.py)")
    p.add_argument("--toleranz", type=float, default=6.0, help="Zuordnungstoleranz in PDF-Points (Standard 6)")
    p.add_argument("--details", action="store_true", help="verpasste Maße und Fehlalarme je Zeichnung auflisten")
    p.add_argument("--json", dest="json_pfad", help="vollständiges Ergebnis als JSON speichern")
    p.add_argument("--min-f1", type=float, default=None, help="Exit-Code 1, wenn Gesamt-F1 darunter liegt")
    p.add_argument("--erkenner", default=None, help="alternativer Erkenner als modul:funktion")
    p.add_argument("--laut", action="store_true", help="Ausgaben des Erkenners nicht unterdrücken")
    args = p.parse_args(argv)

    erkenner = erkenner_laden(args.erkenner)
    erg = ordner_auswerten(args.ordner, erkenner, args.toleranz, leise=not args.laut)
    if erg["anzahl_zeichnungen"] == 0:
        print("Keine Paare aus PDF und JSON gefunden.")
        return 2
    print(bericht(erg, args.details))
    if args.json_pfad:
        with open(args.json_pfad, "w", encoding="utf-8") as f:
            json.dump(erg, f, ensure_ascii=False, indent=2)
        print(f"\nJSON gespeichert: {args.json_pfad}")
    if args.min_f1 is not None and erg["gesamt"]["f1"] < args.min_f1:
        print(f"\nF1 {erg['gesamt']['f1']:.3f} < Mindestwert {args.min_f1}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
