# QS-Suite — Installer erstellen

## Voraussetzungen (einmalig installieren)

### 1. Poppler (für PDF-Rendering)
- Download: https://github.com/oschwartz10612/poppler-windows/releases
- ZIP entpacken nach `C:\poppler\`
- Ergebnis: `C:\poppler\Library\bin\pdftoppm.exe` muss existieren

### 2. Tesseract OCR (für OCR-Fallback)
- Download: https://github.com/UB-Mannheim/tesseract/wiki
- Installer ausführen → Standard-Pfad `C:\Program Files\Tesseract-OCR\`
- Bei Installation: "Additional language data" → Deutsch auswählen

### 3. Inno Setup (für den Windows-Installer)
- Download: https://jrsoftware.org/isinfo.php
- Standard-Installation nach `C:\Program Files (x86)\Inno Setup 6\`

## Build-Anleitung

### Schritt 1: Alle Dateien nach C:\QS-Suite\ kopieren
```
C:\QS-Suite\
  main.py
  datenbank.py
  einstellungen_dialog.py
  login_dialog.py
  pruefberichte.py
  gewindemessung.py
  pdf_erkennung.py
  import_export.py
  modul_1_messmittel.py
  zeichnungsstempel.py
  masserkennung.py         ← Maßerkennung (Qt-frei)
  runtime_hook.py
  QS-Suite.spec
  build.bat
  setup_installer.iss
  EMPB_Vorlage.docx        ← Neue Vorlage!
```

### Schritt 2: build.bat als Administrator ausführen
- Rechtsklick auf `build.bat` → "Als Administrator ausführen"
- Der Build dauert ca. 3–5 Minuten
- Ausgabe: `C:\QS-Suite\Installer\QS-Suite_Setup_v1.0.exe`

## Was der Installer macht
- Installiert QS-Suite nach `C:\Program Files\QS-Suite\`
- Erstellt Desktop-Verknüpfung
- Legt Datenbank-Ordner in `C:\ProgramData\QS-Suite\datenbank\` an
- Speichert DB-Pfad in der Windows-Registry
- Bündelt Python-Runtime, PyQt6, Poppler, Tesseract, alle Abhängigkeiten
- Ziel-PC braucht NUR Windows 10/11 64-Bit — nichts extra installieren

## Enthaltene Module
| Modul | Funktion |
|---|---|
| PyQt6 | Benutzeroberfläche |
| pdfplumber | PDF-Textextraktion (Zeichnungen + Berichte) |
| pdf2image + Poppler | PDF → Bild rendern |
| Tesseract OCR | OCR-Fallback |
| python-docx | Word-Dokumente (EMPB-Vorlage) |
| reportlab | PDF-Export |
| openpyxl | Excel-Export |
| numpy + opencv | Bildverarbeitung |

## Entwicklungswerkzeuge (werden NICHT in den Installer gebündelt)
| Datei | Zweck |
|---|---|
| zeichnungsgenerator.py | Synthetische Zeichnungen + Ground-Truth für Training/Test |
| zeichnungs_eval.py | Kennzahlen der Maßerkennung (Präzision/Recall/F1) |
| doctr_export.py | Generator-Ausgabe → docTR-Detektionsdatensatz (images/ + labels.json), optional Scan-Simulation |
| tests/ | Unit-Tests: `python -m unittest discover -s tests -v` |

Details: `docs/PLAN_Zeichnungserkennung.md`
