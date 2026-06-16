import math
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QCheckBox,
    QFrame, QGridLayout, QSizePolicy
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import (
    QFont, QColor, QPainter, QPen, QBrush,
    QPainterPath, QPolygonF, QTransform
)
from PyQt6.QtCore import QPointF

# ─────────────────────────────────────────
#  GEWINDEDATENBANKEN
# ─────────────────────────────────────────
THREAD_DB_COARSE = {
    'M3':   {'P': 0.50, 'd_max': 2.980, 'd2_max': 2.655, 'd2_min': 2.580, 'wire': 0.290},
    'M4':   {'P': 0.70, 'd_max': 3.978, 'd2_max': 3.523, 'd2_min': 3.433, 'wire': 0.390},
    'M5':   {'P': 0.80, 'd_max': 4.976, 'd2_max': 4.456, 'd2_min': 4.361, 'wire': 0.455},
    'M6':   {'P': 1.00, 'd_max': 5.974, 'd2_max': 5.324, 'd2_min': 5.212, 'wire': 0.620},
    'M8':   {'P': 1.25, 'd_max': 7.972, 'd2_max': 7.160, 'd2_min': 7.042, 'wire': 0.725},
    'M10':  {'P': 1.50, 'd_max': 9.968, 'd2_max': 8.994, 'd2_min': 8.862, 'wire': 0.895},
    'M12':  {'P': 1.75, 'd_max': 11.966,'d2_max': 10.829,'d2_min': 10.679,'wire': 1.100},
    'M14':  {'P': 2.00, 'd_max': 13.962,'d2_max': 12.663,'d2_min': 12.503,'wire': 1.350},
    'M16':  {'P': 2.00, 'd_max': 15.962,'d2_max': 14.663,'d2_min': 14.503,'wire': 1.350},
    'M20':  {'P': 2.50, 'd_max': 19.958,'d2_max': 18.334,'d2_min': 18.164,'wire': 1.650},
    'M24':  {'P': 3.00, 'd_max': 23.952,'d2_max': 22.003,'d2_min': 21.803,'wire': 2.050},
    'M30':  {'P': 3.50, 'd_max': 29.947,'d2_max': 27.674,'d2_min': 27.462,'wire': 2.050},
}

THREAD_DB_FINE = {
    'M8x0.75':  {'P': 0.75, 'd_max': 7.978, 'd2_max': 7.488, 'd2_min': 7.393, 'wire': 0.455},
    'M8x1':     {'P': 1.00, 'd_max': 7.974, 'd2_max': 7.324, 'd2_min': 7.212, 'wire': 0.620},
    'M10x1':    {'P': 1.00, 'd_max': 9.974, 'd2_max': 9.324, 'd2_min': 9.212, 'wire': 0.620},
    'M10x1.25': {'P': 1.25, 'd_max': 9.972, 'd2_max': 9.160, 'd2_min': 9.042, 'wire': 0.725},
    'M12x1':    {'P': 1.00, 'd_max': 11.974,'d2_max': 11.324,'d2_min': 11.212,'wire': 0.620},
    'M12x1.25': {'P': 1.25, 'd_max': 11.972,'d2_max': 11.160,'d2_min': 11.042,'wire': 0.725},
    'M12x1.5':  {'P': 1.50, 'd_max': 11.968,'d2_max': 10.994,'d2_min': 10.862,'wire': 0.895},
    'M14x1.5':  {'P': 1.50, 'd_max': 13.968,'d2_max': 12.994,'d2_min': 12.862,'wire': 0.895},
    'M16x1.5':  {'P': 1.50, 'd_max': 15.968,'d2_max': 14.994,'d2_min': 14.862,'wire': 0.895},
    'M20x1.5':  {'P': 1.50, 'd_max': 19.968,'d2_max': 18.994,'d2_min': 18.962,'wire': 0.895},
    'M24x2':    {'P': 2.00, 'd_max': 23.962,'d2_max': 22.663,'d2_min': 22.503,'wire': 1.350},
    'M30x2':    {'P': 2.00, 'd_max': 29.962,'d2_max': 28.663,'d2_min': 28.503,'wire': 1.350},
}

THREAD_DB_INCH = {
    'G1/8"':  {'d_in': 0.125,'TPI': 40,'d_max': 3.175, 'd2_max': 2.767,'d2_min': 2.690,'wire': 0.400},
    'G1/4"':  {'d_in': 0.250,'TPI': 20,'d_max': 6.350, 'd2_max': 5.537,'d2_min': 5.420,'wire': 0.750},
    'G3/8"':  {'d_in': 0.375,'TPI': 16,'d_max': 9.525, 'd2_max': 8.509,'d2_min': 8.380,'wire': 0.950},
    'G1/2"':  {'d_in': 0.500,'TPI': 12,'d_max': 12.700,'d2_max': 11.349,'d2_min': 11.190,'wire': 1.250},
    'G5/8"':  {'d_in': 0.625,'TPI': 11,'d_max': 15.875,'d2_max': 14.397,'d2_min': 14.230,'wire': 1.350},
    'G3/4"':  {'d_in': 0.750,'TPI': 10,'d_max': 19.050,'d2_max': 17.424,'d2_min': 17.250,'wire': 1.500},
    'G1"':    {'d_in': 1.000,'TPI': 8, 'd_max': 25.400,'d2_max': 23.368,'d2_min': 23.160,'wire': 2.000},
}

FULL_THREAD_DB = {**THREAD_DB_COARSE, **THREAD_DB_FINE, **THREAD_DB_INCH}

# ─────────────────────────────────────────
#  TOLERANZKLASSEN NACH DIN 13 / ISO 965
#  Außengewinde (Bolzen): Flankendurchmesser d2
#  Innengewinde (Mutter): Flankendurchmesser D2
#
#  Abmaß-Faktor (es_faktor) und Toleranzfeld (td_faktor) in Vielfachen von P
#  Formel: d2_max = d2_nenn + es_faktor * P
#          d2_min = d2_max  - td_faktor * P
#
#  Werte streng nach ISO 965-1:1998 / DIN 13-20
# ─────────────────────────────────────────
#
#  Toleranzklassen Außengewinde (Bolzen):
#  Qualitäten: 3, 4, 5, 6, 7, 8  (3=eng/präzise, 8=weit/grob)
#  Grundabmaße: e, f, g, h        (h = kein Abstand zur Nennlinie)
#
#  Toleranzklassen Innengewinde (Mutter):
#  Qualitäten: 4, 5, 6, 7, 8
#  Grundabmaße: E, F, G, H        (H = kein Abstand)
#
#  Gängige Kombinationen:
#  6g  = Standardgewinde Außen    (Regelfall DIN)
#  6H  = Standardgewinde Innen    (Regelfall DIN)
#  4g6g = Feingewinde Außen
#  6e  = Galvanische Beschichtung vorgesehen
#  3h  = Präzisionsgewinde Außen
#  7H  = Gewinde für harte Werkstoffe

