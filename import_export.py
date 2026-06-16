import os
import re
import sqlite3
from datetime import datetime, timedelta


# ─────────────────────────────────────────
#  EXCEL IMPORT
# ─────────────────────────────────────────
def excel_importieren(pfad):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(pfad, data_only=True)
        ws = wb.active

        zeilen = list(ws.iter_rows(values_only=True))
        if not zeilen:
            return None, "Excel-Datei ist leer."

        header = [str(h).strip().lower() if h else "" for h in zeilen[0]]
        spalten_map = spalten_erkennen(header)

        daten = []
        for zeile in zeilen[1:]:
            if not any(zeile):
                continue
            eintrag = zeile_zu_dict(zeile, header, spalten_map)
            if eintrag:
                daten.append(eintrag)

        return daten, None

    except Exception as e:
        return None, f"Excel-Fehler: {e}"


# ─────────────────────────────────────────
#  CSV IMPORT
# ─────────────────────────────────────────
def csv_importieren(pfad):
    try:
        import csv
        with open(pfad, encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, delimiter=";")
            zeilen = list(reader)

        if not zeilen:
            with open(pfad, encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f, delimiter=",")
                zeilen = list(reader)

        if not zeilen:
            return None, "CSV-Datei ist leer."

        header = [h.strip().lower() for h in zeilen[0]]
        spalten_map = spalten_erkennen(header)

        daten = []
        for zeile in zeilen[1:]:
            if not any(zeile):
                continue
            eintrag = zeile_zu_dict(zeile, header, spalten_map)
            if eintrag:
                daten.append(eintrag)

        return daten, None

    except Exception as e:
        return None, f"CSV-Fehler: {e}"


# ─────────────────────────────────────────
#  WORD IMPORT
# ─────────────────────────────────────────
def word_importieren(pfad):
    try:
        from docx import Document
        doc = Document(pfad)

        if not doc.tables:
            return None, "Keine Tabellen in Word-Datei gefunden."

        tabelle = doc.tables[0]
        zeilen = []
        for zeile in tabelle.rows:
            zeilen.append([zelle.text.strip() for zelle in zeile.cells])

        if not zeilen:
            return None, "Tabelle ist leer."

        header = [h.lower() for h in zeilen[0]]
        spalten_map = spalten_erkennen(header)

        daten = []
        for zeile in zeilen[1:]:
            if not any(zeile):
                continue
            eintrag = zeile_zu_dict(zeile, header, spalten_map)
            if eintrag:
                daten.append(eintrag)

        return daten, None

    except Exception as e:
        return None, f"Word-Fehler: {e}"


# ─────────────────────────────────────────
#  SPALTEN AUTOMATISCH ERKENNEN
# ─────────────────────────────────────────
def spalten_erkennen(header):
    mapping = {}

    schluessel = {
        "messmittel_nr": [
            "nr", "nummer", "id", "ident", "geräte-nr", "gerätenr",
            "messmittel-nr", "prüfmittel-nr", "identnummer", "equipment"
        ],
        "bezeichnung": [
            "bezeichnung", "name", "gerät", "description", "instrument",
            "prüfmittel", "messmittel", "type", "typ"
        ],
        "messbereich": [
            "messbereich", "bereich", "range", "nennmaß", "nominal"
        ],
        "hersteller": [
            "hersteller", "manufacturer", "fabrikat", "make", "marke"
        ],
        "seriennummer": [
            "serien", "serial", "seriennummer", "serie"
        ],
        "standort": [
            "standort", "location", "ort", "abteilung", "raum", "kostenstelle"
        ],
        "intervall_monate": [
            "intervall", "interval", "zyklus", "cycle", "periode"
        ],
        "letzte_kalibrierung": [
            "letzte kalibrierung", "kalibriert am", "calibration date",
            "datum", "date", "prüfdatum", "letztes datum"
        ],
        "naechste_kalibrierung": [
            "nächste kalibrierung", "fällig", "next calibration",
            "next date", "due date", "wiederholung"
        ],
        "kategorie": [
            "kategorie", "category", "gruppe", "group", "art", "klasse"
        ],
    }

    for feld, begriffe in schluessel.items():
        for idx, kopf in enumerate(header):
            for begriff in begriffe:
                if begriff in kopf:
                    if feld not in mapping:
                        mapping[feld] = idx
                    break

    return mapping


