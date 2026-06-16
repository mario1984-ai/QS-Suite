@echo off
chcp 65001 >nul
echo ================================================
echo  QS-Suite Build-Skript v2.0
echo ================================================
echo.

SET PYTHON="C:\Users\mario\AppData\Local\Python\pythoncore-3.14-64\python.exe"
SET PYINSTALLER=%PYTHON% -m PyInstaller
SET INNO="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
SET QUELLPFAD=C:\QS-Suite

cd /d %QUELLPFAD%

REM ── Schritt 1: Python-Pakete ─────────────────────────────────────────────
echo [1/5] Python-Pakete pruefen und installieren...
%PYTHON% -m pip install --quiet --upgrade ^
    pyinstaller ^
    PyQt6 ^
    pdfplumber ^
    pdf2image ^
    Pillow ^
    pytesseract ^
    opencv-python ^
    numpy ^
    reportlab ^
    openpyxl ^
    python-docx ^
    anthropic
if errorlevel 1 (
    echo FEHLER bei pip install!
    pause & exit /b 1
)
echo       OK

REM ── Schritt 2: Alte Builds loeschen ──────────────────────────────────────
echo [2/5] Alte Build-Dateien loeschen...
if exist dist\QS-Suite  rmdir /s /q dist\QS-Suite
if exist build\QS-Suite rmdir /s /q build\QS-Suite
if not exist datenbank  mkdir datenbank
if not exist Installer  mkdir Installer
echo . > datenbank\.gitkeep
echo       OK

REM ── Schritt 3: Voraussetzungen pruefen ───────────────────────────────────
echo [3/5] Voraussetzungen pruefen...

if not exist "C:\poppler\Library\bin\pdftoppm.exe" (
    echo FEHLER: Poppler nicht gefunden!
    echo Bitte Poppler nach C:\poppler\ entpacken.
    echo Download: https://github.com/oschwartz10612/poppler-windows/releases
    pause & exit /b 1
)
echo       Poppler OK

if not exist "C:\Program Files\Tesseract-OCR\tesseract.exe" (
    echo WARNUNG: Tesseract nicht gefunden.
    echo OCR-Funktionen werden deaktiviert.
    echo Download: https://github.com/UB-Mannheim/tesseract/wiki
) else (
    echo       Tesseract OK
)

if not exist "EMPB_Vorlage.docx" (
    echo FEHLER: EMPB_Vorlage.docx fehlt in %QUELLPFAD%\
    pause & exit /b 1
)
echo       EMPB-Vorlage OK

REM ── Schritt 4: PyInstaller ───────────────────────────────────────────────
echo [4/5] Anwendung kompilieren (kann 2-5 Minuten dauern)...
%PYINSTALLER% QS-Suite.spec --noconfirm
if errorlevel 1 (
    echo FEHLER bei PyInstaller!
    pause & exit /b 1
)
echo       Kompilierung OK

REM ── Schritt 5: Inno Setup Installer ─────────────────────────────────────
echo [5/5] Installer erstellen...
if exist %INNO% (
    %INNO% setup_installer.iss
    if errorlevel 1 (
        echo FEHLER bei Inno Setup!
        pause & exit /b 1
    )
    echo.
    echo ================================================
    echo  FERTIG!
    echo  Installer: %QUELLPFAD%\Installer\QS-Suite_Setup_v1.0.exe
    echo ================================================
) else (
    echo.
    echo HINWEIS: Inno Setup nicht gefunden.
    echo Download: https://jrsoftware.org/isinfo.php
    echo.
    echo Die portable EXE liegt bereits in:
    echo   %QUELLPFAD%\dist\QS-Suite\QS-Suite.exe
    echo ================================================
)
pause
