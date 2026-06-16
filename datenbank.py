import sqlite3
import os
from datetime import datetime, date, timedelta


DB_PFAD = r"C:\QS-Suite\datenbank\qs_suite.db"


def verbindung_herstellen():
    os.makedirs(os.path.dirname(DB_PFAD), exist_ok=True)
    return sqlite3.connect(DB_PFAD)


def datenbank_initialisieren():
    conn = verbindung_herstellen()
    cursor = conn.cursor()

    # ── Messmittel Tabelle ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messmittel (
            id                    INTEGER PRIMARY KEY AUTOINCREMENT,
            messmittel_nr         TEXT NOT NULL UNIQUE,
            kategorie             TEXT,
            bezeichnung           TEXT NOT NULL,
            messbereich           TEXT,
            hersteller            TEXT,
            seriennummer          TEXT,
            standort              TEXT,
            intervall_monate      INTEGER NOT NULL DEFAULT 12,
            letzte_kalibrierung   TEXT,
            naechste_kalibrierung TEXT,
            status                TEXT DEFAULT 'Gültig',
            notizen               TEXT,
            erstellt_am           TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Neue Spalten nachrüsten falls Tabelle bereits existiert
    for spalte, typ in [
        ("messbereich", "TEXT"),
        ("kategorie",   "TEXT"),
    ]:
        try:
            cursor.execute(f"ALTER TABLE messmittel ADD COLUMN {spalte} {typ}")
            conn.commit()
        except sqlite3.OperationalError:
            pass

    # ── Kategorien Tabelle ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messmittel_kategorien (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            kategorie_name    TEXT NOT NULL UNIQUE,
            schluessel_worte  TEXT NOT NULL,
            intervall_monate  INTEGER NOT NULL DEFAULT 12,
            erstellt_am       TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Einstellungen Tabelle ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS einstellungen (
            schluessel  TEXT PRIMARY KEY,
            wert        TEXT NOT NULL
        )
    """)

    # ── Kalibrierhistorie Tabelle ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kalibrierhistorie (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            messmittel_nr    TEXT NOT NULL,
            datum            TEXT NOT NULL,
            ergebnis         TEXT NOT NULL DEFAULT 'Bestanden',
            zertifikat_nr    TEXT,
            benutzer_kuerzel TEXT,
            notizen          TEXT,
            quelle           TEXT DEFAULT 'manuell',
            erstellt_am      TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Benutzer Tabelle ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS benutzer (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            kuerzel     TEXT NOT NULL UNIQUE,
            rolle       TEXT NOT NULL DEFAULT 'Prüfer',
            pin         TEXT NOT NULL DEFAULT '',
            aktiv       INTEGER NOT NULL DEFAULT 1,
            erstellt_am TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Aktionslog Tabelle ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS aktionslog (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            benutzer_kuerzel TEXT NOT NULL,
            aktion           TEXT NOT NULL,
            details          TEXT,
            timestamp        TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

    # Standard-Kategorien eintragen falls noch nicht vorhanden
    standard_kategorien_eintragen()
    # Standard-Einstellungen eintragen falls noch nicht vorhanden
    standard_einstellungen_eintragen()


def standard_kategorien_eintragen():
    """Trägt Standard-Kategorien ein falls noch nicht vorhanden."""
    kategorien = [
        ("Messschieber",         "messschieber,schieber,caliper",                          12),
        ("Bügelmessschraube",    "bügel,bügelm,bügelmess,micrometer,mikromet",             12),
        ("Lehrdorn",             "lehrdorn,dorn,plug gauge",                               24),
        ("Gewindelehrdorn",      "gewindelehrdorn,gewindedorn,thread plug",                24),
        ("Grenzlehrdorn",        "grenzlehrdorn,grenzlehr,limit plug",                     24),
        ("Gewindeprüfring",      "gewindeprüfring,prüfring,thread ring",                   24),
        ("Gewindegrenzlehrdorn", "gewindegrenzlehrdorn,gwlehrdorn",                        24),
        ("Drehmomentschlüssel",  "drehmoment,torque",                                      12),
        ("Tiefenmesser",         "tiefenmess,tiefenmaß,depth",                             12),
        ("Höhenmesser",          "höhenmess,höhenmaß,height",                              12),
        ("Winkelmesser",         "winkel,angle,protractor",                                24),
        ("Rachenlehre",          "rachenlehr,rachen,snap gauge",                           24),
        ("Fühlerlehre",          "fühler,feeler gauge",                                    12),
        ("Radienlehre",          "radien,radius gauge",                                    24),
        ("Parallelendmaß",       "parallelend,endmaß,gauge block",                         24),
        ("Koordinatenmessgerät", "koordinaten,cmm,coordinate",                             12),
        ("Rauheitsmessgerät",    "rauheit,roughness",                                      12),
        ("Dreipunktmessgerät",   "dreipunkt,three point",                                  12),
    ]

    conn = verbindung_herstellen()
    cursor = conn.cursor()
    for name, schluessel, intervall in kategorien:
        cursor.execute("""
            INSERT OR IGNORE INTO messmittel_kategorien
                (kategorie_name, schluessel_worte, intervall_monate)
            VALUES (?, ?, ?)
        """, (name, schluessel, intervall))
    conn.commit()
    conn.close()


def standard_einstellungen_eintragen():
    """Trägt Standard-Einstellungen ein falls noch nicht vorhanden."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    for schluessel, wert in [
        ("standort", ""),
        ("firmenname", ""),
        ("bald_faellig_tage", "30"),
        ("warnungen_aktiv", "1"),
    ]:
        cursor.execute("""
            INSERT OR IGNORE INTO einstellungen (schluessel, wert)
            VALUES (?, ?)
        """, (schluessel, wert))
    conn.commit()
    conn.close()


