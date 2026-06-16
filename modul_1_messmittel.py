import os
import pdfplumber
import anthropic
import base64
from pdf2image import convert_from_path


# ─────────────────────────────────────────
#  HILFSFUNKTION: PDF → Bild konvertieren
# ─────────────────────────────────────────
def pdf_zu_bild(pdf_pfad):
    """Konvertiert erste Seite eines PDFs in ein Bild (für OCR/KI)."""
    try:
        bilder = convert_from_path(pdf_pfad, dpi=300)
        if bilder:
            bild_pfad = pdf_pfad.replace(".pdf", "_seite1.png")
            bilder[0].save(bild_pfad, "PNG")
            return bild_pfad
    except Exception as e:
        print(f"Bild-Konvertierung fehlgeschlagen: {e}")
    return None


# ─────────────────────────────────────────
#  SCHICHT 1: Digitales PDF auslesen
# ─────────────────────────────────────────
def schicht1_text_lesen(pdf_pfad):
    """Versucht Text direkt aus PDF zu lesen."""
    try:
        with pdfplumber.open(pdf_pfad) as pdf:
            text = ""
            for seite in pdf.pages:
                seitentext = seite.extract_text()
                if seitentext:
                    text += seitentext + "\n"
            if len(text.strip()) > 50:  # Mindestens 50 Zeichen = echtes PDF
                return text.strip()
    except Exception as e:
        print(f"Schicht 1 fehlgeschlagen: {e}")
    return None


# ─────────────────────────────────────────
#  SCHICHT 2 + 3: KI-Erkennung via Claude
# ─────────────────────────────────────────
def schicht2_ki_erkennung(pdf_pfad, text=None):
    """
    Schickt PDF-Inhalt (Text oder Bild) an Claude API.
    Claude extrahiert die relevanten Felder zuverlässig.
    """
    try:
        client = anthropic.Anthropic()

        # Prompt für Claude
        system_prompt = """Du bist ein Experte für das Auslesen von Kalibrierscheinen.
Extrahiere aus dem folgenden Kalibrierschein diese Felder und antworte NUR mit einem
JSON-Objekt, ohne Erklärungen, ohne Markdown-Backticks:

{
  "messmittel_nr": "...",
  "bezeichnung": "...",
  "messbereich": "...",
  "hersteller": "...",
  "seriennummer": "...",
  "letzte_kalibrierung": "JJJJ-MM-TT",
  "naechste_kalibrierung": "JJJJ-MM-TT",
  "intervall_monate": 12,
  "standort": "..."
}

Wenn ein Feld nicht gefunden wird, setze es auf null.
Datum immer im Format JJJJ-MM-TT.
Bei Intervall: schätze aus den Daten (z.B. 12 für jährlich, 24 für 2-jährlich)."""

        # Wenn Text vorhanden → Text schicken
        if text:
            nachricht = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1000,
                system=system_prompt,
                messages=[{
                    "role": "user",
                    "content": f"Hier ist der Text des Kalibrierscheins:\n\n{text}"
                }]
            )
            return nachricht.content[0].text

        # Sonst → PDF als Bild schicken
        bild_pfad = pdf_zu_bild(pdf_pfad)
        if bild_pfad and os.path.exists(bild_pfad):
            with open(bild_pfad, "rb") as f:
                bild_data = base64.standard_b64encode(f.read()).decode("utf-8")

            nachricht = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1000,
                system=system_prompt,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": bild_data
                            }
                        },
                        {
                            "type": "text",
                            "text": "Bitte lese diesen Kalibrierschein aus."
                        }
                    ]
                }]
            )
            # Temp-Bild aufräumen
            os.remove(bild_pfad)
            return nachricht.content[0].text

    except Exception as e:
        print(f"KI-Erkennung fehlgeschlagen: {e}")
    return None


# ─────────────────────────────────────────
#  HAUPTFUNKTION: PDF vollständig verarbeiten
# ─────────────────────────────────────────
def pdf_verarbeiten(pdf_pfad):
    """
    Verarbeitet ein PDF mit 3 Schichten.
    Gibt ein dict mit den extrahierten Feldern zurück,
    oder None bei Fehler.
    """
    import json

    print(f"Verarbeite: {pdf_pfad}")

    # Schicht 1: Versuche Text direkt zu lesen
    text = schicht1_text_lesen(pdf_pfad)
    if text:
        print("→ Schicht 1 erfolgreich (digitales PDF)")
        rohdaten = schicht2_ki_erkennung(pdf_pfad, text=text)
    else:
        print("→ Schicht 1 fehlgeschlagen, versuche KI mit Bild...")
        rohdaten = schicht2_ki_erkennung(pdf_pfad, text=None)

    if not rohdaten:
        return None, "PDF konnte nicht verarbeitet werden."

    # JSON parsen
    try:
        daten = json.loads(rohdaten)
        print(f"→ Erfolgreich ausgelesen: {daten}")
        return daten, None
    except json.JSONDecodeError as e:
        print(f"JSON-Fehler: {e}\nRohdaten: {rohdaten}")
        return None, "KI-Antwort konnte nicht verarbeitet werden."