# -*- coding: utf-8 -*-
"""
Tests für zeichnungsgenerator.py.
Ausführen (im Repo-Stammverzeichnis):  python -m unittest discover -s tests -v
Benötigt: reportlab, pdfplumber (beides Projektabhängigkeiten).
"""
import json
import os
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path.insert(0, ROOT)

import zeichnungsgenerator as zg  # noqa: E402

FAELLE = [
    ("welle", "einfach", 1),
    ("welle", "schwer", 2),
    ("platte", "normal", 3),
    ("platte", "schwer", 4),
    ("flansch", "normal", 5),
    ("flansch", "einfach", 6),
]


def _chars_in_bbox(chars, bbox, tol=1.5):
    x0, top, x1, bottom = bbox
    return [c for c in chars
            if c["x0"] >= x0 - tol and c["x1"] <= x1 + tol
            and c["top"] >= top - tol and c["bottom"] <= bottom + tol]


class GeneratorTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.faelle = {}
        for typ, profil, seed in FAELLE:
            pfad = os.path.join(cls.tmp.name, f"{typ}_{profil}.pdf")
            cls.faelle[pfad] = zg.zeichnung_erzeugen(pfad, seed, typ, profil)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_dateien_werden_erzeugt(self):
        for pfad in self.faelle:
            basis = os.path.splitext(pfad)[0]
            for ext in (".pdf", ".json", ".txt"):
                self.assertTrue(os.path.exists(basis + ext), basis + ext)
                self.assertGreater(os.path.getsize(basis + ext), 0, basis + ext)

    def test_jedes_bauteil_hat_masse_und_stoerer(self):
        for pfad, gt in self.faelle.items():
            self.assertGreaterEqual(len(gt.masse), 3, pfad)
            self.assertGreaterEqual(len(gt.stoerer), 10, pfad)   # Schriftfeld + Rahmen
            self.assertEqual(gt.bauteil["typ"], os.path.basename(pfad).split("_")[0])

    def test_ids_eindeutig_und_fortlaufend(self):
        for gt in self.faelle.values():
            ids = [m.id for m in gt.masse]
            self.assertEqual(ids, list(range(1, len(ids) + 1)))

    def test_bboxen_innerhalb_der_seite(self):
        for pfad, gt in self.faelle.items():
            pw, ph = gt.seite["breite_pt"], gt.seite["hoehe_pt"]
            for m in gt.masse:
                x0, top, x1, bottom = m.bbox
                self.assertLess(x0, x1, (pfad, m.text))
                self.assertLess(top, bottom, (pfad, m.text))
                self.assertGreaterEqual(x0, 0, (pfad, m.text))
                self.assertGreaterEqual(top, 0, (pfad, m.text))
                self.assertLessEqual(x1, pw, (pfad, m.text))
                self.assertLessEqual(bottom, ph, (pfad, m.text))
                self.assertEqual(m.ankerpunkt, [m.mitte[0], round(bottom, 2)])

    def test_text_steht_wirklich_an_der_bbox(self):
        """Ground-Truth muss zum PDF passen: alle Zeichen des Maßtextes liegen in der Box."""
        import pdfplumber
        for pfad, gt in self.faelle.items():
            with pdfplumber.open(pfad) as pdf:
                chars = pdf.pages[0].chars
            for m in gt.masse:
                innen = _chars_in_bbox(chars, m.bbox)
                gefunden = sorted(c["text"] for c in innen if not c["text"].isspace())
                erwartet = sorted(ch for ch in m.text if not ch.isspace())
                # Box darf zusätzlich Abmaße enthalten → Teilmenge prüfen
                for ch in erwartet:
                    self.assertIn(ch, gefunden, (pfad, m.text, gefunden))
                    gefunden.remove(ch)
            for t in gt.stoerer:
                innen = _chars_in_bbox(chars, t.bbox)
                self.assertTrue(innen, (pfad, "Störer ohne Zeichen", t.text))

    def test_gedrehte_masse_kommen_vor(self):
        gedreht = sum(1 for gt in self.faelle.values() for m in gt.masse if m.ausrichtung == 90)
        self.assertGreater(gedreht, 0)

    def test_toleranztexte_konsistent(self):
        for gt in self.faelle.values():
            for m in gt.masse:
                tol = m.toleranz
                if tol.art == "iso":
                    self.assertIn(tol.klasse, m.text, m)
                elif tol.art == "pm":
                    self.assertIn("±", m.text, m)
                elif tol.art == "abmass":
                    self.assertIn("/", m.anzeige, m)
                if m.typ == "durchmesser":
                    self.assertTrue(m.text.startswith("Ø"), m)
                if m.typ == "gewinde":
                    self.assertTrue(m.text.startswith("M"), m)
                if m.typ == "fase":
                    self.assertIn("x45°", m.text, m)

    def test_dezimaltrenner(self):
        for gt in self.faelle.values():
            falsch = "." if gt.dezimaltrenner == "," else ","
            for m in gt.masse:
                if m.typ in ("laenge", "durchmesser", "radius", "rauheit"):
                    self.assertNotIn(falsch, m.text, (gt.dezimaltrenner, m.text))

    def test_yolo_labels(self):
        for pfad, gt in self.faelle.items():
            with open(os.path.splitext(pfad)[0] + ".txt", encoding="utf-8") as f:
                zeilen = [z for z in f.read().splitlines() if z.strip()]
            self.assertEqual(len(zeilen), len(gt.masse) + 1)   # + Schriftfeld
            for z in zeilen:
                teile = z.split()
                self.assertEqual(len(teile), 5)
                klasse = int(teile[0])
                self.assertTrue(0 <= klasse < len(zg.KLASSEN))
                for v in map(float, teile[1:]):
                    self.assertTrue(0.0 <= v <= 1.0, z)

    def test_json_ist_vollstaendig(self):
        for pfad in self.faelle:
            with open(os.path.splitext(pfad)[0] + ".json", encoding="utf-8") as f:
                d = json.load(f)
            for key in ("version", "seed", "datei", "profil", "seite", "bauteil", "dezimaltrenner",
                        "schriftfeld_layout", "schriftfeld_bbox", "zeichenflaeche_bbox",
                        "masse", "stoerer", "neutral"):
                self.assertIn(key, d)
            self.assertEqual(d["datei"], os.path.basename(pfad))

    def test_determinismus(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            p1 = os.path.join(d1, "x.pdf")
            p2 = os.path.join(d2, "x.pdf")
            gt1 = zg.zeichnung_erzeugen(p1, 4711, "zufall", "normal")
            gt2 = zg.zeichnung_erzeugen(p2, 4711, "zufall", "normal")
            self.assertEqual(zg.asdict(gt1), zg.asdict(gt2))
            with open(p1, "rb") as f1, open(p2, "rb") as f2:
                self.assertEqual(f1.read(), f2.read(), "PDF-Bytes müssen bei gleichem Seed identisch sein")
            gt3 = zg.zeichnung_erzeugen(p2, 4712, "zufall", "normal")
            self.assertNotEqual(zg.asdict(gt1)["masse"], zg.asdict(gt3)["masse"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            rc = zg.main(["--anzahl", "3", "--ausgabe", d, "--seed", "7", "--profil", "gemischt"])
            self.assertEqual(rc, 0)
            with open(os.path.join(d, "manifest.json"), encoding="utf-8") as f:
                man = json.load(f)
            self.assertEqual(len(man["zeichnungen"]), 3)
            self.assertEqual(man["klassen"], zg.KLASSEN)
            self.assertTrue(os.path.exists(os.path.join(d, "klassen.txt")))
            self.assertTrue(os.path.exists(os.path.join(d, "zeichnung_0003.pdf")))


class FormatTests(unittest.TestCase):

    def _z(self, dez=","):
        import random
        z = zg.Zeichnung.__new__(zg.Zeichnung)
        z.dez = dez
        z.rnd = random.Random(0)
        return z

    def test_fmt(self):
        z = self._z(",")
        self.assertEqual(z.fmt(40), "40")
        self.assertEqual(z.fmt(40.5), "40,5")
        self.assertEqual(z.fmt(0.02), "0,02")
        self.assertEqual(z.fmt(1.25, 2), "1,25")
        self.assertEqual(self._z(".").fmt(0.1), "0.1")

    def test_vorzeichen(self):
        z = self._z(",")
        self.assertEqual(z._vorz(0.0), "0")
        self.assertEqual(z._vorz(0.025), "+0,025")
        self.assertEqual(z._vorz(-0.1), "-0,1")

    def test_masstext(self):
        z = self._z(",")
        self.assertEqual(z._masstext("Ø", 40, zg.Toleranz("iso", klasse="H7")), ("Ø40 H7", "Ø40 H7"))
        self.assertEqual(z._masstext("", 25, zg.Toleranz("abmass", oben=0.2, unten=0.0)), ("25", "25 +0,2/0"))
        haupt, anzeige = z._masstext("", 25, zg.Toleranz("pm", plus_minus=0.1))
        self.assertIn("±0,1", haupt)
        self.assertEqual(haupt, anzeige)


if __name__ == "__main__":
    unittest.main()
