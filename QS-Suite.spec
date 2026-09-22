# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[r'C:\QS-Suite'],
    binaries=[
        (r'C:\poppler\Library\bin\*.dll',                           'poppler'),
        (r'C:\poppler\Library\bin\*.exe',                           'poppler'),
        (r'C:\Program Files\Tesseract-OCR\tesseract.exe',           'tesseract'),
        (r'C:\Program Files\Tesseract-OCR\*.dll',                   'tesseract'),
        (r'C:\Program Files\Tesseract-OCR\tessdata\deu.traineddata','tesseract/tessdata'),
        (r'C:\Program Files\Tesseract-OCR\tessdata\eng.traineddata','tesseract/tessdata'),
    ],
    datas=[
        # Python-Module
        (r'C:\QS-Suite\datenbank.py',             '.'),
        (r'C:\QS-Suite\einstellungen_dialog.py',   '.'),
        (r'C:\QS-Suite\login_dialog.py',           '.'),
        (r'C:\QS-Suite\pruefberichte.py',          '.'),
        (r'C:\QS-Suite\gewindemessung.py',         '.'),
        (r'C:\QS-Suite\pdf_erkennung.py',          '.'),
        (r'C:\QS-Suite\import_export.py',          '.'),
        (r'C:\QS-Suite\modul_1_messmittel.py',     '.'),
        (r'C:\QS-Suite\zeichnungsstempel.py',      '.'),
        (r'C:\QS-Suite\masserkennung.py',         '.'),
        # EMPB-Vorlage mitbündeln
        (r'C:\QS-Suite\EMPB_Vorlage.docx',         '.'),
    ],
    hiddenimports=[
        'PyQt6', 'PyQt6.QtWidgets', 'PyQt6.QtCore',
        'PyQt6.QtGui', 'PyQt6.QtPrintSupport',
        'pdfplumber', 'pdf2image', 'PIL', 'PIL.Image',
        'pytesseract', 'cv2', 'numpy',
        'reportlab', 'reportlab.pdfgen', 'reportlab.lib', 'reportlab.platypus',
        'openpyxl', 'docx', 'anthropic', 'sqlite3',
        'collections', 'collections.defaultdict',
        'datenbank', 'einstellungen_dialog', 'login_dialog',
        'pruefberichte', 'gewindemessung', 'pdf_erkennung',
        'import_export', 'modul_1_messmittel', 'zeichnungsstempel',
        'masserkennung',
    ],
    hookspath=[],
    runtime_hooks=['runtime_hook.py'],
    excludes=[],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='QS-Suite',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='QS-Suite',
)
