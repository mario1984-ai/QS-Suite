import sys
import os
sys.path.insert(0, r"C:\QS-Suite")

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QHBoxLayout, QVBoxLayout, QPushButton, QLabel,
    QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QDialog, QFormLayout,
    QLineEdit, QSpinBox, QDialogButtonBox, QMessageBox,
    QCalendarWidget, QMenu, QScrollArea, QTabWidget,
    QGroupBox, QSizePolicy, QInputDialog, QFileDialog,
    QProgressDialog, QCheckBox, QComboBox
)
from PyQt6.QtCore import Qt, QDate, QTimer
from PyQt6.QtGui import QFont, QColor
from datetime import date, datetime

import datenbank


# ─────────────────────────────────────────
#  HILFSFUNKTION: Einheitlicher Dialog
# ─────────────────────────────────────────
def zeige_meldung(parent, titel, text, typ="info"):
    msg = QMessageBox(parent)
    msg.setWindowTitle(titel)
    msg.setText(text)
    if typ == "info":
        msg.setIcon(QMessageBox.Icon.Information)
    elif typ == "fehler":
        msg.setIcon(QMessageBox.Icon.Warning)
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


# ─────────────────────────────────────────
#  HILFSFUNKTION: Status mit Tagen
# ─────────────────────────────────────────
def status_mit_tagen(status, naechste_kalibrierung_str):
    try:
        naechstes = datetime.strptime(
            naechste_kalibrierung_str, "%Y-%m-%d").date()
        heute = date.today()
        differenz = (naechstes - heute).days
        if status == "Abgelaufen":
            return f"Abgelaufen\n{abs(differenz)} Tage überfällig"
        elif status == "Bald fällig":
            return f"Bald fällig\nnoch {differenz} Tage"
        elif status == "Gültig":
            return f"Gültig\nnoch {differenz} Tage"
    except Exception:
        pass
    return status


