# Plan: Maßerkennung auf technischen Zeichnungen — Ist-Analyse, Zielbild, Trainings-Workflow

Stand: 2026-09-22 · Branch `claude/chat-fable-drawing-generator-631dnw`

> Hinweis zur Entstehung: Der vorherige Chatverlauf war in dieser Sitzung nicht verfügbar.
> Dieses Dokument rekonstruiert das Vorhaben aus dem Repository-Stand (Initial-Commit) und aus
> dem Artefakt „Maßkontrolle“ vom 16.09.2026 (docTR-Bewertung, siehe §4.5). Das lokale Projekt
> `C:\Python\QS-Suite` (Viewer, OCR, docTR-Training) liegt nicht im GitHub-Repo; Absprachen
> von dort bitte hier nachtragen.

---

## 1. Worum es geht

QS-Suite hat zwei Module, die aus Zeichnungs-PDFs Maße ziehen:

| Modul | Funktion | Ergebnis |
|---|---|---|
| `zeichnungsstempel.py` | „Auto-Stempel“: erkennt Maßzahlen und setzt nummerierte Prüfstempel (Ballons) auf die Zeichnung | Positionen + Nummern |
| `pruefberichte.py` | Liest Maße aus PDF/Word und erzeugt einen Prüfbericht (HTML oder Word-Vorlage/EMPB) | Liste „Maß 1..n“ mit Nennmaß/Toleranz |

Beides basiert auf einer Regel-Heuristik über `pdfplumber`-Wörtern, die auf **einer** Pro/ENGINEER-Zeichnung
(„Lagernabe“, 34/34 Treffer) entwickelt wurde. Ziel des Vorhabens: die Erkennung robust für beliebige
Zeichnungen machen, messbar und trainierbar — deshalb der Zeichnungsgenerator.

---

## 2. Ist-Analyse des gesamten Ablaufs

### 2.1 Ablauf heute

```
PDF ──► zeichnungsstempel: stempel_automatisch_erkennen()  ──► Stempel 1..n auf Zeichnung ──► PDF/Druck
PDF ──► pruefberichte: pdf_text_lesen() ──► _masse_aus_zeichnung() ──► masse_aus_text_extrahieren()
        ──► MasseBearbeitenDialog ──► HTML-Bericht  oder  vorlage_befuellen() (EMPB .docx)
```

Die beiden Pfade sind **unabhängig** voneinander: zwei Kopien fast gleicher Heuristik, zweimal eigene
Nummerierung. Die Stempelnummer auf der Zeichnung und „Maß i“ im Prüfbericht stimmen nur zufällig überein.

### 2.2 Befunde

| Nr. | Befund | Schwere | Status |
|---|---|---|---|
| B1 | `zeichnungsstempel.py` begann mit eingefügtem Fremdcode; dadurch stand `import sys` in einem Kommentar → `NameError` beim Import → **Hauptfenster startet nicht** (main.py importiert das Modul unbedingt) | kritisch | **behoben** (Kopf bereinigt) |
| B2 | Erkennung doppelt implementiert (`zeichnungsstempel` + `pruefberichte._masse_aus_zeichnung`), Nummern Bericht ≠ Stempel | hoch | Zielbild §3, Stufe 1 |
| B3 | Heuristik auf Lagernabe überangepasst: feste Ausschlusszonen in Prozent der Seite, Wortliste `IMMER_NEIN` mit `'Hamburg'`, `'Lagernabe'`, `'01'`, `'08'`, `'57'` … | hoch | messbar gemacht (§4), Stufe 1 |
| B4 | `pruefberichte._masse_aus_zeichnung`: Zeile `if i in ra_gebruikt if False else … : continue` war immer `False`; Ra-Partnerwerte wurden doppelt aufgenommen | mittel | **behoben** |
| B5 | `pruefberichte.py` `MASS_REGEX`: zwei doppelt escapte Muster (`r'^\\d+…'`) können nie matchen (tote Einträge, harmlos) | niedrig | offen, kosmetisch |
| B6 | Gedrehte Maßtexte (DIN-üblich bei vertikalen Maßen) werden nur zu ~35 % gefunden (Messung §4) | hoch | Stufe 1 |
| B7 | Fehlalarme in Rauheitslegende und Schriftfeld, sobald das Layout vom Lagernabe-Layout abweicht (Messung §4) | hoch | Stufe 1 |
| B8 | Erkennung war nur mit PyQt6 importierbar → nicht testbar, nicht per CLI auswertbar | mittel | **behoben**: `masserkennung.py` (Qt-frei) |
| B9 | Keine Tests, kein Datensatz, keine Kennzahl | hoch | **behoben**: Generator, Eval, docTR-Export, 37 Unit-Tests |
| B10 | `Stempel` trug keinen Text → Bericht konnte den Stempel nicht mit einem Maß verknüpfen | mittel | **behoben**: `Stempel.text` (optional, rückwärtskompatibel) |
| B11 | `modul_1_messmittel.schicht2_ki_erkennung` (Kalibrierscheine) nutzt `anthropic`-Client mit `claude-sonnet-4-6`; kein Key-Handling in der GUI, `anthropic` ist nur im Build gelistet | niedrig (anderes Modul) | Hinweis: aktuelle Modell-IDs sind `claude-sonnet-5` / `claude-opus-5`; bei Umstellung Modell-Doku prüfen |
| B12 | `QS-Suite.spec`, `ANLEITUNG` kannten das neue Modul nicht | — | **behoben** (Datei + hiddenimport ergänzt) |

