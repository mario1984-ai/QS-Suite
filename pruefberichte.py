# -*- coding: utf-8 -*-
"""
pruefberichte.py — Prüfberichte Modul für QS-Suite
Liest Maße aus PDF/Word und erstellt ausfüllbare Prüfberichte.
Unterstützt rotierten Pro/ENGINEER PDF-Text.
"""

import os
import re
import sys
from datetime import date

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QFileDialog, QDialog,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QLineEdit, QDialogButtonBox, QMessageBox,
    QSizePolicy, QSpinBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QColor


# ─────────────────────────────────────────
#  HILFSFUNKTION: Zahl umdrehen
# ─────────────────────────────────────────
def _zahl_umdrehen(s):
    """Dreht rückwärts-Zahlen um: '810.0-' -> '-0.018', '06' -> '60'"""
    s = s.strip()
    if s.endswith('-'):
        return '-' + s[:-1][::-1]
    if s.endswith('+'):
        return '+' + s[:-1][::-1]
    try:
        u = s[::-1]
        float(u)
        return u
    except Exception:
        return s


# ─────────────────────────────────────────
#  TEXT VORVERARBEITEN (rotierten PDF-Text korrigieren)
# ─────────────────────────────────────────
def _text_vorverarbeiten(text):
    """
    Korrigiert rotierten/gespiegelten Text aus Pro/ENGINEER und ähnlichen CAD-PDFs.
    Erkennt rückwärts geschriebene Toleranzblöcke und dreht sie um.
    """
    ersetzungen = []

    # ── Muster 1: P9/G6-Blöcke (oberes Abmaß rückwärts, dann ), (NrBst, Nenn, unteres Abmaß rückwärts)
    # z.B. "810.0-\n)\n(9P\n41\n160.0-" -> "14 P9 -0.018 -0.061"
    p1 = re.compile(
        r'([\d\.]+[\+\-])\n\)\n\((\d+)([A-Za-z]+)\n(\d+)\n([\d\.]+[\+\-])',
        re.MULTILINE
    )
    for m in p1.finditer(text):
        ob_raw  = m.group(1)
        tol_nr  = m.group(2)
        tol_bst = m.group(3)
        nenn_r  = m.group(4)
        un_raw  = m.group(5)

        ob   = _zahl_umdrehen(ob_raw)
        un   = _zahl_umdrehen(un_raw)
        tol  = tol_bst + tol_nr
        nenn = nenn_r[::-1] if (len(nenn_r) > 1 and not nenn_r[::-1].startswith('0')) else nenn_r

        # Größeren Wert als oberes Abmaß
        try:
            v_ob = float(ob)
            v_un = float(un)
            if v_un > v_ob:
                ob, un = un, ob
        except Exception:
            pass

        ersetzungen.append((m.group(0), f"\n{nenn} {tol} {ob} {un}\n"))

    # ── Muster 2: h6/h11-Blöcke: ")\n(6h\n07\n910.0-\n0" -> "70 h6 0 -0.019"
    p2 = re.compile(
        r'\)\n\((\d+)([a-z]+)\n(\d+)\n([\d\.]+[\-])\n(\d)',
        re.MULTILINE
    )
    for m in p2.finditer(text):
        tol_nr  = m.group(1)
        tol_bst = m.group(2)
        nenn_r  = m.group(3)
        un_raw  = m.group(4)

        tol  = tol_bst + tol_nr
        nenn = nenn_r[::-1] if (len(nenn_r) > 1 and not nenn_r[::-1].startswith('0')) else nenn_r
        un   = _zahl_umdrehen(un_raw)
        ob   = "0"

        # Prüfen ob nicht bereits durch Muster 1 erfasst
        bereits = any(m.group(0) in alt for alt, _ in ersetzungen)
        if not bereits:
            ersetzungen.append((m.group(0), f"\n{nenn} {tol} {ob} {un}\n"))

    result = text
    for alt, neu in ersetzungen:
        result = result.replace(alt, neu)

    # ── Einzelne rückwärts-Ganzzahlen in eigener Zeile korrigieren
    # "06" -> "60", "07" -> "70", "08" -> "80", "021" -> "120"
    def _korr_zeile(m):
        s = m.group(1)
        u = s[::-1]
        if u != s and not u.startswith('0') and len(u) >= 2:
            return u
        return s

    result = re.sub(r'^(\d{2,3})$', _korr_zeile, result, flags=re.MULTILINE)
    return result


