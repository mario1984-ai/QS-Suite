# -*- coding: utf-8 -*-
"""
doctr_export.py — Generator-Ausgabe → docTR-Textdetektions-Datensatz
=====================================================================

Wandelt die Zeichnungen aus zeichnungsgenerator.py (PDF + Ground-Truth-JSON)
in das Datensatzformat von docTR (DetectionDataset) um:

    <ausgabe>/train/images/*.png      gerenderte Seiten
    <ausgabe>/train/labels.json       {"bild.png": {"img_dimensions": [w, h],
                                                    "img_hash": "<sha256>",
                                                    "polygons": [[[x,y],[x,y],[x,y],[x,y]], ...]}}
    <ausgabe>/val/...                 gleiches Layout (Anteil --val-anteil)

Wesentlicher Unterschied zu einer OCR-Textdetektion: Es werden **nur Prüfmaße**
als Polygone ausgegeben. Schriftfeld, Rahmen, Legenden und Hinweise bleiben
unmarkiert und wirken damit als Negativbeispiele. Genau das fehlte den
"Ersatzlabels" aus der ersten docTR-Runde (Rahmen auf Nicht-Maßen, Schriftfeld).

Scan-Simulation (--scan): Graustufen, leichte Drehung, Unschärfe, Rauschen,
Helligkeits-/Kontrastschwankung und JPEG-Artefakte, damit das Modell die
Domäne der echten Scans sieht. Polygone werden bei Drehung mitgedreht.

Training (docTR-Referenzskript, PyTorch):
    python references/detection/train_pytorch.py db_resnet50 \
        --train_path <ausgabe>/train --val_path <ausgabe>/val --epochs 5 --pretrained

Aufruf:
    python doctr_export.py training --ausgabe doctr_ds --dpi 150 --val-anteil 0.2 --scan

Abhängigkeiten: Pillow (Projektabhängigkeit); Rendering über pypdfium2 (Abhängigkeit
von pdfplumber, bereits im Projekt) oder ersatzweise pdf2image + Poppler.
"""
import argparse
import glob
import hashlib
import json
import math
import os
import random
import sys
from typing import Dict, List, Optional, Tuple

Punkt = Tuple[float, float]
Polygon = List[List[float]]


# ─────────────────────────────────────────
#  RENDERING
# ─────────────────────────────────────────
def seite_rendern(pdf_pfad: str, dpi: int):
    """Erste Seite als PIL-Bild (RGB). Bevorzugt pypdfium2, sonst pdf2image."""
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(pdf_pfad)
        try:
            bild = pdf[0].render(scale=dpi / 72.0).to_pil().convert("RGB")
        finally:
            pdf.close()
        return bild
    except ImportError:
        pass
    from pdf2image import convert_from_path  # Poppler nötig
    poppler = os.environ.get("POPPLER_PATH")
    bilder = convert_from_path(pdf_pfad, dpi=dpi, poppler_path=poppler) if poppler \
        else convert_from_path(pdf_pfad, dpi=dpi)
    return bilder[0].convert("RGB")


# ─────────────────────────────────────────
#  GEOMETRIE
# ─────────────────────────────────────────
def bbox_zu_polygon(bbox: List[float], skala: float) -> Polygon:
    """[x0, top, x1, bottom] in PDF-Points → 4-Punkt-Polygon in Pixeln (im Uhrzeigersinn ab oben links)."""
    x0, top, x1, bottom = (v * skala for v in bbox)
    return [[x0, top], [x1, top], [x1, bottom], [x0, bottom]]


def punkt_drehen(x: float, y: float, cx: float, cy: float, winkel_grad: float) -> Punkt:
    """
    Dreht einen Bildpunkt um das Zentrum so, wie PIL.Image.rotate(winkel_grad) das Bild dreht
    (positiver Winkel = gegen den Uhrzeigersinn auf dem Bildschirm, y-Achse zeigt nach unten).
    """
    t = math.radians(winkel_grad)
    dx, dy = x - cx, y - cy
    return (cx + dx * math.cos(t) + dy * math.sin(t),
            cy - dx * math.sin(t) + dy * math.cos(t))


