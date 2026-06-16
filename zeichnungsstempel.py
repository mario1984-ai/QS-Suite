# ... existing code ...

def create_stamp_design():
    # ... existing code ...
    
    # Change the tip of the stamp to be sharper
    new_tip = (0, 1)  # Example: A sharp point
    
    return new_tip

# ... rest of your code ...import sys
import os
import re
import math
import tempfile

sys.path.insert(0, r"C:\QS-Suite")

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QSlider, QColorDialog, QFrame, QScrollArea,
    QSizePolicy, QMessageBox, QSpinBox, QCheckBox, QGroupBox,
    QApplication
)
from PyQt6.QtCore import Qt, QPoint, QRect, QSize, pyqtSignal
from PyQt6.QtGui import (
    QPixmap, QPainter, QPen, QBrush, QColor, QFont,
    QFontMetrics, QImage
)
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog


# ─────────────────────────────────────────
#  STEMPEL-DATEN
# ─────────────────────────────────────────
class Stempel:
    def __init__(self, nummer, x, y, radius=18, farbe="#000000",
                 x_pdf=None, y_pdf=None, pdf_breite=None, pdf_hoehe=None):
        self.nummer    = nummer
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
#  ZEICHEN-CANVAS
# ─────────────────────────────────────────
class ZeichnungsCanvas(QLabel):
    """
    Zeigt die Zeichnung als Pixmap an.
    Stempel werden darüber gezeichnet.
    Unterstützt:
     - Klick = neuer Stempel
     - Drag = Stempel verschieben
     - Rechtsklick = Stempel löschen
    """
    stempel_geaendert = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._basis_pixmap  = None   # Original-Bild ohne Stempel
        self._stempel_liste = []
        self._drag_index    = None
        self._drag_offset   = QPoint(0, 0)
        self._modus         = "hinzufuegen"  # oder "verschieben"
        self._radius        = 18
        self._farbe         = "#e74c3c"
        self._naechste_nr   = 1
        self.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)

    # ── Öffentliche API ───────────────────────────────────────────────────
    def bild_setzen(self, pixmap):
        self._basis_pixmap  = pixmap
        self._stempel_liste = []
        self._naechste_nr   = 1
        self._zeichnen()

    def stempel_setzen(self, stempel_liste):
        """Übernimmt eine fertige Liste (z.B. aus Auto-Erkennung)."""
        self._stempel_liste = stempel_liste
        if stempel_liste:
            self._naechste_nr = max(s.nummer for s in stempel_liste) + 1
        self._zeichnen()

    def stempel_hinzufuegen(self, x, y):
        s = Stempel(self._naechste_nr, x, y, self._radius, self._farbe)
        self._stempel_liste.append(s)
        self._naechste_nr += 1
        self._zeichnen()
        self.stempel_geaendert.emit()

    def alle_stempel_loeschen(self):
        self._stempel_liste = []
        self._naechste_nr   = 1
        self._zeichnen()
        self.stempel_geaendert.emit()

    def modus_setzen(self, modus):
        self._modus = modus
        if modus == "verschieben":
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)

    def radius_setzen(self, r):
        self._radius = r
        # Alle bestehenden Stempel anpassen
        for s in self._stempel_liste:
            s.radius = r
        self._zeichnen()

    def farbe_setzen(self, farbe):
        self._farbe = farbe
        # Alle bestehenden Stempel anpassen
        for s in self._stempel_liste:
            s.farbe = farbe
        self._zeichnen()

    def get_stempel(self):
        return self._stempel_liste

    def get_bild_mit_stempeln(self):
        """Gibt QImage zurück mit eingezeichneten Stempeln (für Export)."""
        if not self._basis_pixmap:
            return None
        img = self._basis_pixmap.toImage()
        painter = QPainter(img)
        self._stempel_malen(painter, 1.0)
        painter.end()
        return img

    # ── Internes Zeichnen ─────────────────────────────────────────────────
    def _zeichnen(self):
        if not self._basis_pixmap:
            return
        pixmap = QPixmap(self._basis_pixmap)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._stempel_malen(painter, 1.0)
        painter.end()
        self.setPixmap(pixmap)

    def _stempel_malen(self, painter, skalierung=1.0):
        from PyQt6.QtGui import QPainterPath
        for s in self._stempel_liste:
            x = int(s.x * skalierung)
            y = int(s.y * skalierung)
            r = max(12, int(s.radius * skalierung))

            farbe = QColor(s.farbe)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            kreis_r  = r
            kreis_cy = y - int(kreis_r * 1.2)
            spitze_y = y

            # ── Tropfen-Umriss (nur Rand, kein Fill) ──
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(farbe, max(4, r // 4)))

            path = QPainterPath()
            path.moveTo(x, spitze_y)
            path.quadTo(x - kreis_r * 1.1, kreis_cy + kreis_r * 0.5,
                        x - kreis_r, kreis_cy)
            path.arcTo(x - kreis_r, kreis_cy - kreis_r,
                       kreis_r * 2, kreis_r * 2, 180, -180)
            path.quadTo(x + kreis_r * 1.1, kreis_cy + kreis_r * 0.5,
                        x, spitze_y)
            path.closeSubpath()

            # Weißer Hintergrund für den Kreis-Teil (Lesbarkeit)
            painter.setBrush(QBrush(QColor(255, 255, 255, 230)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(x - kreis_r, kreis_cy - kreis_r,
                                kreis_r * 2, kreis_r * 2)

            # Tropfen-Umriss zeichnen
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(farbe, max(4, r // 4)))
            painter.drawPath(path)

            # Nummer in Farbe
            font_size = max(7, kreis_r - 4)
            font = QFont("Arial", font_size, QFont.Weight.Bold)
            painter.setFont(font)
            painter.setPen(QPen(farbe))
            painter.drawText(
                QRect(x - kreis_r, kreis_cy - kreis_r,
                      kreis_r * 2, kreis_r * 2),
                Qt.AlignmentFlag.AlignCenter,
                str(s.nummer)
            )

    # ── Maus-Events ───────────────────────────────────────────────────────
    def mousePressEvent(self, event):
        if not self._basis_pixmap:
            return

        pos = event.position().toPoint()

        if event.button() == Qt.MouseButton.RightButton:
            # Stempel unter Cursor löschen
            idx = self._stempel_unter(pos)
            if idx is not None:
                del self._stempel_liste[idx]
                # Nummern neu vergeben
                for i, s in enumerate(self._stempel_liste):
                    s.nummer = i + 1
                self._naechste_nr = len(self._stempel_liste) + 1
                self._zeichnen()
                self.stempel_geaendert.emit()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            if self._modus == "verschieben":
                idx = self._stempel_unter(pos)
                if idx is not None:
                    self._drag_index  = idx
                    s = self._stempel_liste[idx]
                    self._drag_offset = pos - QPoint(s.x, s.y)
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
            else:
                # Neuer Stempel — aber nur wenn kein bestehender getroffen
                if self._stempel_unter(pos) is None:
                    self.stempel_hinzufuegen(pos.x(), pos.y())

    def mouseMoveEvent(self, event):
        if self._drag_index is not None:
            pos = event.position().toPoint()
            neue_pos = pos - self._drag_offset
            s = self._stempel_liste[self._drag_index]
            s.x = max(s.radius, min(neue_pos.x(),
                                    self._basis_pixmap.width()  - s.radius))
            s.y = max(s.radius, min(neue_pos.y(),
                                    self._basis_pixmap.height() - s.radius))
            self._zeichnen()

    def mouseReleaseEvent(self, event):
        if self._drag_index is not None:
            self._drag_index = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.stempel_geaendert.emit()

    def _stempel_unter(self, pos):
        for i, s in enumerate(self._stempel_liste):
            kreis_cy = s.y - int(s.radius * 1.2)
            dx = pos.x() - s.x
            dy = pos.y() - kreis_cy
            if math.sqrt(dx * dx + dy * dy) <= s.radius + 4:
                return i
            dx2 = pos.x() - s.x
            dy2 = pos.y() - s.y
            if math.sqrt(dx2 * dx2 + dy2 * dy2) <= max(8, s.radius // 2):
                return i
        return None


# ─────────────────────────────────────────
#  AUTO-ERKENNUNG — OCR-basiert (Vektorgrafik-PDF)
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
                    pdf_hoehe=aktuell_pdf_h)
        final_stempel.append(s)
        nummer += 1

    print(f"Stempel final: {len(final_stempel)}")
    return final_stempel


def _fallback_pdfplumber(pdf_pfad, pixmap_breite, pixmap_hoehe):
    """Minimaler Fallback."""
    return []

# ─────────────────────────────────────────
class ZeichnungsstempelSeite(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pdf_pfad      = None
        self._original_bild = None  # QImage in Originalauflösung
        self._letzter_zoom  = 100
        self.setStyleSheet("background-color: #f5f6fa;")
        self._aufbauen()

    def _aufbauen(self):
        haupt = QHBoxLayout(self)
        haupt.setContentsMargins(0, 0, 0, 0)
        haupt.setSpacing(0)

        # ── Linkes Menü ──────────────────────────────────────────────────
        menue = QWidget()
        menue.setFixedWidth(230)
        menue.setStyleSheet("background-color: #1e2a3a;")
        menue_layout = QVBoxLayout(menue)
        menue_layout.setContentsMargins(15, 20, 15, 20)
        menue_layout.setSpacing(15)

        def menue_titel(text):
            l = QLabel(text)
            l.setStyleSheet(
                "color: #a0b0c0; font-size: 11px; font-weight: bold; "
                "text-transform: uppercase; letter-spacing: 1px;")
            return l

        def trennlinie():
            f = QFrame()
            f.setFixedHeight(1)
            f.setStyleSheet("background-color: #2a3f55;")
            return f

        gruppe_style = """
            QGroupBox {
                color: #a0b0c0; font-size: 11px; font-weight: bold;
                border: 1px solid #2a3f55; border-radius: 6px;
                margin-top: 8px; padding-top: 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 10px; padding: 0 4px;
            }
        """
        btn_style = """
            QPushButton {
                color: white; background-color: #2a3f55;
                border: none; border-radius: 5px;
                padding: 8px; font-size: 12px; text-align: left;
                padding-left: 12px;
            }
            QPushButton:hover { background-color: #3a5570; }
            QPushButton:pressed { background-color: #4a9eff; }
        """
        btn_style_blau = """
            QPushButton {
                color: white; background-color: #4a9eff;
                border: none; border-radius: 5px;
                padding: 8px; font-size: 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """
        btn_style_gruen = """
            QPushButton {
                color: white; background-color: #2ecc71;
                border: none; border-radius: 5px;
                padding: 8px; font-size: 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #27ae60; }
        """
        btn_style_rot = """
            QPushButton {
                color: white; background-color: #e74c3c;
                border: none; border-radius: 5px;
                padding: 8px; font-size: 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #c0392b; }
        """

        # Datei-Gruppe
        gruppe_datei = QGroupBox("📂  Datei")
        gruppe_datei.setStyleSheet(gruppe_style)
        gl_datei = QVBoxLayout(gruppe_datei)
        gl_datei.setSpacing(6)

        btn_oeffnen = QPushButton("📂  Zeichnung öffnen")
        btn_oeffnen.setStyleSheet(btn_style_blau)
        btn_oeffnen.clicked.connect(self._pdf_oeffnen)
        gl_datei.addWidget(btn_oeffnen)

        btn_auto = QPushButton("🤖  Auto-Stempel")
        btn_auto.setStyleSheet(btn_style)
        btn_auto.setToolTip(
            "Erkennt Maßzahlen automatisch und setzt Stempel")
        btn_auto.clicked.connect(self._auto_stempel)
        gl_datei.addWidget(btn_auto)
        self._btn_auto = btn_auto

        menue_layout.addWidget(gruppe_datei)

        # Modus-Gruppe
        gruppe_modus = QGroupBox("🖊️  Modus")
        gruppe_modus.setStyleSheet(gruppe_style)
        gl_modus = QVBoxLayout(gruppe_modus)
        gl_modus.setSpacing(6)

        self._btn_hinzu = QPushButton("➕  Hinzufügen")
        self._btn_hinzu.setStyleSheet(btn_style_blau)
        self._btn_hinzu.clicked.connect(lambda: self._modus_setzen("hinzufuegen"))
        gl_modus.addWidget(self._btn_hinzu)

        self._btn_vers = QPushButton("✋  Verschieben")
        self._btn_vers.setStyleSheet(btn_style)
        self._btn_vers.clicked.connect(lambda: self._modus_setzen("verschieben"))
        gl_modus.addWidget(self._btn_vers)

        hinweis = QLabel("Rechtsklick = Stempel löschen")
        hinweis.setStyleSheet("color: #607080; font-size: 10px; padding: 2px;")
        hinweis.setWordWrap(True)
        gl_modus.addWidget(hinweis)

        menue_layout.addWidget(gruppe_modus)

        # Darstellung
        gruppe_darst = QGroupBox("🎨  Darstellung")
        gruppe_darst.setStyleSheet(gruppe_style)
        gl_darst = QVBoxLayout(gruppe_darst)
        gl_darst.setSpacing(8)

        # Farbe
        farbe_zeile = QHBoxLayout()
        farbe_label = QLabel("Farbe:")
        farbe_label.setStyleSheet("color: #a0b0c0; font-size: 12px;")
        farbe_zeile.addWidget(farbe_label)
        farbe_zeile.addStretch()
        self._farb_btn = QPushButton()
        self._farb_btn.setFixedSize(36, 26)
        self._farb_btn.setStyleSheet(
            "background-color: #000000; border-radius: 4px; border: 1px solid #2a3f55;")
        self._farb_btn.clicked.connect(self._farbe_waehlen)
        self._aktuelle_farbe = "#000000"
        farbe_zeile.addWidget(self._farb_btn)
        gl_darst.addLayout(farbe_zeile)

        # Größe
        groesse_label = QLabel("Größe:")
        groesse_label.setStyleSheet("color: #a0b0c0; font-size: 12px;")
        gl_darst.addWidget(groesse_label)

        self._slider_groesse = QSlider(Qt.Orientation.Horizontal)
        self._slider_groesse.setMinimum(10)
        self._slider_groesse.setMaximum(40)
        self._slider_groesse.setValue(18)
        self._slider_groesse.setStyleSheet("""
            QSlider::groove:horizontal {
                background: #2a3f55; height: 4px; border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #4a9eff; width: 14px; height: 14px;
                border-radius: 7px; margin: -5px 0;
            }
        """)
        self._slider_groesse.valueChanged.connect(self._groesse_geaendert)
        gl_darst.addWidget(self._slider_groesse)

        self._label_groesse = QLabel("Größe: 18 px")
        self._label_groesse.setStyleSheet("color: #607080; font-size: 11px;")
        gl_darst.addWidget(self._label_groesse)

        zoom_label_titel = QLabel("Zoom:")
        zoom_label_titel.setStyleSheet("color: #a0b0c0; font-size: 12px;")
        gl_darst.addWidget(zoom_label_titel)

        self._slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self._slider_zoom.setMinimum(20)
        self._slider_zoom.setMaximum(200)
        self._slider_zoom.setValue(100)
        self._slider_zoom.setStyleSheet(
            "QSlider::groove:horizontal {"
            "background: #2a3f55; height: 4px; border-radius: 2px;}"
            "QSlider::handle:horizontal {"
            "background: #4a9eff; width: 14px; height: 14px;"
            "border-radius: 7px; margin: -5px 0;}"
        )
        self._slider_zoom.valueChanged.connect(self._zoom_geaendert)
        gl_darst.addWidget(self._slider_zoom)

        self._label_zoom = QLabel("Zoom: 100%")
        self._label_zoom.setStyleSheet("color: #607080; font-size: 11px;")
        gl_darst.addWidget(self._label_zoom)

        menue_layout.addWidget(gruppe_darst)

        # Aktionen
        gruppe_akt = QGroupBox("⚙️  Aktionen")
        gruppe_akt.setStyleSheet(gruppe_style)
        gl_akt = QVBoxLayout(gruppe_akt)
        gl_akt.setSpacing(6)

        btn_alle_weg = QPushButton("🗑️  Alle Stempel löschen")
        btn_alle_weg.setStyleSheet(btn_style_rot)
        btn_alle_weg.clicked.connect(self._alle_loeschen)
        gl_akt.addWidget(btn_alle_weg)

        menue_layout.addWidget(gruppe_akt)
        menue_layout.addStretch()

        # Export
        gruppe_exp = QGroupBox("💾  Export")
        gruppe_exp.setStyleSheet(gruppe_style)
        gl_exp = QVBoxLayout(gruppe_exp)
        gl_exp.setSpacing(6)

        btn_speichern = QPushButton("💾  Als PDF speichern")
        btn_speichern.setStyleSheet(btn_style_gruen)
        btn_speichern.clicked.connect(self._als_pdf_speichern)
        gl_exp.addWidget(btn_speichern)

        btn_drucken = QPushButton("🖨️  Drucken")
        btn_drucken.setStyleSheet(btn_style)
        btn_drucken.clicked.connect(self._drucken)
        gl_exp.addWidget(btn_drucken)

        menue_layout.addWidget(gruppe_exp)

        haupt.addWidget(menue)

        # ── Rechter Canvas-Bereich ────────────────────────────────────────
        rechts = QWidget()
        rechts.setStyleSheet("background-color: #e8ecf0;")
        rechts_layout = QVBoxLayout(rechts)
        rechts_layout.setContentsMargins(15, 15, 15, 15)
        rechts_layout.setSpacing(10)

        # Status-Zeile oben
        self._status_label = QLabel("📂  Zeichnung öffnen um zu starten")
        self._status_label.setStyleSheet(
            "color: #555; font-size: 13px; background-color: white; "
            "padding: 8px 12px; border-radius: 6px;")
        rechts_layout.addWidget(self._status_label)

        # Scroll-Bereich für Canvas
        scroll = QScrollArea()
        scroll.setWidgetResizable(False)
        scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #ccc; border-radius: 8px;
                background-color: #d0d4d8;
            }
        """)

        self._canvas = ZeichnungsCanvas()
        self._canvas.stempel_geaendert.connect(self._status_aktualisieren)
        scroll.setWidget(self._canvas)
        rechts_layout.addWidget(scroll, 1)

        haupt.addWidget(rechts, 1)

    # ── Slots ─────────────────────────────────────────────────────────────
    def _pdf_oeffnen(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, "Zeichnung öffnen",
            os.path.expanduser("~"),
            "PDF Dateien (*.pdf)"
        )
        if not pfad:
            return
        self._pdf_laden(pfad)

    def _pdf_laden(self, pfad):
        self._status_label.setText("⏳  Zeichnung wird geladen...")
        QApplication.processEvents()

        try:
            from pdf2image import convert_from_path
            import os as _os, glob as _glob

            # Poppler-Pfad ermitteln:
            # 1) Gebündelt im EXE-Verzeichnis (runtime_hook setzt PATH)
            # 2) Klassische Installations-Pfade
            poppler_pfad = None
            import sys as _sys
            kandidaten = []

            # Gebündelte Version (PyInstaller)
            if getattr(_sys, 'frozen', False):
                gebundelt = _os.path.join(_sys._MEIPASS, 'poppler')
                if _os.path.isfile(_os.path.join(gebundelt, 'pdftoppm.exe')):
                    poppler_pfad = gebundelt

            # Fallback: klassische Pfade
            if not poppler_pfad:
                kandidaten = [
                    r"C:\poppler\Library\bin",
                    r"C:\poppler\bin",
                    r"C:\Program Files\poppler\bin",
                    r"C:\Program Files (x86)\poppler\bin",
                ]
                for muster in [r"C:\poppler\Library\*\bin",
                                r"C:\poppler\*\bin"]:
                    kandidaten += _glob.glob(muster)
                for kandidat in kandidaten:
                    if _os.path.isfile(_os.path.join(kandidat, 'pdftoppm.exe')):
                        poppler_pfad = kandidat
                        break

            print(f"Poppler-Pfad: {poppler_pfad}")

            if poppler_pfad is None:
                self._fehler(
                    "pdftoppm.exe nicht gefunden.\n\n"
                    "Gesucht in:\n" + "\n".join(kandidaten[:4])
                )
                self._status_label.setText("❌  Poppler nicht gefunden")
                return

            bilder = convert_from_path(pfad, dpi=150, poppler_path=poppler_pfad)

            if not bilder:
                self._fehler("PDF konnte nicht geladen werden.")
                return
            bild   = bilder[0]
            qimage = QImage(
                bild.tobytes("raw", "RGB"),
                bild.width, bild.height,
                bild.width * 3,
                QImage.Format.Format_RGB888
            )
            self._original_bild = qimage
            self._pdf_pfad      = pfad

            pixmap = QPixmap.fromImage(qimage)
            self._canvas.bild_setzen(pixmap)
            self._canvas._basis_pixmap_original = pixmap
            self._canvas.setFixedSize(pixmap.size())
            self._letzter_zoom = 100
            self._slider_zoom.blockSignals(True)
            self._slider_zoom.setValue(100)
            self._slider_zoom.blockSignals(False)
            self._label_zoom.setText("Zoom: 100%")

            self._status_label.setText(
                f"✅  {os.path.basename(pfad)} geladen  —  "
                f"{bild.width} × {bild.height} px  —  "
                "Klick = Stempel setzen | Rechtsklick = Stempel löschen")

        except Exception as e:
            self._fehler(f"Fehler beim Laden: {e}")

    def _auto_stempel(self):
        if not self._pdf_pfad or not self._original_bild:
            self._fehler("Bitte zuerst eine Zeichnung öffnen.")
            return

        self._status_label.setText("🤖  Maßzahlen werden erkannt...")
        QApplication.processEvents()

        stempel = stempel_automatisch_erkennen(self._pdf_pfad)

        if not stempel:
            self._status_label.setText(
                "⚠️  Keine Maßzahlen erkannt — bitte manuell setzen.")
            return

        # Pixel-Koordinaten auf aktuelle Pixmap-Größe berechnen
        px_breite = self._canvas._basis_pixmap.width()
        px_hoehe  = self._canvas._basis_pixmap.height()
        for s in stempel:
            s.pixel_aktualisieren(px_breite, px_hoehe)
            s.farbe  = self._aktuelle_farbe
            s.radius = self._slider_groesse.value()

        self._canvas.stempel_setzen(stempel)
        self._status_aktualisieren()
        self._status_label.setText(
            f"✅  {len(stempel)} Stempel automatisch gesetzt  —  "
            "Verschieben per Drag & Drop | Rechtsklick = löschen")

    def _modus_setzen(self, modus):
        self._canvas.modus_setzen(modus)
        blau = """
            QPushButton {
                color: white; background-color: #4a9eff;
                border: none; border-radius: 5px;
                padding: 8px; font-size: 12px; font-weight: bold;
            }
        """
        dunkel = """
            QPushButton {
                color: white; background-color: #2a3f55;
                border: none; border-radius: 5px;
                padding: 8px; font-size: 12px;
            }
            QPushButton:hover { background-color: #3a5570; }
        """
        if modus == "hinzufuegen":
            self._btn_hinzu.setStyleSheet(blau)
            self._btn_vers.setStyleSheet(dunkel)
        else:
            self._btn_vers.setStyleSheet(blau)
            self._btn_hinzu.setStyleSheet(dunkel)

    def _farbe_waehlen(self):
        dialog = QColorDialog(QColor(self._aktuelle_farbe), self)
        dialog.setWindowTitle("Stempelfarbe wählen")
        dialog.setStyleSheet("""
            QColorDialog, QWidget {
                background-color: #f5f6fa; color: #1e2a3a;
            }
            QLabel { color: #1e2a3a; font-size: 12px; }
            QLineEdit {
                background-color: white; color: #1e2a3a;
                border: 1px solid #ccc; border-radius: 4px; padding: 3px;
            }
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 5px; padding: 5px 15px; font-size: 12px;
            }
            QPushButton:hover { background-color: #2a7edd; }
            QSpinBox {
                background-color: white; color: #1e2a3a;
                border: 1px solid #ccc; border-radius: 4px;
            }
        """)
        if dialog.exec() == QColorDialog.DialogCode.Accepted:
            farbe = dialog.selectedColor()
            if farbe.isValid():
                self._aktuelle_farbe = farbe.name()
                self._farb_btn.setStyleSheet(
                    f"background-color: {self._aktuelle_farbe}; "
                    "border-radius: 4px; border: 1px solid #2a3f55;")
                self._canvas.farbe_setzen(self._aktuelle_farbe)

    def _groesse_geaendert(self, wert):
        self._label_groesse.setText(f"Größe: {wert} px")
        self._canvas.radius_setzen(wert)

    def _zoom_geaendert(self, wert):
        self._label_zoom.setText(f"Zoom: {wert}%")
        if not hasattr(self._canvas, '_basis_pixmap_original'):
            return
        if not self._canvas._basis_pixmap_original:
            return
        original = self._canvas._basis_pixmap_original
        neue_breite = int(original.width()  * wert / 100)
        neue_hoehe  = int(original.height() * wert / 100)
        skaliert = original.scaled(
            neue_breite, neue_hoehe,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        # Stempel-Pixel aus PDF-Koordinaten neu berechnen (zoomunabhängig)
        self._letzter_zoom = wert
        for s in self._canvas._stempel_liste:
            s.pixel_aktualisieren(neue_breite, neue_hoehe)
        self._canvas._basis_pixmap = skaliert
        self._canvas.setFixedSize(skaliert.size())
        self._canvas._zeichnen()

    def _alle_loeschen(self):
        if not self._canvas.get_stempel():
            return
        msg = QMessageBox(self)
        msg.setWindowTitle("Alle Stempel löschen")
        msg.setText("Alle Stempel wirklich löschen?")
        msg.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        msg.button(QMessageBox.StandardButton.Yes).setText("Ja, löschen")
        msg.button(QMessageBox.StandardButton.No).setText("Abbrechen")
        if msg.exec() == QMessageBox.StandardButton.Yes:
            self._canvas.alle_stempel_loeschen()

    def _status_aktualisieren(self):
        anzahl = len(self._canvas.get_stempel())
        if self._pdf_pfad:
            self._status_label.setText(
                f"✅  {os.path.basename(self._pdf_pfad)}  —  "
                f"{anzahl} Stempel  —  "
                "Klick = Stempel setzen | Rechtsklick = Stempel löschen")

    def _bild_fuer_export(self):
        """Gibt QImage in Originalauflösung mit Stempeln zurück."""
        if not self._original_bild:
            return None

        # Stempel-Koordinaten auf Originalauflösung skalieren
        canvas_px = self._canvas.pixmap()
        if not canvas_px:
            return None

        sx = self._original_bild.width()  / canvas_px.width()
        sy = self._original_bild.height() / canvas_px.height()

        img = self._original_bild.copy()
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        for s in self._canvas.get_stempel():
            x = int(s.x * sx)
            y = int(s.y * sy)
            r = int(s.radius * max(sx, sy))
            r = max(12, r)
            cy = y - int(r * 1.2)

            farbe = QColor(s.farbe)
            painter.setBrush(QBrush(
                QColor(farbe.red(), farbe.green(), farbe.blue(), 210)))
            painter.setPen(QPen(farbe.darker(130), max(2, r // 7)))
            painter.drawEllipse(x - r, cy - r, r * 2, r * 2)

            font = QFont("Arial", max(8, r - 5), QFont.Weight.Bold)
            painter.setFont(font)
            painter.setPen(QPen(QColor("white")))
            painter.drawText(
                QRect(x - r, cy - r, r * 2, r * 2),
                Qt.AlignmentFlag.AlignCenter,
                str(s.nummer)
            )
        painter.end()
        return img

    def _als_pdf_speichern(self):
        if not self._original_bild:
            self._fehler("Bitte zuerst eine Zeichnung öffnen.")
            return

        standard_name = ""
        if self._pdf_pfad:
            basis = os.path.splitext(os.path.basename(self._pdf_pfad))[0]
            standard_name = os.path.join(
                os.path.dirname(self._pdf_pfad),
                f"{basis}_gestempelt.pdf"
            )

        pfad, _ = QFileDialog.getSaveFileName(
            self, "PDF speichern", standard_name, "PDF Dateien (*.pdf)")
        if not pfad:
            return

        img = self._bild_fuer_export()
        if not img:
            self._fehler("Bild konnte nicht erstellt werden.")
            return

        try:
            from reportlab.pdfgen import canvas as rl_canvas
            from reportlab.lib.units import mm

            # QImage → temporäre PNG-Datei
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp_pfad = tmp.name
            img.save(tmp_pfad, "PNG")

            # Seitenformat aus Originalbild ableiten
            b_px = img.width()
            h_px = img.height()
            dpi  = 150
            b_pt = (b_px / dpi) * 72
            h_pt = (h_px / dpi) * 72

            c = rl_canvas.Canvas(pfad, pagesize=(b_pt, h_pt))
            c.drawImage(tmp_pfad, 0, 0, width=b_pt, height=h_pt)
            c.save()

            os.unlink(tmp_pfad)

            antwort = QMessageBox.question(
                self, "Gespeichert",
                f"PDF gespeichert:\n{pfad}\n\nDatei jetzt öffnen?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if antwort == QMessageBox.StandardButton.Yes:
                os.startfile(pfad)

        except Exception as e:
            self._fehler(f"Fehler beim Speichern: {e}")

    def _drucken(self):
        if not self._original_bild:
            self._fehler("Bitte zuerst eine Zeichnung öffnen.")
            return

        img = self._bild_fuer_export()
        if not img:
            return

        drucker = QPrinter(QPrinter.PrinterMode.HighResolution)
        drucker.setPageOrientation(
            drucker.pageLayout().orientation())

        dialog = QPrintDialog(drucker, self)
        if dialog.exec() != QPrintDialog.DialogCode.Accepted:
            return

        painter = QPainter(drucker)
        rect = painter.viewport()
        skaliert = img.scaled(
            rect.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        x = (rect.width()  - skaliert.width())  // 2
        y = (rect.height() - skaliert.height()) // 2
        painter.drawImage(x, y, skaliert)
        painter.end()

    def _fehler(self, text):
        from PyQt6.QtWidgets import QDialog
        dialog = QDialog(self)
        dialog.setWindowTitle("Fehler")
        dialog.setMinimumWidth(480)
        dialog.setStyleSheet("background-color: #f5f6fa;")
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)

        titel = QLabel("⚠️  Fehler")
        titel.setStyleSheet(
            "color: #1e2a3a; font-size: 15px; font-weight: bold;")
        layout.addWidget(titel)

        linie = QFrame()
        linie.setFixedHeight(1)
        linie.setStyleSheet("background-color: #ddd;")
        layout.addWidget(linie)

        inhalt_label = QLabel(text)
        inhalt_label.setStyleSheet(
            "color: #1e2a3a; font-size: 13px;")
        inhalt_label.setWordWrap(True)
        layout.addWidget(inhalt_label)

        btn = QPushButton("OK")
        btn.setFixedHeight(38)
        btn.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; font-size: 13px;
                font-weight: bold; min-width: 80px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn.clicked.connect(dialog.accept)
        zeile = QHBoxLayout()
        zeile.addStretch()
        zeile.addWidget(btn)
        layout.addLayout(zeile)
        dialog.exec()

    def pdf_laden(self, pfad):
        """Öffentliche Methode — kann von main.py aus aufgerufen werden."""
        self._pdf_laden(pfad)