# ─────────────────────────────────────────
#  EINSTELLUNGEN
# ─────────────────────────────────────────
def einstellung_laden(schluessel):
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (schluessel,))
    ergebnis = cursor.fetchone()
    conn.close()
    return ergebnis[0] if ergebnis else ""


def einstellung_speichern(schluessel, wert):
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO einstellungen (schluessel, wert)
        VALUES (?, ?)
    """, (schluessel, wert))
    conn.commit()
    conn.close()


# ─────────────────────────────────────────
#  KATEGORIEN
# ─────────────────────────────────────────
def alle_kategorien_laden():
    """Gibt alle Kategorien zurück."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, kategorie_name, schluessel_worte, intervall_monate
        FROM messmittel_kategorien
        ORDER BY kategorie_name ASC
    """)
    zeilen = cursor.fetchall()
    conn.close()
    return zeilen


def kategorie_speichern(name, schluessel_worte, intervall_monate):
    """Speichert eine neue oder aktualisiert eine bestehende Kategorie."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO messmittel_kategorien
            (kategorie_name, schluessel_worte, intervall_monate)
        VALUES (?, ?, ?)
    """, (name, schluessel_worte, intervall_monate))
    conn.commit()
    conn.close()


def kategorie_erkennen(bezeichnung):
    """
    Erkennt die Kategorie anhand der Bezeichnung.
    Gibt (kategorie_name, intervall_monate) zurück oder (None, None).
    """
    if not bezeichnung:
        return None, None

    bezeichnung_lower = bezeichnung.lower()
    kategorien = alle_kategorien_laden()

    for _, name, schluessel_worte, intervall in kategorien:
        for schluessel in schluessel_worte.split(","):
            if schluessel.strip() in bezeichnung_lower:
                return name, intervall

    return None, None


# ─────────────────────────────────────────
#  STATUS
# ─────────────────────────────────────────
def status_berechnen(naechste_kalibrierung_str, aktueller_status=None):
    """
    Berechnet Status anhand des Datums.
    Wenn aktueller_status == 'Defekt', wird dieser IMMER beibehalten.
    """
    if aktueller_status == "Defekt":
        return "Defekt"
    if not naechste_kalibrierung_str:
        return "Unbekannt"
    try:
        naechstes_datum = datetime.strptime(
            naechste_kalibrierung_str, "%Y-%m-%d").date()
        heute = date.today()
        differenz = (naechstes_datum - heute).days

        # Schwellwert aus DB lesen, Fallback auf 30 falls nicht vorhanden
        try:
            schwellwert = int(einstellung_laden("bald_faellig_tage") or 30)
        except (ValueError, TypeError):
            schwellwert = 30

        if differenz < 0:
            return "Abgelaufen"
        elif differenz <= schwellwert:
            return "Bald fällig"
        else:
            return "Gültig"
    except ValueError:
        return "Unbekannt"


# ─────────────────────────────────────────
#  MESSMITTEL LADEN
# ─────────────────────────────────────────
def alle_messmittel_laden():
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT messmittel_nr, kategorie, bezeichnung, naechste_kalibrierung,
               intervall_monate, standort, status
        FROM messmittel
        ORDER BY
            CASE WHEN kategorie IS NULL THEN 1 ELSE 0 END,
            kategorie ASC,
            bezeichnung ASC
    """)
    zeilen = cursor.fetchall()
    conn.close()

    ergebnis = []
    for zeile in zeilen:
        nr, kat, bez, datum, intervall, ort, db_status = zeile
        status = status_berechnen(datum, db_status)
        ergebnis.append((
            nr,
            kat or "—",
            bez,
            datum or "—",
            f"{intervall} Monate",
            ort or "—",
            status
        ))
    return ergebnis


