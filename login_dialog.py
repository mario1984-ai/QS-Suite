import sys
import os
sys.path.insert(0, r"C:\QS-Suite")

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

import datenbank


class LoginDialog(QDialog):
    """
    Wird beim Programmstart angezeigt.
    Benutzer wählt sein Kürzel und gibt seinen PIN ein.
    Ergebnis: self.benutzer (dict) oder None wenn abgebrochen.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.benutzer = None
        self.setWindowTitle("QS-Suite — Anmeldung")
        self.setFixedSize(420, 380)
        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.WindowTitleHint |
            Qt.WindowType.CustomizeWindowHint
        )
        self.setStyleSheet("background-color: #f5f6fa;")
        self._aufbauen()

    def _aufbauen(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)

        # ── Titel ──
        titel = QLabel("QS-Suite")
        titel.setFont(QFont("Arial", 22, QFont.Weight.Bold))
        titel.setStyleSheet("color: #1e2a3a;")
        titel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(titel)

        untertitel = QLabel("Bitte anmelden")
        untertitel.setStyleSheet("color: #888; font-size: 13px;")
        untertitel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(untertitel)

        # ── Trennlinie ──
        linie = QFrame()
        linie.setFixedHeight(1)
        linie.setStyleSheet("background-color: #ddd;")
        layout.addWidget(linie)

        # ── Benutzer-Auswahl ──
        label_benutzer = QLabel("Benutzer")
        label_benutzer.setStyleSheet("color: #1e2a3a; font-size: 13px; font-weight: bold;")
        layout.addWidget(label_benutzer)

        self.combo_benutzer = QComboBox()
        self.combo_benutzer.setFixedHeight(40)
        self.combo_benutzer.setStyleSheet("""
            QComboBox {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 13px;
            }
            QComboBox:focus { border: 1px solid #4a9eff; }
            QComboBox::drop-down { border: none; }
        """)
        self._benutzer_laden()
        layout.addWidget(self.combo_benutzer)

        # ── PIN ──
        label_pin = QLabel("PIN")
        label_pin.setStyleSheet("color: #1e2a3a; font-size: 13px; font-weight: bold;")
        layout.addWidget(label_pin)

        self.feld_pin = QLineEdit()
        self.feld_pin.setFixedHeight(40)
        self.feld_pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.feld_pin.setMaxLength(8)
        self.feld_pin.setPlaceholderText("PIN eingeben...")
        self.feld_pin.setStyleSheet("""
            QLineEdit {
                padding: 8px; border: 1px solid #ccc;
                border-radius: 5px; background-color: white;
                color: #1e2a3a; font-size: 14px; letter-spacing: 4px;
            }
            QLineEdit:focus { border: 1px solid #4a9eff; }
        """)
        self.feld_pin.returnPressed.connect(self._anmelden)
        layout.addWidget(self.feld_pin)

        # ── Fehlermeldung (versteckt) ──
        self.label_fehler = QLabel("")
        self.label_fehler.setStyleSheet(
            "color: #e74c3c; font-size: 12px; font-weight: bold;")
        self.label_fehler.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_fehler.setVisible(False)
        layout.addWidget(self.label_fehler)

        layout.addStretch()

        # ── Anmelden-Button ──
        btn_anmelden = QPushButton("Anmelden")
        btn_anmelden.setFixedHeight(44)
        btn_anmelden.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff; color: white;
                border-radius: 6px; font-size: 14px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2a7edd; }
            QPushButton:pressed { background-color: #1a6ecd; }
        """)
        btn_anmelden.clicked.connect(self._anmelden)
        layout.addWidget(btn_anmelden)

    def _benutzer_laden(self):
        self.combo_benutzer.clear()
        benutzer_liste = datenbank.alle_benutzer_laden()
        if not benutzer_liste:
            self.combo_benutzer.addItem("— Kein Benutzer angelegt —", None)
            return
        for bid, name, kuerzel, rolle, pin, aktiv in benutzer_liste:
            if aktiv:
                self.combo_benutzer.addItem(
                    f"{name}  [{kuerzel}]  — {rolle}", kuerzel)

    def _anmelden(self):
        kuerzel = self.combo_benutzer.currentData()
        pin     = self.feld_pin.text().strip()

        if not kuerzel:
            self._fehler("Kein aktiver Benutzer vorhanden.")
            return

        if not pin:
            self._fehler("Bitte PIN eingeben.")
            return

        if datenbank.benutzer_pin_pruefen(kuerzel, pin):
            self.benutzer = datenbank.benutzer_by_kuerzel(kuerzel)
            datenbank.aktion_loggen(kuerzel, "Anmeldung", "Programmstart")
            self.accept()
        else:
            self._fehler("Falscher PIN. Bitte erneut versuchen.")
            self.feld_pin.clear()
            self.feld_pin.setFocus()

    def _fehler(self, text):
        self.label_fehler.setText(f"⚠️  {text}")
        self.label_fehler.setVisible(True)