# ─────────────────────────────────────────
#  ZEILE ZU DICT
# ─────────────────────────────────────────
def zeile_zu_dict(zeile, header, spalten_map):
    def wert(feld):
        idx = spalten_map.get(feld)
        if idx is not None and idx < len(zeile):
            v = zeile[idx]
            return str(v).strip() if v is not None else ""
        return ""

    nr          = wert("messmittel_nr")
    bezeichnung = wert("bezeichnung")

    if not nr and not bezeichnung:
        return None

    letzte_kal   = datum_parsen(wert("letzte_kalibrierung"))
    naechste_kal = datum_parsen(wert("naechste_kalibrierung"))

    intervall_str = wert("intervall_monate")
    intervall = 12
    if intervall_str:
        zahlen = re.findall(r'\d+', intervall_str)
        if zahlen:
            intervall = int(zahlen[0])

    if letzte_kal and not naechste_kal:
        try:
            letzte = datetime.strptime(letzte_kal, "%Y-%m-%d")
            naechste_kal = (
                letzte + timedelta(days=intervall * 30)
            ).strftime("%Y-%m-%d")
        except Exception:
            pass

    return {
        "messmittel_nr":         nr or "UNBEKANNT",
        "bezeichnung":           bezeichnung,
        "messbereich":           wert("messbereich"),
        "hersteller":            wert("hersteller"),
        "seriennummer":          wert("seriennummer"),
        "standort":              wert("standort"),
        "kategorie":             wert("kategorie"),
        "intervall_monate":      intervall,
        "letzte_kalibrierung":   letzte_kal or "",
        "naechste_kalibrierung": naechste_kal or "",
    }


