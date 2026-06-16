import sys
import os
sys.path.insert(0, r"C:\QS-Suite")

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QSpinBox, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QFrame, QGroupBox, QMessageBox, QCheckBox,
    QTabWidget, QWidget, QFormLayout
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor

import datenbank


ROLLEN = ["Admin", "Prüfer", "Gast"]

FELDER_STYLE = """
    QLineEdit, QSpinBox, QComboBox {
        padding: 8px; border: 1px solid #ccc;
        border-radius: 5px; background-color: white;
        color: #1e2a3a; font-size: 13px;
    }
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
        border: 1px solid #4a9eff;
    }
"""

GRUPPE_STYLE = """
    QGroupBox {
        font-size: 13px; font-weight: bold; color: #1e2a3a;
        border: 1px solid #ddd; border-radius: 8px;
        margin-top: 10px; padding-top: 15px;
    }
    QGroupBox::title {
        subcontrol-origin: margin; left: 15px; padding: 0 5px;
    }
"""

BTN_BLAU = """
    QPushButton {
        background-color: #4a9eff; color: white;
        border-radius: 6px; padding: 0 20px;
        font-size: 13px; font-weight: bold;
    }
    QPushButton:hover { background-color: #2a7edd; }
"""

BTN_ROT = """
    QPushButton {
        background-color: #e74c3c; color: white;
        border-radius: 6px; padding: 0 20px;
        font-size: 13px; font-weight: bold;
    }
    QPushButton:hover { background-color: #c0392b; }
"""

BTN_GRUEN = """
    QPushButton {
        background-color: #2ecc71; color: white;
        border-radius: 6px; padding: 0 20px;
        font-size: 13px; font-weight: bold;
    }
    QPushButton:hover { background-color: #27ae60; }
"""