def polygon_drehen(poly: Polygon, cx: float, cy: float, winkel_grad: float) -> Polygon:
    return [list(punkt_drehen(x, y, cx, cy, winkel_grad)) for x, y in poly]


def polygon_beschneiden(poly: Polygon, breite: int, hoehe: int) -> Polygon:
    return [[min(max(x, 0.0), breite - 1.0), min(max(y, 0.0), hoehe - 1.0)] for x, y in poly]


# ─────────────────────────────────────────
#  SCAN-SIMULATION
# ─────────────────────────────────────────
def scan_simulieren(bild, rnd: random.Random, staerke: float = 1.0):
    """
    Macht aus dem sauberen Rendering ein scan-ähnliches Bild. Liefert (bild, drehwinkel).
    Nur Pillow. Größe bleibt erhalten (Drehung ohne expand, weißer Rand).
    """
    from PIL import Image, ImageChops, ImageEnhance, ImageFilter

    winkel = rnd.uniform(-1.5, 1.5) * staerke
    bild = bild.rotate(winkel, resample=Image.BICUBIC, expand=False, fillcolor=(255, 255, 255))

    # Graustufen wie ein SW-Scanner, danach wieder RGB (docTR erwartet 3 Kanäle)
    grau = bild.convert("L")
    grau = ImageEnhance.Contrast(grau).enhance(rnd.uniform(0.75, 1.25))
    grau = ImageEnhance.Brightness(grau).enhance(rnd.uniform(0.9, 1.1))
    if rnd.random() < 0.7:
        grau = grau.filter(ImageFilter.GaussianBlur(radius=rnd.uniform(0.2, 0.9) * staerke))
    if rnd.random() < 0.8:
        rauschen = Image.effect_noise(grau.size, rnd.uniform(6, 22) * staerke)
        grau = ImageChops.blend(grau, rauschen, rnd.uniform(0.05, 0.18))
    if rnd.random() < 0.5:  # leichte Schwelle wie beim Binarisieren mancher Scanner
        schwelle = rnd.randint(150, 200)
        grau = grau.point(lambda v, s=schwelle: 255 if v > s else (v if v < s - 60 else int(v * 0.6)))
    bild = grau.convert("RGB")

    # JPEG-Artefakte über einen Zwischenspeicher
    if rnd.random() < 0.7:
        import io
        puffer = io.BytesIO()
        bild.save(puffer, "JPEG", quality=rnd.randint(45, 85))
        puffer.seek(0)
        bild = Image.open(puffer).convert("RGB")
    return bild, winkel


# ─────────────────────────────────────────
#  EXPORT
# ─────────────────────────────────────────
def sha256_datei(pfad: str) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def eintrag_erzeugen(pdf_pfad: str, gt: dict, ziel_png: str, dpi: int, klassen: str,
                     scan: bool, rnd: random.Random, nur_pruefrelevant: bool = True) -> dict:
    """Rendert eine Zeichnung, schreibt das PNG und liefert den labels.json-Eintrag."""
    bild = seite_rendern(pdf_pfad, dpi)
    skala = dpi / 72.0
    breite, hoehe = bild.size

    winkel = 0.0
    if scan:
        bild, winkel = scan_simulieren(bild, rnd)
    cx, cy = breite / 2.0, hoehe / 2.0

    polygone: Dict[str, List[Polygon]] = {}
    for m in gt["masse"]:
        if nur_pruefrelevant and not m.get("pruefrelevant", True):
            continue
        poly = bbox_zu_polygon(m["bbox"], skala)
        if winkel:
            poly = polygon_drehen(poly, cx, cy, winkel)
        poly = polygon_beschneiden(poly, breite, hoehe)
        poly = [[round(x, 1), round(y, 1)] for x, y in poly]
        klasse = m["typ"] if klassen == "typ" else "mass"
        polygone.setdefault(klasse, []).append(poly)

    bild.save(ziel_png, "PNG")
    eintrag = {
        "img_dimensions": [breite, hoehe],
        "img_hash": sha256_datei(ziel_png),
        "polygons": polygone if klassen == "typ" else polygone.get("mass", []),
    }
    return eintrag