def messmittel_details_laden(nr):
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT messmittel_nr, kategorie, bezeichnung, messbereich,
               hersteller, seriennummer, standort, intervall_monate,
               letzte_kalibrierung, naechste_kalibrierung
        FROM messmittel WHERE messmittel_nr = ?
    """, (nr,))
    zeile = cursor.fetchone()
    conn.close()
    if zeile:
        return {
            "messmittel_nr":         zeile[0],
            "kategorie":             zeile[1],
            "bezeichnung":           zeile[2],
            "messbereich":           zeile[3],
            "hersteller":            zeile[4],
            "seriennummer":          zeile[5],
            "standort":              zeile[6],
            "intervall_monate":      zeile[7],
            "letzte_kalibrierung":   zeile[8],
            "naechste_kalibrierung": zeile[9],
        }
    return None


# ─────────────────────────────────────────
#  MESSMITTEL SPEICHERN
# ─────────────────────────────────────────
def messmittel_hinzufuegen(nr, kategorie, bezeichnung, messbereich,
                            hersteller, seriennummer, standort,
                            intervall_monate, letzte_kalibrierung):
    try:
        letzte = datetime.strptime(letzte_kalibrierung, "%Y-%m-%d").date()
        naechste = letzte + timedelta(days=intervall_monate * 30)
        naechste_str = naechste.strftime("%Y-%m-%d")
        status = status_berechnen(naechste_str)

        conn = verbindung_herstellen()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO messmittel
                (messmittel_nr, kategorie, bezeichnung, messbereich,
                 hersteller, seriennummer, standort, intervall_monate,
                 letzte_kalibrierung, naechste_kalibrierung, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (nr, kategorie, bezeichnung, messbereich, hersteller,
              seriennummer, standort, intervall_monate,
              letzte_kalibrierung, naechste_str, status))
        conn.commit()
        conn.close()
        # Automatisch in Kalibrierhistorie eintragen
        kalibrierung_eintragen(
            messmittel_nr    = nr,
            datum            = letzte_kalibrierung,
            ergebnis         = "Bestanden",
            zertifikat_nr    = "",
            benutzer_kuerzel = "",
            notizen          = "Automatisch beim Anlegen eingetragen",
            quelle           = "automatisch"
        )
        return True, "Messmittel erfolgreich gespeichert."
    except sqlite3.IntegrityError:
        return False, f"Fehler: Messmittel-Nr. '{nr}' existiert bereits."
    except ValueError:
        return False, "Fehler: Ungültiges Datumsformat."


def messmittel_aktualisieren(alte_nr, nr, kategorie, bezeichnung, messbereich,
                              hersteller, seriennummer, standort,
                              intervall_monate, letzte_kalibrierung):
    try:
        letzte = datetime.strptime(letzte_kalibrierung, "%Y-%m-%d").date()
        naechste = letzte + timedelta(days=intervall_monate * 30)
        naechste_str = naechste.strftime("%Y-%m-%d")
        status = status_berechnen(naechste_str)

        conn = verbindung_herstellen()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE messmittel SET
                messmittel_nr         = ?,
                kategorie             = ?,
                bezeichnung           = ?,
                messbereich           = ?,
                hersteller            = ?,
                seriennummer          = ?,
                standort              = ?,
                intervall_monate      = ?,
                letzte_kalibrierung   = ?,
                naechste_kalibrierung = ?,
                status                = ?
            WHERE messmittel_nr = ?
        """, (nr, kategorie, bezeichnung, messbereich, hersteller,
              seriennummer, standort, intervall_monate,
              letzte_kalibrierung, naechste_str, status, alte_nr))
        conn.commit()
        conn.close()
        # Automatisch in Kalibrierhistorie eintragen
        kalibrierung_eintragen(
            messmittel_nr    = nr,
            datum            = letzte_kalibrierung,
            ergebnis         = "Bestanden",
            zertifikat_nr    = "",
            benutzer_kuerzel = "",
            notizen          = "Automatisch bei Bearbeitung eingetragen",
            quelle           = "automatisch"
        )
        return True, "Messmittel erfolgreich aktualisiert."
    except sqlite3.IntegrityError:
        return False, f"Fehler: Messmittel-Nr. '{nr}' existiert bereits."
    except ValueError:
        return False, "Fehler: Ungültiges Datumsformat."


