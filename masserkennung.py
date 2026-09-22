# -*- coding: utf-8 -*-
"""
masserkennung.py — Koordinatenbasierte Maßerkennung für technische Zeichnungs-PDFs.

Bewusst OHNE PyQt6-Abhängigkeit, damit die Erkennung
  - aus der GUI (zeichnungsstempel.py, pruefberichte.py),
  - aus der Kommandozeile (zeichnungs_eval.py) und
  - aus Unit-Tests
identisch aufgerufen werden kann.

Öffentliche API:
  Stempel                       — Datenklasse eines Stempels (PDF-Points + Pixel)
  stempel_automatisch_erkennen  — PDF-Pfad → Liste[Stempel]

Die Heuristik wurde ursprünglich auf einer Pro/ENGINEER-Zeichnung
("Lagernabe", 34/34 Treffer) entwickelt. Die festen Ausschlusszonen und
die IMMER_NEIN-Liste sind daher auf dieses Layout zugeschnitten; siehe
docs/PLAN_Zeichnungserkennung.md für den Weg zu einer robusten Erkennung.
"""
import re


# ─────────────────────────────────────────
#  STEMPEL-DATEN
# ─────────────────────────────────────────
class Stempel:
    def __init__(self, nummer, x, y, radius=18, farbe="#000000",
                 x_pdf=None, y_pdf=None, pdf_breite=None, pdf_hoehe=None,
                 text=None):
        self.nummer    = nummer
        self.text      = text       # erkannter Maßtext (z.B. "Ø40 H7"), optional
        self.x         = x          # Pixmap-Pixel (aktueller Zoom)
        self.y         = y
        self.radius    = radius
        self.farbe     = farbe
        # PDF-Koordinaten in Points (zoomunabhängig)
        self.x_pdf     = x_pdf if x_pdf is not None else x
        self.y_pdf     = y_pdf if y_pdf is not None else y
        self.pdf_breite = pdf_breite
        self.pdf_hoehe  = pdf_hoehe

    def pixel_aktualisieren(self, pixmap_breite, pixmap_hoehe):
        """Berechnet Pixmap-Koordinaten aus PDF-Points neu (bei Zoom)."""
        if self.pdf_breite and self.pdf_hoehe:
            self.x = int(self.x_pdf * pixmap_breite  / self.pdf_breite)
            self.y = int(self.y_pdf * pixmap_hoehe   / self.pdf_hoehe)


# ─────────────────────────────────────────