# ─────────────────────────────────────────
#  DIALOG: IMPORT VORSCHAU
# ─────────────────────────────────────────
class ImportVorschauDialog(QDialog):
    def __init__(self, daten, dateiname, parent=None):
        super().__init__(parent)
        self.daten = daten
        self.setWindowTitle(f"Import Vorschau — {dateiname}")
        self.setMinimumSize(1000, 600)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        titel = QLabel(f"📋  {len(daten)} Einträge gefunden — bitte prüfen:")
        titel.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        hinweis = QLabel(
            "✅ Grün = wird importiert    "
            "⚠️ Gelb = Datum fehlt    "
            "❌ Rot = bereits vorhanden (wird übersprungen)"
        )
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        layout.addWidget(hinweis)

        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(8)
        self.tabelle.setHorizontalHeaderLabels([
            "Nr.", "Kategorie", "Bezeichnung", "Messbereich",
            "Hersteller", "Standort", "Letzte Kalib.", "Status"
        ])
        self.tabelle.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.tabelle.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabelle.setAlternatingRowColors(False)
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
        """)

        vorhandene = self._vorhandene_laden()
        self.tabelle.setRowCount(len(daten))
        self.import_status = []

        for i, eintrag in enumerate(daten):
            nr  = eintrag.get("messmittel_nr", "")
            bez = eintrag.get("bezeichnung", "")
            kat = eintrag.get("kategorie", "")
            mb  = eintrag.get("messbereich", "")
            her = eintrag.get("hersteller", "")
            ort = eintrag.get("standort", "")
            dat = eintrag.get("letzte_kalibrierung", "")

            if nr in vorhandene:
                bg = "#fdecea"; st = "vorhanden"
            elif not dat:
                bg = "#fff8e8"; st = "kein_datum"
            else:
                bg = "#e8f8f0"; st = "ok"

            self.import_status.append(st)

            for spalte, wert in enumerate([nr, kat, bez, mb, her, ort, dat, st]):
                item = QTableWidgetItem(str(wert) if wert else "—")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setBackground(QColor(bg))
                item.setForeground(QColor("#1e2a3a"))
                self.tabelle.setItem(i, spalte, item)

        layout.addWidget(self.tabelle)

        ok_c  = self.import_status.count("ok")
        kd_c  = self.import_status.count("kein_datum")
        vor_c = self.import_status.count("vorhanden")

        zus = QLabel(
            f"✅ {ok_c} werden importiert   "
            f"⚠️ {kd_c} ohne Datum   "
            f"❌ {vor_c} bereits vorhanden")
        zus.setStyleSheet(
            "color: #1e2a3a; font-size: 13px; font-weight: bold;")
        layout.addWidget(zus)

        btn_z = QHBoxLayout()
        btn_imp = QPushButton(f"✅  {ok_c + kd_c} Einträge importieren")
        btn_imp.setFixedHeight(42)
        btn_imp.setStyleSheet("""
            QPushButton {
                background-color: #2ecc71; color: white;
                border-radius: 6px; padding: 0 25px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #27ae60; }
        """)
        btn_imp.clicked.connect(self.accept)
        btn_z.addWidget(btn_imp)

        btn_ab = QPushButton("Abbrechen")
        btn_ab.setFixedHeight(42)
        btn_ab.setStyleSheet("""
            QPushButton {
                background-color: #ddd; color: #333;
                border-radius: 6px; padding: 0 25px; font-size: 13px;
            }
            QPushButton:hover { background-color: #bbb; }
        """)
        btn_ab.clicked.connect(self.reject)
        btn_z.addWidget(btn_ab)
        btn_z.addStretch()
        layout.addLayout(btn_z)

    def _vorhandene_laden(self):
        try:
            import sqlite3
            conn = sqlite3.connect(r"C:\QS-Suite\datenbank\qs_suite.db")
            cursor = conn.cursor()
            cursor.execute("SELECT messmittel_nr FROM messmittel")
            nummern = {r[0] for r in cursor.fetchall()}
            conn.close()
            return nummern
        except Exception:
            return set()

    def get_import_daten(self):
        return [
            e for e, s in zip(self.daten, self.import_status)
            if s in ["ok", "kein_datum"]
        ]


# ─────────────────────────────────────────
#  BENACHRICHTIGUNGS-DIALOG
# ─────────────────────────────────────────
class BenachrichtigungDialog(QDialog):
    def __init__(self, abgelaufen, bald_faellig, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⚠️  Kalibrierung erforderlich")
        self.setMinimumWidth(650)
        self.setMinimumHeight(400)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        titel = QLabel("⚠️  Kalibrierungswarnung")
        titel.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }")

        inhalt = QWidget()
        inhalt.setStyleSheet("background: transparent;")
        inhalt_layout = QVBoxLayout(inhalt)
        inhalt_layout.setSpacing(10)
        inhalt_layout.setContentsMargins(0, 0, 0, 0)

        if abgelaufen:
            t = QLabel(f"🔴  Abgelaufen ({len(abgelaufen)} Messmittel)")
            t.setFont(QFont("Arial", 12, QFont.Weight.Bold))
            t.setStyleSheet("color: #e74c3c;")
            inhalt_layout.addWidget(t)
            for e in abgelaufen:
                nr, kat, bez, datum, intervall, ort, status = e
                inhalt_layout.addWidget(
                    self._karte(nr, bez, datum, ort, "#fdecea", "#e74c3c"))

        if bald_faellig:
            if abgelaufen:
                l = QFrame()
                l.setFixedHeight(1)
                l.setStyleSheet("background-color: #ddd;")
                inhalt_layout.addWidget(l)
            t2 = QLabel(f"🟡  Bald fällig ({len(bald_faellig)} Messmittel)")
            t2.setFont(QFont("Arial", 12, QFont.Weight.Bold))
            t2.setStyleSheet("color: #f39c12;")
            inhalt_layout.addWidget(t2)
            for e in bald_faellig:
                nr, kat, bez, datum, intervall, ort, status = e
                inhalt_layout.addWidget(
                    self._karte(nr, bez, datum, ort, "#fef9e7", "#f39c12"))

        inhalt_layout.addStretch()
        scroll.setWidget(inhalt)
        layout.addWidget(scroll)

        btn_ok = QPushButton("Verstanden")
        btn_ok.setFixedHeight(40)
        btn_ok.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_ok.clicked.connect(self.accept)
        layout.addWidget(btn_ok)

    def _karte(self, nr, bez, datum, ort, bg, rand):
        karte = QFrame()
        karte.setStyleSheet(f"""
            QFrame {{
                background-color: {bg};
                border: 1px solid {rand};
                border-radius: 8px;
            }}
        """)
        kl = QHBoxLayout(karte)
        kl.setContentsMargins(15, 10, 15, 10)
        li = QVBoxLayout()
        n = QLabel(f"Nr. {nr}")
        n.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        n.setStyleSheet("color: #1e2a3a;")
        b = QLabel(bez)
        b.setStyleSheet("color: #555; font-size: 12px;")
        li.addWidget(n)
        li.addWidget(b)
        re = QVBoxLayout()
        re.setAlignment(Qt.AlignmentFlag.AlignRight)
        d = QLabel(f"📅 Fällig: {datum}")
        d.setStyleSheet(f"color: {rand}; font-weight: bold; font-size: 12px;")
        d.setAlignment(Qt.AlignmentFlag.AlignRight)
        o = QLabel(f"📍 {ort}")
        o.setStyleSheet("color: #888; font-size: 11px;")
        o.setAlignment(Qt.AlignmentFlag.AlignRight)
        re.addWidget(d)
        re.addWidget(o)
        kl.addLayout(li)
        kl.addStretch()
        kl.addLayout(re)
        return karte


# ─────────────────────────────────────────
#  DIALOG: UNBEKANNTE KATEGORIE
# ─────────────────────────────────────────
class UnbekannteKategorieDialog(QDialog):
    def __init__(self, bezeichnung, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neue Messmittelkategorie")
        self.setMinimumWidth(480)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        hinweis = QLabel(
            f"Die Messmittelart konnte nicht erkannt werden:\n"
            f"'{bezeichnung}'\n\n"
            f"Bitte Kategorie und Kalibrierintervall angeben.\n"
            f"Diese Angaben werden dauerhaft gespeichert."
        )
        hinweis.setStyleSheet("""
            background-color: #fff3cd; color: #856404;
            border-radius: 6px; padding: 12px; font-size: 12px;
        """)
        hinweis.setWordWrap(True)
        layout.addWidget(hinweis)

        felder_style = """
            QLineEdit, QSpinBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px;
            }
            QLineEdit:focus, QSpinBox:focus { border: 1px solid #4a9eff; }
        """
        label_style = "color: #1e2a3a; font-size: 13px;"

        formular = QFormLayout()
        formular.setSpacing(12)
        formular.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.feld_kategorie = QLineEdit()
        self.feld_kategorie.setPlaceholderText("z.B. Innenmessschraube")
        self.feld_kategorie.setStyleSheet(felder_style)

        self.feld_schluessel = QLineEdit()
        self.feld_schluessel.setPlaceholderText("z.B. innenmess,innen,inside")
        self.feld_schluessel.setStyleSheet(felder_style)

        self.feld_intervall = QSpinBox()
        self.feld_intervall.setMinimum(1)
        self.feld_intervall.setMaximum(120)
        self.feld_intervall.setValue(12)
        self.feld_intervall.setSuffix(" Monate")
        self.feld_intervall.setStyleSheet(felder_style)

        def label(text):
            l = QLabel(text)
            l.setStyleSheet(label_style)
            return l

        formular.addRow(label("Kategoriename *:"),      self.feld_kategorie)
        formular.addRow(label("Schlüsselwörter *:"),    self.feld_schluessel)
        formular.addRow(label("Kalibrierintervall *:"), self.feld_intervall)

        layout.addLayout(formular)

        hinweis2 = QLabel("* Schlüsselwörter durch Komma trennen")
        hinweis2.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(hinweis2)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Speichern")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Abbrechen")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                padding: 8px 20px; border-radius: 5px; font-size: 13px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet("""
            QPushButton {
                background-color: #ddd; color: #333;
                padding: 8px 20px; border-radius: 5px; font-size: 13px;
            }
            QPushButton:hover { background-color: #bbb; }
        """)
        buttons.accepted.connect(self.speichern)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def speichern(self):
        if not self.feld_kategorie.text().strip():
            zeige_meldung(self, "Fehler", "Bitte Kategoriename eingeben.", "fehler")
            return
        if not self.feld_schluessel.text().strip():
            zeige_meldung(self, "Fehler", "Bitte Schlüsselwörter eingeben.", "fehler")
            return
        datenbank.kategorie_speichern(
            self.feld_kategorie.text().strip(),
            self.feld_schluessel.text().strip(),
            self.feld_intervall.value()
        )
        self.accept()

    def get_ergebnis(self):
        return (
            self.feld_kategorie.text().strip(),
            self.feld_intervall.value()
        )


# ─────────────────────────────────────────
#  KALENDER-DIALOG
# ─────────────────────────────────────────
class KalenderDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Datum auswählen")
        self.setFixedSize(380, 320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        self.kalender = QCalendarWidget()
        self.kalender.setGridVisible(True)
        self.kalender.setStyleSheet("""
            QCalendarWidget { background-color: white; color: #1e2a3a; }
            QCalendarWidget QToolButton {
                color: #1e2a3a; background-color: #f0f4f8;
                border-radius: 4px; padding: 4px;
            }
            QCalendarWidget QMenu { color: #1e2a3a; }
            QCalendarWidget QAbstractItemView {
                color: #1e2a3a;
                selection-background-color: #4a9eff;
                selection-color: white;
            }
        """)
        layout.addWidget(self.kalender)

        btn_ok = QPushButton("Datum übernehmen")
        btn_ok.setFixedHeight(38)
        btn_ok.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_ok.clicked.connect(self.accept)
        layout.addWidget(btn_ok)

    def gewaehltes_datum(self):
        return self.kalender.selectedDate().toString("yyyy-MM-dd")


# ─────────────────────────────────────────
#  DIALOG: MESSMITTEL BEARBEITEN
# ─────────────────────────────────────────
class MessmittelBearbeitenDialog(QDialog):
    def __init__(self, parent=None, details=None):
        super().__init__(parent)
        self.alte_nr = details.get("messmittel_nr") if details else None
        self.setWindowTitle("Messmittel bearbeiten")
        self.setMinimumWidth(550)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        titel = QLabel("Messmittel bearbeiten")
        titel.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        formular = QFormLayout()
        formular.setSpacing(12)
        formular.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        formular.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        felder_style = """
            QLineEdit, QSpinBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px; min-width: 280px;
            }
            QLineEdit:focus, QSpinBox:focus { border: 1px solid #4a9eff; }
        """
        label_style = "color: #1e2a3a; font-size: 13px;"

        self.feld_nr           = QLineEdit()
        self.feld_kategorie    = QLineEdit()
        self.feld_bezeichnung  = QLineEdit()
        self.feld_messbereich  = QLineEdit()
        self.feld_hersteller   = QLineEdit()
        self.feld_seriennummer = QLineEdit()
        self.feld_standort     = QLineEdit()
        self.feld_intervall    = QSpinBox()
        self.feld_intervall.setMinimum(1)
        self.feld_intervall.setMaximum(120)
        self.feld_intervall.setValue(12)
        self.feld_intervall.setSuffix(" Monate")

        for feld in [self.feld_nr, self.feld_kategorie, self.feld_bezeichnung,
                     self.feld_messbereich, self.feld_hersteller,
                     self.feld_seriennummer, self.feld_standort]:
            feld.setStyleSheet(felder_style)
        self.feld_intervall.setStyleSheet(felder_style)

        if details:
            self.feld_nr.setText(details.get("messmittel_nr") or "")
            self.feld_kategorie.setText(details.get("kategorie") or "")
            self.feld_bezeichnung.setText(details.get("bezeichnung") or "")
            self.feld_messbereich.setText(details.get("messbereich") or "")
            self.feld_hersteller.setText(details.get("hersteller") or "")
            self.feld_seriennummer.setText(details.get("seriennummer") or "")
            self.feld_standort.setText(details.get("standort") or "")
            if details.get("intervall_monate"):
                self.feld_intervall.setValue(int(details["intervall_monate"]))

        datum_zeile = QHBoxLayout()
        datum_zeile.setSpacing(8)
        self.feld_datum = QLineEdit()
        self.feld_datum.setReadOnly(True)
        self.feld_datum.setPlaceholderText("Datum auswählen...")
        self.feld_datum.setStyleSheet(felder_style)

        if details and details.get("letzte_kalibrierung"):
            self.feld_datum.setText(details["letzte_kalibrierung"])

        btn_kalender = QPushButton("📅")
        btn_kalender.setFixedSize(40, 38)
        btn_kalender.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 5px; font-size: 16px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_kalender.clicked.connect(self.kalender_oeffnen)
        datum_zeile.addWidget(self.feld_datum)
        datum_zeile.addWidget(btn_kalender)

        def label(text):
            l = QLabel(text)
            l.setStyleSheet(label_style)
            return l

        formular.addRow(label("Messmittel-Nr. *:"),     self.feld_nr)
        formular.addRow(label("Kategorie:"),             self.feld_kategorie)
        formular.addRow(label("Bezeichnung *:"),         self.feld_bezeichnung)
        formular.addRow(label("Messbereich:"),           self.feld_messbereich)
        formular.addRow(label("Hersteller:"),            self.feld_hersteller)
        formular.addRow(label("Seriennummer:"),          self.feld_seriennummer)
        formular.addRow(label("Standort:"),              self.feld_standort)
        formular.addRow(label("Kalibrierintervall:"),    self.feld_intervall)
        formular.addRow(label("Letzte Kalibrierung *:"), datum_zeile)

        layout.addLayout(formular)

        hinweis = QLabel("* Pflichtfelder")
        hinweis.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(hinweis)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Aktualisieren")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Abbrechen")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                padding: 8px 20px; border-radius: 5px; font-size: 13px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet("""
            QPushButton {
                background-color: #ddd; color: #333;
                padding: 8px 20px; border-radius: 5px; font-size: 13px;
            }
            QPushButton:hover { background-color: #bbb; }
        """)
        buttons.accepted.connect(self.speichern)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def kalender_oeffnen(self):
        dialog = KalenderDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.feld_datum.setText(dialog.gewaehltes_datum())

    def speichern(self):
        if not self.feld_nr.text().strip():
            zeige_meldung(self, "Fehler", "Bitte Messmittel-Nr. eingeben.", "fehler")
            return
        if not self.feld_bezeichnung.text().strip():
            zeige_meldung(self, "Fehler", "Bitte Bezeichnung eingeben.", "fehler")
            return
        if not self.feld_datum.text().strip():
            zeige_meldung(self, "Fehler",
                "Bitte letzte Kalibrierung auswählen.", "fehler")
            return

        erfolg, meldung = datenbank.messmittel_aktualisieren(
            alte_nr             = self.alte_nr,
            nr                  = self.feld_nr.text().strip(),
            kategorie           = self.feld_kategorie.text().strip(),
            bezeichnung         = self.feld_bezeichnung.text().strip(),
            messbereich         = self.feld_messbereich.text().strip(),
            hersteller          = self.feld_hersteller.text().strip(),
            seriennummer        = self.feld_seriennummer.text().strip(),
            standort            = self.feld_standort.text().strip(),
            intervall_monate    = self.feld_intervall.value(),
            letzte_kalibrierung = self.feld_datum.text().strip()
        )

        if erfolg:
            zeige_meldung(self, "Erfolg", meldung, "info")
            self.accept()
        else:
            zeige_meldung(self, "Fehler", meldung, "fehler")


# ─────────────────────────────────────────
#  DIALOG: NEUES MESSMITTEL MANUELL
# ─────────────────────────────────────────
class NeuesMessmittelDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neues Messmittel hinzufügen")
        self.setMinimumWidth(550)
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        titel = QLabel("Neues Messmittel")
        titel.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        formular = QFormLayout()
        formular.setSpacing(12)
        formular.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        formular.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        felder_style = """
            QLineEdit, QSpinBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px; min-width: 280px;
            }
            QLineEdit:focus, QSpinBox:focus { border: 1px solid #4a9eff; }
        """
        label_style = "color: #1e2a3a; font-size: 13px;"

        self.feld_nr           = QLineEdit()
        self.feld_kategorie    = QLineEdit()
        self.feld_bezeichnung  = QLineEdit()
        self.feld_messbereich  = QLineEdit()
        self.feld_messbereich.setPlaceholderText("z.B. 0-150mm")
        self.feld_hersteller   = QLineEdit()
        self.feld_seriennummer = QLineEdit()
        self.feld_standort     = QLineEdit()
        self.feld_standort.setText(datenbank.einstellung_laden("standort"))
        self.feld_intervall    = QSpinBox()
        self.feld_intervall.setMinimum(1)
        self.feld_intervall.setMaximum(120)
        self.feld_intervall.setValue(12)
        self.feld_intervall.setSuffix(" Monate")

        for feld in [self.feld_nr, self.feld_kategorie, self.feld_bezeichnung,
                     self.feld_messbereich, self.feld_hersteller,
                     self.feld_seriennummer, self.feld_standort]:
            feld.setStyleSheet(felder_style)
        self.feld_intervall.setStyleSheet(felder_style)

        datum_zeile = QHBoxLayout()
        datum_zeile.setSpacing(8)
        self.feld_datum = QLineEdit()
        self.feld_datum.setReadOnly(True)
        self.feld_datum.setPlaceholderText("Datum auswählen...")
        self.feld_datum.setStyleSheet(felder_style)

        btn_kalender = QPushButton("📅")
        btn_kalender.setFixedSize(40, 38)
        btn_kalender.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 5px; font-size: 16px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_kalender.clicked.connect(self.kalender_oeffnen)
        datum_zeile.addWidget(self.feld_datum)
        datum_zeile.addWidget(btn_kalender)

        def label(text):
            l = QLabel(text)
            l.setStyleSheet(label_style)
            return l

        formular.addRow(label("Messmittel-Nr. *:"),     self.feld_nr)
        formular.addRow(label("Kategorie:"),             self.feld_kategorie)
        formular.addRow(label("Bezeichnung *:"),         self.feld_bezeichnung)
        formular.addRow(label("Messbereich:"),           self.feld_messbereich)
        formular.addRow(label("Hersteller:"),            self.feld_hersteller)
        formular.addRow(label("Seriennummer:"),          self.feld_seriennummer)
        formular.addRow(label("Standort:"),              self.feld_standort)
        formular.addRow(label("Kalibrierintervall:"),    self.feld_intervall)
        formular.addRow(label("Letzte Kalibrierung *:"), datum_zeile)

        layout.addLayout(formular)

        hinweis = QLabel("* Pflichtfelder")
        hinweis.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(hinweis)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Speichern")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Abbrechen")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                padding: 8px 20px; border-radius: 5px; font-size: 13px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet("""
            QPushButton {
                background-color: #ddd; color: #333;
                padding: 8px 20px; border-radius: 5px; font-size: 13px;
            }
            QPushButton:hover { background-color: #bbb; }
        """)
        buttons.accepted.connect(self.speichern)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def kalender_oeffnen(self):
        dialog = KalenderDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.feld_datum.setText(dialog.gewaehltes_datum())

    def speichern(self):
        if not self.feld_nr.text().strip():
            zeige_meldung(self, "Fehler", "Bitte Messmittel-Nr. eingeben.", "fehler")
            return
        if not self.feld_bezeichnung.text().strip():
            zeige_meldung(self, "Fehler", "Bitte Bezeichnung eingeben.", "fehler")
            return
        if not self.feld_datum.text().strip():
            zeige_meldung(self, "Fehler",
                "Bitte letzte Kalibrierung auswählen.", "fehler")
            return

        kategorie = self.feld_kategorie.text().strip()
        if not kategorie:
            kat, intervall = datenbank.kategorie_erkennen(
                self.feld_bezeichnung.text().strip())
            kategorie = kat or "Sonstige"
            if intervall:
                self.feld_intervall.setValue(intervall)

        erfolg, meldung = datenbank.messmittel_hinzufuegen(
            nr                  = self.feld_nr.text().strip(),
            kategorie           = kategorie,
            bezeichnung         = self.feld_bezeichnung.text().strip(),
            messbereich         = self.feld_messbereich.text().strip(),
            hersteller          = self.feld_hersteller.text().strip(),
            seriennummer        = self.feld_seriennummer.text().strip(),
            standort            = self.feld_standort.text().strip(),
            intervall_monate    = self.feld_intervall.value(),
            letzte_kalibrierung = self.feld_datum.text().strip()
        )

        if erfolg:
            zeige_meldung(self, "Erfolg", meldung, "info")
            self.accept()
        else:
            zeige_meldung(self, "Fehler", meldung, "fehler")


# ─────────────────────────────────────────
#  DRAG & DROP BEREICH
# ─────────────────────────────────────────
class DropBereich(QLabel):
    def __init__(self, callback_pdf, callback_liste, parent=None):
        super().__init__(parent)
        self.callback_pdf   = callback_pdf
        self.callback_liste = callback_liste
        self.setText(
            "📂  PDF Kalibrierscheine, Excel, Word oder CSV hier reinziehen\n"
            "(Drag & Drop — auch mehrere gleichzeitig)")
        self.setFixedHeight(90)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(QFont("Arial", 11))
        self.setAcceptDrops(True)
        self.stil_normal()

    def stil_normal(self):
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #4a9eff; border-radius: 10px;
                color: #4a9eff; background-color: #eaf4ff;
            }
        """)

    def stil_aktiv(self):
        self.setStyleSheet("""
            QLabel {
                border: 2px solid #2ecc71; border-radius: 10px;
                color: #2ecc71; background-color: #e8f8f0;
            }
        """)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            erlaubt = [".pdf", ".xlsx", ".xls", ".csv", ".docx", ".doc"]
            if any(
                os.path.splitext(u.toLocalFile())[1].lower() in erlaubt
                for u in event.mimeData().urls()
            ):
                event.acceptProposedAction()
                self.stil_aktiv()
                self.setText("📄  Loslassen zum Einlesen...")

    def dragLeaveEvent(self, event):
        self.stil_normal()
        self.setText(
            "📂  PDF Kalibrierscheine, Excel, Word oder CSV hier reinziehen\n"
            "(Drag & Drop — auch mehrere gleichzeitig)")

    def dropEvent(self, event):
        self.stil_normal()
        self.setText(
            "📂  PDF Kalibrierscheine, Excel, Word oder CSV hier reinziehen\n"
            "(Drag & Drop — auch mehrere gleichzeitig)")
        pdfs   = []
        listen = []
        for url in event.mimeData().urls():
            pfad = url.toLocalFile()
            ext  = os.path.splitext(pfad)[1].lower()
            if ext == ".pdf":
                pdfs.append(pfad)
            elif ext in [".xlsx", ".xls", ".csv", ".docx", ".doc"]:
                listen.append(pfad)
        if pdfs:
            self.callback_pdf(pdfs)
        for pfad in listen:
            self.callback_liste(pfad)


# ─────────────────────────────────────────
#  EINSTELLUNGEN-SEITE
# ─────────────────────────────────────────
class EinstellungenSeite(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("background-color: #f5f6fa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        titel = QLabel("⚙️  Einstellungen")
        titel.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #ddd; border-radius: 8px;
                background-color: white;
            }
            QTabBar::tab {
                background-color: #f0f4f8; color: #555;
                padding: 10px 20px; border-radius: 5px 5px 0 0;
                font-size: 13px; margin-right: 3px;
            }
            QTabBar::tab:selected {
                background-color: white; color: #1e2a3a;
                font-weight: bold;
            }
        """)

        tabs.addTab(self.erstelle_allgemein_tab(),  "🏢  Allgemein")
        tabs.addTab(self.erstelle_kategorien_tab(), "📋  Messmittelkategorien")
        tabs.addTab(self.erstelle_vorlage_tab(),    "📄  Prüfbericht-Vorlage")
        layout.addWidget(tabs)

    def erstelle_allgemein_tab(self):
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        felder_style = """
            QLineEdit {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px;
            }
            QLineEdit:focus { border: 1px solid #4a9eff; }
        """
        gruppe_style = """
            QGroupBox {
                font-size: 13px; font-weight: bold; color: #1e2a3a;
                border: 1px solid #ddd; border-radius: 8px;
                margin-top: 10px; padding-top: 15px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 15px; padding: 0 5px;
            }
        """

        gruppe_standort = QGroupBox("Standard-Standort")
        gruppe_standort.setStyleSheet(gruppe_style)
        gruppe_layout = QVBoxLayout(gruppe_standort)
        gruppe_layout.setContentsMargins(20, 20, 20, 20)
        standort_hinweis = QLabel(
            "Wird automatisch bei jedem neuen Messmittel eingetragen.")
        standort_hinweis.setStyleSheet("color: #888; font-size: 12px;")
        gruppe_layout.addWidget(standort_hinweis)
        self.feld_standort = QLineEdit()
        self.feld_standort.setPlaceholderText(
            "z.B. Halle 1, Messraum, Werkstatt...")
        self.feld_standort.setText(datenbank.einstellung_laden("standort"))
        self.feld_standort.setStyleSheet(felder_style)
        gruppe_layout.addWidget(self.feld_standort)
        layout.addWidget(gruppe_standort)

        gruppe_firma = QGroupBox("Firmenname")
        gruppe_firma.setStyleSheet(gruppe_style)
        gruppe_firma_layout = QVBoxLayout(gruppe_firma)
        gruppe_firma_layout.setContentsMargins(20, 20, 20, 20)
        firma_hinweis = QLabel("Wird in Berichten und Exporten verwendet.")
        firma_hinweis.setStyleSheet("color: #888; font-size: 12px;")
        gruppe_firma_layout.addWidget(firma_hinweis)
        self.feld_firma = QLineEdit()
        self.feld_firma.setPlaceholderText("z.B. Mustermann GmbH")
        self.feld_firma.setText(datenbank.einstellung_laden("firmenname"))
        self.feld_firma.setStyleSheet(felder_style)
        gruppe_firma_layout.addWidget(self.feld_firma)
        layout.addWidget(gruppe_firma)

        gruppe_faellig = QGroupBox("Kalibrierungswarnung")
        gruppe_faellig.setStyleSheet(gruppe_style)
        gruppe_faellig_layout = QVBoxLayout(gruppe_faellig)
        gruppe_faellig_layout.setContentsMargins(20, 20, 20, 20)
        faellig_hinweis = QLabel(
            "Messmittel gelten als 'Bald fällig', wenn die nächste Kalibrierung "
            "innerhalb des angegebenen Zeitraums liegt.")
        faellig_hinweis.setStyleSheet("color: #888; font-size: 12px;")
        faellig_hinweis.setWordWrap(True)
        gruppe_faellig_layout.addWidget(faellig_hinweis)
        self.spin_bald_faellig = QSpinBox()
        self.spin_bald_faellig.setMinimum(1)
        self.spin_bald_faellig.setMaximum(365)
        self.spin_bald_faellig.setSuffix(" Tage vor Ablauf")
        self.spin_bald_faellig.setStyleSheet("""
            QSpinBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px;
            }
            QSpinBox:focus { border: 1px solid #4a9eff; }
        """)
        try:
            gespeichert_tage = int(
                datenbank.einstellung_laden("bald_faellig_tage") or 30)
        except (ValueError, TypeError):
            gespeichert_tage = 30
        self.spin_bald_faellig.setValue(gespeichert_tage)
        gruppe_faellig_layout.addWidget(self.spin_bald_faellig)

        self.check_warnungen = QCheckBox("Warnmeldung beim Programmstart anzeigen")
        self.check_warnungen.setStyleSheet("""
            QCheckBox {
                color: #1e2a3a; font-size: 13px; padding-top: 8px;
            }
            QCheckBox::indicator {
                width: 18px; height: 18px;
            }
        """)
        warnungen_aktiv = datenbank.einstellung_laden("warnungen_aktiv")
        self.check_warnungen.setChecked(warnungen_aktiv != "0")
        gruppe_faellig_layout.addWidget(self.check_warnungen)
        layout.addWidget(gruppe_faellig)

        btn_speichern = QPushButton("💾  Einstellungen speichern")
        btn_speichern.setFixedHeight(42)
        btn_speichern.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_speichern.clicked.connect(self.allgemein_speichern)
        layout.addWidget(btn_speichern)
        layout.addStretch()
        return widget

    def erstelle_kategorien_tab(self):
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        hinweis = QLabel(
            "Hier kannst du den Kalibrierintervall für jede Messmittelkategorie "
            "einstellen.\nDer Intervall wird automatisch beim Einlesen von PDFs verwendet."
        )
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        hinweis.setWordWrap(True)
        layout.addWidget(hinweis)

        self.kategorien_tabelle = QTableWidget()
        self.kategorien_tabelle.setColumnCount(3)
        self.kategorien_tabelle.setHorizontalHeaderLabels([
            "Kategorie", "Schlüsselwörter", "Intervall"
        ])
        self.kategorien_tabelle.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents)
        self.kategorien_tabelle.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)
        self.kategorien_tabelle.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Fixed)
        self.kategorien_tabelle.setColumnWidth(2, 220)
        self.kategorien_tabelle.verticalHeader().setDefaultSectionSize(40)
        self.kategorien_tabelle.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd; border-radius: 8px;
                background-color: white; gridline-color: #eee;
                font-size: 13px;
            }
            QHeaderView::section {
                background-color: #1e2a3a; color: white;
                padding: 8px; font-weight: bold; border: none;
            }
            QTableWidget::item { color: #1e2a3a; padding: 5px; }
            QTableWidget::item:selected {
                background-color: #d0e8ff; color: #1e2a3a;
            }
        """)
        self.kategorien_laden()
        layout.addWidget(self.kategorien_tabelle)

        btn_zeile = QHBoxLayout()
        btn_zeile.setSpacing(10)

        btn_neu = QPushButton("➕  Neue Kategorie")
        btn_neu.setFixedHeight(38)
        btn_neu.setStyleSheet("""
            QPushButton {
                background-color: #2ecc71; color: white;
                border-radius: 6px; padding: 0 20px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #27ae60; }
        """)
        btn_neu.clicked.connect(self.neue_kategorie_dialog)
        btn_zeile.addWidget(btn_neu)

        btn_speichern = QPushButton("💾  Intervalle speichern")
        btn_speichern.setFixedHeight(38)
        btn_speichern.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; padding: 0 20px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_speichern.clicked.connect(self.kategorien_speichern)
        btn_zeile.addWidget(btn_speichern)
        btn_zeile.addStretch()
        layout.addLayout(btn_zeile)
        return widget

    def kategorien_laden(self):
        kategorien = datenbank.alle_kategorien_laden()
        self.kategorien_tabelle.setRowCount(len(kategorien))
        for zeile, (id_, name, schluessel, intervall) in enumerate(kategorien):
            item_name = QTableWidgetItem(name)
            item_name.setFlags(item_name.flags() & ~Qt.ItemFlag.ItemIsEditable)
            item_name.setForeground(QColor("#1e2a3a"))
            self.kategorien_tabelle.setItem(zeile, 0, item_name)

            item_schluessel = QTableWidgetItem(schluessel)
            item_schluessel.setForeground(QColor("#555"))
            self.kategorien_tabelle.setItem(zeile, 1, item_schluessel)

            spin = QSpinBox()
            spin.setMinimum(1)
            spin.setMaximum(120)
            spin.setValue(intervall)
            spin.setSuffix(" Monate")
            spin.setStyleSheet("""
                QSpinBox {
                    color: #1e2a3a; padding: 4px;
                    border: 1px solid #ddd; border-radius: 4px;
                    background-color: white; min-width: 180px;
                }
            """)
            self.kategorien_tabelle.setCellWidget(zeile, 2, spin)

    def neue_kategorie_dialog(self):
        dialog = UnbekannteKategorieDialog("", self)
        dialog.setWindowTitle("Neue Kategorie anlegen")
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.kategorien_laden()
            zeige_meldung(self, "Erfolg", "Neue Kategorie gespeichert.", "info")

    def kategorien_speichern(self):
        for zeile in range(self.kategorien_tabelle.rowCount()):
            name       = self.kategorien_tabelle.item(zeile, 0).text()
            schluessel = self.kategorien_tabelle.item(zeile, 1).text()
            spin       = self.kategorien_tabelle.cellWidget(zeile, 2)
            intervall  = spin.value()
            datenbank.kategorie_speichern(name, schluessel, intervall)
        zeige_meldung(self, "Erfolg",
            "Kategorien erfolgreich gespeichert.", "info")

    def allgemein_speichern(self):
        datenbank.einstellung_speichern(
            "standort", self.feld_standort.text().strip())
        datenbank.einstellung_speichern(
            "firmenname", self.feld_firma.text().strip())
        datenbank.einstellung_speichern(
            "bald_faellig_tage", str(self.spin_bald_faellig.value()))
        datenbank.einstellung_speichern(
            "warnungen_aktiv", "1" if self.check_warnungen.isChecked() else "0")
        zeige_meldung(self, "Erfolg", "Einstellungen gespeichert.", "info")

    def erstelle_vorlage_tab(self):
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        gruppe_style = """
            QGroupBox {
                font-size: 13px; font-weight: bold; color: #1e2a3a;
                border: 1px solid #ddd; border-radius: 8px;
                margin-top: 10px; padding-top: 15px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 15px; padding: 0 5px;
            }
        """
        felder_style = """
            QLineEdit {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: #f8fafc;
                color: #1e2a3a; font-size: 12px;
            }
        """

        gruppe = QGroupBox("Prüfbericht Word-Vorlage (.docx)")
        gruppe.setStyleSheet(gruppe_style)
        gl = QVBoxLayout(gruppe)
        gl.setContentsMargins(20, 20, 20, 20)
        gl.setSpacing(10)

        hinweis = QLabel(
            "Hinterlege hier eine Word-Vorlage (.docx) für Prüfberichte.\n"
            "Wenn eine Zeichnung geöffnet wird, werden die Maße in diese Vorlage eingetragen.\n"
            "Platzhalter in der Vorlage: {{BAUTEIL}}, {{DATUM}}, {{PRUEFER}}, {{MAß_1}}, {{TOL_1}} etc."
        )
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        hinweis.setWordWrap(True)
        gl.addWidget(hinweis)

        pfad_zeile = QHBoxLayout()
        pfad_zeile.setSpacing(8)

        self.feld_vorlage_pfad = QLineEdit()
        self.feld_vorlage_pfad.setReadOnly(True)
        self.feld_vorlage_pfad.setPlaceholderText("Keine Vorlage hinterlegt...")
        self.feld_vorlage_pfad.setStyleSheet(felder_style)
        gespeicherter_pfad = datenbank.einstellung_laden("pruefbericht_vorlage")
        if gespeicherter_pfad:
            self.feld_vorlage_pfad.setText(gespeicherter_pfad)
        pfad_zeile.addWidget(self.feld_vorlage_pfad, 1)

        btn_auswaehlen = QPushButton("📂  Vorlage auswählen")
        btn_auswaehlen.setFixedHeight(38)
        btn_auswaehlen.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 5px; padding: 0 15px; font-size: 12px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_auswaehlen.clicked.connect(self._vorlage_auswaehlen)
        pfad_zeile.addWidget(btn_auswaehlen)

        btn_loeschen = QPushButton("🗑️")
        btn_loeschen.setFixedSize(38, 38)
        btn_loeschen.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c; color: white;
                border-radius: 5px; font-size: 14px;
            }
            QPushButton:hover { background-color: #c0392b; }
        """)
        btn_loeschen.clicked.connect(self._vorlage_loeschen)
        pfad_zeile.addWidget(btn_loeschen)

        gl.addLayout(pfad_zeile)

        # Status-Anzeige
        self.vorlage_status = QLabel("")
        self.vorlage_status.setStyleSheet("font-size: 12px;")
        self._vorlage_status_aktualisieren()
        gl.addWidget(self.vorlage_status)

        layout.addWidget(gruppe)

        # Platzhalter-Hilfe
        hilfe = QGroupBox("Verfügbare Platzhalter in der Word-Vorlage")
        hilfe.setStyleSheet(gruppe_style)
        hl = QVBoxLayout(hilfe)
        hl.setContentsMargins(20, 15, 20, 15)

        platzhalter_text = QLabel(
            "{{BAUTEIL}}     — Bauteilbezeichnung\n"
            "{{DATUM}}       — Aktuelles Datum\n"
            "{{PRUEFER}}     — Prüfer (leer, zum Ausfüllen)\n"
            "{{AUFTRAG}}     — Auftragsnummer\n"
            "{{FIRMA}}       — Firmenname aus Einstellungen\n"
            "{{MAß_1}} ... {{MAß_20}}   — Nennmaß der erkannten Maße\n"
            "{{TOL_1}} ... {{TOL_20}}   — Toleranz der erkannten Maße\n"
            "{{MERKMAL_1}} ... {{MERKMAL_20}}  — Merkmalbezeichnung"
        )
        platzhalter_text.setStyleSheet(
            "font-family: Courier New; font-size: 11px; color: #1e2a3a;")
        hl.addWidget(platzhalter_text)
        layout.addWidget(hilfe)
        layout.addStretch()
        return widget

    def _vorlage_auswaehlen(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, "Word-Vorlage auswählen",
            os.path.expanduser("~"),
            "Word Dateien (*.docx)"
        )
        if pfad:
            datenbank.einstellung_speichern("pruefbericht_vorlage", pfad)
            self.feld_vorlage_pfad.setText(pfad)
            self._vorlage_status_aktualisieren()
            zeige_meldung(self, "Gespeichert",
                f"Vorlage gespeichert:\n{pfad}", "info")

    def _vorlage_loeschen(self):
        datenbank.einstellung_speichern("pruefbericht_vorlage", "")
        self.feld_vorlage_pfad.setText("")
        self._vorlage_status_aktualisieren()

    def _vorlage_status_aktualisieren(self):
        pfad = datenbank.einstellung_laden("pruefbericht_vorlage")
        if pfad and os.path.exists(pfad):
            self.vorlage_status.setText(f"✅  Vorlage gefunden: {os.path.basename(pfad)}")
            self.vorlage_status.setStyleSheet("color: #2ecc71; font-size: 12px; font-weight: bold;")
        elif pfad:
            self.vorlage_status.setText(f"⚠️  Vorlage nicht gefunden: {pfad}")
            self.vorlage_status.setStyleSheet("color: #e74c3c; font-size: 12px;")
        else:
            self.vorlage_status.setText("ℹ️  Keine Vorlage hinterlegt — HTML-Bericht wird verwendet")
            self.vorlage_status.setStyleSheet("color: #888; font-size: 12px;")


# ─────────────────────────────────────────
#  DIALOG: KALIBRIERUNG EINTRAGEN
# ─────────────────────────────────────────
class KalibrierungEintragenDialog(QDialog):
    def __init__(self, messmittel_nr, aktiver_benutzer=None, parent=None):
        super().__init__(parent)
        self._aktiver_benutzer = aktiver_benutzer
        self._messmittel_nr = messmittel_nr
        self.setWindowTitle(f"Kalibrierung eintragen — {messmittel_nr}")
        self.setFixedSize(480, 380)
        self.setStyleSheet("background-color: #f5f6fa;")
        self._aufbauen()

    def _aufbauen(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        titel = QLabel(f"Kalibrierung eintragen")
        titel.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        sub = QLabel(f"Messmittel-Nr.: {self._messmittel_nr}")
        sub.setStyleSheet("color: #888; font-size: 12px;")
        layout.addWidget(sub)

        felder_style = """
            QLineEdit, QComboBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px;
            }
            QLineEdit:focus, QComboBox:focus { border: 1px solid #4a9eff; }
        """

        formular = QFormLayout()
        formular.setSpacing(12)
        formular.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        formular.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        def label(text):
            l = QLabel(text)
            l.setStyleSheet("color: #1e2a3a; font-size: 13px;")
            return l

        # Datum
        datum_zeile = QHBoxLayout()
        datum_zeile.setSpacing(8)
        self.feld_datum = QLineEdit()
        self.feld_datum.setReadOnly(True)
        self.feld_datum.setPlaceholderText("Datum auswählen...")
        self.feld_datum.setStyleSheet(felder_style)
        from datetime import date as _date
        self.feld_datum.setText(_date.today().strftime("%Y-%m-%d"))
        btn_kal = QPushButton("📅")
        btn_kal.setFixedSize(40, 38)
        btn_kal.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 5px; font-size: 16px;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_kal.clicked.connect(self._datum_waehlen)
        datum_zeile.addWidget(self.feld_datum)
        datum_zeile.addWidget(btn_kal)

        # Ergebnis
        self.combo_ergebnis = QComboBox()
        self.combo_ergebnis.addItems(["Bestanden", "Nicht bestanden", "Defekt"])
        self.combo_ergebnis.setStyleSheet(felder_style)

        # Zertifikat-Nr.
        self.feld_zert = QLineEdit()
        self.feld_zert.setPlaceholderText("z.B. DKD-K-12345")
        self.feld_zert.setStyleSheet(felder_style)

        # Notizen
        self.feld_notizen = QLineEdit()
        self.feld_notizen.setPlaceholderText("Optionale Anmerkungen...")
        self.feld_notizen.setStyleSheet(felder_style)

        formular.addRow(label("Datum *:"),          datum_zeile)
        formular.addRow(label("Ergebnis *:"),       self.combo_ergebnis)
        formular.addRow(label("Zertifikat-Nr.:"),   self.feld_zert)
        formular.addRow(label("Notizen:"),           self.feld_notizen)
        layout.addLayout(formular)
        layout.addStretch()

        btn_zeile = QHBoxLayout()
        btn_ok = QPushButton("💾  Eintragen")
        btn_ok.setFixedHeight(42)
        btn_ok.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_ok.clicked.connect(self._speichern)
        btn_zeile.addWidget(btn_ok)

        btn_ab = QPushButton("Abbrechen")
        btn_ab.setFixedHeight(42)
        btn_ab.setStyleSheet("""
            QPushButton {
                background-color: #ddd; color: #333;
                border-radius: 6px; font-size: 13px;
            }
            QPushButton:hover { background-color: #bbb; }
        """)
        btn_ab.clicked.connect(self.reject)
        btn_zeile.addWidget(btn_ab)
        layout.addLayout(btn_zeile)

    def _datum_waehlen(self):
        dialog = KalenderDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.feld_datum.setText(dialog.gewaehltes_datum())

    def _speichern(self):
        if not self.feld_datum.text():
            zeige_meldung(self, "Fehler", "Bitte Datum auswählen.", "fehler")
            return
        self.accept()

    def get_daten(self):
        return {
            "datum":            self.feld_datum.text(),
            "ergebnis":         self.combo_ergebnis.currentText(),
            "zertifikat_nr":    self.feld_zert.text().strip(),
            "notizen":          self.feld_notizen.text().strip(),
            "benutzer_kuerzel": (self._aktiver_benutzer["kuerzel"]
                                 if self._aktiver_benutzer else ""),
        }


# ─────────────────────────────────────────
#  MESSMITTEL-SEITE
# ─────────────────────────────────────────
class MessmittelSeite(QWidget):
    def __init__(self, aktiver_benutzer=None):
        super().__init__()
        self._aktiver_benutzer = aktiver_benutzer
        self.setStyleSheet("background-color: #f5f6fa;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        titel_zeile = QHBoxLayout()
        titel = QLabel("📏 Messmittelverwaltung")
        titel.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        titel_zeile.addWidget(titel)
        titel_zeile.addStretch()

        btn_neu = QPushButton("+ Neues Messmittel")
        btn_neu.setFixedHeight(38)
        btn_neu.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; padding: 0 20px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
        """)
        btn_neu.clicked.connect(self.neues_messmittel_dialog)
        titel_zeile.addWidget(btn_neu)

        btn_pdf = QPushButton("📄 Als PDF exportieren")
        btn_pdf.setFixedHeight(38)
        btn_pdf.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c; color: white;
                border-radius: 6px; padding: 0 20px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #c0392b; }
        """)
        btn_pdf.clicked.connect(self.als_pdf_exportieren)
        titel_zeile.addWidget(btn_pdf)
        layout.addLayout(titel_zeile)

        kacheln_layout = QHBoxLayout()
        kacheln_layout.setSpacing(15)
        self.kachel_gesamt     = self.erstelle_kachel("Gesamt",      "0", "#4a9eff")
        self.kachel_ok         = self.erstelle_kachel("Gültig",      "0", "#2ecc71")
        self.kachel_bald       = self.erstelle_kachel("Bald fällig", "0", "#f39c12")
        self.kachel_abgelaufen = self.erstelle_kachel("Abgelaufen",  "0", "#e74c3c")
        for kachel in [self.kachel_gesamt, self.kachel_ok,
                       self.kachel_bald, self.kachel_abgelaufen]:
            kacheln_layout.addWidget(kachel)
        layout.addLayout(kacheln_layout)

        # ── Tab-Widget ──
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #ddd; border-radius: 8px;
                background-color: white;
            }
            QTabBar::tab {
                background-color: #f0f4f8; color: #555;
                padding: 8px 22px; border-radius: 5px 5px 0 0;
                font-size: 13px; margin-right: 3px;
            }
            QTabBar::tab:selected {
                background-color: white; color: #1e2a3a; font-weight: bold;
            }
        """)
        self.tab_widget.currentChanged.connect(self._tab_gewechselt)

        # ── Tab 1: Messmittel-Liste ──
        tab_liste = QWidget()
        tab_liste.setStyleSheet("background-color: white;")
        tab_liste_layout = QVBoxLayout(tab_liste)
        tab_liste_layout.setContentsMargins(0, 10, 0, 0)
        tab_liste_layout.setSpacing(10)

        self.tabelle = QTableWidget()
        self.tabelle.setColumnCount(7)
        self.tabelle.setHorizontalHeaderLabels([
            "Messmittel-Nr.", "Kategorie", "Bezeichnung",
            "Nächste Kalibrierung", "Intervall", "Standort", "Status"
        ])
        self.tabelle.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.tabelle.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabelle.setAlternatingRowColors(False)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.verticalHeader().setDefaultSectionSize(50)
        self.tabelle.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabelle.customContextMenuRequested.connect(self.kontext_menue)
        self.tabelle.setStyleSheet("""
            QTableWidget {
                border: none; background-color: white;
                gridline-color: #eee; font-size: 13px; color: #1e2a3a;
            }
            QHeaderView::section {
                background-color: #1e2a3a; color: white;
                padding: 10px; font-weight: bold; border: none;
            }
            QTableWidget::item { color: #1e2a3a; }
            QTableWidget::item:selected {
                background-color: #d0e8ff; color: #1e2a3a;
            }
        """)
        tab_liste_layout.addWidget(self.tabelle)

        self.drop_bereich = DropBereich(
            self.pdfs_verarbeiten,
            self.liste_importieren
        )
        tab_liste_layout.addWidget(self.drop_bereich)
        self.tab_widget.addTab(tab_liste, "📋  Messmittelliste")

        # ── Tab 2: Kalibrierhistorie ──
        tab_historie = QWidget()
        tab_historie.setStyleSheet("background-color: white;")
        tab_historie_layout = QVBoxLayout(tab_historie)
        tab_historie_layout.setContentsMargins(15, 15, 15, 15)
        tab_historie_layout.setSpacing(10)

        # Auswahl-Zeile
        auswahl_zeile = QHBoxLayout()
        auswahl_label = QLabel("Messmittel:")
        auswahl_label.setStyleSheet("color: #1e2a3a; font-size: 13px; font-weight: bold;")
        auswahl_zeile.addWidget(auswahl_label)

        self.combo_historie_nr = QComboBox()
        self.combo_historie_nr.setFixedHeight(36)
        self.combo_historie_nr.setStyleSheet("""
            QComboBox {
                padding: 6px; border: 1px solid #ccc; border-radius: 5px;
                background-color: white; color: #1e2a3a; font-size: 13px;
            }
            QComboBox:focus { border: 1px solid #4a9eff; }
        """)
        self.combo_historie_nr.currentIndexChanged.connect(self._historie_laden)
        auswahl_zeile.addWidget(self.combo_historie_nr, 1)

        btn_eintragen = QPushButton("➕  Kalibrierung eintragen")
        btn_eintragen.setFixedHeight(36)
        btn_eintragen.setStyleSheet("""
            QPushButton {
                background-color: #2ecc71; color: white;
                border-radius: 6px; padding: 0 18px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #27ae60; }
        """)
        btn_eintragen.clicked.connect(self._kalibrierung_manuell_eintragen)
        auswahl_zeile.addWidget(btn_eintragen)

        btn_loeschen_eintrag = QPushButton("🗑️  Eintrag löschen")
        btn_loeschen_eintrag.setFixedHeight(36)
        btn_loeschen_eintrag.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c; color: white;
                border-radius: 6px; padding: 0 18px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #c0392b; }
        """)
        btn_loeschen_eintrag.clicked.connect(self._historieneintrag_loeschen)
        auswahl_zeile.addWidget(btn_loeschen_eintrag)
        tab_historie_layout.addLayout(auswahl_zeile)

        # Info-Zeile
        self.label_historie_info = QLabel("")
        self.label_historie_info.setStyleSheet("color: #888; font-size: 12px;")
        tab_historie_layout.addWidget(self.label_historie_info)

        # Historien-Tabelle
        self.historie_tabelle = QTableWidget()
        self.historie_tabelle.setColumnCount(6)
        self.historie_tabelle.setHorizontalHeaderLabels([
            "Datum", "Ergebnis", "Zertifikat-Nr.", "Benutzer", "Notizen", "Quelle"
        ])
        self.historie_tabelle.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents)
        self.historie_tabelle.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self.historie_tabelle.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents)
        self.historie_tabelle.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents)
        self.historie_tabelle.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeMode.Stretch)
        self.historie_tabelle.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.ResizeToContents)
        self.historie_tabelle.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.historie_tabelle.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.historie_tabelle.verticalHeader().setVisible(False)
        self.historie_tabelle.setAlternatingRowColors(True)
        self.historie_tabelle.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd; border-radius: 8px;
                background-color: white; gridline-color: #eee;
                font-size: 13px; alternate-background-color: #f8fafc;
            }
            QHeaderView::section {
                background-color: #1e2a3a; color: white;
                padding: 10px; font-weight: bold; border: none;
            }
            QTableWidget::item { color: #1e2a3a; padding: 6px; }
            QTableWidget::item:selected {
                background-color: #d0e8ff; color: #1e2a3a;
            }
        """)
        tab_historie_layout.addWidget(self.historie_tabelle)

        iso_hinweis = QLabel(
            "🔒  ISO 9001 konform — lückenlose Kalibrierhistorie. "
            "Einträge können nicht bearbeitet, nur gelöscht werden (mit Protokoll).")
        iso_hinweis.setStyleSheet(
            "color: #888; font-size: 11px; padding: 4px;")
        iso_hinweis.setWordWrap(True)
        tab_historie_layout.addWidget(iso_hinweis)

        self.tab_widget.addTab(tab_historie, "📜  Kalibrierhistorie")
        layout.addWidget(self.tab_widget)
        self.tabelle_aktualisieren()

    def _tab_gewechselt(self, index):
        if index == 1:
            self._combo_historie_befuellen()

    def _combo_historie_befuellen(self):
        aktuelle_nr = self.combo_historie_nr.currentData()
        self.combo_historie_nr.blockSignals(True)
        self.combo_historie_nr.clear()
        alle = datenbank.alle_messmittel_laden()
        for m in alle:
            nr, kat, bez = m[0], m[1], m[2]
            self.combo_historie_nr.addItem(f"{nr}  —  {bez}", nr)
        # Vorherige Auswahl wiederherstellen
        if aktuelle_nr:
            for i in range(self.combo_historie_nr.count()):
                if self.combo_historie_nr.itemData(i) == aktuelle_nr:
                    self.combo_historie_nr.setCurrentIndex(i)
                    break
        self.combo_historie_nr.blockSignals(False)
        self._historie_laden()

    def _historie_laden(self):
        nr = self.combo_historie_nr.currentData()
        if not nr:
            self.historie_tabelle.setRowCount(0)
            self.label_historie_info.setText("")
            return

        eintraege = datenbank.kalibrierhistorie_laden(nr)
        self._historie_ids = [e[0] for e in eintraege]
        self.historie_tabelle.setRowCount(len(eintraege))

        ergebnis_farben = {
            "Bestanden":        ("#2ecc71", "white"),
            "Nicht bestanden":  ("#e74c3c", "white"),
            "Defekt":           ("#c0392b", "white"),
        }

        for i, (eid, datum, ergebnis, zert_nr, benutzer, notizen,
                quelle, erstellt_am) in enumerate(eintraege):
            hg, tf = ergebnis_farben.get(ergebnis, ("#aaa", "white"))
            werte = [datum or "—", ergebnis, zert_nr or "—",
                     benutzer or "—", notizen or "—", quelle or "—"]
            for spalte, wert in enumerate(werte):
                item = QTableWidgetItem(str(wert))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if spalte == 1:
                    item.setBackground(QColor(hg))
                    item.setForeground(QColor(tf))
                    item.setFont(QFont("Arial", 10, QFont.Weight.Bold))
                else:
                    item.setForeground(QColor("#1e2a3a"))
                self.historie_tabelle.setItem(i, spalte, item)

        anzahl = len(eintraege)
        self.label_historie_info.setText(
            f"{anzahl} Kalibriereinträge gefunden — neueste zuerst")

    def _kalibrierung_manuell_eintragen(self):
        nr = self.combo_historie_nr.currentData()
        if not nr:
            zeige_meldung(self, "Hinweis",
                "Bitte zuerst ein Messmittel auswählen.", "fehler")
            return
        dialog = KalibrierungEintragenDialog(
            nr, self._aktiver_benutzer, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            daten = dialog.get_daten()
            datenbank.kalibrierung_eintragen(
                messmittel_nr    = nr,
                datum            = daten["datum"],
                ergebnis         = daten["ergebnis"],
                zertifikat_nr    = daten["zertifikat_nr"],
                benutzer_kuerzel = daten["benutzer_kuerzel"],
                notizen          = daten["notizen"],
                quelle           = "manuell"
            )
            if self._aktiver_benutzer:
                datenbank.aktion_loggen(
                    self._aktiver_benutzer["kuerzel"],
                    "Kalibrierung manuell eingetragen",
                    f"{nr} — {daten['datum']} — {daten['ergebnis']}")
            self._historie_laden()

    def _historieneintrag_loeschen(self):
        zeile = self.historie_tabelle.currentRow()
        if zeile < 0:
            zeige_meldung(self, "Hinweis",
                "Bitte zuerst einen Eintrag auswählen.", "fehler")
            return
        eid = self._historie_ids[zeile]
        datum_item = self.historie_tabelle.item(zeile, 0)
        datum = datum_item.text() if datum_item else "?"

        msg = QMessageBox(self)
        msg.setWindowTitle("Eintrag löschen")
        msg.setText(
            f"Kalibrierungseintrag vom {datum} wirklich löschen?\n\n"
            "Hinweis: Dieser Vorgang wird im Aktionslog protokolliert.")

        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        msg.button(QMessageBox.StandardButton.Yes).setText("Ja, löschen")
        msg.button(QMessageBox.StandardButton.No).setText("Abbrechen")
        if msg.exec() == QMessageBox.StandardButton.Yes:
            nr = self.combo_historie_nr.currentData()
            datenbank.kalibrierhistorie_eintrag_loeschen(eid)
            if self._aktiver_benutzer:
                datenbank.aktion_loggen(
                    self._aktiver_benutzer["kuerzel"],
                    "Kalibrierhistorie-Eintrag gelöscht",
                    f"{nr} — {datum}")
            self._historie_laden()

    def erstelle_kachel(self, titel, wert, farbe):
        kachel = QFrame()
        kachel.setFixedHeight(90)
        kachel.setStyleSheet(f"""
            QFrame {{ background-color: {farbe}; border-radius: 10px; }}
        """)
        k_layout = QVBoxLayout(kachel)
        k_layout.setContentsMargins(15, 10, 15, 10)

        wert_label = QLabel(wert)
        wert_label.setFont(QFont("Arial", 28, QFont.Weight.Bold))
        wert_label.setStyleSheet("color: white;")
        wert_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        titel_label = QLabel(titel)
        titel_label.setFont(QFont("Arial", 11))
        titel_label.setStyleSheet("color: rgba(255,255,255,0.85);")
        titel_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        k_layout.addWidget(wert_label)
        k_layout.addWidget(titel_label)
        kachel.wert_label = wert_label
        return kachel

    def tabelle_aktualisieren(self):
        import sqlite3
        conn = sqlite3.connect(r"C:\QS-Suite\datenbank\qs_suite.db")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT messmittel_nr, kategorie, bezeichnung,
                   naechste_kalibrierung, intervall_monate, standort, status
            FROM messmittel
            ORDER BY
                CASE WHEN kategorie IS NULL OR kategorie = '' THEN 1 ELSE 0 END,
                kategorie ASC, bezeichnung ASC
        """)
        zeilen = cursor.fetchall()
        conn.close()

        gesamt, gueltig, bald, abgelaufen, defekt = datenbank.statistik_laden()

        # ── Farben pro Status (Zeilenhintergrund) ──
        status_zeilenfarbe = {
            "Abgelaufen":  "#fdecea",   # helles Rot
            "Defekt":      "#f0e0e0",   # dunkles Rosa für gesamte Zeile
            "Bald fällig": None,
            "Gültig":      None,
        }

        # Statusfarben für Status-Spalte
        status_farben = {
            "Gültig":      ("#2ecc71", "white"),
            "Abgelaufen":  ("#e74c3c", "white"),
            "Bald fällig": ("#f39c12", "white"),
            "Defekt":      ("#c0392b", "white"),
            "Unbekannt":   ("#aaa",    "white"),
        }

        # Feste Farben pro Kategorie (konsistent)
        farb_palette = [
            "#eaf4ff", "#e8f8f0", "#fff8e8", "#f8eaff",
            "#e8ffff", "#ffffe8", "#ffe8f4", "#eaeaff"
        ]
        kategorien_farben = {}
        farb_index = 0

        self.tabelle.setRowCount(len(zeilen))
        for i, (nr, kat, bez, datum, intervall, ort, db_status) in enumerate(zeilen):
            status = datenbank.status_berechnen(datum, db_status)
            kat_d  = kat or "—"

            # Kategorie-Farbe — IMMER gleiche Farbe pro Kategorie
            if kat_d not in kategorien_farben:
                kategorien_farben[kat_d] = farb_palette[
                    farb_index % len(farb_palette)]
                farb_index += 1

            # Bei Abgelaufen: rote Zeilenfarbe überschreibt Kategoriefarbe
            zeilen_bg = status_zeilenfarbe.get(status) or kategorien_farben[kat_d]

            for spalte, wert in enumerate(
                    [nr, kat_d, bez, datum or "—",
                     f"{intervall} Monate", ort or "—"]):
                item = QTableWidgetItem(wert)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setForeground(QColor("#1e2a3a"))
                item.setBackground(QColor(zeilen_bg))
                self.tabelle.setItem(i, spalte, item)

            # Status-Spalte
            st_text = status_mit_tagen(status, datum or "")
            hg, tf  = status_farben.get(status, ("#aaa", "white"))
            st_item = QTableWidgetItem(st_text)
            st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            st_item.setForeground(QColor(tf))
            st_item.setBackground(QColor(hg))
            st_item.setFont(QFont("Arial", 10, QFont.Weight.Bold))
            self.tabelle.setItem(i, 6, st_item)

        self.kachel_gesamt.wert_label.setText(str(gesamt))
        self.kachel_ok.wert_label.setText(str(gueltig))
        self.kachel_bald.wert_label.setText(str(bald))
        self.kachel_abgelaufen.wert_label.setText(str(abgelaufen))

    def kontext_menue(self, position):
        zeile = self.tabelle.rowAt(position.y())
        if zeile < 0:
            return
        nr_item = self.tabelle.item(zeile, 0)
        if not nr_item:
            return
        nr = nr_item.text()

        menue = QMenu(self)
        menue.setStyleSheet("""
            QMenu {
                background-color: white; border: 1px solid #ddd;
                border-radius: 6px; padding: 4px; font-size: 13px;
            }
            QMenu::item {
                padding: 8px 20px; color: #1e2a3a; border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #eaf4ff; color: #4a9eff;
            }
        """)
        aktion_bearbeiten = menue.addAction("✏️  Bearbeiten")
        menue.addSeparator()
        aktion_defekt = menue.addAction("🔴  Als Defekt markieren")
        aktion_gueltig = menue.addAction("✅  Status zurücksetzen")
        menue.addSeparator()
        aktion_loeschen = menue.addAction("🗑️  Löschen")
        aktion = menue.exec(self.tabelle.viewport().mapToGlobal(position))

        if aktion == aktion_bearbeiten:
            self.messmittel_bearbeiten(nr)
        elif aktion == aktion_defekt:
            self.messmittel_als_defekt(nr)
        elif aktion == aktion_gueltig:
            self.messmittel_status_zuruecksetzen(nr)
        elif aktion == aktion_loeschen:
            self.messmittel_loeschen(nr)

    def messmittel_als_defekt(self, nr):
        erfolg, meldung = datenbank.messmittel_status_setzen(nr, "Defekt")
        if erfolg:
            if self._aktiver_benutzer:
                datenbank.aktion_loggen(
                    self._aktiver_benutzer["kuerzel"],
                    "Messmittel als Defekt markiert", nr)
            self.tabelle_aktualisieren()
        else:
            zeige_meldung(self, "Fehler", meldung, "fehler")

    def messmittel_status_zuruecksetzen(self, nr):
        details = datenbank.messmittel_details_laden(nr)
        if not details:
            return
        # Status neu berechnen anhand Datum
        neuer_status = datenbank.status_berechnen(
            details.get("naechste_kalibrierung"), None)
        erfolg, meldung = datenbank.messmittel_status_setzen(nr, neuer_status)
        if erfolg:
            if self._aktiver_benutzer:
                datenbank.aktion_loggen(
                    self._aktiver_benutzer["kuerzel"],
                    "Messmittel-Status zurückgesetzt", f"{nr} → {neuer_status}")
            self.tabelle_aktualisieren()
        else:
            zeige_meldung(self, "Fehler", meldung, "fehler")

    def messmittel_bearbeiten(self, nr):
        details = datenbank.messmittel_details_laden(nr)
        if not details:
            zeige_meldung(self, "Fehler", "Eintrag nicht gefunden.", "fehler")
            return
        dialog = MessmittelBearbeitenDialog(self, details=details)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            if self._aktiver_benutzer:
                datenbank.aktion_loggen(
                    self._aktiver_benutzer["kuerzel"],
                    "Messmittel bearbeitet", nr)
            self.tabelle_aktualisieren()

    def messmittel_loeschen(self, nr):
        msg = QMessageBox(self)
        msg.setWindowTitle("Löschen bestätigen")
        msg.setText(
            f"Messmittel '{nr}' wirklich löschen?\n"
            "Dieser Vorgang kann nicht rückgängig gemacht werden.")
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        msg.button(QMessageBox.StandardButton.Yes).setText("Ja, löschen")
        msg.button(QMessageBox.StandardButton.No).setText("Abbrechen")
        msg.setStyleSheet("""
            QMessageBox { background-color: #f5f6fa; }
            QLabel { color: #1e2a3a; font-size: 13px; }
            QPushButton {
                padding: 6px 20px; border-radius: 5px;
                font-size: 13px; min-width: 80px;
                background-color: #ddd; color: #333;
            }
        """)
        if msg.exec() == QMessageBox.StandardButton.Yes:
            erfolg, meldung = datenbank.messmittel_loeschen(nr)
            if erfolg:
                if self._aktiver_benutzer:
                    datenbank.aktion_loggen(
                        self._aktiver_benutzer["kuerzel"],
                        "Messmittel gelöscht", nr)
                zeige_meldung(self, "Erfolg", meldung, "info")
                self.tabelle_aktualisieren()
            else:
                zeige_meldung(self, "Fehler", meldung, "fehler")

    def pdfs_verarbeiten(self, pfad_liste):
        from pdf_erkennung import pdf_verarbeiten

        gespeichert = 0
        fehler      = 0

        for pfad in pfad_liste:
            self.drop_bereich.setText(
                f"⏳  Verarbeite {os.path.basename(pfad)}...")

            daten, fehler_text = pdf_verarbeiten(pfad)

            if not daten:
                fehler += 1
                continue

            bezeichnung = daten.get("bezeichnung") or ""
            kategorie, intervall = datenbank.kategorie_erkennen(bezeichnung)

            if not kategorie:
                dialog = UnbekannteKategorieDialog(bezeichnung, self)
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    kategorie, intervall = dialog.get_ergebnis()
                else:
                    fehler += 1
                    continue

            standort   = datenbank.einstellung_laden("standort")
            letzte_kal = daten.get("letzte_kalibrierung") or ""

            if not letzte_kal:
                fehler += 1
                continue

            nr_neu = daten.get("messmittel_nr") or "UNBEKANNT"
            erfolg, _ = datenbank.messmittel_hinzufuegen(
                nr                  = nr_neu,
                kategorie           = kategorie,
                bezeichnung         = bezeichnung,
                messbereich         = daten.get("messbereich") or "",
                hersteller          = daten.get("hersteller") or "",
                seriennummer        = daten.get("seriennummer") or "",
                standort            = standort,
                intervall_monate    = intervall or 12,
                letzte_kalibrierung = letzte_kal
            )
            if erfolg and daten.get("defekt"):
                datenbank.messmittel_status_setzen(nr_neu, "Defekt")

            if erfolg:
                gespeichert += 1
            else:
                fehler += 1

        self.drop_bereich.stil_normal()
        self.drop_bereich.setText(
            "📂  PDF Kalibrierscheine, Excel, Word oder CSV hier reinziehen\n"
            "(Drag & Drop — auch mehrere gleichzeitig)")

        if gespeichert > 0 or fehler > 0:
            zeige_meldung(
                self, "Fertig",
                f"✅  {gespeichert} Messmittel gespeichert."
                + (f"\n⚠️  {fehler} konnten nicht verarbeitet werden."
                   if fehler else ""),
                "info"
            )
        self.tabelle_aktualisieren()

    def liste_importieren(self, pfad):
        from import_export import datei_importieren

        self.drop_bereich.setText(
            f"⏳  Lese {os.path.basename(pfad)}...")

        daten, fehler = datei_importieren(pfad)

        self.drop_bereich.stil_normal()
        self.drop_bereich.setText(
            "📂  PDF Kalibrierscheine, Excel, Word oder CSV hier reinziehen\n"
            "(Drag & Drop — auch mehrere gleichzeitig)")

        if fehler or not daten:
            zeige_meldung(self, "Fehler",
                f"Datei konnte nicht gelesen werden:\n{fehler}", "fehler")
            return

        dialog = ImportVorschauDialog(
            daten, os.path.basename(pfad), self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        import_daten = dialog.get_import_daten()
        standort     = datenbank.einstellung_laden("standort")
        gespeichert  = 0
        fehler_anz   = 0

        for eintrag in import_daten:
            bezeichnung = eintrag.get("bezeichnung") or ""
            kategorie   = eintrag.get("kategorie") or ""

            if not kategorie:
                kat, intervall = datenbank.kategorie_erkennen(bezeichnung)
                kategorie = kat or "Sonstige"
                if intervall:
                    eintrag["intervall_monate"] = intervall

            if not eintrag.get("standort"):
                eintrag["standort"] = standort

            erfolg, _ = datenbank.messmittel_hinzufuegen(
                nr                  = eintrag.get("messmittel_nr") or "UNBEKANNT",
                kategorie           = kategorie,
                bezeichnung         = bezeichnung,
                messbereich         = eintrag.get("messbereich") or "",
                hersteller          = eintrag.get("hersteller") or "",
                seriennummer        = eintrag.get("seriennummer") or "",
                standort            = eintrag.get("standort") or "",
                intervall_monate    = eintrag.get("intervall_monate") or 12,
                letzte_kalibrierung = eintrag.get("letzte_kalibrierung") or ""
            )

            if erfolg:
                gespeichert += 1
            else:
                fehler_anz += 1

        if self._aktiver_benutzer:
            datenbank.aktion_loggen(
                self._aktiver_benutzer["kuerzel"],
                "Messmittel importiert",
                f"{gespeichert} importiert, {fehler_anz} Fehler — {os.path.basename(pfad)}")
        zeige_meldung(
            self, "Import abgeschlossen",
            f"✅  {gespeichert} Messmittel importiert."
            + (f"\n⚠️  {fehler_anz} konnten nicht importiert werden."
               if fehler_anz else ""),
            "info"
        )
        self.tabelle_aktualisieren()

    def als_pdf_exportieren(self):
        from import_export import messmittelliste_als_pdf_exportieren

        speicher_pfad, _ = QFileDialog.getSaveFileName(
            self, "PDF speichern",
            os.path.expanduser("~/Messmittelliste.pdf"),
            "PDF Dateien (*.pdf)"
        )

        if not speicher_pfad:
            return

        firmenname = datenbank.einstellung_laden("firmenname")
        erfolg, ergebnis = messmittelliste_als_pdf_exportieren(
            speicher_pfad, firmenname)

        if erfolg:
            if self._aktiver_benutzer:
                datenbank.aktion_loggen(
                    self._aktiver_benutzer["kuerzel"],
                    "PDF exportiert", speicher_pfad)
            zeige_meldung(self, "Erfolg",
                f"PDF erfolgreich gespeichert:\n{ergebnis}", "info")
            os.startfile(speicher_pfad)
        else:
            zeige_meldung(self, "Fehler", ergebnis, "fehler")

    def neues_messmittel_dialog(self):
        dialog = NeuesMessmittelDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            if self._aktiver_benutzer:
                datenbank.aktion_loggen(
                    self._aktiver_benutzer["kuerzel"],
                    "Messmittel hinzugefügt", "")
            self.tabelle_aktualisieren()


# ─────────────────────────────────────────
#  HAUPTFENSTER
# ─────────────────────────────────────────
class HauptFenster(QMainWindow):
    def __init__(self, aktiver_benutzer=None):
        super().__init__()
        self._aktiver_benutzer = aktiver_benutzer
        self.setWindowTitle("QS-Suite")
        self.setMinimumSize(1200, 800)

        zentral = QWidget()
        self.setCentralWidget(zentral)
        haupt_layout = QHBoxLayout(zentral)
        haupt_layout.setSpacing(0)
        haupt_layout.setContentsMargins(0, 0, 0, 0)

        seitenleiste = QWidget()
        seitenleiste.setFixedWidth(220)
        seitenleiste.setStyleSheet("background-color: #1e2a3a;")
        seiten_layout = QVBoxLayout(seitenleiste)
        seiten_layout.setContentsMargins(0, 0, 0, 0)
        seiten_layout.setSpacing(0)

        titel = QLabel("QS-Suite")
        titel.setFixedHeight(70)
        titel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titel.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        titel.setStyleSheet("color: white; background-color: #162030;")
        seiten_layout.addWidget(titel)

        self.nav_buttons = []
        module = [
            ("📏  Messmittel",        0),
            ("🖊️  Zeichnungsstempel", 1),
            ("📋  Prüfberichte",      2),
            ("🔩  Gewindemessung",    3),
            ("⚙️  Einstellungen",     4),
        ]
        for name, index in module:
            btn = QPushButton(name)
            btn.setFixedHeight(55)
            btn.setStyleSheet("""
                QPushButton {
                    color: #a0b0c0; background-color: transparent;
                    border: none; text-align: left;
                    padding-left: 25px; font-size: 13px;
                }
                QPushButton:hover {
                    background-color: #2a3f55; color: white;
                }
                QPushButton:checked {
                    background-color: #2a3f55; color: white;
                    border-left: 3px solid #4a9eff;
                }
            """)
            btn.setCheckable(True)
            if index == 4:
                btn.clicked.connect(self.einstellungen_oeffnen)
            else:
                btn.clicked.connect(lambda checked, i=index: self.zeige_modul(i))
            seiten_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        seiten_layout.addStretch()
        haupt_layout.addWidget(seitenleiste)

        self.seiten_stapel = QStackedWidget()
        self.seiten_stapel.addWidget(
            MessmittelSeite(aktiver_benutzer=self._aktiver_benutzer))  # 0

        # 1 — Zeichnungsstempel
        from zeichnungsstempel import ZeichnungsstempelSeite
        self.seiten_stapel.addWidget(ZeichnungsstempelSeite())

        # 2 — Prüfberichte
        from pruefberichte import PruefberichteSeite
        self.seiten_stapel.addWidget(PruefberichteSeite())

        # 3 — Gewindemessung
        from gewindemessung import GewindemessungSeite
        self.seiten_stapel.addWidget(GewindemessungSeite())

        # 4 — Einstellungen (wird als Dialog geöffnet, Platzhalter nötig)
        seite_es = QLabel("")
        self.seiten_stapel.addWidget(seite_es)

        haupt_layout.addWidget(self.seiten_stapel)
        self.zeige_modul(0)

        QTimer.singleShot(500, self.benachrichtigung_pruefen)

    def aktiver_benutzer(self):
        return self._aktiver_benutzer

    def einstellungen_oeffnen(self):
        from einstellungen_dialog import EinstellungenDialog
        dialog = EinstellungenDialog(
            aktiver_benutzer=self._aktiver_benutzer, parent=self)
        dialog.exec()
        # Nav-Button-Auswahl zurücksetzen
        for btn in self.nav_buttons:
            btn.setChecked(False)
        self.nav_buttons[self.seiten_stapel.currentIndex()].setChecked(True)

    def zeige_modul(self, index):
        self.seiten_stapel.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)

    def benachrichtigung_pruefen(self):
        if datenbank.einstellung_laden("warnungen_aktiv") == "0":
            return
        abgelaufen, bald_faellig = datenbank.ablaufende_messmittel_laden()
        if abgelaufen or bald_faellig:
            dialog = BenachrichtigungDialog(abgelaufen, bald_faellig, self)
            dialog.exec()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # ── Login ──
    # Nur anzeigen wenn mindestens ein Benutzer angelegt ist
    benutzer = None
    alle_benutzer = datenbank.alle_benutzer_laden()
    if alle_benutzer:
        from login_dialog import LoginDialog
        login = LoginDialog()
        if login.exec() != login.DialogCode.Accepted:
            sys.exit(0)
        benutzer = login.benutzer

    fenster = HauptFenster(aktiver_benutzer=benutzer)
    fenster.show()
    sys.exit(app.exec())