TOLERANZ_AUSSEN = {
    # Grundabmaß 'h': Oberes Abmaß = 0 (kein Übermaß)
    "3h":  {"es": 0.000, "Td_faktor": 0.530},
    "4h":  {"es": 0.000, "Td_faktor": 0.670},
    "5h":  {"es": 0.000, "Td_faktor": 0.840},
    "6h":  {"es": 0.000, "Td_faktor": 1.060},
    "7h":  {"es": 0.000, "Td_faktor": 1.320},
    "8h":  {"es": 0.000, "Td_faktor": 1.700},
    # Grundabmaß 'g': Oberes Abmaß = -0.026*P^0.5 (ca.)
    "4g":  {"es": -0.017,"Td_faktor": 0.670},
    "5g":  {"es": -0.017,"Td_faktor": 0.840},
    "6g":  {"es": -0.026,"Td_faktor": 1.060},  # ← Standard
    "7g":  {"es": -0.026,"Td_faktor": 1.320},
    "8g":  {"es": -0.026,"Td_faktor": 1.700},
    # Grundabmaß 'f': Für galvanische Beschichtung (dünn)
    "5f":  {"es": -0.034,"Td_faktor": 0.840},
    "6f":  {"es": -0.034,"Td_faktor": 1.060},
    # Grundabmaß 'e': Für galvanische Beschichtung (dick)
    "5e":  {"es": -0.060,"Td_faktor": 0.840},
    "6e":  {"es": -0.060,"Td_faktor": 1.060},
    "7e":  {"es": -0.060,"Td_faktor": 1.320},
}

TOLERANZ_INNEN = {
    # Grundabmaß 'H': Unteres Abmaß = 0
    "4H":  {"EI": 0.000, "TD_faktor": 0.670},
    "5H":  {"EI": 0.000, "TD_faktor": 0.840},
    "6H":  {"EI": 0.000, "TD_faktor": 1.060},  # ← Standard
    "7H":  {"EI": 0.000, "TD_faktor": 1.320},
    "8H":  {"EI": 0.000, "TD_faktor": 1.700},
    # Grundabmaß 'G': Unteres Abmaß positiv (Spiel)
    "5G":  {"EI": 0.017, "TD_faktor": 0.840},
    "6G":  {"EI": 0.026, "TD_faktor": 1.060},
    "7G":  {"EI": 0.026, "TD_faktor": 1.320},
    # Grundabmaß 'F'
    "5F":  {"EI": 0.034, "TD_faktor": 0.840},
    "6F":  {"EI": 0.034, "TD_faktor": 1.060},
    # Grundabmaß 'E'
    "5E":  {"EI": 0.060, "TD_faktor": 0.840},
    "6E":  {"EI": 0.060, "TD_faktor": 1.060},
}

# Kombinierte Toleranzklassen (Qualität Flanke / Qualität Kern, Außengewinde)
KOMBINIERT_AUSSEN = {
    "4g6g": {"beschreibung": "Feingewinde, Außen"},
    "4h6h": {"beschreibung": "Präzision, kein Spiel"},
}

# Alle wählbaren Klassen für Außengewinde
TOLERANZKLASSEN_AUSSEN = list(TOLERANZ_AUSSEN.keys())
# Alle wählbaren Klassen für Innengewinde
TOLERANZKLASSEN_INNEN  = list(TOLERANZ_INNEN.keys())