def messmittel_loeschen(nr):
    try:
        conn = verbindung_herstellen()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM messmittel WHERE messmittel_nr = ?", (nr,))
        conn.commit()
        conn.close()
        return True, "Messmittel erfolgreich gelöscht."
    except Exception as e:
        return False, f"Fehler beim Löschen: {e}"


def messmittel_status_setzen(nr, status):
    """Setzt den Status eines Messmittels direkt (z.B. 'Defekt')."""
    try:
        conn = verbindung_herstellen()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE messmittel SET status = ? WHERE messmittel_nr = ?",
            (status, nr))
        conn.commit()
        conn.close()
        return True, f"Status auf '{status}' gesetzt."
    except Exception as e:
        return False, f"Fehler beim Setzen des Status: {e}"


# ─────────────────────────────────────────
#  STATISTIK
# ─────────────────────────────────────────
def statistik_laden():
    alle = alle_messmittel_laden()
    gesamt     = len(alle)
    gueltig    = sum(1 for m in alle if m[6] == "Gültig")
    bald       = sum(1 for m in alle if m[6] == "Bald fällig")
    abgelaufen = sum(1 for m in alle if m[6] == "Abgelaufen")
    defekt     = sum(1 for m in alle if m[6] == "Defekt")
    return gesamt, gueltig, bald, abgelaufen, defekt


def ablaufende_messmittel_laden():
    alle = alle_messmittel_laden()
    abgelaufen   = [m for m in alle if m[6] == "Abgelaufen"]
    bald_faellig = [m for m in alle if m[6] == "Bald fällig"]
    return abgelaufen, bald_faellig

def bestehende_messmittel_kategorisieren():
    """Kategorisiert alle Messmittel ohne Kategorie automatisch."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT messmittel_nr, bezeichnung
        FROM messmittel
        WHERE kategorie IS NULL OR kategorie = '' OR kategorie = '—'
    """)
    ohne_kategorie = cursor.fetchall()

    for nr, bezeichnung in ohne_kategorie:
        kategorie, intervall = kategorie_erkennen(bezeichnung)
        if kategorie:
            cursor.execute("""
                UPDATE messmittel SET kategorie = ?, intervall_monate = ?
                WHERE messmittel_nr = ?
            """, (kategorie, intervall, nr))

    conn.commit()
    conn.close()