Verifikation B1: Import mit Qt-Stubs vor der Änderung → `NameError: name 'sys' is not defined`; nach der Änderung → Import OK.

---

## 3. Zielbild

```
                     ┌──────────────────────────────┐
PDF ───────────────► │ masserkennung.py (Qt-frei)   │ ──► Liste[Mass]: text, typ, nennmass, toleranz,
                     │  1 Kandidaten (Wörter+Zeichen)│      bbox (PDF-Points), ausrichtung, konfidenz
                     │  2 Zusammenführen (Ø40+H7+Abmaße)
                     │  3 Klassifizieren (Regel/Modell)
                     │  4 Deduplizieren, Nummerieren │
                     └──────────────┬───────────────┘
                                    │  eine Quelle der Wahrheit
             ┌──────────────────────┼─────────────────────────┐
             ▼                      ▼                         ▼
   zeichnungsstempel           pruefberichte             Export/JSON
   Ballons 1..n (manuell        Zeilen 1..n mit           (Ground-Truth aus
   korrigierbar)                gleicher Nummer           Nutzerkorrekturen)
```

Grundsätze:
1. **Eine Erkennung, ein Nummernkreis.** Der Prüfbericht übernimmt die Stempelliste (nach manueller Korrektur), nicht eine zweite Erkennung.
2. **Layout-Erkennung statt fester Zonen.** Schriftfeld und Rahmen werden aus den Linien/Rechtecken der Seite (`page.rects`, `page.lines`) bestimmt, nicht aus Prozentwerten.
3. **Messen vor Ändern.** Jede Änderung an der Heuristik läuft gegen den synthetischen Datensatz (`zeichnungs_eval.py`) und gegen die echten Referenz-PDFs (Lagernabe 34/34).
4. **Manuelle Korrekturen werden zu Trainingsdaten.** Das Stempel-Modul exportiert die korrigierte Liste im selben JSON-Format wie der Generator.

---

## 4. Was jetzt existiert: Generator, Eval, Basislinie

### 4.1 `zeichnungsgenerator.py`

Erzeugt DIN-nahe Zeichnungen als **Vektor-PDF mit echtem Text** (reportlab, bereits Projektabhängigkeit) plus Ground-Truth:

- Bauteile: Stufenwelle, Lochplatte (mit Seitenansicht), Flansch (Vorderansicht + Schnitt A-A)
- Maßarten: Länge, Ø, R, Fase `1x45°`, Gewinde `M20x1,5`, Winkel, `Ra`, Form-/Lagetoleranzrahmen, Lochbild `4x Ø8,5`
- Toleranzen: ISO-Klassen (`H7`, `h6`, `P9`…), `±`, Abmaß-Stapel `+0,2 / 0` in kleiner Schrift
- Texte horizontal **und um 90° gedreht** (DIN-üblich), Fonts Helvetica/Bold/Courier/Times, 1,8–5 mm Schrifthöhe
- Störer wie in echten Zeichnungen: Rahmen-Feldeinteilung (A, B, 1, 2 …), Schriftfeld in 4 Layouts (ISO 7200, DIN 6771, Streifen, oben rechts), Änderungstabelle (`01`, `08`, Daten), Rauheitslegende, Hinweistexte, `A-A`
- Dezimaltrenner `,` oder `.`, Profile `einfach / normal / schwer`, Formate A4/A3 quer
- Determinismus: gleicher Seed ⇒ byte-identisches PDF und identische JSON