# ─────────────────────────────────────────
#  MAßE AUS TEXT EXTRAHIEREN
# ─────────────────────────────────────────
def masse_aus_text_extrahieren(text_roh):
    """
    Erkennt alle Maße aus technischen Zeichnungen (PDF/Word).
    Unterstützt ISO-Toleranzen, ±-Toleranzen, Fasen, Radien, Winkel.
    Verarbeitet auch rotierten Pro/ENGINEER PDF-Text.
    """
    text = _text_vorverarbeiten(text_roh)
    masse = []

    # ── 1. ISO-Toleranz voll: "14 P9 -0.018 -0.061" oder "70 h6 0 -0.019" ──
    for m in re.finditer(
            r'(\d+[\.,]?\d*)\s+([A-Za-z]{1,2}\d+)\s+([\+\-]?\d+[\.,]?\d*)\s+([\+\-]\d+[\.,]?\d*)',
            text, re.MULTILINE):
        nenn = m.group(1)
        tol  = m.group(2)
        try:
            v1, v2 = float(m.group(3)), float(m.group(4))
            ob = m.group(3) if v1 >= v2 else m.group(4)
            un = m.group(4) if v1 >= v2 else m.group(3)
        except Exception:
            ob, un = m.group(3), m.group(4)

        masse.append({
            'nennmass': nenn,
            'toleranz': f"{tol} ({ob} / {un})",
            'merkmal':  f"Ø{nenn} {tol}",
            'position': m.start(),
            'typ':      'iso'
        })

    # ── 2. ±-Toleranz: "25.5±0.1" ──
    for m in re.finditer(r'(\d+[\.,]\d+|\d+)\s*[±]\s*(\d+[\.,]\d+|\d+)', text):
        bereits = any(abs(e['position'] - m.start()) < 8 for e in masse)
        if not bereits:
            masse.append({
                'nennmass': m.group(1).replace(',', '.'),
                'toleranz': f"±{m.group(2).replace(',', '.')}",
                'merkmal':  '',
                'position': m.start(),
                'typ':      'pm'
            })

    # ── 3. +0.2/0 Toleranz (mehrzeilig) ──
    for m in re.finditer(r'(\+\d+[\.,]\d+)\n(\d+[\.,]\d+)\n(\d)', text, re.MULTILINE):
        bereits = any(abs(e['position'] - m.start()) < 8 for e in masse)
        if not bereits:
            masse.append({
                'nennmass': m.group(2).replace(',', '.'),
                'toleranz': f"{m.group(1)}/{m.group(3)}",
                'merkmal':  '',
                'position': m.start(),
                'typ':      'plus_null'
            })

    # ── 4. Fase: 1.2x30° oder 1x45° ──
    for m in re.finditer(r'(\d+[\.,]?\d*)\s*[xX]\s*(\d+)\s*°', text):
        bereits = any(abs(e['position'] - m.start()) < 4 for e in masse)
        if not bereits:
            nenn = m.group(1).replace(',', '.')
            grad = m.group(2)
            masse.append({
                'nennmass': nenn,
                'toleranz': f"x{grad}°",
                'merkmal':  f"Fase {nenn}x{grad}°",
                'position': m.start(),
                'typ':      'fase'
            })

    # ── 5. Teilungswinkel mehrzeilig: "6\nx\n6" = 6 Bohrungen à 60° ──
    for m in re.finditer(r'^(\d+)\nx\n(\d+)$', text, re.MULTILINE):
        bereits = any(abs(e['position'] - m.start()) < 8 for e in masse)
        if not bereits:
            anz  = m.group(1)
            grad = m.group(2)
            masse.append({
                'nennmass': grad,
                'toleranz': f"{anz}x",
                'merkmal':  f"{anz}x {grad}° Teilung",
                'position': m.start(),
                'typ':      'teilung'
            })

    # ── 6. Radius: R2, R3.5 ──
    for m in re.finditer(r'\bR(\d+[\.,]?\d*)\b', text):
        bereits = any(abs(e['position'] - m.start()) < 4 for e in masse)
        if not bereits:
            masse.append({
                'nennmass': m.group(1),
                'toleranz': '',
                'merkmal':  f"Radius R{m.group(1)}",
                'position': m.start(),
                'typ':      'radius'
            })

    # ── 7. Winkel allein: 30°, 45° (nicht Teil von Fase) ──
    for m in re.finditer(r'(?<![xX\d])(\d+[\.,]?\d*)\s*°', text):
        bereits = any(abs(e['position'] - m.start()) < 4 for e in masse)
        kontext = text[max(0, m.start()-5):m.start()]
        if not bereits and 'x' not in kontext.lower():
            masse.append({
                'nennmass': m.group(1).replace(',', '.'),
                'toleranz': '°',
                'merkmal':  f"Winkel {m.group(1)}°",
                'position': m.start(),
                'typ':      'winkel'
            })

    # ── 8. Dezimalmaße: 41.5, 3.4, 28.8 ──
    for m in re.finditer(r'\b(\d+[\.,]\d+)\b', text):
        bereits = any(abs(e['position'] - m.start()) < 5 for e in masse)
        kontext = text[max(0, m.start()-20):m.start()]
        if bereits:
            continue
        if any(x in kontext for x in ['Ra ', 'HRC', 'ISO', 'Blatt', 'Gew', 'Eins']):
            continue
        val = float(m.group(1).replace(',', '.'))
        # Ra-Werte rausfiltern
        if val in [0.4, 0.8, 1.6, 3.2, 6.3, 12.5, 25.0, 0.02]:
            continue
        if 0.1 <= val <= 2000:
            masse.append({
                'nennmass': m.group(1).replace(',', '.'),
                'toleranz': '',
                'merkmal':  '',
                'position': m.start(),
                'typ':      'dezimal'
            })

    # ── 9. Ganzzahlen: 55, 80, 100 etc. ──
    for m in re.finditer(r'(?<![.\d,xX/\-\+])(\d{1,3})(?![.\d,°xX])', text):
        bereits = any(abs(e['position'] - m.start()) < 4 for e in masse)
        if bereits:
            continue
        kontext_vor = text[max(0, m.start()-35):m.start()]
        if any(x in kontext_vor for x in
               ['Ra ', 'HRC', 'ISO', 'Blatt', 'Gew', '201', '202',
                'Dat', 'Nam', 'Ers', 'Art', 'Maß', 'Bearbeitung']):
            continue
        val_str = m.group(1)
        try:
            val = int(val_str)
        except Exception:
            continue
        if val in range(2010, 2030):
            continue
        # Formtoleranz 0.02 skip
        if val_str == '02':
            continue
        if 2 <= val <= 500:
            masse.append({
                'nennmass': val_str,
                'toleranz': '',
                'merkmal':  '',
                'position': m.start(),
                'typ':      'ganz'
            })

    # ── Deduplizieren und sortieren ──
    gesehen = set()
    eindeutig = []
    for m in sorted(masse, key=lambda x: x['position']):
        key = round(m['position'] / 4)
        if key not in gesehen:
            gesehen.add(key)
            eindeutig.append(m)

    # ── Merkmal-Nummern vergeben ──
    for i, m in enumerate(eindeutig, 1):
        if not m['merkmal']:
            m['merkmal'] = f"Maß {i}"

    return eindeutig


# ─────────────────────────────────────────
#  PDF EINLESEN
# ─────────────────────────────────────────
def _ist_technische_zeichnung(seite, text):
    """
    Erkennt ob eine PDF-Seite eine technische Zeichnung ist
    (wenig zusammenhängender Text, viele kurze Zahlen/Maße)
    oder ein strukturiertes Protokoll (viel Fließtext).
    """
    woerter = seite.extract_words(x_tolerance=3, y_tolerance=3) or []
    if not woerter:
        return False
    # Zeichnungen haben viele kurze Wörter (Maßzahlen)
    kurze = sum(1 for w in woerter if len(w["text"]) <= 6)
    anteil_kurz = kurze / len(woerter) if woerter else 0
    # Wenig zusammenhängender Text = Zeichnung
    zeilen = [z for z in text.split("\n") if z.strip()]
    avg_zeilenlaenge = (sum(len(z) for z in zeilen) / len(zeilen)) if zeilen else 0
    return anteil_kurz > 0.65 and avg_zeilenlaenge < 40


