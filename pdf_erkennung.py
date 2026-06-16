import os
import json
import re
import pdfplumber
import pytesseract
import cv2
import numpy as np
from pdf2image import convert_from_path
from datetime import datetime, timedelta


# Tesseract Pfad
# Tesseract-Pfad: zuerst Umgebungsvariable (gebündelt), dann Standard
import os as _os
_tess = _os.environ.get('TESSERACT_CMD',
    r"C:\Program Files\Tesseract-OCR\tesseract.exe")
pytesseract.pytesseract.tesseract_cmd = _tess


# ─────────────────────────────────────────
#  HILFSFUNKTION: Bild vorverarbeiten
# ─────────────────────────────────────────
def bild_verbessern(bild_array):
    grau = cv2.cvtColor(bild_array, cv2.COLOR_RGB2GRAY)
    entrauscht = cv2.fastNlMeansDenoising(grau, h=10)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    kontrast = clahe.apply(entrauscht)
    _, schwellenwert = cv2.threshold(
        kontrast, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    return schwellenwert


# ─────────────────────────────────────────
#  SCHICHT 1: Digitales PDF direkt lesen
# ─────────────────────────────────────────
def schicht1_text_lesen(pdf_pfad):
    try:
        with pdfplumber.open(pdf_pfad) as pdf:
            text = ""
            for seite in pdf.pages:
                seitentext = seite.extract_text()
                if seitentext:
                    text += seitentext + "\n"
            if len(text.strip()) > 50:
                print("→ Schicht 1 erfolgreich (digitales PDF)")
                return text.strip()
    except Exception as e:
        print(f"Schicht 1 fehlgeschlagen: {e}")
    return None


# ─────────────────────────────────────────
#  SCHICHT 2: OCR für gescannte PDFs
# ─────────────────────────────────────────
def schicht2_ocr_lesen(pdf_pfad):
    try:
        bilder = convert_from_path(pdf_pfad, dpi=300)
        if not bilder:
            return None

        gesamttext = ""
        for bild in bilder:
            bild_array = np.array(bild)
            verbessertes_bild = bild_verbessern(bild_array)
            text = pytesseract.image_to_string(
                verbessertes_bild,
                lang="deu+eng",
                config="--psm 6"
            )
            gesamttext += text + "\n"

        if len(gesamttext.strip()) > 20:
            print("→ Schicht 2 erfolgreich (OCR)")
            return gesamttext.strip()

    except Exception as e:
        print(f"Schicht 2 fehlgeschlagen: {e}")
    return None


# ─────────────────────────────────────────
#  DATUM PARSEN
# ─────────────────────────────────────────
def datum_parsen(datum_str):
    formate = [
        "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y",
        "%m/%d/%Y", "%Y/%m/%d",
    ]
    for fmt in formate:
        try:
            return datetime.strptime(datum_str.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


# ─────────────────────────────────────────
#  WERT NACH SCHLÜSSELWORT EXTRAHIEREN
# ─────────────────────────────────────────
def wert_nach_schluessel(zeile, schluessel_liste):
    z = zeile.strip()
    z_lower = z.lower()
    for schluessel in schluessel_liste:
        if schluessel in z_lower:
            pos = z_lower.find(schluessel)
            rest = z[pos + len(schluessel):].strip()
            rest = rest.lstrip(":").strip()
            if len(rest) > 1:
                return rest
    return None


# ─────────────────────────────────────────
#  MESSBEREICH AUS GESAMTTEXT
# ─────────────────────────────────────────
def messbereich_aus_gesamttext(text):
    """
    Sucht Messbereich im Gesamttext — auch wenn 'von X mm' und
    'bis Y mm' auf verschiedenen Zeilen stehen.
    """
    treffer = re.search(
        r'(?:messbereich|meßbereich)\s+von\s+([\d.,]+)\s*(mm|cm|m|")?'
        r'.*?bis\s+([\d.,]+)\s*(mm|cm|m|")?',
        text, re.IGNORECASE | re.DOTALL
    )
    if treffer:
        von_wert = treffer.group(1)
        bis_wert = treffer.group(3)
        einheit  = treffer.group(4) or treffer.group(2) or ""
        return f"{von_wert}-{bis_wert} {einheit}".strip()
    return None


# ─────────────────────────────────────────
#  MESSBEREICH PARSEN (einzelne Zeile)
# ─────────────────────────────────────────
def messbereich_parsen(zeile):
    z = zeile.strip()

    # Format: "von X [einheit] bis Y [einheit]"
    treffer = re.search(
        r'von\s+([\d.,]+)\s*(mm|cm|m|°|")?\s*bis\s+([\d.,]+)\s*(mm|cm|m|°|")?',
        z, re.IGNORECASE
    )
    if treffer:
        von_wert = treffer.group(1)
        bis_wert = treffer.group(3)
        einheit  = treffer.group(4) or treffer.group(2) or ""
        return f"{von_wert}-{bis_wert} {einheit}".strip()

    # Format: "X [einheit] bis Y [einheit]"
    treffer = re.search(
        r'([\d.,]+)\s*(mm|cm|m|°|")?\s*bis\s+([\d.,]+)\s*(mm|cm|m|°|")?',
        z, re.IGNORECASE
    )
    if treffer:
        von_wert = treffer.group(1)
        bis_wert = treffer.group(3)
        einheit  = treffer.group(4) or treffer.group(2) or ""
        return f"{von_wert}-{bis_wert} {einheit}".strip()

    # Format: "X - Y mm" oder "X-Ymm"
    treffer = re.search(
        r'([\d.,/]+)\s*[-–]\s*([\d.,/]+\s*(?:mm|cm|m|UNC|UNF|M|°|")?[^\s]*)',
        z
    )
    if treffer:
        return f"{treffer.group(1)}-{treffer.group(2)}".strip()

    # Fallback: alles nach Schlüsselwort
    wert = wert_nach_schluessel(z, [
        "messbereich von", "messbereich", "meßbereich",
        "nennmaß", "nennmass", "range", "nominal"
    ])
    if wert:
        teile = re.split(r'\s{3,}', wert)
        return teile[0].strip()

    return None


# ─────────────────────────────────────────
#  FELDER EXTRAHIEREN
# ─────────────────────────────────────────
def felder_extrahieren(text):
    daten = {
        "messmittel_nr":         None,
        "bezeichnung":           None,
        "messbereich":           None,
        "hersteller":            None,
        "seriennummer":          None,
        "letzte_kalibrierung":   None,
        "naechste_kalibrierung": None,
        "intervall_monate":      12,
        "standort":              None,
        "kalibrierschein_nr":    None,
        "defekt":                False,
    }

    zeilen = text.split("\n")

    for i, zeile in enumerate(zeilen):
        z = zeile.strip()
        if not z:
            continue
        z_lower = z.lower()

        # ── Messmittel-Nr / Identnummer ──
        if any(x in z_lower for x in [
            "identnummer", "ident-nr", "ident nr",
            "geräte-nr", "messmittel-nr", "prüfmittel-nr",
            "equipment-no", "item no"
        ]) and not daten["messmittel_nr"]:
            wert = wert_nach_schluessel(z, [
                "identnummer", "ident-nr", "ident nr",
                "geräte-nr", "messmittel-nr", "prüfmittel-nr",
                "equipment-no", "item no"
            ])
            if wert:
                teile = wert.split()
                daten["messmittel_nr"] = teile[0]

        # ── Bezeichnung / Kalibriergegenstand ──
        if any(x in z_lower for x in [
            "kalibriergegenstand", "prüfgegenstand",
            "object of calibration", "item description"
        ]) and not daten["bezeichnung"]:
            wert = wert_nach_schluessel(z, [
                "kalibriergegenstand", "prüfgegenstand",
                "object of calibration", "item description"
            ])
            if wert:
                teile = re.split(r'\s{3,}', wert)
                daten["bezeichnung"] = teile[0].strip()

        # ── Messbereich (einzelne Zeile) ──
        if any(x in z_lower for x in [
            "messbereich", "meßbereich", "nennmaß", "nennmass",
            "measuring range", "range", "nominal"
        ]) and not daten["messbereich"]:
            ergebnis = messbereich_parsen(z)
            if ergebnis and ergebnis not in ["0 mm", "0mm", "0"]:
                daten["messbereich"] = ergebnis

        # ── Hersteller ──
        if any(x in z_lower for x in [
            "herstellerzeichen", "hersteller", "fabrikat",
            "manufacturer", "make"
        ]) and not daten["hersteller"]:
            wert = wert_nach_schluessel(z, [
                "herstellerzeichen", "hersteller", "fabrikat",
                "manufacturer", "make"
            ])
            if wert:
                teile = re.split(r'\s{3,}', wert)
                daten["hersteller"] = teile[0].strip()

        # ── Seriennummer ──
        if any(x in z_lower for x in [
            "kommissionsnummer", "serien-nr", "seriennummer",
            "serial no", "serial number", "commission no"
        ]) and not daten["seriennummer"]:
            wert = wert_nach_schluessel(z, [
                "kommissionsnummer", "serien-nr", "seriennummer",
                "serial no", "serial number", "commission no"
            ])
            if wert:
                teile = wert.split()
                daten["seriennummer"] = teile[0].strip()

        # ── Kalibrierschein-Nr ──
        if any(x in z_lower for x in [
            "kalibrierschein-nr", "certificate-no",
            "certificate no", "zertifikat-nr"
        ]) and not daten["kalibrierschein_nr"]:
            wert = wert_nach_schluessel(z, [
                "kalibrierschein-nr", "certificate-no",
                "certificate no", "zertifikat-nr"
            ])
            if wert:
                teile = wert.split()
                daten["kalibrierschein_nr"] = teile[0].strip()

        # ── Datum der Kalibrierung ──
        if any(x in z_lower for x in [
            "datum", "date", "kalibrierdatum",
            "ausstellungsdatum", "calibration date"
        ]) and not daten["letzte_kalibrierung"]:
            datum_treffer = re.findall(
                r'\b(\d{1,2}[./]\d{1,2}[./]\d{4}|\d{4}[-/]\d{2}[-/]\d{2})\b', z
            )
            for d in datum_treffer:
                geparst = datum_parsen(d)
                if geparst:
                    daten["letzte_kalibrierung"] = geparst
                    break

        # ── Nächste Kalibrierung ──
        if any(x in z_lower for x in [
            "nächste kalibrierung", "gültig bis",
            "next calibration", "valid until",
            "fällig", "due date", "wiederholungstermin"
        ]) and not daten["naechste_kalibrierung"]:
            datum_treffer = re.findall(
                r'\b(\d{1,2}[./]\d{1,2}[./]\d{4}|\d{4}[-/]\d{2}[-/]\d{2})\b', z
            )
            for d in datum_treffer:
                geparst = datum_parsen(d)
                if geparst:
                    daten["naechste_kalibrierung"] = geparst
                    break

    # ── Defekt-Erkennung aus Gesamttext ──
    defekt_begriffe = [
        "nicht geeignet", "nicht einsatzfähig", "außer betrieb",
        "ausser betrieb", "gesperrt", "defekt", "beschädigt",
        "not suitable", "out of service", "failed", "rejected",
        "nicht konform", "nicht in ordnung", "unbrauchbar",
        "einzuziehen", "zurückzuziehen", "nicht bestanden",
        "not calibrated", "calibration failed",
    ]
    text_lower = text.lower()
    for begriff in defekt_begriffe:
        if begriff in text_lower:
            daten["defekt"] = True
            break

    # ── Kalibrierschein-Nr aus freiem Text ──
    if not daten["kalibrierschein_nr"] or daten["kalibrierschein_nr"] in [".:",":",""]:
        treffer = re.search(r'\b([A-Z][A-Z0-9]*/\d{2}-\d+)\b', text)
        if treffer:
            daten["kalibrierschein_nr"] = treffer.group(1)

    # ── Messbereich Fallback: Gesamttext durchsuchen ──
    if not daten["messbereich"] or daten["messbereich"] in ["0 mm", "0mm", "0"]:
        ergebnis = messbereich_aus_gesamttext(text)
        if ergebnis:
            daten["messbereich"] = ergebnis

    # ── Nächste Kalibrierung berechnen falls nicht gefunden ──
    if daten["letzte_kalibrierung"] and not daten["naechste_kalibrierung"]:
        letzte = datetime.strptime(daten["letzte_kalibrierung"], "%Y-%m-%d")
        naechste = letzte + timedelta(days=daten["intervall_monate"] * 30)
        daten["naechste_kalibrierung"] = naechste.strftime("%Y-%m-%d")

    # ── Fallback: Alle Daten suchen ──
    if not daten["letzte_kalibrierung"]:
        alle_daten = re.findall(r'\b(\d{1,2}[./]\d{1,2}[./]\d{4})\b', text)
        geparste = sorted(set(filter(None, [datum_parsen(d) for d in alle_daten])))
        if geparste:
            daten["letzte_kalibrierung"] = geparste[0]
            if len(geparste) > 1:
                daten["naechste_kalibrierung"] = geparste[-1]

    return daten


# ─────────────────────────────────────────
#  HAUPTFUNKTION
# ─────────────────────────────────────────
def pdf_verarbeiten(pdf_pfad):
    print(f"\nVerarbeite: {pdf_pfad}")

    text = schicht1_text_lesen(pdf_pfad)
    if not text:
        text = schicht2_ocr_lesen(pdf_pfad)

    if not text:
        return None, "PDF konnte nicht gelesen werden."

    daten = felder_extrahieren(text)
    print(f"→ Extrahierte Felder: {daten}")
    return daten, None


# ─────────────────────────────────────────
#  SCHICHT 3: KI (später aktivierbar)
# ─────────────────────────────────────────
# def schicht3_ki_erkennung(pdf_pfad, text):
#     import anthropic, base64
#     client = anthropic.Anthropic()
#     ... (wird später eingebaut)