Ausgabe je Zeichnung: `.pdf`, `.json` (Maße mit bbox in PDF-Points, Störer, neutrale Texte, Schriftfeld-Box), `.txt` (YOLO-Labels, 10 Klassen), dazu `manifest.json`, `klassen.txt`. Optional `--png` über pdf2image/Poppler (wie in QS-Suite).

```
python zeichnungsgenerator.py --anzahl 200 --ausgabe training --seed 42
python zeichnungsgenerator.py --anzahl 20 --typ welle --profil schwer --png --dpi 150
```

### 4.2 `zeichnungs_eval.py`

Führt einen Erkenner (Standard `masserkennung.stempel_automatisch_erkennen`, alternativ `--erkenner modul:funktion`)
über den Ordner, ordnet Stempel per Ankerpunkt-in-Box zu und berichtet Präzision/Recall/F1 gesamt, nach Maßtyp,
Ausrichtung, Bauteil, Profil, Schriftfeld-Layout und Font; Fehlalarme nach Störer-Kategorie. `--details`, `--json`, `--min-f1` (CI-Gate).

### 4.3 Basislinie der bestehenden Heuristik (60 Zeichnungen, Seed 100, 658 Maße)

| Kennzahl | Wert |
|---|---|
| Präzision / Recall / F1 gesamt | 0,78 / 0,76 / **0,77** |
| Recall horizontal (0°) | 0,84 |
| Recall gedreht (90°) | **0,35** |
| Recall Ø-Maße | 0,59 (fast alle Verluste gedreht) |
| Recall Gewinde | 0,33 |
| Recall Länge / Fase / Winkel / Ra | 0,82 / 0,92 / 0,94 / 0,91 |
| Fehlalarme | 130 auf Störern: Rauheitslegende 71, Schriftfeld 51, Änderungstabelle 8; 0 sonstige |
| Schriftfeld oben rechts | F1 0,70 (Ausschlusszonen greifen nicht) |

Reproduzieren:
```
python zeichnungsgenerator.py --anzahl 60 --ausgabe training --seed 100
python zeichnungs_eval.py training --details
```

Wichtig: Synthetik ist nicht die Realität (Fonts, CAD-Textexport wie `(cid:1)`, gespiegelte Zeichen bei Pro/E).
Die Basislinie zeigt strukturelle Schwächen, ersetzt aber keine echten Referenz-PDFs.

### 4.4 `doctr_export.py` — Trainingsdatensatz für docTR

Wandelt die Generator-Ausgabe in das Format von `doctr.datasets.DetectionDataset` um
(`images/` + `labels.json` mit `img_dimensions`, `img_hash` = SHA256, `polygons` als absolute
Pixel-Vierecke; wahlweise Mehrklassen-Dict nach Maßtyp). Es werden **nur Prüfmaße** markiert,
alles andere (Schriftfeld, Rahmen, Legende, Hinweise) bleibt unmarkiert und wirkt als Negativbeispiel.

```
python zeichnungsgenerator.py --anzahl 400 --ausgabe training --seed 42
python doctr_export.py training --ausgabe doctr_ds --dpi 150 --val-anteil 0.2 --scan
python references/detection/train_pytorch.py db_resnet50 --train_path doctr_ds/train --val_path doctr_ds/val --epochs 5 --pretrained
```

`--scan` simuliert Scans (Graustufen, Drehung ±1,5°, Unschärfe, Rauschen, Kontrast, JPEG) und dreht
die Polygone mit; die Drehung ist gegen `PIL.Image.rotate` getestet. Rendering über pypdfium2
(bereits als pdfplumber-Abhängigkeit im Projekt) oder pdf2image.

Format-Quelle: docTR `references/detection/README.md` (Stand 09/2026). Ich bin mir bei der Reihenfolge in
`img_dimensions` (dort als Breite, Höhe beschrieben) nicht zu 100 % sicher; `DetectionDataset` wertet das Feld
nach dem Quelltext nicht aus, nur `polygons`. Bitte beim ersten Training gegen die installierte docTR-Version verifizieren.