def _masse_aus_zeichnung(seite):
    """
    Extrahiert Maße aus technischer Zeichnung via koordinatenbasierter
    Erkennung (übernommen aus zeichnungsstempel.py).
    Gibt Liste von Maß-Strings zurück.
    """
    import re, math
    from collections import defaultdict

    pw = float(seite.width)
    ph = float(seite.height)

    def ausschliessen(cx, cy):
        if cx < pw*0.072 or cx > pw*0.968: return True
        if cy < ph*0.045 or cy > ph*0.972: return True
        if cy > ph*0.715 and cx > pw*0.515: return True
        if cy > ph*0.920: return True
        return False

    NEIN = {
        'A','B','C','D','E','F','A-A','B-B','1/1','1:1',
        'PART','Pro/ENGINEER','bearing','hub','Maschinenbau',
        'Hamburg','Schutzvermerk','beachten!','Maße','ohne',
        'Toleranzangabe','nach','Werkstoff/Halbzeug','Benennung:',
        'Zeichnungsnummer','Maßstab','Ersteller','Bearbeitung',
        'Prüfer','Datum','Name','Ersatz','Ers.','durch:-','für:-',
        'Dateiname','des','Zeichnungsobjektes:','Dateityp:',
        'Artikelnummer','ÄndStd','(cid:2)','(cid:1)','$',
        '01','08','HRC',
    }
    NEIN_RE = [
        r'^[A-Za-z]{5,}$', r'^[A-Z][a-z]{4,}',
        r'^\d{4}$', r'^\d{1,2}\.\d{2}\.\d{4}$',
        r'^M-\d', r'^\d{7,}$', r'^\d+\.\d+[+\-]$',
        r'^Gew\.', r'^AEM\d', r'^16MnCr', r'^1\.713',
    ]
    MASS_REGEX = [
        r'^[ØøO]?\s*\d+([,\.]\d+)?$',
        r'^\d+([,\.]\d+)?\s*[A-Z][0-9]{1,2}$',
        r'^\d+([,\.]\d+)?\s*[a-z][0-9]{1,2}$',
        r'^Ra\s*\d+([,\.]\d+)?$',
        r'^R\s*\d+([,\.]\d+)?$',
        r'^\\d+([,\\.]\\d+)?\\s*[\xc2\xb0]$',
        r'^\\d+[xX]\\d+([,\\.]\\d+)?\\s*[\xc2\xb0]*$',
        r'^\d+[xX]\d+([,\.]\d+)?\s*[°]*$',
        r'^M\s*\d+/\d+$',
        r'^[0-9]+[,\.][0-9]+$',
        r'^[+\-±]\s*[0-9]+[,\.][0-9]+$',
        r'^\d+([,\.]\d+)?$',
        r'^[0-9]+[,\.][0-9]+[+\-]',
        r'^\+[0-9]+$',
    ]
    MASS_MUSTER_GEDREHT = [
        r'\d+[PGhH][0-9]', r'\d+[°]', r'[xX]\d+',
        r'\d+/\d+', r'tief', r'\d{2,}[A-Z][0-9]',
    ]

    def ja(text):
        t = text.strip()
        if not t or t in NEIN: return False
        for m in NEIN_RE:
            if re.match(m, t): return False
        if re.search(r'[0-9]', t):
            return any(re.match(m, t, re.I) for m in MASS_REGEX)
        return False

    woerter = seite.extract_words(x_tolerance=3, y_tolerance=3) or []
    chars   = seite.chars or []
    masse_gefunden = []

    # Methode 1: extract_words
    wl = [(
        (float(w["x0"])+float(w["x1"]))/2,
        (float(w["top"])+float(w["bottom"]))/2,
        w["text"], float(w["x0"]), float(w["x1"])
    ) for w in woerter]

    ra_verwendet = set()
    for i, (cx, cy, text, x0, x1) in enumerate(wl):
        if i in ra_verwendet: continue
        if ausschliessen(cx, cy): continue
        if text in ("Ra","Rz","Rmax"):
            for j, (cx2, cy2, t2, x02, x12) in enumerate(wl):
                if j in ra_verwendet or j==i: continue
                if abs(cy2-cy)<6 and 0<(x02-x1)<55:
                    masse_gefunden.append(f"{text} {t2}")
                    ra_gebruikt = True
                    ra_verwendet.add(i); ra_verwendet.add(j); break
        elif text == 'A':
            for cx2,cy2,t2,x02,x12 in wl:
                if (abs(cy2-cy)<5 and 0<(x0-x12)<35
                        and re.search(r'[0-9]',t2)
                        and t2 not in ('01','08')):
                    masse_gefunden.append(f"0,02 A")
                    ra_gebruikt = True
                    ra_verwendet.add(i); break

    for i, (cx, cy, text, x0, x1) in enumerate(wl):
        if i in ra_gebruikt if False else i in ra_gebruikt if False else False: continue
        if ausschliessen(cx, cy): continue
        if text in ('Ra','Rz','Rmax','A'): continue
        if ja(text):
            masse_gefunden.append(text)

    # Methode 2: X-Gruppen (gedreht)
    x_gruppen = defaultdict(list)
    for c in chars:
        xr = round(float(c['x0'])/8)*8
        x_gruppen[xr].append(c)

    for xr, clist in x_gruppen.items():
        cz = [c for c in clist if not ausschliessen(float(c['x0']),float(c['top']))]
        if len(cz) < 3: continue
        t = ''.join(c['text'] for c in sorted(cz, key=lambda c: float(c['top'])))
        t = t.replace('(cid:1)','').replace('(cid:2)','').replace('$','').replace(')','').replace('(','').strip()
        if not re.search(r'[0-9]', t): continue
        if re.match(r'^[\d\.]+[+\-]', t): continue
        if t.startswith(',') or t.startswith('.'): continue
        if re.match(r'^[a-z]', t): continue
        if not any(re.search(m, t, re.I) for m in MASS_MUSTER_GEDREHT): continue
        if re.search(r'[a-z]{3,}', t):
            if not re.search(r'(tief|x[0-9])', t, re.I): continue
        masse_gefunden.append(t)

    return list(dict.fromkeys(masse_gefunden))  # Deduplizieren


def pdf_text_lesen(pfad):
    try:
        import pdfplumber
        text = ""
        with pdfplumber.open(pfad) as pdf:
            for seite in pdf.pages:
                seiten_text = seite.extract_text()
                if seiten_text:
                    text += seiten_text + "\n"

                # Automatisch erkennen ob Zeichnung
                if _ist_technische_zeichnung(seite, seiten_text or ""):
                    # Koordinatenbasierte Erkennung
                    masse_strings = _masse_aus_zeichnung(seite)
                    # Als strukturierten Text zurückgeben
                    # (masse_aus_text_extrahieren verarbeitet ihn weiter)
                    text += "\n".join(masse_strings) + "\n"

        return text, None
    except ImportError:
        return None, "pdfplumber nicht installiert. Bitte: pip install pdfplumber"
    except Exception as e:
        return None, f"PDF-Fehler: {e}"


# ─────────────────────────────────────────
#  WORD EINLESEN
# ─────────────────────────────────────────
def word_text_lesen(pfad):
    try:
        from docx import Document
        doc = Document(pfad)
        text = ""
        for para in doc.paragraphs:
            text += para.text + "\n"
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    text += cell.text + "\t"
                text += "\n"
        return text, None
    except ImportError:
        return None, "python-docx nicht installiert. Bitte: pip install python-docx"
    except Exception as e:
        return None, f"Word-Fehler: {e}"