def zeige_meldung(parent, titel, text, typ="info"):
    msg = QMessageBox(parent)
    msg.setWindowTitle(titel)
    msg.setText(text)
    msg.setIcon(
        QMessageBox.Icon.Information if typ == "info"
        else QMessageBox.Icon.Warning
    )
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
#  DIALOG: BENUTZER ANLEGEN / BEARBEITEN
# ─────────────────────────────────────────
class BenutzerDialog(QDialog):
    def __init__(self, parent=None, benutzer=None):
        """
        benutzer: dict mit id, name, kuerzel, rolle, pin — oder None für Neu.
        """
        super().__init__(parent)
        self.benutzer = benutzer
        self.setWindowTitle(
            "Benutzer bearbeiten" if benutzer else "Neuen Benutzer anlegen")
        self.setFixedSize(420, 380)
        self.setStyleSheet("background-color: #f5f6fa;")
        self._aufbauen()

    def _aufbauen(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        titel = QLabel(
            "Benutzer bearbeiten" if self.benutzer else "Neuen Benutzer anlegen")
        titel.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        formular = QFormLayout()
        formular.setSpacing(12)
        formular.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        formular.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        def label(text):
            l = QLabel(text)
            l.setStyleSheet("color: #1e2a3a; font-size: 13px;")
            return l

        self.feld_name = QLineEdit()
        self.feld_name.setPlaceholderText("z.B. Max Mustermann")
        self.feld_name.setStyleSheet(FELDER_STYLE)

        self.feld_kuerzel = QLineEdit()
        self.feld_kuerzel.setPlaceholderText("z.B. MM")
        self.feld_kuerzel.setMaxLength(5)
        self.feld_kuerzel.setStyleSheet(FELDER_STYLE)

        self.combo_rolle = QComboBox()
        self.combo_rolle.addItems(ROLLEN)
        self.combo_rolle.setStyleSheet(FELDER_STYLE)

        self.feld_pin = QLineEdit()
        self.feld_pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.feld_pin.setPlaceholderText(
            "Neuen PIN eingeben" if self.benutzer else "PIN festlegen")
        self.feld_pin.setMaxLength(8)
        self.feld_pin.setStyleSheet(FELDER_STYLE)

        self.feld_pin2 = QLineEdit()
        self.feld_pin2.setEchoMode(QLineEdit.EchoMode.Password)
        self.feld_pin2.setPlaceholderText("PIN wiederholen")
        self.feld_pin2.setMaxLength(8)
        self.feld_pin2.setStyleSheet(FELDER_STYLE)

        if self.benutzer:
            self.feld_name.setText(self.benutzer.get("name", ""))
            self.feld_kuerzel.setText(self.benutzer.get("kuerzel", ""))
            rolle = self.benutzer.get("rolle", "Prüfer")
            if rolle in ROLLEN:
                self.combo_rolle.setCurrentIndex(ROLLEN.index(rolle))

        formular.addRow(label("Name *:"),           self.feld_name)
        formular.addRow(label("Kürzel *:"),         self.feld_kuerzel)
        formular.addRow(label("Rolle *:"),          self.combo_rolle)
        formular.addRow(label("PIN *:"),            self.feld_pin)
        formular.addRow(label("PIN wiederholen *:"), self.feld_pin2)

        layout.addLayout(formular)

        hinweis = QLabel("* Pflichtfelder  |  PIN: 4–8 Zeichen")
        hinweis.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(hinweis)

        layout.addStretch()

        btn_zeile = QHBoxLayout()
        btn_speichern = QPushButton(
            "Aktualisieren" if self.benutzer else "Anlegen")
        btn_speichern.setFixedHeight(40)
        btn_speichern.setStyleSheet(BTN_BLAU)
        btn_speichern.clicked.connect(self._speichern)
        btn_zeile.addWidget(btn_speichern)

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
        btn_zeile.addWidget(btn_ab)
        layout.addLayout(btn_zeile)

    def _speichern(self):
        name    = self.feld_name.text().strip()
        kuerzel = self.feld_kuerzel.text().strip().upper()
        rolle   = self.combo_rolle.currentText()
        pin     = self.feld_pin.text().strip()
        pin2    = self.feld_pin2.text().strip()

        if not name:
            zeige_meldung(self, "Fehler", "Bitte Name eingeben.", "fehler")
            return
        if not kuerzel:
            zeige_meldung(self, "Fehler", "Bitte Kürzel eingeben.", "fehler")
            return

        # PIN nur prüfen wenn ein neuer eingegeben wurde
        # (bei Bearbeiten darf das Feld leer bleiben → PIN bleibt)
        if pin or not self.benutzer:
            if len(pin) < 4:
                zeige_meldung(
                    self, "Fehler", "PIN muss mindestens 4 Zeichen haben.", "fehler")
                return
            if pin != pin2:
                zeige_meldung(self, "Fehler", "PINs stimmen nicht überein.", "fehler")
                return

        # Benutzer-ID und finaler PIN
        benutzer_id = self.benutzer["id"] if self.benutzer else None
        if self.benutzer and not pin:
            # PIN nicht geändert → alten Wert aus DB holen
            alle = datenbank.alle_benutzer_laden()
            alter_pin = next(
                (b[4] for b in alle if b[0] == benutzer_id), "")
            pin = alter_pin

        try:
            datenbank.benutzer_speichern(name, kuerzel, rolle, pin, benutzer_id)
            self.accept()
        except Exception as e:
            zeige_meldung(
                self, "Fehler",
                f"Kürzel bereits vergeben oder anderer Fehler:\n{e}", "fehler")

    def get_kuerzel(self):
        return self.feld_kuerzel.text().strip().upper()


# ─────────────────────────────────────────
#  EINSTELLUNGEN-DIALOG (Haupt-Dialog)
# ─────────────────────────────────────────
class EinstellungenDialog(QDialog):
    """
    Vollständiger Einstellungs-Dialog mit Tabs:
    Allgemein | Messmittelkategorien | Prüfbericht-Vorlage | Benutzer | Aktionslog
    """

    def __init__(self, aktiver_benutzer, parent=None):
        super().__init__(parent)
        self.aktiver_benutzer = aktiver_benutzer
        self.setWindowTitle("⚙️  Einstellungen")
        self.setMinimumSize(900, 650)
        self.setStyleSheet("background-color: #f5f6fa;")
        self._aufbauen()

    def _aufbauen(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(15)

        titel = QLabel("⚙️  Einstellungen")
        titel.setFont(QFont("Arial", 18, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        layout.addWidget(titel)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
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
                background-color: white; color: #1e2a3a; font-weight: bold;
            }
        """)

        self.tabs.addTab(self._erstelle_allgemein_tab(),    "🏢  Allgemein")
        self.tabs.addTab(self._erstelle_kategorien_tab(),   "📋  Messmittelkategorien")
        self.tabs.addTab(self._erstelle_vorlage_tab(),      "📄  Prüfbericht-Vorlage")
        self.tabs.addTab(self._erstelle_benutzer_tab(),     "👤  Benutzer")
        self.tabs.addTab(self._erstelle_log_tab(),          "📜  Aktionslog")

        # Gast darf keine Einstellungen ändern
        if self.aktiver_benutzer is not None and \
                self.aktiver_benutzer.get("rolle") == "Gast":
            for i in range(4):
                self.tabs.setTabEnabled(i, False)

        layout.addWidget(self.tabs)

        btn_schliessen = QPushButton("Schließen")
        btn_schliessen.setFixedHeight(40)
        btn_schliessen.setStyleSheet("""
            QPushButton {
                background-color: #ddd; color: #333;
                border-radius: 6px; padding: 0 25px; font-size: 13px;
            }
            QPushButton:hover { background-color: #bbb; }
        """)
        btn_schliessen.clicked.connect(self.accept)
        zeile = QHBoxLayout()
        zeile.addStretch()
        zeile.addWidget(btn_schliessen)
        layout.addLayout(zeile)

    # ── Allgemein-Tab ──────────────────────────────────────────────────────
    def _erstelle_allgemein_tab(self):
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        gruppe_standort = QGroupBox("Standard-Standort")
        gruppe_standort.setStyleSheet(GRUPPE_STYLE)
        gl = QVBoxLayout(gruppe_standort)
        gl.setContentsMargins(20, 20, 20, 20)
        gl.addWidget(QLabel("Wird automatisch bei jedem neuen Messmittel eingetragen."))
        self.feld_standort = QLineEdit()
        self.feld_standort.setPlaceholderText("z.B. Halle 1, Messraum, Werkstatt...")
        self.feld_standort.setText(datenbank.einstellung_laden("standort"))
        self.feld_standort.setStyleSheet(FELDER_STYLE)
        gl.addWidget(self.feld_standort)
        layout.addWidget(gruppe_standort)

        gruppe_firma = QGroupBox("Firmenname")
        gruppe_firma.setStyleSheet(GRUPPE_STYLE)
        gfl = QVBoxLayout(gruppe_firma)
        gfl.setContentsMargins(20, 20, 20, 20)
        gfl.addWidget(QLabel("Wird in Berichten und Exporten verwendet."))
        self.feld_firma = QLineEdit()
        self.feld_firma.setPlaceholderText("z.B. Mustermann GmbH")
        self.feld_firma.setText(datenbank.einstellung_laden("firmenname"))
        self.feld_firma.setStyleSheet(FELDER_STYLE)
        gfl.addWidget(self.feld_firma)
        layout.addWidget(gruppe_firma)

        gruppe_faellig = QGroupBox("Kalibrierungswarnung")
        gruppe_faellig.setStyleSheet(GRUPPE_STYLE)
        gkl = QVBoxLayout(gruppe_faellig)
        gkl.setContentsMargins(20, 20, 20, 20)
        hinweis = QLabel(
            "Messmittel gelten als 'Bald fällig', wenn die nächste Kalibrierung "
            "innerhalb des angegebenen Zeitraums liegt.")
        hinweis.setWordWrap(True)
        hinweis.setStyleSheet("color: #888; font-size: 12px;")
        gkl.addWidget(hinweis)

        self.spin_bald_faellig = QSpinBox()
        self.spin_bald_faellig.setMinimum(1)
        self.spin_bald_faellig.setMaximum(365)
        self.spin_bald_faellig.setSuffix(" Tage vor Ablauf")
        self.spin_bald_faellig.setStyleSheet(FELDER_STYLE)
        try:
            tage = int(datenbank.einstellung_laden("bald_faellig_tage") or 30)
        except (ValueError, TypeError):
            tage = 30
        self.spin_bald_faellig.setValue(tage)
        gkl.addWidget(self.spin_bald_faellig)

        self.check_warnungen = QCheckBox(
            "Warnmeldung beim Programmstart anzeigen")
        self.check_warnungen.setStyleSheet(
            "color: #1e2a3a; font-size: 13px; padding-top: 8px;")
        aktiv = datenbank.einstellung_laden("warnungen_aktiv")
        self.check_warnungen.setChecked(aktiv != "0")
        gkl.addWidget(self.check_warnungen)
        layout.addWidget(gruppe_faellig)

        btn = QPushButton("💾  Einstellungen speichern")
        btn.setFixedHeight(42)
        btn.setStyleSheet(BTN_BLAU)
        btn.clicked.connect(self._allgemein_speichern)
        layout.addWidget(btn)
        layout.addStretch()
        return widget

    def _allgemein_speichern(self):
        datenbank.einstellung_speichern(
            "standort", self.feld_standort.text().strip())
        datenbank.einstellung_speichern(
            "firmenname", self.feld_firma.text().strip())
        datenbank.einstellung_speichern(
            "bald_faellig_tage", str(self.spin_bald_faellig.value()))
        datenbank.einstellung_speichern(
            "warnungen_aktiv",
            "1" if self.check_warnungen.isChecked() else "0")
        if self.aktiver_benutzer:
            datenbank.aktion_loggen(
                self.aktiver_benutzer["kuerzel"],
                "Einstellungen geändert",
                f"Standort, Firmenname, bald_faellig_tage="
                f"{self.spin_bald_faellig.value()}, "
                f"warnungen_aktiv="
                f"{'1' if self.check_warnungen.isChecked() else '0'}"
            )
        zeige_meldung(self, "Erfolg", "Einstellungen gespeichert.", "info")

    # ── Kategorien-Tab ─────────────────────────────────────────────────────
    def _erstelle_kategorien_tab(self):
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        hinweis = QLabel(
            "Hier kannst du den Kalibrierintervall für jede Messmittelkategorie "
            "einstellen.\nDer Intervall wird automatisch beim Einlesen von PDFs verwendet.")
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        hinweis.setWordWrap(True)
        layout.addWidget(hinweis)

        self.kategorien_tabelle = QTableWidget()
        self.kategorien_tabelle.setColumnCount(3)
        self.kategorien_tabelle.setHorizontalHeaderLabels(
            ["Kategorie", "Schlüsselwörter", "Intervall"])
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
        self._kategorien_laden()
        layout.addWidget(self.kategorien_tabelle)

        btn_zeile = QHBoxLayout()
        btn_neu = QPushButton("➕  Neue Kategorie")
        btn_neu.setFixedHeight(38)
        btn_neu.setStyleSheet(BTN_GRUEN)
        btn_neu.clicked.connect(self._neue_kategorie_dialog)
        btn_zeile.addWidget(btn_neu)

        btn_speichern = QPushButton("💾  Intervalle speichern")
        btn_speichern.setFixedHeight(38)
        btn_speichern.setStyleSheet(BTN_BLAU)
        btn_speichern.clicked.connect(self._kategorien_speichern)
        btn_zeile.addWidget(btn_speichern)
        btn_zeile.addStretch()
        layout.addLayout(btn_zeile)
        return widget

    def _kategorien_laden(self):
        from PyQt6.QtWidgets import QSpinBox as _QSpinBox
        kategorien = datenbank.alle_kategorien_laden()
        self.kategorien_tabelle.setRowCount(len(kategorien))
        for zeile, (id_, name, schluessel, intervall) in enumerate(kategorien):
            item_name = QTableWidgetItem(name)
            item_name.setFlags(
                item_name.flags() & ~Qt.ItemFlag.ItemIsEditable)
            item_name.setForeground(QColor("#1e2a3a"))
            self.kategorien_tabelle.setItem(zeile, 0, item_name)

            item_schluessel = QTableWidgetItem(schluessel)
            item_schluessel.setForeground(QColor("#555"))
            self.kategorien_tabelle.setItem(zeile, 1, item_schluessel)

            spin = _QSpinBox()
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

    def _neue_kategorie_dialog(self):
        # Wiederverwendung des bestehenden Dialogs aus main.py
        from main import UnbekannteKategorieDialog
        dialog = UnbekannteKategorieDialog("", self)
        dialog.setWindowTitle("Neue Kategorie anlegen")
        if dialog.exec():
            self._kategorien_laden()

    def _kategorien_speichern(self):
        for zeile in range(self.kategorien_tabelle.rowCount()):
            name       = self.kategorien_tabelle.item(zeile, 0).text()
            schluessel = self.kategorien_tabelle.item(zeile, 1).text()
            spin       = self.kategorien_tabelle.cellWidget(zeile, 2)
            intervall  = spin.value()
            datenbank.kategorie_speichern(name, schluessel, intervall)
        if self.aktiver_benutzer:
            datenbank.aktion_loggen(
                self.aktiver_benutzer["kuerzel"],
                "Messmittelkategorien gespeichert", "")
        zeige_meldung(self, "Erfolg", "Kategorien erfolgreich gespeichert.", "info")

    # ── Vorlage-Tab ────────────────────────────────────────────────────────
    def _erstelle_vorlage_tab(self):
        from PyQt6.QtWidgets import QFileDialog
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        gruppe = QGroupBox("Prüfbericht Word-Vorlage (.docx)")
        gruppe.setStyleSheet(GRUPPE_STYLE)
        gl = QVBoxLayout(gruppe)
        gl.setContentsMargins(20, 20, 20, 20)
        gl.setSpacing(10)

        hinweis = QLabel(
            "Hinterlege hier eine Word-Vorlage (.docx) für Prüfberichte.\n"
            "Platzhalter: {{BAUTEIL}}, {{DATUM}}, {{PRUEFER}}, {{MAß_1}}, {{TOL_1}} etc.")
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        hinweis.setWordWrap(True)
        gl.addWidget(hinweis)

        pfad_zeile = QHBoxLayout()
        pfad_zeile.setSpacing(8)

        self.feld_vorlage_pfad = QLineEdit()
        self.feld_vorlage_pfad.setReadOnly(True)
        self.feld_vorlage_pfad.setPlaceholderText("Keine Vorlage hinterlegt...")
        self.feld_vorlage_pfad.setStyleSheet(FELDER_STYLE)
        gespeicherter_pfad = datenbank.einstellung_laden("pruefbericht_vorlage")
        if gespeicherter_pfad:
            self.feld_vorlage_pfad.setText(gespeicherter_pfad)
        pfad_zeile.addWidget(self.feld_vorlage_pfad, 1)

        btn_auswaehlen = QPushButton("📂  Vorlage auswählen")
        btn_auswaehlen.setFixedHeight(38)
        btn_auswaehlen.setStyleSheet(BTN_BLAU)
        btn_auswaehlen.clicked.connect(self._vorlage_auswaehlen)
        pfad_zeile.addWidget(btn_auswaehlen)

        btn_loeschen = QPushButton("🗑️")
        btn_loeschen.setFixedSize(38, 38)
        btn_loeschen.setStyleSheet(BTN_ROT)
        btn_loeschen.clicked.connect(self._vorlage_loeschen)
        pfad_zeile.addWidget(btn_loeschen)

        gl.addLayout(pfad_zeile)

        self.vorlage_status = QLabel("")
        self.vorlage_status.setStyleSheet("font-size: 12px;")
        self._vorlage_status_aktualisieren()
        gl.addWidget(self.vorlage_status)
        layout.addWidget(gruppe)
        layout.addStretch()
        return widget

    def _vorlage_auswaehlen(self):
        from PyQt6.QtWidgets import QFileDialog
        pfad, _ = QFileDialog.getOpenFileName(
            self, "Word-Vorlage auswählen",
            os.path.expanduser("~"), "Word Dateien (*.docx)")
        if pfad:
            datenbank.einstellung_speichern("pruefbericht_vorlage", pfad)
            self.feld_vorlage_pfad.setText(pfad)
            self._vorlage_status_aktualisieren()
            if self.aktiver_benutzer:
                datenbank.aktion_loggen(
                    self.aktiver_benutzer["kuerzel"],
                    "Prüfbericht-Vorlage geändert", pfad)

    def _vorlage_loeschen(self):
        datenbank.einstellung_speichern("pruefbericht_vorlage", "")
        self.feld_vorlage_pfad.setText("")
        self._vorlage_status_aktualisieren()

    def _vorlage_status_aktualisieren(self):
        pfad = datenbank.einstellung_laden("pruefbericht_vorlage")
        if pfad and os.path.exists(pfad):
            self.vorlage_status.setText(
                f"✅  Vorlage gefunden: {os.path.basename(pfad)}")
            self.vorlage_status.setStyleSheet(
                "color: #2ecc71; font-size: 12px; font-weight: bold;")
        elif pfad:
            self.vorlage_status.setText(
                f"⚠️  Vorlage nicht gefunden: {pfad}")
            self.vorlage_status.setStyleSheet("color: #e74c3c; font-size: 12px;")
        else:
            self.vorlage_status.setText(
                "ℹ️  Keine Vorlage hinterlegt — HTML-Bericht wird verwendet")
            self.vorlage_status.setStyleSheet("color: #888; font-size: 12px;")

    # ── Benutzer-Tab ───────────────────────────────────────────────────────
    def _erstelle_benutzer_tab(self):
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        hinweis = QLabel(
            "Benutzerverwaltung — Nur Admins können Benutzer anlegen und löschen.")
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        layout.addWidget(hinweis)

        self.benutzer_tabelle = QTableWidget()
        self.benutzer_tabelle.setColumnCount(4)
        self.benutzer_tabelle.setHorizontalHeaderLabels(
            ["Name", "Kürzel", "Rolle", "Status"])
        self.benutzer_tabelle.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.benutzer_tabelle.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers)
        self.benutzer_tabelle.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows)
        self.benutzer_tabelle.verticalHeader().setVisible(False)
        self.benutzer_tabelle.setStyleSheet("""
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
        self._benutzer_laden()
        layout.addWidget(self.benutzer_tabelle)

        # Buttons — nur für Admins aktiv
        # Kein Benutzer = Erststart = volle Rechte damit erster Admin angelegt werden kann
        ist_admin = bool(
            self.aktiver_benutzer is None or
            self.aktiver_benutzer.get("rolle") == "Admin"
        )

        btn_zeile = QHBoxLayout()
        btn_neu = QPushButton("➕  Neuen Benutzer anlegen")
        btn_neu.setFixedHeight(38)
        btn_neu.setStyleSheet(BTN_GRUEN)
        btn_neu.setEnabled(ist_admin)
        btn_neu.clicked.connect(self._neuer_benutzer)
        btn_zeile.addWidget(btn_neu)

        btn_bearb = QPushButton("✏️  Bearbeiten")
        btn_bearb.setFixedHeight(38)
        btn_bearb.setStyleSheet(BTN_BLAU)
        btn_bearb.setEnabled(ist_admin)
        btn_bearb.clicked.connect(self._benutzer_bearbeiten)
        btn_zeile.addWidget(btn_bearb)

        btn_del = QPushButton("🗑️  Löschen")
        btn_del.setFixedHeight(38)
        btn_del.setStyleSheet(BTN_ROT)
        btn_del.setEnabled(ist_admin)
        btn_del.clicked.connect(self._benutzer_loeschen)
        btn_zeile.addWidget(btn_del)

        btn_zeile.addStretch()
        layout.addLayout(btn_zeile)

        if not ist_admin:
            hinweis_admin = QLabel(
                "⚠️  Nur Admins können Benutzer verwalten.")
            hinweis_admin.setStyleSheet(
                "color: #e74c3c; font-size: 12px; font-weight: bold;")
            layout.addWidget(hinweis_admin)
        elif self.aktiver_benutzer is None:
            hinweis_erst = QLabel(
                "ℹ️  Erststart: Bitte zuerst einen Admin-Benutzer anlegen.")
            hinweis_erst.setStyleSheet(
                "color: #4a9eff; font-size: 12px; font-weight: bold;")
            layout.addWidget(hinweis_erst)

        return widget

    def _benutzer_laden(self):
        benutzer_liste = datenbank.alle_benutzer_laden()
        self.benutzer_tabelle.setRowCount(len(benutzer_liste))
        self._benutzer_ids = []
        for i, (bid, name, kuerzel, rolle, pin, aktiv) in \
                enumerate(benutzer_liste):
            self._benutzer_ids.append(bid)
            status = "Aktiv" if aktiv else "Inaktiv"
            farbe  = "#e8f8f0" if aktiv else "#fdecea"
            for spalte, wert in enumerate([name, kuerzel, rolle, status]):
                item = QTableWidgetItem(wert)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setBackground(QColor(farbe))
                item.setForeground(QColor("#1e2a3a"))
                self.benutzer_tabelle.setItem(i, spalte, item)

    def _neuer_benutzer(self):
        dialog = BenutzerDialog(self)
        if dialog.exec():
            kuerzel = dialog.get_kuerzel()
            if self.aktiver_benutzer:
                datenbank.aktion_loggen(
                    self.aktiver_benutzer["kuerzel"],
                    "Benutzer angelegt", kuerzel)
            self._benutzer_laden()

    def _benutzer_bearbeiten(self):
        zeile = self.benutzer_tabelle.currentRow()
        if zeile < 0:
            zeige_meldung(
                self, "Hinweis", "Bitte zuerst einen Benutzer auswählen.", "fehler")
            return
        bid = self._benutzer_ids[zeile]
        alle = datenbank.alle_benutzer_laden()
        b = next((x for x in alle if x[0] == bid), None)
        if not b:
            return
        benutzer_dict = {
            "id": b[0], "name": b[1], "kuerzel": b[2],
            "rolle": b[3], "pin": b[4]
        }
        dialog = BenutzerDialog(self, benutzer=benutzer_dict)
        if dialog.exec():
            if self.aktiver_benutzer:
                datenbank.aktion_loggen(
                    self.aktiver_benutzer["kuerzel"],
                    "Benutzer bearbeitet", b[2])
            self._benutzer_laden()

    def _benutzer_loeschen(self):
        zeile = self.benutzer_tabelle.currentRow()
        if zeile < 0:
            zeige_meldung(
                self, "Hinweis", "Bitte zuerst einen Benutzer auswählen.", "fehler")
            return
        bid     = self._benutzer_ids[zeile]
        kuerzel = self.benutzer_tabelle.item(zeile, 1).text()

        # Eigenen Account nicht löschen
        if self.aktiver_benutzer and \
                self.aktiver_benutzer.get("kuerzel") == kuerzel:
            zeige_meldung(
                self, "Fehler",
                "Du kannst deinen eigenen Account nicht löschen.", "fehler")
            return

        msg = QMessageBox(self)
        msg.setWindowTitle("Benutzer löschen")
        msg.setText(
            f"Benutzer '{kuerzel}' wirklich löschen?\n"
            "Dieser Vorgang kann nicht rückgängig gemacht werden.")
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        msg.button(QMessageBox.StandardButton.Yes).setText("Ja, löschen")
        msg.button(QMessageBox.StandardButton.No).setText("Abbrechen")
        if msg.exec() == QMessageBox.StandardButton.Yes:
            datenbank.benutzer_loeschen(bid)
            if self.aktiver_benutzer:
                datenbank.aktion_loggen(
                    self.aktiver_benutzer["kuerzel"],
                    "Benutzer gelöscht", kuerzel)
            self._benutzer_laden()

    # ── Log-Tab ────────────────────────────────────────────────────────────
    def _erstelle_log_tab(self):
        widget = QWidget()
        widget.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        hinweis = QLabel(
            "Protokoll aller Aktionen — schreibgeschützt. "
            "Letzte 200 Einträge werden angezeigt.")
        hinweis.setStyleSheet("color: #555; font-size: 12px;")
        layout.addWidget(hinweis)

        self.log_tabelle = QTableWidget()
        self.log_tabelle.setColumnCount(4)
        self.log_tabelle.setHorizontalHeaderLabels(
            ["Zeitstempel", "Benutzer", "Aktion", "Details"])
        self.log_tabelle.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents)
        self.log_tabelle.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self.log_tabelle.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents)
        self.log_tabelle.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch)
        self.log_tabelle.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers)
        self.log_tabelle.verticalHeader().setVisible(False)
        self.log_tabelle.setAlternatingRowColors(True)
        self.log_tabelle.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd; border-radius: 8px;
                background-color: white; gridline-color: #eee;
                font-size: 12px; alternate-background-color: #f8fafc;
            }
            QHeaderView::section {
                background-color: #1e2a3a; color: white;
                padding: 8px; font-weight: bold; border: none;
            }
            QTableWidget::item { color: #1e2a3a; padding: 4px; }
        """)
        self._log_laden()
        layout.addWidget(self.log_tabelle)

        btn_aktualisieren = QPushButton("🔄  Aktualisieren")
        btn_aktualisieren.setFixedHeight(36)
        btn_aktualisieren.setStyleSheet(BTN_BLAU)
        btn_aktualisieren.clicked.connect(self._log_laden)
        zeile = QHBoxLayout()
        zeile.addStretch()
        zeile.addWidget(btn_aktualisieren)
        layout.addLayout(zeile)
        return widget

    def _log_laden(self):
        eintraege = datenbank.aktionslog_laden(limit=200)
        self.log_tabelle.setRowCount(len(eintraege))
        for i, (ts, kuerzel, aktion, details) in enumerate(eintraege):
            for spalte, wert in enumerate([ts, kuerzel, aktion, details or ""]):
                item = QTableWidgetItem(str(wert))
                item.setForeground(QColor("#1e2a3a"))
                self.log_tabelle.setItem(i, spalte, item)