### 4.5 Befund aus der docTR-Bewertung vom 16.09.2026 („Maßkontrolle“)

docTR `db_resnet50`, trainiert mit **Ersatzlabels** (Pseudo-Labels) auf 70 echten Scans, 80 Ausschnitte bewertet:

| Bewertung | Anzahl |
|---|---|
| gut (Box auf einem Maß) | 12 |
| schlecht | 68 |
| unklar | 0 |

Gesamteindruck laut Bewertung: „Sehr viele Bereiche gerahmt, die keine Maße sind oder in Schriftfeldern hängen.“
Kein Zusammenhang zwischen Vertrauenswert und Qualität erkennbar (schlechte Boxen bei 0,3 wie bei 0,7).

Ursache aus Sicht der Trainingsdaten: Ersatzlabels aus einem allgemeinen Textdetektor markieren **jeden Text**.
Das Modell lernt damit „Text finden“, nicht „Maß finden“. Genau hier setzt der Generator an: exakte Maß-Labels,
Schriftfeld und Legende als Negativbeispiele, in beliebiger Menge.

Empfohlener Datenmix für die nächste Trainingsrunde:
1. Synthetisch (Generator, `--scan`): 300–500 Blätter, alle Bauteiltypen und Profile.
2. Echte Scans: nur die 12 als „gut“ bewerteten Boxen plus manuell ergänzte Maße auf 5–10 Blättern
   (Ground-Truth im Generator-JSON-Format, dann derselbe Export). Schlechte Ersatzlabels raus.
3. Validierung ausschließlich auf echten, handgeprüften Blättern; Kennzahl ist der Anteil Boxen auf Maßen,
   nicht der docTR-interne Textdetektions-Score.
4. Danach erneut „Maßkontrolle“ mit derselben Stichprobenlogik (über Vertrauen gestreut, dichte und dünne Blätter).

---

## 5. Stufenplan

### Stufe 0 — Fundament (erledigt in diesem Branch)
- [x] B1 Import-Absturz, B4, B8, B10, B12 behoben
- [x] Generator, Eval, Tests (`python -m unittest discover -s tests -v`)

### Stufe 1 — Heuristik datengetrieben härten (Aufwand ca. 2–3 Tage)
Ziel: F1 ≥ 0,90 auf dem synthetischen Set **und** unverändert 34/34 auf Lagernabe.
1. **Schriftfeld/Legende aus Geometrie erkennen**: größte Rechteck-Gruppe am unteren/oberen Rand mit vielen kurzen Texten → Ausschlusszone; Rauheitslegende über `Ra`-Wörter in Klammern nahe dem Schriftfeld. Ersetzt die Prozentzonen (B3, B7).
2. **Gedrehte Wörter über `upright`-Flag** der pdfplumber-Zeichen clustern (statt `round(x0/8)`), Leserichtung beider Rotationen berücksichtigen (B6). Der Generator liefert dafür die Ground-Truth mit `ausrichtung: 90`.
3. **Tokens zusammenführen**: `Ø40` + `H7` + Abmaß-Stapel → ein Maß mit `nennmass`, `toleranz` (nutzt die Parser aus `pruefberichte.masse_aus_text_extrahieren`).
4. `IMMER_NEIN`-Wortliste durch Muster ersetzen (Wörter mit ≥ 4 Buchstaben ohne Maßform, Datumsmuster, Zeichnungsnummern) — die generischen Störer sind im Generator abgedeckt.
5. Regressionsschutz: Schwellwert in `tests/test_masserkennung.py` anheben, `zeichnungs_eval.py --min-f1` in einen CI-Lauf (GitHub Actions: `pip install pdfplumber reportlab`, `python -m unittest`, Eval auf 40 Zeichnungen).
6. **Lagernabe-PDF** (und weitere echte Zeichnungen) als Referenz mit manuell geprüfter JSON-Ground-Truth ablegen (nicht im öffentlichen Repo, falls vertraulich → lokaler Ordner `referenz/`, in `.gitignore`).