# ─────────────────────────────────────────
#  PRÜFBERICHT HTML ERSTELLEN
# ─────────────────────────────────────────
def pruefbericht_html_erstellen(masse, bauteil="", firma="QS-Suite",
                                 auftrag="", pruefer=""):
    heute  = date.today().strftime("%d.%m.%Y")
    dok_nr = f"PB-{date.today().strftime('%Y%m%d')}-{len(masse):02d}"

    zeilen = ""
    for i, m in enumerate(masse, 1):
        zeilen += f"""
        <tr>
          <td class="nr">{i}</td>
          <td class="merkmal">{m.get('merkmal','')}</td>
          <td class="nennmass">{m.get('nennmass','')}</td>
          <td class="toleranz">{m.get('toleranz','')}</td>
          <td class="istmass"><div class="eingabe">&nbsp;</div></td>
          <td class="abw"><div class="eingabe">&nbsp;</div></td>
          <td class="io"><div class="io-box">&nbsp;</div></td>
        </tr>"""

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>Prüfbericht {bauteil}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: Arial, sans-serif; font-size: 11px;
          color: #1e293b; padding: 15mm; background: white; }}
  .print-btn {{ background: #4a9eff; color: white; border: none;
    padding: 10px 25px; border-radius: 5px; font-size: 13px;
    cursor: pointer; margin-bottom: 15px; display: inline-block; }}
  .print-btn:hover {{ background: #2a7edd; }}
  .header {{ display: flex; justify-content: space-between;
    align-items: flex-start; border-bottom: 2px solid #1e2a3a;
    padding-bottom: 10px; margin-bottom: 12px; }}
  .firma-name {{ font-size: 18px; font-weight: bold; color: #1e2a3a; }}
  .firma-sub {{ font-size: 9px; color: #888; margin-top: 2px; }}
  .dok-info {{ text-align: right; font-size: 9px; color: #666; }}
  .titel {{ background: #1e2a3a; color: white; text-align: center;
    font-size: 13px; font-weight: bold; padding: 7px; margin-bottom: 10px;
    letter-spacing: 1px; }}
  .meta {{ display: grid; grid-template-columns: repeat(3, 1fr);
    gap: 6px; border: 1px solid #ccc; padding: 8px;
    margin-bottom: 12px; background: #f8fafc; }}
  .meta-item {{ display: flex; flex-direction: column; }}
  .meta-label {{ font-size: 8px; color: #888; text-transform: uppercase;
    margin-bottom: 2px; }}
  .meta-value {{ font-weight: bold; border-bottom: 1px solid #aaa;
    min-height: 18px; padding: 2px 4px; font-size: 11px; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 8px; }}
  thead tr {{ background: #1e2a3a; }}
  th {{ color: white; padding: 6px 4px; font-size: 10px;
    text-align: center; border: 1px solid #1e2a3a; }}
  td {{ padding: 3px 4px; border: 1px solid #ccc;
    text-align: center; font-size: 11px; vertical-align: middle; }}
  td.nr {{ width: 30px; background: #f0f4f8; font-weight: bold; }}
  td.merkmal {{ text-align: left; min-width: 120px; }}
  td.nennmass {{ font-weight: bold; width: 80px; }}
  td.toleranz {{ width: 100px; color: #555; }}
  td.istmass {{ width: 110px; }}
  td.abw {{ width: 80px; }}
  td.io {{ width: 60px; }}
  .eingabe {{ border-bottom: 1px solid #333; min-height: 16px; margin: 1px 5px; }}
  .io-box {{ width: 40px; height: 16px; border: 1px solid #333; margin: auto; }}
  tr:nth-child(even) {{ background: #f8fafc; }}
  .legende {{ font-size: 9px; color: #666; border: 1px solid #eee;
    padding: 5px; margin-bottom: 15px; background: #fafafa; }}
  .footer {{ display: grid; grid-template-columns: 1fr 1fr 1fr;
    gap: 20px; margin-top: 20px; }}
  .sign {{ border-top: 1px solid #333; padding-top: 5px;
    text-align: center; font-size: 10px; color: #555; min-height: 40px; }}
  .gesamt-box {{ border: 2px solid #1e2a3a; padding: 8px;
    text-align: center; font-weight: bold; font-size: 12px; }}
  @media print {{ .print-btn {{ display: none; }} body {{ padding: 8mm; }} }}
</style>
</head><body>
<button class="print-btn" onclick="window.print()">
  🖨️&nbsp; Drucken / Als PDF speichern
</button>
<div class="header">
  <div>
    <div class="firma-name">{firma}</div>
    <div class="firma-sub">Qualitätssicherung — Prüfwesen</div>
  </div>
  <div class="dok-info">
    Dok-Nr.: {dok_nr}<br>Erstellt: {heute}<br>Rev.: 00
  </div>
</div>
<div class="titel">P R Ü F B E R I C H T &nbsp;—&nbsp; M A S S P R Ü F U N G</div>
<div class="meta">
  <div class="meta-item">
    <span class="meta-label">Bauteil / Zeichnung</span>
    <span class="meta-value">{bauteil or '&nbsp;'}</span>
  </div>
  <div class="meta-item">
    <span class="meta-label">Auftrag-Nr.</span>
    <span class="meta-value">{auftrag or '&nbsp;'}</span>
  </div>
  <div class="meta-item">
    <span class="meta-label">Prüfdatum</span>
    <span class="meta-value">&nbsp;</span>
  </div>
  <div class="meta-item">
    <span class="meta-label">Prüfer</span>
    <span class="meta-value">{pruefer or '&nbsp;'}</span>
  </div>
  <div class="meta-item">
    <span class="meta-label">Menge geprüft / Losgröße</span>
    <span class="meta-value">&nbsp;</span>
  </div>
  <div class="meta-item">
    <span class="meta-label">Messmittel</span>
    <span class="meta-value">&nbsp;</span>
  </div>
</div>
<table>
  <thead>
    <tr>
      <th>Nr.</th><th>Merkmal / Maß</th><th>Nennmaß</th>
      <th>Toleranz</th><th>Ist-Maß</th><th>Abweichung</th><th>i.O./n.i.O.</th>
    </tr>
  </thead>
  <tbody>{zeilen}</tbody>
</table>
<div class="legende">
  <strong>Legende:</strong>&nbsp;
  i.O. = in Ordnung (innerhalb Toleranz) &nbsp;|&nbsp;
  n.i.O. = nicht in Ordnung &nbsp;|&nbsp;
  Abweichung = Ist-Maß − Nennmaß
</div>
<div class="footer">
  <div class="sign">
    Geprüft von<br><br>_________________________<br>Datum / Unterschrift
  </div>
  <div class="sign">
    Freigabe Qualitätssicherung<br><br>_________________________<br>Datum / Unterschrift
  </div>
  <div>
    <div class="gesamt-box">
      Gesamtbeurteilung:<br><br>&nbsp;&nbsp; ☐ i.O. &nbsp;&nbsp;&nbsp; ☐ n.i.O. &nbsp;&nbsp;
    </div>
  </div>
</div>
</body></html>"""




# ─────────────────────────────────────────
#  WORD-VORLAGE MIT MAßEN BEFÜLLEN
# ─────────────────────────────────────────
def vorlage_befuellen(vorlage_pfad, masse, bauteil="", auftrag="", firma=""):
    """
    Befüllt eine Word-Prüfberichtsvorlage mit erkannten Maßen.
    - Bereinigt vorher eingetragene Maße automatisch
    - Nutzt leere Zeilen für zusätzliche Maße
    - Behält feste Forderungen (Ra, Formtoleranzen etc.) unverändert
    - Unterstützt Platzhalter-Modus: {{MAß_1}}, {{TOL_1}} etc.
    """
    try:
        from docx import Document
        import re as _re

        # Original-Vorlage als Basis
        basis_pfad = vorlage_pfad
        if "_ausgefuellt_" in os.path.basename(vorlage_pfad):
            original = _re.sub(r'_ausgefuellt_\d{8}', '', vorlage_pfad)
            if os.path.exists(original):
                basis_pfad = original

        doc   = Document(basis_pfad)
        heute = date.today().strftime("%d.%m.%Y")

        # ── Hilfsfunktionen ──────────────────────────────
        def cell_text(cell):
            return " ".join(p.text for p in cell.paragraphs).strip()

        def setze_para_text(para, text):
            if not para.runs:
                para.add_run(text)
                return
            para.runs[0].text = text
            for r in para.runs[1:]:
                r.text = ""

        def setze_cell(cell, text):
            if cell.paragraphs:
                setze_para_text(cell.paragraphs[0], text)

        def ist_maß_zelle(text):
            """Erkennt reine Maßzellen die bereinigt werden sollen."""
            t = text.strip()
            if not t or len(t) > 80 or "{{" in t:
                return False
            # Feste Forderungen behalten: Ra, Formtoleranzen mit |, Texte
            if any(k in t for k in ["Ra", "| A", "//", "Einsatz", "gem.", "i.O"]):
                return False
            muster = [
                _re.compile(r'^[ØÃ∅]?\s*\d+[.,]?\d*\s*(?:[A-Za-z]{1,2}\d+\s*(?:[\+\-]\d+[.,]?\d*\s*){0,2})?$'),
                _re.compile(r'^\d+[.,]?\d*\s*[xX]\s*\d+\s*°$'),
                _re.compile(r'^M\d+(?:[xX/]\d+)?$'),
                _re.compile(r'^\d+[.,]?\d*°$'),
                _re.compile(r'^R\d+[.,]?\d*$'),
            ]
            return any(m.match(t) for m in muster)

        def ist_leer_datenzeile(row, maß_sp, ref_sp):
            maß = cell_text(row.cells[maß_sp])
            ref = cell_text(row.cells[ref_sp])
            ist = cell_text(row.cells[2]) if len(row.cells) > 2 else ""
            return not maß and not ist and not ref

        def ist_kopfzeile(row):
            texte = " ".join(cell_text(c) for c in row.cells).lower()
            kw = ["forderung", "spezifik", "ref", "ist-wert", "lieferant",
                  "merkmal", "ja", "nein", "prüfmerkmal"]
            return sum(1 for k in kw if k in texte) >= 2

        # ── Platzhalter-Modus prüfen ──────────────────────
        alle_texte = (
            [p.text for p in doc.paragraphs] +
            [cell_text(c)
             for tbl in doc.tables
             for row in tbl.rows
             for c in row.cells]
        )
        hat_platzhalter = any("{{" in t for t in alle_texte)

        if hat_platzhalter:
            # ═══ MODUS 1: Platzhalter ═══
            ers = {
                "{{BAUTEIL}}": bauteil or "",
                "{{DATUM}}":   heute,
                "{{PRUEFER}}": "",
                "{{AUFTRAG}}": auftrag or "",
                "{{FIRMA}}":   firma or "",
            }
            for i, m in enumerate(masse, 1):
                ers[f"{{{{MAß_{i}}}}}"]     = m.get("nennmass", "")
                ers[f"{{{{TOL_{i}}}}}"]     = m.get("toleranz", "")
                ers[f"{{{{MERKMAL_{i}}}}}"] = m.get("merkmal", f"Maß {i}")

            def ersetze_para(para):
                full = "".join(r.text for r in para.runs)
                if "{{" in full:
                    neu = full
                    for alt, val in ers.items():
                        neu = neu.replace(alt, val)
                    neu = _re.sub(r'\{\{[^}]+\}\}', '', neu)
                    setze_para_text(para, neu)

            for p in doc.paragraphs:
                ersetze_para(p)
            for tbl in doc.tables:
                for row in tbl.rows:
                    for cell in row.cells:
                        for p in cell.paragraphs:
                            ersetze_para(p)

        else:
            # ═══ MODUS 2: Tabellen-Modus (EMPB / Prüfbericht-Format) ═══

            # Metadaten in Kopftabelle eintragen
            for tbl in doc.tables:
                for row in tbl.rows:
                    for cell in row.cells:
                        ct = cell_text(cell)
                        if ct.startswith("Benennung:") and bauteil:
                            setze_cell(cell, "Benennung: " + bauteil)
                        elif ct.startswith("Zeichnungsnummer:") and bauteil:
                            setze_cell(cell, "Zeichnungsnummer: " + bauteil)
                        elif ct.startswith("Stand/Datum:"):
                            setze_cell(cell, "Stand/Datum: " + heute)

            # Prüf-Tabelle finden (größte Tabelle mit Forderungen-Spalte)
            pruef_tbls = []
            for tbl in doc.tables:
                for row in tbl.rows:
                    if ist_kopfzeile(row):
                        pruef_tbls.append(tbl)
                        break

            if not pruef_tbls and doc.tables:
                pruef_tbls = [max(doc.tables, key=lambda t: len(t.rows))]

            maß_idx = 0

            for pruef_tbl in pruef_tbls:
                rows = list(pruef_tbl.rows)

                # Kopfzeile + Spalten bestimmen
                kopf_idx   = 0
                maß_spalte = 1
                ref_spalte = 0

                for r_idx, row in enumerate(rows):
                    if ist_kopfzeile(row):
                        kopf_idx = r_idx
                        # Spalten aus Header
                        header = [cell_text(c) for c in row.cells]
                        for i, h in enumerate(header):
                            hl = h.lower()
                            if any(k in hl for k in ["forderung","spezifik","merkmal","maß"]):
                                maß_spalte = i
                            if any(k in hl for k in ["ref","nr.","pos","lfd"]):
                                ref_spalte = i
                        break

                # Letzte Kopfzeile finden (manche Tabellen haben 2 Header-Zeilen)
                for r_idx in range(kopf_idx + 1, min(kopf_idx + 3, len(rows))):
                    if ist_kopfzeile(rows[r_idx]):
                        kopf_idx = r_idx

                daten_start = kopf_idx + 1

                for r_idx, row in enumerate(rows[daten_start:], daten_start):
                    if maß_idx >= len(masse):
                        break
                    if len(row.cells) <= maß_spalte:
                        continue

                    maß_cell = row.cells[maß_spalte]
                    ref_cell  = row.cells[ref_spalte]
                    maß_text  = cell_text(maß_cell)

                    m       = masse[maß_idx]
                    nenn    = m.get("nennmass", "")
                    tol     = m.get("toleranz", "")
                    eintrag = f"{nenn} {tol}".strip() if tol else nenn

                    if ist_maß_zelle(maß_text):
                        # Bereinigen + neu befüllen
                        for p in maß_cell.paragraphs:
                            setze_para_text(p, "")
                        setze_cell(maß_cell, eintrag)
                        setze_cell(ref_cell, str(maß_idx + 1))
                        maß_idx += 1

                    elif ist_leer_datenzeile(row, maß_spalte, ref_spalte):
                        # Leere Zeile nutzen
                        setze_cell(maß_cell, eintrag)
                        setze_cell(ref_cell, str(maß_idx + 1))
                        maß_idx += 1

                    # Feste Forderungen (Ra, Formtoleranzen) → unverändert

        # Ausgabe
        basis    = os.path.splitext(basis_pfad)[0]
        out_pfad = f"{basis}_ausgefuellt_{date.today().strftime('%Y%m%d')}.docx"
        doc.save(out_pfad)
        return out_pfad, None

    except ImportError:
        return None, "python-docx nicht installiert. Bitte: pip install python-docx"
    except Exception as e:
        return None, f"Fehler: {e}"

# ─────────────────────────────────────────
#  DIALOG: MAßE BEARBEITEN
# ─────────────────────────────────────────
class MasseBearbeitenDialog(QDialog):
    def __init__(self, masse, dateiname, parent=None):
        super().__init__(parent)
        self.masse = [m.copy() for m in masse]
        self.setWindowTitle(f"Erkannte Maße — {dateiname}")
        self.setMinimumSize(900, 600)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        titel = QLabel(f"📐  {len(masse)} Maße erkannt — bitte prüfen:")
        titel.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        hinweis = QLabel(
            "💡 Merkmal-Bezeichnungen direkt in der Tabelle bearbeitbar. "
            "Nicht benötigte Zeilen markieren und löschen.")
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        layout.addWidget(hinweis)

        # Bauteil + Auftrag
        info = QHBoxLayout()
        info.setSpacing(10)

        for text, attr, placeholder, breite in [
            ("Bauteilbezeichnung:", "feld_bauteil", "z.B. Lagernabe M-9645-003A", None),
            ("Auftrag-Nr.:",        "feld_auftrag", "optional", 150),
        ]:
            lbl = QLabel(text)
            lbl.setStyleSheet("color: #1e2a3a; font-size: 12px;")
            info.addWidget(lbl)
            feld = QLineEdit()
            feld.setPlaceholderText(placeholder)
            feld.setStyleSheet("""
                QLineEdit {
                    padding: 7px; border: 1px solid #ccc;
                    border-radius: 5px; background-color: white;
                    color: #1e2a3a; font-size: 13px;
                }
            """)
            if breite:
                feld.setFixedWidth(breite)
            else:
                info.addWidget(feld, 1)
                setattr(self, attr, feld)
                continue
            info.addWidget(feld)
            setattr(self, attr, feld)

        layout.addLayout(info)

        # Tabelle
        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(4)
        self.tabelle.setHorizontalHeaderLabels([
            "Nr.", "Merkmal / Bezeichnung", "Nennmaß", "Toleranz"
        ])
        self.tabelle.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Fixed)
        self.tabelle.setColumnWidth(0, 45)
        self.tabelle.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)
        self.tabelle.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Fixed)
        self.tabelle.setColumnWidth(2, 100)
        self.tabelle.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.Fixed)
        self.tabelle.setColumnWidth(3, 140)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd; border-radius: 8px;
                background-color: white; gridline-color: #eee;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #1e2a3a; color: white;
                padding: 8px; font-weight: bold; border: none;
            }
            QTableWidget::item { color: #1e2a3a; padding: 4px; }
            QTableWidget::item:selected {
                background-color: #d0e8ff; color: #1e2a3a;
            }
        """)
        self._tabelle_fuellen()
        layout.addWidget(self.tabelle)

        # Buttons
        btn_z = QHBoxLayout()
        btn_z.setSpacing(10)

        for text, farbe, hover, slot in [
            ("➕  Zeile hinzufügen",    "#2ecc71", "#27ae60", self._zeile_hinzu),
            ("🗑️  Ausgewählte löschen", "#e74c3c", "#c0392b", self._zeile_del),
        ]:
            btn = QPushButton(text)
            btn.setFixedHeight(36)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {farbe}; color: white;
                    border-radius: 5px; padding: 0 15px; font-size: 12px;
                }}
                QPushButton:hover {{ background-color: {hover}; }}
            """)
            btn.clicked.connect(slot)
            btn_z.addWidget(btn)

        btn_z.addStretch()

        btn_ok = QPushButton("📄  Prüfbericht erstellen")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; padding: 0 25px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_ok.clicked.connect(self.accept)
        btn_z.addWidget(btn_ok)

        btn_ab = QPushButton("Abbrechen")
        btn_ab.setFixedHeight(40)
        btn_ab.setStyleSheet("""
            QPushButton {
                background-color: #ddd; color: #333;
                border-radius: 6px; padding: 0 20px; font-size: 13px;
            }
            QPushButton:hover { background-color: #bbb; }
        """)
        btn_ab.clicked.connect(self.reject)
        btn_z.addWidget(btn_ab)

        layout.addLayout(btn_z)

    def _tabelle_fuellen(self):
        self.tabelle.setRowCount(len(self.masse))
        for i, m in enumerate(self.masse):
            nr = QTableWidgetItem(str(i + 1))
            nr.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            nr.setFlags(nr.flags() & ~Qt.ItemFlag.ItemIsEditable)
            nr.setBackground(QColor("#f0f4f8"))
            nr.setForeground(QColor("#1e2a3a"))
            self.tabelle.setItem(i, 0, nr)

            for spalte, key in enumerate(['merkmal', 'nennmass', 'toleranz'], 1):
                item = QTableWidgetItem(m.get(key, ''))
                item.setForeground(QColor("#1e2a3a"))
                if spalte > 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabelle.setItem(i, spalte, item)

    def _zeile_hinzu(self):
        z = self.tabelle.rowCount()
        self.tabelle.insertRow(z)
        nr = QTableWidgetItem(str(z + 1))
        nr.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        nr.setFlags(nr.flags() & ~Qt.ItemFlag.ItemIsEditable)
        nr.setBackground(QColor("#f0f4f8"))
        self.tabelle.setItem(z, 0, nr)
        for s in range(1, 4):
            self.tabelle.setItem(z, s, QTableWidgetItem(""))

    def _zeile_del(self):
        zeilen = sorted(set(
            idx.row() for idx in self.tabelle.selectedIndexes()
        ), reverse=True)
        for z in zeilen:
            self.tabelle.removeRow(z)
        for i in range(self.tabelle.rowCount()):
            item = self.tabelle.item(i, 0)
            if item:
                item.setText(str(i + 1))

    def get_masse(self):
        masse = []
        for i in range(self.tabelle.rowCount()):
            items = [self.tabelle.item(i, s) for s in range(1, 4)]
            masse.append({
                'merkmal':  items[0].text() if items[0] else f"Maß {i+1}",
                'nennmass': items[1].text() if items[1] else "",
                'toleranz': items[2].text() if items[2] else "",
            })
        return masse

    def get_bauteil(self):
        return self.feld_bauteil.text().strip()

    def get_auftrag(self):
        return self.feld_auftrag.text().strip()


# ─────────────────────────────────────────
#  DRAG & DROP BEREICH
# ─────────────────────────────────────────
class PruefberichtDropBereich(QLabel):
    def __init__(self, callback, parent=None):
        super().__init__(parent)
        self.callback = callback
        self._reset_text()
        self.setMinimumHeight(120)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(QFont("Arial", 11))
        self.setAcceptDrops(True)
        self._stil_normal()

    def _reset_text(self):
        self.setText(
            "📂  Zeichnung hier reinziehen\n"
            "PDF oder Word (.docx) — Maße werden automatisch erkannt"
        )

    def _stil_normal(self):
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #4a9eff; border-radius: 10px;
                color: #4a9eff; background-color: #eaf4ff; padding: 20px;
            }
        """)

    def _stil_aktiv(self):
        self.setStyleSheet("""
            QLabel {
                border: 2px solid #2ecc71; border-radius: 10px;
                color: #2ecc71; background-color: #e8f8f0; padding: 20px;
            }
        """)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            erlaubt = [".pdf", ".docx", ".doc"]
            if any(
                os.path.splitext(u.toLocalFile())[1].lower() in erlaubt
                for u in event.mimeData().urls()
            ):
                event.acceptProposedAction()
                self._stil_aktiv()
                self.setText("📄  Loslassen zum Einlesen...")

    def dragLeaveEvent(self, event):
        self._stil_normal()
        self._reset_text()

    def dropEvent(self, event):
        self._stil_normal()
        self._reset_text()
        for url in event.mimeData().urls():
            pfad = url.toLocalFile()
            ext  = os.path.splitext(pfad)[1].lower()
            if ext in [".pdf", ".docx", ".doc"]:
                self.setText(f"⏳  Lese {os.path.basename(pfad)}...")
                QTimer.singleShot(100, lambda p=pfad: self.callback(p))
                break


# ─────────────────────────────────────────
#  PRÜFBERICHTE-SEITE
# ─────────────────────────────────────────
class PruefberichteSeite(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background-color: #f5f6fa;")
        self._aufbauen()

    def _aufbauen(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        # Titel
        titel = QLabel("📋  Prüfberichte")
        titel.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        untertitel = QLabel(
            "Zeichnung einlesen → Maße werden automatisch erkannt → "
            "Prüfbericht wird erstellt zum Ausfüllen beim Messen"
        )
        untertitel.setStyleSheet("color: #555; font-size: 12px;")
        layout.addWidget(untertitel)

        # Schritt-Kacheln
        schritte = QHBoxLayout()
        schritte.setSpacing(10)
        for nr, text, farbe in [
            ("1", "Zeichnung\neinlesen\n(PDF / Word)", "#4a9eff"),
            ("2", "Maße prüfen\n& anpassen\n(optional)",  "#f39c12"),
            ("3", "Prüfbericht\nerstellen\n& drucken",    "#2ecc71"),
        ]:
            kachel = QFrame()
            kachel.setFixedHeight(80)
            kachel.setStyleSheet(f"QFrame {{ background-color: {farbe}; border-radius: 8px; }}")
            kl = QHBoxLayout(kachel)
            nl = QLabel(nr)
            nl.setFont(QFont("Arial", 24, QFont.Weight.Bold))
            nl.setStyleSheet("color: rgba(255,255,255,0.4);")
            nl.setFixedWidth(40)
            kl.addWidget(nl)
            tl = QLabel(text)
            tl.setStyleSheet("color: white; font-size: 12px; font-weight: bold;")
            kl.addWidget(tl)
            schritte.addWidget(kachel)
        layout.addLayout(schritte)

        # Drop + Buttons
        haupt = QHBoxLayout()
        haupt.setSpacing(15)

        self.drop_bereich = PruefberichtDropBereich(self._datei_verarbeiten)
        haupt.addWidget(self.drop_bereich, 1)

        rechts = QVBoxLayout()
        rechts.setSpacing(10)

        for text, farbe, hover, slot in [
            ("📄  PDF öffnen",         "#e74c3c", "#c0392b", self._pdf_oeffnen),
            ("📝  Word öffnen",        "#2980b9", "#1a5276", self._word_oeffnen),
            ("➕  Leeren Bericht\nerstellen", "#2ecc71", "#27ae60", self._leer_erstellen),
        ]:
            btn = QPushButton(text)
            btn.setFixedHeight(50)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {farbe}; color: white;
                    border-radius: 8px; font-size: 13px; font-weight: bold;
                }}
                QPushButton:hover {{ background-color: {hover}; }}
            """)
            btn.clicked.connect(slot)
            rechts.addWidget(btn)

        rechts.addStretch()
        haupt.addLayout(rechts)
        layout.addLayout(haupt)

        # Info-Box
        info = QFrame()
        info.setStyleSheet("""
            QFrame {
                background-color: #eaf4ff; border: 1px solid #4a9eff;
                border-radius: 8px;
            }
        """)
        il = QVBoxLayout(info)
        il.setContentsMargins(15, 10, 15, 10)
        it = QLabel("💡  Hinweise")
        it.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        it.setStyleSheet("color: #1e2a3a; background: transparent;")
        il.addWidget(it)
        itxt = QLabel(
            "• PDF: Technische Zeichnung als PDF einziehen — Maße werden automatisch erkannt\n"
            "• Word: Bestehenden Prüfbericht als Vorlage einziehen\n"
            "• Nach dem Einlesen können alle Maße geprüft, bearbeitet und ergänzt werden\n"
            "• Der fertige Prüfbericht öffnet sich im Browser — dort drucken oder als PDF speichern"
        )
        itxt.setStyleSheet("color: #1e2a3a; font-size: 12px; background: transparent;")
        itxt.setWordWrap(True)
        il.addWidget(itxt)
        layout.addWidget(info)
        layout.addStretch()

    def _pdf_oeffnen(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, "PDF-Zeichnung öffnen",
            os.path.expanduser("~"), "PDF Dateien (*.pdf)")
        if pfad:
            self._datei_verarbeiten(pfad)

    def _word_oeffnen(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, "Word-Datei öffnen",
            os.path.expanduser("~"), "Word Dateien (*.docx *.doc)")
        if pfad:
            self._datei_verarbeiten(pfad)

    def _datei_verarbeiten(self, pfad):
        ext      = os.path.splitext(pfad)[1].lower()
        dateiname = os.path.basename(pfad)

        if ext == ".pdf":
            text, fehler = pdf_text_lesen(pfad)
        elif ext in [".docx", ".doc"]:
            text, fehler = word_text_lesen(pfad)
        else:
            self._meldung("Fehler",
                f"Dateityp '{ext}' nicht unterstützt.\nBitte PDF oder Word.", "fehler")
            return

        if fehler or not text:
            self._meldung("Fehler",
                f"Datei konnte nicht gelesen werden:\n{fehler or 'Kein Text'}",
                "fehler")
            if hasattr(self, 'drop_bereich'):
                self.drop_bereich._stil_normal()
                self.drop_bereich._reset_text()
            return

        masse = masse_aus_text_extrahieren(text)

        if not masse:
            antwort = QMessageBox.question(
                self, "Keine Maße gefunden",
                "In der Datei wurden keine Maße erkannt.\n\n"
                "Trotzdem einen leeren Prüfbericht erstellen?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if antwort != QMessageBox.StandardButton.Yes:
                return
            masse = []

        if hasattr(self, 'drop_bereich'):
            self.drop_bereich._stil_normal()
            self.drop_bereich._reset_text()

        dialog = MasseBearbeitenDialog(masse, dateiname, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        bearbeitete = dialog.get_masse()
        bauteil     = dialog.get_bauteil() or os.path.splitext(dateiname)[0]
        auftrag     = dialog.get_auftrag()

        try:
            sys.path.insert(0, r"C:\QS-Suite")
            import datenbank
            firma = datenbank.einstellung_laden("firmenname") or "QS-Suite"
        except Exception:
            firma = "QS-Suite"

        import webbrowser

        # Prüfen ob Word-Vorlage hinterlegt
        try:
            sys.path.insert(0, r"C:\QS-Suite")
            import datenbank as _db
            vorlage_pfad = _db.einstellung_laden("pruefbericht_vorlage")
        except Exception:
            vorlage_pfad = ""

        if vorlage_pfad and os.path.exists(vorlage_pfad):
            # Word-Vorlage befüllen
            out_pfad, fehler_w = vorlage_befuellen(
                vorlage_pfad, bearbeitete, bauteil, auftrag, firma)
            if out_pfad:
                try:
                    os.startfile(out_pfad)
                except Exception:
                    pass
                self._meldung(
                    "Prüfbericht erstellt",
                    f"✅  Word-Vorlage mit {len(bearbeitete)} Maßen befüllt!\n\n"
                    f"Gespeichert:\n{out_pfad}\n\n"
                    f"Die Datei wurde geöffnet.",
                    "info"
                )
            else:
                # Fallback: HTML
                self._meldung("Vorlage fehlgeschlagen",
                    f"Word-Vorlage konnte nicht befüllt werden:\n{fehler_w}\n\n"
                    f"Erstelle HTML-Bericht als Fallback.", "fehler")
                self._als_html_speichern(
                    bearbeitete, bauteil, firma, auftrag, pfad, dateiname)
        else:
            # Kein Word-Vorlage: HTML-Bericht
            self._als_html_speichern(
                bearbeitete, bauteil, firma, auftrag, pfad, dateiname)


    def _als_html_speichern(self, masse, bauteil, firma, auftrag, pfad, dateiname):
        """Fallback: HTML-Prüfbericht erstellen und im Browser öffnen."""
        import webbrowser
        html = pruefbericht_html_erstellen(masse, bauteil, firma, auftrag)
        speicher_pfad = os.path.join(
            os.path.dirname(pfad),
            f"Pruefbericht_{os.path.splitext(dateiname)[0]}.html"
        )
        try:
            with open(speicher_pfad, 'w', encoding='utf-8') as f:
                f.write(html)
            webbrowser.open(f"file:///{speicher_pfad}")
            self._meldung(
                "Prüfbericht erstellt",
                f"✅  {len(masse)} Maße — HTML-Prüfbericht im Browser.\n\n"
                f"Tipp: Hinterlege eine Word-Vorlage unter\n"
                f"Einstellungen → Prüfbericht-Vorlage\n"
                f"für einen professionelleren Bericht.",
                "info"
            )
        except Exception as e:
            self._meldung("Fehler", f"Fehler:\n{e}", "fehler")

    def _leer_erstellen(self):
        dialog = _AnzahlDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        anzahl = dialog.get_anzahl()
        masse  = [{'merkmal': f'Maß {i}', 'nennmass': '', 'toleranz': ''}
                  for i in range(1, anzahl + 1)]

        dlg = MasseBearbeitenDialog(masse, "Leerer Prüfbericht", self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            sys.path.insert(0, r"C:\QS-Suite")
            import datenbank
            firma = datenbank.einstellung_laden("firmenname") or "QS-Suite"
        except Exception:
            firma = "QS-Suite"

        html = pruefbericht_html_erstellen(
            dlg.get_masse(), dlg.get_bauteil(), firma, dlg.get_auftrag())

        pfad = os.path.join(os.path.expanduser("~"), "Pruefbericht_Leer.html")
        try:
            with open(pfad, 'w', encoding='utf-8') as f:
                f.write(html)
            import webbrowser
            webbrowser.open(f"file:///{pfad}")
        except Exception as e:
            self._meldung("Fehler", str(e), "fehler")

    def _meldung(self, titel, text, typ="info"):
        msg = QMessageBox(self)
        msg.setWindowTitle(titel)
        msg.setText(text)
        msg.setIcon(QMessageBox.Icon.Information if typ == "info"
                    else QMessageBox.Icon.Warning)
        msg.setStyleSheet("""
            QMessageBox { background-color: #f5f6fa; }
            QLabel { color: #1e2a3a; font-size: 13px; }
            QPushButton {
                background-color: #4a9eff; color: white;
                padding: 6px 20px; border-radius: 5px;
                font-size: 13px; min-width: 80px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        msg.exec()


class _AnzahlDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Leerer Prüfbericht")
        self.setFixedSize(350, 150)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        lbl = QLabel("Wie viele Maßzeilen soll der Bericht haben?")
        lbl.setStyleSheet("color: #1e2a3a; font-size: 13px;")
        layout.addWidget(lbl)

        self.spin = QSpinBox()
        self.spin.setMinimum(1)
        self.spin.setMaximum(100)
        self.spin.setValue(10)
        self.spin.setStyleSheet("""
            QSpinBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 14px;
            }
        """)
        layout.addWidget(self.spin)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("OK")
        btns.button(QDialogButtonBox.StandardButton.Cancel).setText("Abbrechen")
        btns.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                padding: 6px 20px; border-radius: 5px; font-size: 13px;
            }
        """)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def get_anzahl(self):
        return self.spin.value()
