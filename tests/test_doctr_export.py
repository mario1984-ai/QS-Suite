# -*- coding: utf-8 -*-
"""Tests für doctr_export.py (Rendering, Polygone, Drehung, Datensatzlayout)."""
import hashlib
import json
import math
import os
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path.insert(0, ROOT)

import doctr_export as de  # noqa: E402
import zeichnungsgenerator as zg  # noqa: E402


class GeometrieTests(unittest.TestCase):

    def test_bbox_zu_polygon(self):
        poly = de.bbox_zu_polygon([72, 144, 144, 216], 150 / 72)
        erwartet = [[150, 300], [300, 300], [300, 450], [150, 450]]
        for (x, y), (ex, ey) in zip(poly, erwartet):
            self.assertAlmostEqual(x, ex, places=6)
            self.assertAlmostEqual(y, ey, places=6)

    def test_drehung_null(self):
        self.assertEqual(de.punkt_drehen(10, 20, 50, 50, 0.0), (10, 20))

    def test_drehung_passt_zu_pil(self):
        """Ein schwarzer Punkt wird mit PIL gedreht; die berechnete Position muss auf ihm liegen."""
        from PIL import Image
        for winkel in (7.0, -7.0, 1.5):
            img = Image.new("L", (400, 300), 255)
            x, y = 300, 80
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    img.putpixel((x + dx, y + dy), 0)
            gedreht = img.rotate(winkel, expand=False, fillcolor=255)
            nx, ny = de.punkt_drehen(x, y, 200, 150, winkel)
            self.assertLess(gedreht.getpixel((int(round(nx)), int(round(ny)))), 128,
                            f"Winkel {winkel}: Punkt nicht auf dem gedrehten Pixel")

    def test_beschneiden(self):
        poly = de.polygon_beschneiden([[-5, 10], [500, 10], [500, 400], [-5, 400]], 200, 100)
        self.assertEqual(poly, [[0, 10], [199, 10], [199, 99], [0, 99]])


class ExportTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.quelle = os.path.join(cls.tmp.name, "gen")
        zg.main(["--anzahl", "5", "--ausgabe", cls.quelle, "--seed", "900", "--profil", "gemischt"])
        cls.ziel = os.path.join(cls.tmp.name, "ds")
        cls.stat = de.datensatz_exportieren(cls.quelle, cls.ziel, dpi=72, val_anteil=0.2,
                                            klassen="einzel", scan=False, seed=3, leise=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_layout_und_aufteilung(self):
        self.assertEqual(self.stat["splits"]["train"]["bilder"], 4)
        self.assertEqual(self.stat["splits"]["val"]["bilder"], 1)
        for split in ("train", "val"):
            self.assertTrue(os.path.isdir(os.path.join(self.ziel, split, "images")))
            self.assertTrue(os.path.exists(os.path.join(self.ziel, split, "labels.json")))

    def test_labels_format(self):
        with open(os.path.join(self.ziel, "train", "labels.json"), encoding="utf-8") as f:
            labels = json.load(f)
        for name, e in labels.items():
            pfad = os.path.join(self.ziel, "train", "images", name)
            self.assertTrue(os.path.exists(pfad))
            self.assertEqual(hashlib.sha256(open(pfad, "rb").read()).hexdigest(), e["img_hash"])
            w, h = e["img_dimensions"]
            from PIL import Image
            self.assertEqual(Image.open(pfad).size, (w, h))
            self.assertIsInstance(e["polygons"], list)
            self.assertGreater(len(e["polygons"]), 0)
            for poly in e["polygons"]:
                self.assertEqual(len(poly), 4)
                for x, y in poly:
                    self.assertTrue(0 <= x < w and 0 <= y < h, (name, poly))

    def test_polygone_entsprechen_ground_truth(self):
        """Bei 72 dpi sind Pixel = Points: Polygon muss der Ground-Truth-bbox entsprechen."""
        with open(os.path.join(self.ziel, "train", "labels.json"), encoding="utf-8") as f:
            labels = json.load(f)
        name, e = next(iter(labels.items()))
        with open(os.path.join(self.quelle, name[:-4] + ".json"), encoding="utf-8") as f:
            gt = json.load(f)
        relevante = [m for m in gt["masse"] if m.get("pruefrelevant", True)]
        self.assertEqual(len(e["polygons"]), len(relevante))
        for poly, m in zip(e["polygons"], relevante):
            x0, top, x1, bottom = m["bbox"]
            self.assertAlmostEqual(poly[0][0], x0, delta=0.1)
            self.assertAlmostEqual(poly[0][1], top, delta=0.1)
            self.assertAlmostEqual(poly[2][0], x1, delta=0.1)
            self.assertAlmostEqual(poly[2][1], bottom, delta=0.1)

    def test_mehrklassen_und_scan(self):
        ziel = os.path.join(self.tmp.name, "ds_scan")
        stat = de.datensatz_exportieren(self.quelle, ziel, dpi=72, val_anteil=0.0,
                                        klassen="typ", scan=True, seed=5, leise=True)
        self.assertNotIn("val", stat["splits"])
        with open(os.path.join(ziel, "train", "labels.json"), encoding="utf-8") as f:
            labels = json.load(f)
        for name, e in labels.items():
            self.assertIsInstance(e["polygons"], dict)
            for klasse, polys in e["polygons"].items():
                self.assertIn(klasse, zg.KLASSEN)
                w, h = e["img_dimensions"]
                for poly in polys:
                    for x, y in poly:
                        self.assertTrue(0 <= x < w and 0 <= y < h)

    def test_scan_simulation_erhaelt_groesse(self):
        from PIL import Image
        import random
        img = Image.new("RGB", (300, 200), (255, 255, 255))
        out, winkel = de.scan_simulieren(img, random.Random(1))
        self.assertEqual(out.size, (300, 200))
        self.assertEqual(out.mode, "RGB")
        self.assertLessEqual(abs(winkel), 1.5)


if __name__ == "__main__":
    unittest.main()