### Stufe 2 — Ablauf zusammenführen (Aufwand ca. 2 Tage)
1. `pruefberichte.pdf_text_lesen` ruft `masserkennung` auf statt `_masse_aus_zeichnung` (B2).
2. Stempel-Modul: Button „Prüfbericht aus Stempeln“ → übergibt die korrigierte Stempelliste (Nummer, Text, Nennmaß, Toleranz) an `PruefberichteSeite`; die Nummern im EMPB entsprechen den Ballons.
3. Export der korrigierten Liste als Generator-kompatibles JSON („Korrektur wird Trainingsdatum“).

### Stufe 3 — Klassifikator statt Regelwerk (optional, Aufwand ca. 3 Tage)
- Merkmale je Textkandidat: Textmuster (Regex-Klasse), Position relativ zu Schriftfeld/Zeichenfläche, Schriftgröße, `upright`, Abstand zu nächster Linie/Pfeilspitze, Nachbarwörter.
- Modell: kleiner Entscheidungsbaum oder logistische Regression, trainiert auf Generator-Ground-Truth (Labels kostenlos) + Referenz-PDFs.
- Ohne externe Bibliothek machbar (Entscheidungsbaum in reinem Python); mit **scikit-learn (BSD)** deutlich komfortabler → **Freigabe nötig**.

### Stufe 4 — Scan-Zeichnungen mit docTR (läuft bereits im lokalen Projekt)
- docTR (Apache 2.0) `db_resnet50` ist gesetzt; `doctr_export.py` liefert den Datensatz, Datenmix siehe §4.5.
- Ablauf: Generator → Export mit `--scan` → Training (Referenzskript) → Bewertung „Maßkontrolle“ auf echten Scans → Korrekturen als Ground-Truth zurück in den Datenmix.
- Nach der Detektion bleibt der Text zu lesen (docTR-Recognition oder Tesseract, bereits im Projekt) und mit den Parsern aus `pruefberichte.masse_aus_text_extrahieren` in Nennmaß/Toleranz zu zerlegen; die Eval (`zeichnungs_eval.py`) nimmt jeden Erkenner mit `x_pdf/y_pdf`, also auch einen docTR-Wrapper (Pixel ÷ Skala).
- Lizenzhinweis: `ultralytics` (YOLO) wäre **AGPL-3.0** und bleibt außen vor; YOLO-Labels werden nur als neutrales Austauschformat erzeugt.

---

## 6. Prüfablauf (Definition of Done je Änderung)

1. `python -m unittest discover -s tests -v` grün.
2. `python zeichnungs_eval.py training --min-f1 <aktueller Wert>` nicht schlechter; `--details` auf Regressionen sichten.
3. Referenz-PDFs (Lagernabe): Treffer unverändert.
4. Windows-Build: `build.bat` → Installer → Stempel-Modul öffnen, Auto-Stempel, PDF speichern, Prüfbericht erzeugen.
5. Ergebnis-JSON der Eval im Branch-Kommentar/PR festhalten.

Testumgebung ohne Windows: `pip install pdfplumber reportlab` reicht für Generator, Eval und Tests (kein Qt, kein Poppler nötig; `--png` benötigt Poppler).

---

## 7. Offene Fragen an dich

1. **Lagernabe-PDF und weitere echte Zeichnungen** als Referenz bereitstellen? (lokal oder im Repo — Vertraulichkeit?)
2. Soll der Prüfbericht künftig **die Stempelnummern übernehmen** (Stufe 2, Punkt 2)? Das ändert den bisherigen Ablauf im Prüfbericht-Modul.
3. **scikit-learn** (BSD) für Stufe 3 freigeben, oder rein Standardbibliothek?
4. Ist ein Detektor auf Bildern (Stufe 4) überhaupt nötig, d. h. kommen **gescannte** Zeichnungen vor, oder immer CAD-PDFs mit Text?
5. Welche Toleranzen/Feature-Arten fehlen im Generator für deine typischen Teile (z. B. Freistiche DIN 509, Passfedernuten, Kegel, Zentrierbohrungen, Kernlochangaben)?
6. Die Planung vom 21.09. (gestern Abend) liegt mir nicht vor. Bitte die Kernpunkte hier einfügen oder die
   lokale Planungsdatei aus `C:\Python\QS-Suite` ins Repo legen, damit Generator und Export daran ausgerichtet werden.
7. Welche docTR-Version und welches Trainingsskript (PyTorch/TensorFlow) sind lokal im Einsatz? Davon hängt ab, ob
   `img_dimensions` als (Breite, Höhe) oder (Höhe, Breite) erwartet wird.