# ─────────────────────────────────────────
#  DATUM PARSEN
# ─────────────────────────────────────────
def datum_parsen(datum_str):
    if not datum_str:
        return ""
    formate = [
        "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y",
        "%m/%d/%Y", "%Y/%m/%d", "%d.%m.%y",
        "%Y-%m-%d %H:%M:%S",
    ]
    try:
        zahl = float(datum_str)
        from datetime import date
        basis = datetime(1899, 12, 30)
        d = basis + timedelta(days=int(zahl))
        return d.strftime("%Y-%m-%d")
    except Exception:
        pass

    for fmt in formate:
        try:
            return datetime.strptime(
                datum_str.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


# ─────────────────────────────────────────
#  DATEI VERARBEITEN
# ─────────────────────────────────────────
def datei_importieren(pfad):
    ext = os.path.splitext(pfad)[1].lower()

    if ext in [".xlsx", ".xls"]:
        return excel_importieren(pfad)
    elif ext == ".csv":
        return csv_importieren(pfad)
    elif ext in [".docx", ".doc"]:
        return word_importieren(pfad)
    else:
        return None, f"Dateityp '{ext}' wird nicht unterstützt."


# ─────────────────────────────────────────
#  PDF EXPORT
# ─────────────────────────────────────────
def messmittelliste_als_pdf_exportieren(speicher_pfad, firmenname=""):
    try:
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            SimpleDocTemplate, Table, TableStyle,
            Paragraph, Spacer
        )
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from datetime import date
        import sys
        sys.path.insert(0, r"C:\QS-Suite")
        import datenbank

        conn = sqlite3.connect(r"C:\QS-Suite\datenbank\qs_suite.db")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT messmittel_nr, kategorie, bezeichnung,
                   messbereich, naechste_kalibrierung,
                   intervall_monate, standort
            FROM messmittel
            ORDER BY
                CASE WHEN kategorie IS NULL OR kategorie = '' THEN 1 ELSE 0 END,
                kategorie ASC, bezeichnung ASC
        """)
        zeilen = cursor.fetchall()
        conn.close()

        doc = SimpleDocTemplate(
            speicher_pfad,
            pagesize=landscape(A4),
            rightMargin=1*cm, leftMargin=1*cm,
            topMargin=1.5*cm, bottomMargin=1.5*cm
        )

        styles = getSampleStyleSheet()
        elemente = []

        titel_style = ParagraphStyle(
            "titel",
            fontSize=16, fontName="Helvetica-Bold",
            alignment=TA_LEFT, spaceAfter=5
        )
        untertitel_style = ParagraphStyle(
            "untertitel",
            fontSize=10, fontName="Helvetica",
            textColor=colors.HexColor("#666666"),
            alignment=TA_LEFT, spaceAfter=15
        )

        firma = firmenname or "QS-Suite"
        elemente.append(
            Paragraph(f"{firma} — Messmittelverwaltung", titel_style))
        elemente.append(Paragraph(
            f"Stand: {date.today().strftime('%d.%m.%Y')}  |  "
            f"Gesamt: {len(zeilen)} Messmittel",
            untertitel_style
        ))

        kopf = [
            "Nr.", "Kategorie", "Bezeichnung",
            "Messbereich", "Nächste Kalib.", "Intervall",
            "Standort", "Status"
        ]

        farben = {
            "Gültig":      colors.HexColor("#2ecc71"),
            "Abgelaufen":  colors.HexColor("#e74c3c"),
            "Bald fällig": colors.HexColor("#f39c12"),
        }

        tabellen_daten  = [kopf]
        zeilen_farben   = []
        kat_farben      = {}
        farb_palette    = [
            "#eaf4ff", "#e8f8f0", "#fff8e8", "#f8eaff",
            "#e8ffff", "#ffffe8", "#ffe8f4", "#eaeaff"
        ]
        farb_idx = 0

        for nr, kat, bez, mb, datum, intervall, ort in zeilen:
            status = datenbank.status_berechnen(datum)
            kat_d  = kat or "—"

            if kat_d not in kat_farben:
                kat_farben[kat_d] = farb_palette[
                    farb_idx % len(farb_palette)]
                farb_idx += 1

            try:
                naechstes = datetime.strptime(datum, "%Y-%m-%d")
                tage = (naechstes - datetime.today()).days
                status_text = (f"Abgelaufen\n{abs(tage)}d"
                               if tage < 0 else f"{status}\n{tage}d")
            except Exception:
                status_text = status

            tabellen_daten.append([
                nr or "—",
                kat_d,
                (bez[:35] + "..."
                 if bez and len(bez) > 35 else bez or "—"),
                mb or "—",
                datum or "—",
                f"{intervall} Mon.",
                ort or "—",
                status_text,
            ])
            zeilen_farben.append((kat_d, status))

        breiten = [2.5*cm, 4*cm, 7*cm, 3*cm, 3*cm,
                   2.5*cm, 3*cm, 3*cm]

        t = Table(tabellen_daten, colWidths=breiten, repeatRows=1)

        style = [
            ("BACKGROUND",    (0, 0), (-1, 0), colors.HexColor("#1e2a3a")),
            ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
            ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, 0), 9),
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("FONTSIZE",      (0, 1), (-1, -1), 8),
            ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
            ("GRID",          (0, 0), (-1, -1), 0.3,
             colors.HexColor("#dddddd")),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]

        for idx, (kat_d, status) in enumerate(zeilen_farben):
            zn = idx + 1
            bg = colors.HexColor(kat_farben.get(kat_d, "#ffffff"))
            style.append(("BACKGROUND", (0, zn), (6, zn), bg))
            sf = farben.get(status, colors.HexColor("#aaaaaa"))
            style.append(("BACKGROUND", (7, zn), (7, zn), sf))
            style.append(("TEXTCOLOR",  (7, zn), (7, zn), colors.white))
            style.append(("FONTNAME",   (7, zn), (7, zn), "Helvetica-Bold"))

        t.setStyle(TableStyle(style))
        elemente.append(t)
        doc.build(elemente)
        return True, speicher_pfad

    except Exception as e:
        return False, f"PDF-Export fehlgeschlagen: {e}"