# ─────────────────────────────────────────
#  KALIBRIERHISTORIE
# ─────────────────────────────────────────
def kalibrierung_eintragen(messmittel_nr, datum, ergebnis,
                           zertifikat_nr="", benutzer_kuerzel="",
                           notizen="", quelle="manuell"):
    """Trägt eine Kalibrierung in die Historie ein."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO kalibrierhistorie
            (messmittel_nr, datum, ergebnis, zertifikat_nr,
             benutzer_kuerzel, notizen, quelle)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (messmittel_nr, datum, ergebnis, zertifikat_nr,
            benutzer_kuerzel, notizen, quelle))
    conn.commit()
    conn.close()


def kalibrierhistorie_laden(messmittel_nr):
    """Gibt alle Historieneinträge für ein Messmittel zurück, neueste zuerst."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, datum, ergebnis, zertifikat_nr,
               benutzer_kuerzel, notizen, quelle, erstellt_am
        FROM kalibrierhistorie
        WHERE messmittel_nr = ?
        ORDER BY datum DESC, id DESC
    """, (messmittel_nr,))
    zeilen = cursor.fetchall()
    conn.close()
    return zeilen


def kalibrierhistorie_eintrag_loeschen(eintrag_id):
    """Löscht einen einzelnen Historieneintrag."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM kalibrierhistorie WHERE id = ?", (eintrag_id,))
    conn.commit()
    conn.close()


# ─────────────────────────────────────────
#  BENUTZER
# ─────────────────────────────────────────
def alle_benutzer_laden():
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, kuerzel, rolle, pin, aktiv
        FROM benutzer
        ORDER BY name ASC
    """)
    zeilen = cursor.fetchall()
    conn.close()
    return zeilen


def benutzer_speichern(name, kuerzel, rolle, pin, benutzer_id=None):
    """Legt neuen Benutzer an oder aktualisiert bestehenden."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    if benutzer_id is None:
        cursor.execute("""
            INSERT INTO benutzer (name, kuerzel, rolle, pin)
            VALUES (?, ?, ?, ?)
        """, (name, kuerzel, rolle, pin))
    else:
        cursor.execute("""
            UPDATE benutzer SET name=?, kuerzel=?, rolle=?, pin=?
            WHERE id=?
        """, (name, kuerzel, rolle, pin, benutzer_id))
    conn.commit()
    conn.close()


def benutzer_loeschen(benutzer_id):
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM benutzer WHERE id=?", (benutzer_id,))
    conn.commit()
    conn.close()


def benutzer_pin_pruefen(kuerzel, pin):
    """Gibt True zurück wenn Kürzel + PIN korrekt sind."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id FROM benutzer
        WHERE kuerzel=? AND pin=? AND aktiv=1
    """, (kuerzel, pin))
    ergebnis = cursor.fetchone()
    conn.close()
    return ergebnis is not None


def benutzer_by_kuerzel(kuerzel):
    """Gibt dict mit Benutzerdaten oder None zurück."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, kuerzel, rolle
        FROM benutzer WHERE kuerzel=? AND aktiv=1
    """, (kuerzel,))
    zeile = cursor.fetchone()
    conn.close()
    if zeile:
        return {"id": zeile[0], "name": zeile[1],
                "kuerzel": zeile[2], "rolle": zeile[3]}
    return None


# ─────────────────────────────────────────
#  AKTIONSLOG
# ─────────────────────────────────────────
def aktion_loggen(benutzer_kuerzel, aktion, details=""):
    """Schreibt einen Eintrag in den Aktionslog."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO aktionslog (benutzer_kuerzel, aktion, details)
        VALUES (?, ?, ?)
    """, (benutzer_kuerzel, aktion, details))
    conn.commit()
    conn.close()


def aktionslog_laden(limit=200):
    """Gibt die neuesten Log-Einträge zurück."""
    conn = verbindung_herstellen()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT timestamp, benutzer_kuerzel, aktion, details
        FROM aktionslog
        ORDER BY id DESC
        LIMIT ?
    """, (limit,))
    zeilen = cursor.fetchall()
    conn.close()
    return zeilen


datenbank_initialisieren()
bestehende_messmittel_kategorisieren()