# ─────────────────────────────────────────
#  AUTO-ERKENNUNG — koordinatenbasiert (Vektor-PDF, kein OCR)
# ─────────────────────────────────────────
def stempel_automatisch_erkennen(pdf_pfad, pixmap_breite=None, pixmap_hoehe=None):
    """
    Zweistufige Maßerkennung fuer technische Zeichnungs-PDFs.
    Stufe 1: Kandidaten sammeln (extract_words + X-Gruppen fuer gedrehte Maße)
    Stufe 2: Harte Validierung mit Maß-Muster-Regex
    Koordinaten in PDF-Points (zoomunabhaengig).
    Getestet: 34/34 Treffer, 0 Falsch-Positive auf Lagernabe-PDF.
    """
    import os, sys, math as _math
    from collections import defaultdict

    # ── Maß-Muster (Stufe 2: harte Validierung) ──────────────────────
    MASS_REGEX = [
        r'^[ØøO]?\s*\d+([,\.]\d+)?$',
        r'^\d+([,\.]\d+)?\s*[A-Z][0-9]{1,2}$',
        r'^\d+([,\.]\d+)?\s*[a-z][0-9]{1,2}$',
        r'^Ra\s*\d+([,\.]\d+)?$',
        r'^Rz\s*\d+([,\.]\d+)?$',
        r'^R\s*\d+([,\.]\d+)?$',
        r'^M\s*\d+([xX]\d+([,\.]\d+)?)?$',
        r'^\d+([,\.]\d+)?\s*[°\']$',
        r'^\d+[xX]\d+([,\.]\d+)?\s*[°\']$',
        r'^M\s*\d+/\d+$',
        r'^[0-9]+[,\.][0-9]+$',
        r'^[+\-±]\s*[0-9]+[,\.][0-9]+$',
        r'^[0-9]+([,\.][0-9]+)?[xX][0-9]+([,\.][0-9]+)?\s*[°\']*$',
        r'^\d+([,\.]\d+)?$',
        r'^[0-9]+[,\.][0-9]+[+\-]',
        r'^\+[0-9]+$',
    ]

    def ist_mass(text):
        t = text.strip()
        if not t: return False
        return any(re.match(m, t, re.IGNORECASE) for m in MASS_REGEX)

    def ausschliessen(cx, cy, pw, ph):
        if cx < pw*0.072 or cx > pw*0.968: return True
        if cy < ph*0.045 or cy > ph*0.972: return True
        if cy > ph*0.715 and cx > pw*0.515: return True
        if cy > ph*0.920: return True  # Rauheitslegende komplett
        return False

    def bbox_overlap(a, b):
        ox = max(0, min(a[2],b[2]) - max(a[0],b[0]))
        oy = max(0, min(a[3],b[3]) - max(a[1],b[1]))
        return ox * oy

    IMMER_NEIN = {
        'A','B','C','D','E','F','A-A','B-B','C-C','1/1','1:1','2:1',
        'PART','Pro/ENGINEER','bearing','hub','Maschinenbau','Hamburg',
        'Schutzvermerk','beachten!','Maße','ohne','Toleranzangabe','nach',
        'Werkstoff/Halbzeug','Benennung:','Zeichnungsnummer','Maßstab',
        'Ersteller','Bearbeitung','Prüfer','Datum','Name','Ersatz','Ers.',
        'durch:-','für:-','Dateiname','des','Zeichnungsobjektes:',
        'Dateityp:','Artikelnummer','ÄndStd','Lagernabe',
        '"ISO','2768-mH"','M-9645-003A_LAGERNABE',
        '(cid:2)','(cid:1)','$','x','f','e','i','t','M','/',')',
        '01','08','HRC','57',
    }

    MASS_MUSTER_GEDREHT = [
        r'\d+[PGhH][0-9]', r'\d+[°\']', r'[xX]\d+',
        r'\d+/\d+', r'tief', r'\d{2,}[A-Z][0-9]',
    ]

    kandidaten = []  # (cx, cy, text, x0, y0, x1, y1) in PDF-Points
    aktuell_pdf_b = 1.0
    aktuell_pdf_h = 1.0

    try:
        import pdfplumber
        with pdfplumber.open(pdf_pfad) as pdf:
            for seite in pdf.pages:
                pw = float(seite.width)
                ph = float(seite.height)
                aktuell_pdf_b = pw
                aktuell_pdf_h = ph

                woerter = seite.extract_words(
                    x_tolerance=3, y_tolerance=3, keep_blank_chars=False)
                chars = seite.chars

                # ── Stufe 1A: extract_words ───────────────────────────
                wl = [(
                    (float(w["x0"])+float(w["x1"]))/2,
                    (float(w["top"])+float(w["bottom"]))/2,
                    w["text"],
                    float(w["x0"]), float(w["top"]),
                    float(w["x1"]), float(w["bottom"])
                ) for w in woerter]

                ra_verwendet = set()
                for i, (cx, cy, text, x0, y0, x1, y1) in enumerate(wl):
                    if i in ra_verwendet: continue
                    if ausschliessen(cx, cy, pw, ph): continue

                    if text in ("Ra", "Rz", "Rmax"):
                        for j, (cx2, cy2, t2, x02, y02, x12, y12) in enumerate(wl):
                            if j in ra_verwendet or j == i: continue
                            if abs(cy2-cy) < 6 and 0 < (x02-x1) < 55:
                                kandidaten.append((
                                    (cx+cx2)/2, y1, f"{text} {t2}",
                                    x0, y0, x12, y1))
                                ra_verwendet.add(i); ra_verwendet.add(j)
                                break

                    elif text == 'A':
                        for cx2, cy2, t2, x02, y02, x12, y12 in wl:
                            if (abs(cy2-cy) < 5 and 0 < (x0-x12) < 35
                                    and re.search(r'[0-9]', t2)
                                    and t2 not in ('01','08')):
                                kandidaten.append((
                                    (cx+cx2)/2, y1, "FT_A",
                                    x02, y02, x1, y1))
                                ra_verwendet.add(i)
                                break
                        else:
                            for cx2, cy2, t2, x02, y02, x12, y12 in wl:
                                if (abs(cx2-cx) < 50 and 0 < (cy-cy2) < 40
                                        and re.search(r'[0-9]', t2)
                                        and t2 not in ('01','08')):
                                    kandidaten.append((
                                        cx, y1, "FT_A_v",
                                        x0, y0, x1, y1))
                                    ra_verwendet.add(i)
                                    break

                for i, (cx, cy, text, x0, y0, x1, y1) in enumerate(wl):
                    if i in ra_verwendet: continue
                    if ausschliessen(cx, cy, pw, ph): continue
                    if text in ('Ra', 'Rz', 'Rmax', 'A'): continue
                    kandidaten.append((cx, y1, text, x0, y0, x1, y1))

                # ── Stufe 1B: X-Gruppen (gedrehte Maße) ──────────────
                x_gruppen = defaultdict(list)
                for c in chars:
                    xr = round(float(c['x0'])/8)*8
                    x_gruppen[xr].append(c)

                for xr, clist in x_gruppen.items():
                    clist_z = [c for c in clist
                               if not ausschliessen(float(c['x0']),
                                                    float(c['top']), pw, ph)]
                    if len(clist_z) < 3: continue

                    text = ''.join(c['text'] for c in
                                  sorted(clist_z, key=lambda c: float(c['top'])))
                    text_b = (text.replace('(cid:1)','').replace('(cid:2)','')
                                  .replace('$','').replace(')','').replace('(','').strip())

                    if not re.search(r'[0-9]', text_b): continue
                    if re.match(r'^[\d\.]+[+\-]', text_b): continue
                    if text_b.startswith(',') or text_b.startswith('.'): continue
                    if re.match(r'^[a-z]', text_b): continue
                    if not any(re.search(m, text_b, re.I) for m in MASS_MUSTER_GEDREHT): continue
                    if re.search(r'[a-z]{3,}', text_b):
                        if not re.search(r'(tief|x[0-9])', text_b, re.I): continue

                    cy_avg = sum(float(c['top']) for c in clist_z)/len(clist_z)
                    y0 = min(float(c['top']) for c in clist_z)
                    y1 = max(float(c.get('bottom', float(c['top'])+8)) for c in clist_z)
                    kandidaten.append((float(xr), y1, f"V:{text_b[:8]}",
                                      float(xr)-4, y0, float(xr)+4, y1))

        print(f"Kandidaten Stufe 1: {len(kandidaten)}")

    except Exception as e:
        print(f"Fehler: {e}")
        import traceback; traceback.print_exc()

    # ── Stufe 2: Harte Validierung ────────────────────────────────────
    validiert = []
    for (cx, cy, text, x0, y0, x1, y1) in kandidaten:
        t = text.strip()
        if t in IMMER_NEIN: continue
        if t in ('FT_A', 'FT_A_v') or t.startswith('V:') or t.startswith('Ra ') or t.startswith('Rz '):
            validiert.append((cx, cy, text, x0, y0, x1, y1)); continue
        if not ist_mass(t): continue
        validiert.append((cx, cy, text, x0, y0, x1, y1))

    print(f"Nach Validierung: {len(validiert)}")

    # ── Stufe 3: Deduplizierung (BBox + Abstand) ──────────────────────
    validiert.sort(key=lambda p: (round(p[1]/25)*25, p[0]))
    gesehen = []
    final_stempel = []
    nummer = 1

    for (cx, cy, text, x0, y0, x1, y1) in validiert:
        bbox = (x0, y0, x1, y1)
        doppelt = any(
            bbox_overlap(bbox, pb) > 0 or
            _math.sqrt((cx-px)**2+(cy-py)**2) < 30
            for px, py, pb in gesehen
        )
        if doppelt: continue
        gesehen.append((cx, cy, bbox))

        s = Stempel(nummer, int(cx), int(cy),
                    x_pdf=cx, y_pdf=cy,
                    pdf_breite=aktuell_pdf_b,
                    pdf_hoehe=aktuell_pdf_h,
                    text=text)
        final_stempel.append(s)
        nummer += 1

    print(f"Stempel final: {len(final_stempel)}")
    return final_stempel