# ─────────────────────────────────────────
#  PROFESSIONELLE GEWINDESKIZZE
# ─────────────────────────────────────────
class GewindeSkizze(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.p      = None
        self.dd     = None
        self.alpha  = 60.0
        self.name   = ""
        self.m_max  = None
        self.m_min  = None
        self.setMinimumHeight(300)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding)
        self.setStyleSheet(
            "background-color: white; border-radius: 8px;")

    def set_werte(self, p, dd, alpha=60.0, name="",
                  m_max=None, m_min=None):
        self.p     = p
        self.dd    = dd
        self.alpha = alpha
        self.name  = name
        self.m_max = m_max
        self.m_min = m_min
        self.update()

    # ── Hilfsfunktionen ──────────────────
    def _pfeil(self, painter, x1, y1, x2, y2, farbe="#222222", groesse=7):
        pen = QPen(QColor(farbe))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        # Pfeilspitze
        dx = x2 - x1
        dy = y2 - y1
        L  = math.sqrt(dx*dx + dy*dy)
        if L == 0:
            return
        dx /= L; dy /= L
        ax = x2 - groesse * dx + groesse * 0.4 * (-dy)
        ay = y2 - groesse * dy + groesse * 0.4 * dx
        bx = x2 - groesse * dx - groesse * 0.4 * (-dy)
        by = y2 - groesse * dy - groesse * 0.4 * dx
        poly = QPolygonF([
            QPointF(x2, y2),
            QPointF(ax, ay),
            QPointF(bx, by)
        ])
        painter.setBrush(QBrush(QColor(farbe)))
        painter.drawPolygon(poly)

    def _doppelpfeil(self, painter, x1, y1, x2, y2,
                     farbe="#222222", groesse=6):
        self._pfeil(painter, x2, y2, x1, y1, farbe, groesse)
        self._pfeil(painter, x1, y1, x2, y2, farbe, groesse)

    def _text(self, painter, x, y, text,
              groesse=9, fett=False, farbe="#1e2a3a",
              align=Qt.AlignmentFlag.AlignCenter):
        painter.setPen(QPen(QColor(farbe)))
        gewicht = QFont.Weight.Bold if fett else QFont.Weight.Normal
        painter.setFont(QFont("Arial", groesse, gewicht))
        painter.drawText(
            int(x - 120), int(y - 12), 240, 24, align, text)

    def _mittellinie(self, painter, x1, y1, x2, y2):
        pen = QPen(QColor("#cc0000"))
        pen.setStyle(Qt.PenStyle.DashDotLine)
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawLine(int(x1), int(y1), int(x2), int(y2))

    # ── Hauptzeichnung ───────────────────
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w = self.width()
        h = self.height()

        # Weißer Hintergrund mit leichtem Raster
        painter.fillRect(0, 0, w, h, QColor("#ffffff"))

        # Feines Raster (Millimeterpapier-Stil)
        pen_grid = QPen(QColor("#f0f0f0"))
        pen_grid.setWidth(1)
        painter.setPen(pen_grid)
        for x in range(0, w, 20):
            painter.drawLine(x, 0, x, h)
        for y in range(0, h, 20):
            painter.drawLine(0, y, w, y)

        if self.p is None:
            painter.setPen(QPen(QColor("#94a3b8")))
            painter.setFont(QFont("Arial", 11))
            painter.drawText(
                0, 0, w, h,
                Qt.AlignmentFlag.AlignCenter,
                "Gewinde auswählen und Berechnung\n"
                "ausführen — Skizze erscheint hier"
            )
            return

        self._zeichne_professionell(painter, w, h)

    def _zeichne_professionell(self, painter, w, h):
        p   = self.p
        dd  = self.dd
        alp = self.alpha

        # ── Layout-Berechnung ────────────
        # Linke Seite: Gewindeprofil-Querschnitt (60% der Breite)
        # Rechte Seite: Legende / Bemaßung (40%)
        profil_w = int(w * 0.62)
        cx = profil_w // 2
        cy = h // 2

        # Skalierung: 4 Gewindegänge sichtbar
        zaehne     = 4
        hoehe_ges  = h * 0.72
        p_s        = hoehe_ges / zaehne          # Pixelhöhe pro Gang
        r_s        = dd / p * p_s * 0.5          # Drahtradius skaliert

        # Flankenwinkel in Radianten (halber Winkel)
        halb_alpha = math.radians(alp / 2.0)
        flanke_dx  = (p_s / 2.0) * math.tan(halb_alpha)

        # Außenradius des Bolzens (visuell)
        r_aussen = flanke_dx * 1.15

        # Y-Startpunkt
        y_start = cy - (zaehne / 2.0) * p_s

        # ═══════════════════════════════════════
        #  1. GEWINDEPROFIL (Längsschnitt)
        # ═══════════════════════════════════════

        # Hintergrund Bolzenkern
        kern_breite = int(flanke_dx * 0.55)
        painter.fillRect(
            int(cx - kern_breite), int(y_start),
            int(kern_breite * 2), int(p_s * zaehne),
            QColor("#e8edf2")
        )

        # Schraffur (45°-Linien für Schnittfläche)
        pen_schr = QPen(QColor("#9aa8b8"))
        pen_schr.setWidth(1)
        painter.setPen(pen_schr)
        schr_abstand = 6
        for i in range(-int(p_s * zaehne / schr_abstand) - 4,
                       int(p_s * zaehne / schr_abstand) + 4):
            x1s = cx - kern_breite
            y1s = y_start + i * schr_abstand
            x2s = cx + kern_breite
            y2s = y_start + i * schr_abstand + kern_breite * 2
            # Clippen auf Kern-Rechteck
            if y2s > y_start and y1s < y_start + p_s * zaehne:
                painter.drawLine(
                    int(x1s), int(max(y1s, y_start)),
                    int(x2s), int(min(y2s, y_start + p_s * zaehne))
                )

        # Gewindezähne (Profil) — linke und rechte Seite
        pen_profil = QPen(QColor("#1e2a3a"))
        pen_profil.setWidth(2)
        painter.setPen(pen_profil)
        painter.setBrush(QBrush(QColor("#d0d8e4")))

        # Profil-Pfad links
        path_links = QPainterPath()
        path_links.moveTo(cx - kern_breite, y_start)

        for i in range(zaehne):
            y_grund  = y_start + i * p_s
            y_spitze = y_start + (i + 0.5) * p_s
            y_naechst = y_start + (i + 1) * p_s

            # Zahnflanke links: Grund → Spitze
            path_links.lineTo(cx - kern_breite,    y_grund)
            path_links.lineTo(cx - kern_breite - flanke_dx, y_spitze)
            path_links.lineTo(cx - kern_breite,    y_naechst)

        path_links.lineTo(cx - kern_breite, y_start + p_s * zaehne)
        path_links.lineTo(cx - kern_breite, y_start)
        painter.drawPath(path_links)

        # Profil-Pfad rechts (gespiegelt)
        path_rechts = QPainterPath()
        path_rechts.moveTo(cx + kern_breite, y_start)

        for i in range(zaehne):
            y_grund   = y_start + i * p_s
            y_spitze  = y_start + (i + 0.5) * p_s
            y_naechst = y_start + (i + 1) * p_s

            path_rechts.lineTo(cx + kern_breite,    y_grund)
            path_rechts.lineTo(cx + kern_breite + flanke_dx, y_spitze)
            path_rechts.lineTo(cx + kern_breite,    y_naechst)

        path_rechts.lineTo(cx + kern_breite, y_start + p_s * zaehne)
        path_rechts.lineTo(cx + kern_breite, y_start)
        painter.drawPath(path_rechts)

        # ═══════════════════════════════════════
        #  2. MESSDRÄHTE (3 Stück, rot)
        # ═══════════════════════════════════════
        # Drähte sitzen im Flankental
        # Gang 1 links (oben), Gang 2 links (unten), Gang 2 rechts (mitte)
        draht_farbe   = QColor("#cc0000")
        draht_rand    = QColor("#880000")
        draht_mitte_y = [
            y_start + 1.0 * p_s,   # links oben
            y_start + 2.0 * p_s,   # links unten
            y_start + 1.5 * p_s,   # rechts mitte
        ]
        draht_x = [
            cx - kern_breite - flanke_dx * 0.7,
            cx - kern_breite - flanke_dx * 0.7,
            cx + kern_breite + flanke_dx * 0.7,
        ]

        for dx_d, dy_d in zip(draht_x, draht_mitte_y):
            # Drahtschatten
            pen_sh = QPen(QColor("#88000066"))
            pen_sh.setWidth(1)
            painter.setPen(pen_sh)
            painter.setBrush(QBrush(QColor("#00000022")))
            painter.drawEllipse(
                QPointF(dx_d + 1.5, dy_d + 1.5),
                r_s, r_s
            )
            # Draht
            pen_d = QPen(draht_rand)
            pen_d.setWidth(2)
            painter.setPen(pen_d)
            painter.setBrush(QBrush(draht_farbe))
            painter.drawEllipse(QPointF(dx_d, dy_d), r_s, r_s)

            # Glanzpunkt
            painter.setBrush(QBrush(QColor("#ff888888")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(
                QPointF(dx_d - r_s * 0.3, dy_d - r_s * 0.35),
                r_s * 0.3, r_s * 0.25
            )

        # ═══════════════════════════════════════
        #  3. MESSBACKEN (Bügelmessschraube)
        # ═══════════════════════════════════════
        backe_links  = cx - kern_breite - flanke_dx - r_s
        backe_rechts = cx + kern_breite + flanke_dx + r_s
        backe_h      = int(p_s * zaehne * 0.7)
        backe_y      = int(cy - backe_h / 2)
        backe_breite = 28

        # Linke Backe — Füllung mit Gradient-Effekt
        painter.setBrush(QBrush(QColor("#c8d4e0")))
        pen_b = QPen(QColor("#1e2a3a"))
        pen_b.setWidth(2)
        painter.setPen(pen_b)
        painter.drawRect(
            int(backe_links - backe_breite), backe_y,
            backe_breite, backe_h
        )
        # Innenkante betonen
        pen_inner = QPen(QColor("#8899aa"))
        pen_inner.setWidth(1)
        painter.setPen(pen_inner)
        painter.drawLine(
            int(backe_links), backe_y,
            int(backe_links), backe_y + backe_h
        )

        # Rechte Backe
        painter.setBrush(QBrush(QColor("#c8d4e0")))
        painter.setPen(pen_b)
        painter.drawRect(
            int(backe_rechts), backe_y,
            backe_breite, backe_h
        )
        painter.setPen(pen_inner)
        painter.drawLine(
            int(backe_rechts), backe_y,
            int(backe_rechts), backe_y + backe_h
        )

        # Schraffur auf Backen
        pen_bs = QPen(QColor("#aabbcc"))
        pen_bs.setWidth(1)
        painter.setPen(pen_bs)
        for i in range(0, backe_h, 8):
            # Links
            painter.drawLine(
                int(backe_links - backe_breite), backe_y + i,
                int(backe_links), backe_y + i + backe_breite
            )
            # Rechts
            painter.drawLine(
                int(backe_rechts), backe_y + i,
                int(backe_rechts + backe_breite),
                backe_y + i + backe_breite
            )

        # ═══════════════════════════════════════
        #  4. BEMAßUNGEN
        # ═══════════════════════════════════════
        bem_y = backe_y + backe_h + 22

        # M-Maß (Messmaß über Drähte)
        pen_bem = QPen(QColor("#1e2a3a"))
        pen_bem.setWidth(1)
        painter.setPen(pen_bem)

        # Hilfslinien
        painter.drawLine(
            int(backe_links - backe_breite), backe_y + backe_h,
            int(backe_links - backe_breite), int(bem_y + 5)
        )
        painter.drawLine(
            int(backe_rechts + backe_breite), backe_y + backe_h,
            int(backe_rechts + backe_breite), int(bem_y + 5)
        )

        self._doppelpfeil(
            painter,
            backe_links - backe_breite, bem_y,
            backe_rechts + backe_breite, bem_y,
            "#cc3300", 6
        )

        if self.m_max and self.m_min:
            m_text = f"M = {self.m_min:.3f} … {self.m_max:.3f} mm"
        else:
            m_text = "Messmaß M (über Drähte)"

        painter.setPen(QPen(QColor("#cc3300")))
        painter.setFont(QFont("Arial", 9, QFont.Weight.Bold))
        painter.drawText(
            int(cx - 130), int(bem_y + 6), 260, 18,
            Qt.AlignmentFlag.AlignCenter, m_text
        )

        # Steigung P
        p_x = cx + kern_breite + flanke_dx + r_s + backe_breite + 18
        pen_p = QPen(QColor("#0055aa"))
        pen_p.setWidth(1)
        painter.setPen(pen_p)
        # Hilfslinie
        painter.drawLine(
            int(p_x - 5), int(y_start + p_s),
            int(p_x + 15), int(y_start + p_s)
        )
        painter.drawLine(
            int(p_x - 5), int(y_start + 2 * p_s),
            int(p_x + 15), int(y_start + 2 * p_s)
        )
        self._doppelpfeil(
            painter,
            p_x + 8, y_start + p_s,
            p_x + 8, y_start + 2 * p_s,
            "#0055aa", 5
        )
        painter.setPen(QPen(QColor("#0055aa")))
        painter.setFont(QFont("Arial", 9, QFont.Weight.Bold))
        painter.drawText(
            int(p_x + 12), int(y_start + 1.5 * p_s - 8),
            60, 18,
            Qt.AlignmentFlag.AlignLeft,
            f"P={p} mm"
        )

        # Flankenwinkel α
        alpha_cx = cx - kern_breite - flanke_dx * 0.5
        alpha_cy = y_start + 0.5 * p_s
        pen_a = QPen(QColor("#006600"))
        pen_a.setWidth(1)
        pen_a.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen_a)
        painter.drawLine(
            int(alpha_cx), int(alpha_cy - p_s * 0.45),
            int(alpha_cx), int(alpha_cy + p_s * 0.45)
        )
        # Bogen für Winkel
        from PyQt6.QtCore import QRectF
        pen_bogen = QPen(QColor("#006600"))
        pen_bogen.setWidth(1)
        painter.setPen(pen_bogen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        bogen_r = p_s * 0.22
        painter.drawArc(
            QRectF(
                alpha_cx - bogen_r, alpha_cy - bogen_r,
                bogen_r * 2, bogen_r * 2
            ),
            int(-alp / 2 * 16),
            int(alp * 16)
        )
        painter.setPen(QPen(QColor("#006600")))
        painter.setFont(QFont("Arial", 9, QFont.Weight.Bold))
        painter.drawText(
            int(alpha_cx - 35), int(alpha_cy - 8),
            35, 18,
            Qt.AlignmentFlag.AlignRight,
            f"α={int(alp)}°"
        )

        # Mittelachse
        self._mittellinie(painter, cx, y_start - 15, cx,
                          y_start + p_s * zaehne + 15)

        # ═══════════════════════════════════════
        #  5. RECHTE LEGENDE
        # ═══════════════════════════════════════
        leg_x = profil_w + 15
        leg_y = 20
        zeilenhoehe = 22

        painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        painter.setPen(QPen(QColor("#1e2a3a")))
        painter.drawText(leg_x, leg_y, w - leg_x - 10, 20,
                         Qt.AlignmentFlag.AlignLeft,
                         "3-Draht-Verfahren")

        painter.setFont(QFont("Arial", 8))
        painter.setPen(QPen(QColor("#555")))
        painter.drawText(leg_x, leg_y + 18, w - leg_x - 10, 16,
                         Qt.AlignmentFlag.AlignLeft,
                         "Außengewinde (Bolzen)")

        # Trennlinie
        pen_tr = QPen(QColor("#ddd"))
        pen_tr.setWidth(1)
        painter.setPen(pen_tr)
        painter.drawLine(leg_x, leg_y + 36, w - 10, leg_y + 36)

        eintraege = [
            ("■", "#c8d4e0", "#1e2a3a", "Bolzen / Messbacken"),
            ("●", "#cc0000", "#cc0000", f"Messdraht dD = {dd} mm"),
            ("—", "#cc0000", "#cc3300", "Messmaß M"),
            ("—", "#0055aa", "#0055aa", f"Steigung P = {p} mm"),
            ("—", "#006600", "#006600", f"Flankenwinkel α = {int(alp)}°"),
            ("—", "#cc0000", "#cc0000", "Mittellinie"),
        ]

        for i, (sym, sym_farbe, text_farbe, text) in enumerate(eintraege):
            y_l = leg_y + 46 + i * zeilenhoehe

            painter.setFont(QFont("Arial", 12, QFont.Weight.Bold))
            painter.setPen(QPen(QColor(sym_farbe)))
            painter.drawText(leg_x, y_l, 18, 18,
                             Qt.AlignmentFlag.AlignLeft, sym)

            painter.setFont(QFont("Arial", 9))
            painter.setPen(QPen(QColor(text_farbe)))
            painter.drawText(leg_x + 20, y_l, w - leg_x - 30, 18,
                             Qt.AlignmentFlag.AlignLeft, text)

        # Formel-Box
        formel_y = leg_y + 46 + len(eintraege) * zeilenhoehe + 15
        painter.setBrush(QBrush(QColor("#f0f4f8")))
        pen_box = QPen(QColor("#4a9eff"))
        pen_box.setWidth(1)
        painter.setPen(pen_box)
        painter.drawRoundedRect(
            leg_x, formel_y,
            w - leg_x - 10, 62, 5, 5
        )
        painter.setFont(QFont("Courier New", 8))
        painter.setPen(QPen(QColor("#1e2a3a")))
        painter.drawText(
            leg_x + 8, formel_y + 4,
            w - leg_x - 20, 56,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            "M = d₂ + dD·(1 + 1/sin(α/2))\n"
            "      − (P/2)·cot(α/2)\n"
            "\n"
            "Metr. 60°: M = d₂+3·dD−0.866·P\n"
            "Zoll  55°: M = d₂+3.166·dD−0.96·P"
        )

        # Gewinde-Name oben links
        painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        painter.setPen(QPen(QColor("#1e2a3a")))
        painter.fillRect(5, 5, profil_w - 10, 22, QColor("#1e2a3a"))
        painter.setPen(QPen(QColor("white")))
        painter.drawText(
            8, 5, profil_w - 16, 22,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            f"  {self.name}  —  3-Draht-Gewindemessung  (Außengewinde)"
            if self.name else "  3-Draht-Gewindemessung  (Außengewinde)"
        )

        # Rahmen um das Profil
        pen_rahmen = QPen(QColor("#1e2a3a"))
        pen_rahmen.setWidth(2)
        painter.setPen(pen_rahmen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(2, 2, profil_w - 4, h - 4)


# ─────────────────────────────────────────
#  HAUPT-WIDGET: GEWINDEMESSUNG
# ─────────────────────────────────────────
class GewindemessungSeite(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background-color: #f5f6fa;")
        self.report_data = None
        self._aufbauen()

    def _aufbauen(self):
        haupt = QVBoxLayout(self)
        haupt.setContentsMargins(30, 30, 30, 30)
        haupt.setSpacing(20)

        titel = QLabel("🔩  3-Draht-Gewindemessung")
        titel.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        haupt.addWidget(titel)

        untertitel = QLabel(
            "Berechnung der Prüfmaße für Außengewinde (Bolzen) "
            "nach der 3-Draht-Methode — metrisch und Zoll")
        untertitel.setStyleSheet("color: #555; font-size: 12px;")
        haupt.addWidget(untertitel)

        inhalt = QHBoxLayout()
        inhalt.setSpacing(20)
        haupt.addLayout(inhalt)

        # ── Linkes Panel ──
        links_frame = QFrame()
        links_frame.setFixedWidth(340)
        links_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #ddd;
            }
        """)
        links_layout = QVBoxLayout(links_frame)
        links_layout.setContentsMargins(20, 20, 20, 20)
        links_layout.setSpacing(12)

        ein_titel = QLabel("Eingabeparameter")
        ein_titel.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        ein_titel.setStyleSheet("color: #1e2a3a; border: none;")
        links_layout.addWidget(ein_titel)

        aw_label = QLabel("Gewinde auswählen:")
        aw_label.setStyleSheet("color: #555; font-size: 12px; border: none;")
        links_layout.addWidget(aw_label)

        self.cb_gewinde = QComboBox()
        self.cb_gewinde.setStyleSheet("""
            QComboBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                color: #1e2a3a; background-color: white;
                selection-background-color: #4a9eff;
            }
        """)
        self._gewindeliste_laden()
        self.cb_gewinde.currentTextChanged.connect(self._gewinde_ausgewaehlt)
        links_layout.addWidget(self.cb_gewinde)

        # ── Toleranzklasse ──
        tol_label = QLabel("Toleranzklasse (DIN 13 / ISO 965):")
        tol_label.setStyleSheet("color: #555; font-size: 12px; border: none;")
        links_layout.addWidget(tol_label)

        self.cb_toleranz = QComboBox()
        self.cb_toleranz.setStyleSheet("""
            QComboBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                color: #1e2a3a; background-color: white;
                selection-background-color: #4a9eff;
            }
        """)
        self._toleranzliste_laden("metrisch")
        self.cb_toleranz.currentTextChanged.connect(self._toleranz_geaendert)
        links_layout.addWidget(self.cb_toleranz)

        self.chk_manuell = QCheckBox("Manuelle Eingabe (freie Werte)")
        self.chk_manuell.setStyleSheet(
            "color: #4a9eff; font-size: 12px; border: none;")
        self.chk_manuell.toggled.connect(self._manuell_umschalten)
        links_layout.addWidget(self.chk_manuell)

        felder_style = """
            QLineEdit {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: #f8fafc;
                color: #1e2a3a; font-size: 13px;
            }
            QLineEdit:enabled { background-color: white; }
        """

        grid = QGridLayout()
        grid.setSpacing(8)
        felder = [
            ("Außendurchmesser d (mm):", "d"),
            ("Steigung P (mm):",          "p"),
            ("Flankenwinkel α (°):",       "alpha"),
            ("Drahtdurchmesser dD (mm):", "dd"),
        ]
        self.felder = {}
        for i, (lbl_txt, key) in enumerate(felder):
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet("color: #1e2a3a; font-size: 12px; border: none;")
            grid.addWidget(lbl, i, 0)
            feld = QLineEdit()
            feld.setStyleSheet(felder_style)
            feld.setReadOnly(True)
            grid.addWidget(feld, i, 1)
            self.felder[key] = feld
        links_layout.addLayout(grid)

        btn_berechnen = QPushButton("▶  Berechnung ausführen")
        btn_berechnen.setFixedHeight(42)
        btn_berechnen.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; font-size: 13px;
                font-weight: bold; border: none;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_berechnen.clicked.connect(self._berechnen)
        links_layout.addWidget(btn_berechnen)

        self.btn_protokoll = QPushButton("🖨️  Druckprotokoll erstellen")
        self.btn_protokoll.setFixedHeight(42)
        self.btn_protokoll.setEnabled(False)
        self.btn_protokoll.setStyleSheet("""
            QPushButton {
                background-color: #2ecc71; color: white;
                border-radius: 6px; font-size: 13px;
                font-weight: bold; border: none;
            }
            QPushButton:hover { background-color: #27ae60; }
            QPushButton:disabled { background-color: #ccc; color: #888; }
        """)
        self.btn_protokoll.clicked.connect(self._protokoll_erstellen)
        links_layout.addWidget(self.btn_protokoll)

        # Ergebnisse direkt im linken Panel
        linie = QFrame()
        linie.setFixedHeight(1)
        linie.setStyleSheet("background-color: #eee; border: none;")
        links_layout.addWidget(linie)

        erg_titel = QLabel("Berechnete Ergebnisse")
        erg_titel.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        erg_titel.setStyleSheet("color: #1e2a3a; border: none;")
        links_layout.addWidget(erg_titel)

        erg_grid = QGridLayout()
        erg_grid.setSpacing(5)

        ergebnisse = [
            ("Gewinde:",               "name",   True,  "#1e2a3a"),
            ("Flankendurchm. d₂:",     "d2",     False, "#1e2a3a"),
            ("Toleranzen d₂:",         "tols",   False, "#555"),
            ("Optimaler Draht:",       "dd_opt", False, "#555"),
            ("M_max (Soll):",          "m_max",  True,  "#e74c3c"),
            ("M_min (Soll):",          "m_min",  True,  "#2ecc71"),
        ]

        self.ergebnis_labels = {}
        for i, (lbl_txt, key, fett, farbe) in enumerate(ergebnisse):
            l = QLabel(lbl_txt)
            l.setStyleSheet("color: #64748b; font-size: 11px; border: none;")
            erg_grid.addWidget(l, i, 0)

            v = QLabel("—")
            gew = "bold" if fett else "normal"
            v.setStyleSheet(f"""
                color: {farbe}; font-size: 11px; font-weight: {gew};
                background-color: #f8fafc; border: 1px solid #eee;
                border-radius: 3px; padding: 3px 6px;
            """)
            erg_grid.addWidget(v, i, 1)
            self.ergebnis_labels[key] = v

        erg_grid.setColumnStretch(1, 1)
        links_layout.addLayout(erg_grid)
        links_layout.addStretch()
        inhalt.addWidget(links_frame)

        # ── Rechtes Panel: nur Skizze ──
        skizze_frame = QFrame()
        skizze_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #ddd;
            }
        """)
        skizze_layout = QVBoxLayout(skizze_frame)
        skizze_layout.setContentsMargins(8, 8, 8, 8)

        self.skizze = GewindeSkizze()
        skizze_layout.addWidget(self.skizze)
        inhalt.addWidget(skizze_frame, 1)

    def _toleranzliste_laden(self, gewindetyp):
        """Füllt das Toleranz-Dropdown abhängig vom Gewindetyp."""
        self.cb_toleranz.blockSignals(True)
        self.cb_toleranz.clear()

        if gewindetyp == "zoll":
            # Whitworth: feste Toleranzklassen A, B
            self.cb_toleranz.addItem("─── WHITWORTH TOLERANZ ───")
            self.cb_toleranz.addItem("A  — Standard (BSW)")
            self.cb_toleranz.addItem("B  — Präzision (BSW)")
        else:
            # Metrisch: Außen- und Innengewinde nach DIN 13
            self.cb_toleranz.addItem("─── AUSSENGEWINDE (Bolzen) ───")
            for kl in TOLERANZKLASSEN_AUSSEN:
                beschr = {
                    "6g": "6g  ← Standard (DIN)",
                    "4g": "4g  — Fein/Präzision",
                    "5g": "5g  — Erhöhte Genauigkeit",
                    "7g": "7g  — Grob",
                    "3h": "3h  — Höchste Präzision",
                    "4h": "4h  — Sehr präzise",
                    "5h": "5h  — Präzise",
                    "6h": "6h  — Präzise, kein Spiel",
                    "7h": "7h  — Normal, kein Spiel",
                    "8h": "8h  — Grob, kein Spiel",
                    "5f": "5f  — Beschichtung (dünn)",
                    "6f": "6f  — Beschichtung (dünn)",
                    "5e": "5e  — Beschichtung (dick)",
                    "6e": "6e  — Beschichtung (dick)",
                    "7e": "7e  — Beschichtung (dick)",
                    "4g6g":"4g6g — Feingewinde",
                }.get(kl, kl)
                self.cb_toleranz.addItem(beschr)

            self.cb_toleranz.addItem("─── INNENGEWINDE (Mutter) ───")
            for kl in TOLERANZKLASSEN_INNEN:
                beschr = {
                    "6H": "6H  ← Standard (DIN)",
                    "5H": "5H  — Präzise",
                    "4H": "4H  — Sehr präzise",
                    "7H": "7H  — Normal/Grob",
                    "8H": "8H  — Grob",
                    "6G": "6G  — Mit Spiel",
                    "5G": "5G  — Wenig Spiel",
                    "7G": "7G  — Mehr Spiel",
                    "5F": "5F  — Beschichtung",
                    "6F": "6F  — Beschichtung",
                    "5E": "5E  — Beschichtung (dick)",
                    "6E": "6E  — Beschichtung (dick)",
                }.get(kl, kl)
                self.cb_toleranz.addItem(beschr)

        # Standard vorauswählen
        for i in range(self.cb_toleranz.count()):
            if "Standard" in self.cb_toleranz.itemText(i) or "6g  ←" in self.cb_toleranz.itemText(i):
                self.cb_toleranz.setCurrentIndex(i)
                break

        self.cb_toleranz.blockSignals(False)

    def _toleranz_geaendert(self, text):
        """Wird aufgerufen wenn Toleranzklasse geändert wird."""
        if text.startswith("─"): return
        # Nur merken — Neuberechnung nur auf expliziten Klick auf Berechnen
        kl = text.strip().split()[0] if text.strip() else ""
        self._aktive_toleranzklasse = kl

    def _toleranzklasse_lesen(self):
        """Gibt die aktive Toleranzklasse zurück (z.B. '6g', '6H')."""
        text = self.cb_toleranz.currentText().strip()
        if not text or text.startswith("─"):
            return "6g"
        return text.split()[0]

    def _gewindeliste_laden(self):
        self.cb_gewinde.blockSignals(True)
        self.cb_gewinde.clear()
        self.cb_gewinde.addItem("— Gewinde auswählen —")
        self.cb_gewinde.addItem("─── METRISCH REGELGEWINDE (6g) ───")
        for k in sorted(THREAD_DB_COARSE.keys(),
                        key=lambda x: int(x[1:])):
            self.cb_gewinde.addItem(k)
        self.cb_gewinde.addItem("─── METRISCH FEINGEWINDE (6g) ───")
        for k in sorted(THREAD_DB_FINE.keys(),
                        key=lambda x: int(x[1:].split('x')[0])):
            self.cb_gewinde.addItem(k)
        self.cb_gewinde.addItem("─── WHITWORTH ZOLLGEWINDE (BSW) ───")
        for k in THREAD_DB_INCH.keys():
            self.cb_gewinde.addItem(k)
        self.cb_gewinde.blockSignals(False)

    def _feld_setzen(self, key, wert):
        self.felder[key].setReadOnly(False)
        self.felder[key].setText(str(wert))
        if not self.chk_manuell.isChecked():
            self.felder[key].setReadOnly(True)

    def _gewinde_ausgewaehlt(self, name):
        if name.startswith("—") or name.startswith("─"):
            return
        if name not in FULL_THREAD_DB:
            return
        db = FULL_THREAD_DB[name]
        if 'TPI' in db:
            p = round(25.4 / db['TPI'], 4)
            self._feld_setzen('d',     f"{db['d_max']:.3f}")
            self._feld_setzen('p',     str(p))
            self._feld_setzen('alpha', "55")
            self._feld_setzen('dd',    str(db['wire']))
            # Whitworth: Toleranzliste nur laden wenn noch nicht Zoll
            if not hasattr(self, '_letzter_gewindetyp') or self._letzter_gewindetyp != "zoll":
                self._toleranzliste_laden("zoll")
                self._letzter_gewindetyp = "zoll"
        else:
            d_val = name[1:].split('x')[0]
            self._feld_setzen('d',     d_val)
            self._feld_setzen('p',     str(db['P']))
            self._feld_setzen('alpha', "60")
            self._feld_setzen('dd',    str(db['wire']))
            # Metrisch: Toleranzliste nur laden wenn noch nicht metrisch
            if not hasattr(self, '_letzter_gewindetyp') or self._letzter_gewindetyp != "metrisch":
                self._toleranzliste_laden("metrisch")
                self._letzter_gewindetyp = "metrisch" 

    def _manuell_umschalten(self, aktiv):
        self.cb_gewinde.setEnabled(not aktiv)
        for feld in self.felder.values():
            feld.setReadOnly(not aktiv)
            if aktiv:
                feld.setText("")
                feld.setStyleSheet("""
                    QLineEdit {
                        padding: 8px; border: 1px solid #4a9eff;
                        border-radius: 5px; background-color: white;
                        color: #1e2a3a; font-size: 13px;
                    }
                """)
            else:
                feld.setStyleSheet("""
                    QLineEdit {
                        padding: 8px; border: 1px solid #ccc;
                        border-radius: 5px; background-color: #f8fafc;
                        color: #1e2a3a; font-size: 13px;
                    }
                """)

    def _berechnen(self):
        try:
            d_str     = self.felder['d'].text().strip()
            p_str     = self.felder['p'].text().strip()
            alpha_str = self.felder['alpha'].text().strip()
            dd_str    = self.felder['dd'].text().strip()

            if not all([d_str, p_str, alpha_str, dd_str]):
                self._meldung("Fehlende Werte",
                    "Bitte Gewinde auswählen oder alle Felder ausfüllen.")
                return

            d     = float(d_str)
            p     = float(p_str)
            alpha = float(alpha_str)
            dd    = float(dd_str)

            if any(v <= 0 for v in [d, p, alpha, dd]) or alpha >= 180:
                self._meldung("Fehler", "Unzulässige Werte eingegeben.")
                return

            rad    = math.radians(alpha)
            dd_opt = p / (2.0 * math.cos(rad / 2.0))
            name   = self.cb_gewinde.currentText() \
                     if not self.chk_manuell.isChecked() else "Manuell"

            kl = self._toleranzklasse_lesen() if not self.chk_manuell.isChecked() else "6g"

            if "G" in name or alpha == 55:
                # Whitworth/Zoll: feste DB-Werte verwenden
                d2_nenn = d - 0.640327 * p
                if name in FULL_THREAD_DB:
                    d2_max = FULL_THREAD_DB[name]['d2_max']
                    d2_min = FULL_THREAD_DB[name]['d2_min']
                else:
                    d2_max = d2_nenn
                    d2_min = d2_nenn - 0.05 * p
            else:
                # Metrisch: d2 aus Toleranzklasse berechnen
                d2_nenn = d - 0.649519 * p

                if kl in TOLERANZ_AUSSEN:
                    tol = TOLERANZ_AUSSEN[kl]
                    # Oberes Abmaß (es): absolut in mm, skaliert mit P^(1/3) nach ISO 965
                    p_faktor = p ** (1/3)
                    es = tol['es'] * p_faktor if tol['es'] != 0 else 0.0
                    # Toleranzfeld Td: Vielfaches der ISO-Grundtoleranz IT
                    # Vereinfacht: Td ≈ Td_faktor * P^0.4 * d^0.1 (ISO 965 Anhang)
                    td = tol['Td_faktor'] * (p ** 0.4) * (d ** 0.1) * 0.050
                    d2_max = d2_nenn + es
                    d2_min = d2_max - td

                elif kl in TOLERANZ_INNEN:
                    tol = TOLERANZ_INNEN[kl]
                    p_faktor = p ** (1/3)
                    EI = tol['EI'] * p_faktor if tol['EI'] != 0 else 0.0
                    td = tol['TD_faktor'] * (p ** 0.4) * (d ** 0.1) * 0.050
                    d2_min = d2_nenn + EI
                    d2_max = d2_min + td

                elif name in FULL_THREAD_DB:
                    # Fallback: DB-Werte (entsprechen 6g)
                    d2_max = FULL_THREAD_DB[name]['d2_max']
                    d2_min = FULL_THREAD_DB[name]['d2_min']
                else:
                    d2_max = d2_nenn - 0.026
                    d2_min = d2_max - 0.130

            m_const = (dd * (1.0 + 1.0 / math.sin(rad / 2.0))
                       - (p / 2.0) / math.tan(rad / 2.0))
            m_max = d2_max + m_const
            m_min = d2_min + m_const

            self.ergebnis_labels['name'].setText(f"{name}")
            self.ergebnis_labels['d2'].setText(f"{d2_nenn:.4f} mm")
            kl_anzeige = kl if not self.chk_manuell.isChecked() else "manuell"
            self.ergebnis_labels['tols'].setText(
                f"[{kl_anzeige}]  Max: {d2_max:.3f}  /  Min: {d2_min:.3f} mm")
            self.ergebnis_labels['dd_opt'].setText(
                f"{dd_opt:.4f} mm  (gew.: {dd} mm)")
            self.ergebnis_labels['m_max'].setText(f"{m_max:.4f} mm")
            self.ergebnis_labels['m_min'].setText(f"{m_min:.4f} mm")

            self.skizze.set_werte(p, dd, alpha, name, m_max, m_min)
            self.btn_protokoll.setEnabled(True)

            self.report_data = {
                'name': name, 'toleranz': kl, 'd': d, 'p': p, 'alpha': alpha,
                'dd': dd, 'd2_max': d2_max, 'd2_min': d2_min,
                'm_max': m_max, 'm_min': m_min, 'dd_opt': dd_opt
            }

        except ValueError:
            self._meldung("Fehler",
                "Ungültige Eingabe. Bitte nur Zahlen eingeben.")

    def _protokoll_erstellen(self):
        if not self.report_data:
            return
        import os
        d   = self.report_data
        typ = ("Zollgewinde (BSW)"
               if (d['alpha'] == 55 or "G" in d['name'])
               else "Metrisch ISO 60°")

        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  body {{ font-family: Arial, sans-serif; color: #1e293b; padding: 30px; }}
  h2   {{ border-bottom: 2px solid #1e293b; padding-bottom: 8px; }}
  .sec {{ font-weight: bold; background: #f1f5f9; padding: 6px 10px;
           margin-top: 20px; border-left: 4px solid #3b82f6; font-size: 14px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 13px; }}
  th, td {{ padding: 8px; border-bottom: 1px solid #e2e8f0; text-align: left; }}
  th {{ background: #f8fafc; }}
  .box {{ border: 1px solid #475569; height: 22px; width: 140px;
           display: inline-block; }}
</style></head><body>
<h2>PRÜFPROTOKOLL — AUSSENGEWINDEMESSUNG (3-DRAHT-VERFAHREN)</h2>
<p>Qualitätssicherung | Typ: {typ}</p>
<div class="sec">Soll- und Vorgabewerte</div>
<table>
  <tr><th>Parameter</th><th>Wert</th><th>Anmerkung</th></tr>
  <tr><td>Gewindebezeichnung</td><td><strong>{d['name']}</strong></td><td>{typ}</td></tr>
  <tr><td>Außendurchmesser d</td><td>{d['d']:.3f} mm</td><td></td></tr>
  <tr><td>Steigung P</td><td>{d['p']:.3f} mm</td><td></td></tr>
  <tr><td>Flankenwinkel α</td><td>{d['alpha']}°</td><td></td></tr>
  <tr><td>Messdraht dD</td><td>{d['dd']:.3f} mm</td><td>Optimal: {d['dd_opt']:.4f} mm</td></tr>
  <tr><td>Flankendurchmesser d₂ max</td><td>{d['d2_max']:.3f} mm</td><td></td></tr>
  <tr><td>Flankendurchmesser d₂ min</td><td>{d['d2_min']:.3f} mm</td><td></td></tr>
</table>
<div class="sec">Ziel-Prüfmaße (Soll)</div>
<table>
  <tr style="color:#ef4444"><td><strong>M_max</strong></td>
      <td><strong>{d['m_max']:.4f} mm</strong></td></tr>
  <tr style="color:#10b981"><td><strong>M_min</strong></td>
      <td><strong>{d['m_min']:.4f} mm</strong></td></tr>
</table>
<div class="sec">Messtechnische Erfassung (Ist-Werte)</div>
<table>
  <tr><th>Messpunkt</th><th>M_ist</th><th>Beurteilung</th></tr>
  <tr><td>Lage 1 (0°)</td><td><div class="box"></div> mm</td><td></td></tr>
  <tr><td>Lage 2 (90°)</td><td><div class="box"></div> mm</td><td></td></tr>
</table>
<br><br>
<div style="float:left;width:200px;border-top:1px solid #000;
     text-align:center;font-size:12px;padding-top:4px;">Datum / Prüfer</div>
<div style="float:right;width:200px;border-top:1px solid #000;
     text-align:center;font-size:12px;padding-top:4px;">Visum QS</div>
</body></html>"""

        pfad = r"C:\QS-Suite\Gewindeprotokoll.html"
        with open(pfad, "w", encoding="utf-8") as f:
            f.write(html)
        os.startfile(pfad)

    def _meldung(self, titel, text):
        from PyQt6.QtWidgets import QMessageBox
        msg = QMessageBox(self)
        msg.setWindowTitle(titel)
        msg.setText(text)
        msg.setStyleSheet("""
            QMessageBox { background-color: #f5f6fa; }
            QLabel { color: #1e2a3a; font-size: 13px; }
            QPushButton {
                background-color: #4a9eff; color: white;
                padding: 6px 20px; border-radius: 5px; font-size: 13px;
            }
        """)
        msg.exec()