def datensatz_exportieren(quelle: str, ausgabe: str, dpi: int = 150, val_anteil: float = 0.2,
                          klassen: str = "einzel", scan: bool = False, seed: int = 1,
                          nur_pruefrelevant: bool = True, leise: bool = False) -> dict:
    pdfs = sorted(glob.glob(os.path.join(quelle, "*.pdf")))
    paare = [(p, os.path.splitext(p)[0] + ".json") for p in pdfs]
    paare = [(p, j) for p, j in paare if os.path.exists(j)]
    if not paare:
        raise SystemExit(f"Keine PDF/JSON-Paare in {quelle}")

    rnd = random.Random(seed)
    reihenfolge = paare[:]
    rnd.shuffle(reihenfolge)
    n_val = int(round(len(reihenfolge) * val_anteil))
    aufteilung = {"val": reihenfolge[:n_val], "train": reihenfolge[n_val:]}

    statistik = {"dpi": dpi, "klassen": klassen, "scan": scan, "seed": seed, "splits": {}}
    for split, liste in aufteilung.items():
        if not liste:
            continue
        ordner_bilder = os.path.join(ausgabe, split, "images")
        os.makedirs(ordner_bilder, exist_ok=True)
        labels: Dict[str, dict] = {}
        n_poly = 0
        for pdf_pfad, json_pfad in liste:
            with open(json_pfad, encoding="utf-8") as f:
                gt = json.load(f)
            name = os.path.splitext(os.path.basename(pdf_pfad))[0] + ".png"
            eintrag = eintrag_erzeugen(pdf_pfad, gt, os.path.join(ordner_bilder, name), dpi,
                                       klassen, scan, rnd, nur_pruefrelevant)
            labels[name] = eintrag
            polys = eintrag["polygons"]
            n_poly += sum(len(v) for v in polys.values()) if isinstance(polys, dict) else len(polys)
            if not leise:
                print(f"{split}/{name}: {eintrag['img_dimensions'][0]}×{eintrag['img_dimensions'][1]} px")
        with open(os.path.join(ausgabe, split, "labels.json"), "w", encoding="utf-8") as f:
            json.dump(labels, f, ensure_ascii=False, indent=1)
        statistik["splits"][split] = {"bilder": len(labels), "polygone": n_poly}
    with open(os.path.join(ausgabe, "export_info.json"), "w", encoding="utf-8") as f:
        json.dump(statistik, f, ensure_ascii=False, indent=2)
    return statistik


def main(argv=None):
    p = argparse.ArgumentParser(description="Generator-Ausgabe in einen docTR-Detektionsdatensatz exportieren.")
    p.add_argument("quelle", help="Ordner mit <name>.pdf + <name>.json (Ausgabe von zeichnungsgenerator.py)")
    p.add_argument("--ausgabe", default="doctr_ds", help="Zielordner (Standard: doctr_ds)")
    p.add_argument("--dpi", type=int, default=150, help="Render-Auflösung (Standard 150)")
    p.add_argument("--val-anteil", type=float, default=0.2, help="Anteil Validierung (Standard 0.2)")
    p.add_argument("--klassen", choices=["einzel", "typ"], default="einzel",
                   help="einzel = eine Klasse 'mass' (Liste), typ = Mehrklassen-Dict nach Maßtyp")
    p.add_argument("--scan", action="store_true", help="Scan-Simulation (Drehung, Rauschen, Unschärfe, JPEG)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--alle-masse", action="store_true", help="auch nicht prüfrelevante Maße markieren")
    p.add_argument("--leise", action="store_true")
    args = p.parse_args(argv)

    stat = datensatz_exportieren(args.quelle, args.ausgabe, args.dpi, args.val_anteil, args.klassen,
                                 args.scan, args.seed, not args.alle_masse, args.leise)
    for split, s in stat["splits"].items():
        print(f"{split}: {s['bilder']} Bilder, {s['polygone']} Polygone")
    print(f"→ {os.path.abspath(args.ausgabe)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
