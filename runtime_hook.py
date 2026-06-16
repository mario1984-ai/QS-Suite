"""
Runtime Hook fuer PyInstaller.
Wird vor main.py ausgefuehrt — setzt Pfade fuer gebündelte Tools.
"""
import os
import sys

if getattr(sys, 'frozen', False):
    base = sys._MEIPASS

    # Poppler
    poppler = os.path.join(base, 'poppler')
    if os.path.isdir(poppler):
        os.environ['PATH'] = poppler + os.pathsep + os.environ.get('PATH', '')
        os.environ['POPPLER_PATH'] = poppler

    # Tesseract
    tesseract = os.path.join(base, 'tesseract')
    tess_exe  = os.path.join(tesseract, 'tesseract.exe')
    if os.path.isfile(tess_exe):
        os.environ['TESSERACT_CMD']    = tess_exe
        os.environ['TESSDATA_PREFIX']  = os.path.join(tesseract, 'tessdata')
        os.environ['PATH'] = tesseract + os.pathsep + os.environ.get('PATH', '')

    # EMPB-Vorlage
    empb = os.path.join(base, 'EMPB_Vorlage.docx')
    if os.path.isfile(empb):
        os.environ['EMPB_VORLAGE_PFAD'] = empb

    # Datenbank-Pfad: zuerst Registry, dann AppData
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'Software\QS-Suite')
        data_path, _ = winreg.QueryValueEx(key, 'DataPath')
        winreg.CloseKey(key)
        os.environ['QS_DATA_PATH'] = data_path
    except Exception:
        fallback = os.path.join(
            os.environ.get('PROGRAMDATA', r'C:\ProgramData'),
            'QS-Suite'
        )
        os.environ['QS_DATA_PATH'] = fallback

    db_pfad = os.path.join(os.environ['QS_DATA_PATH'], 'datenbank')
    os.makedirs(db_pfad, exist_ok=True)
    os.environ['QS_DB_PFAD'] = db_pfad
