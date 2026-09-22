# -*- coding: utf-8 -*-
"""Tests für zeichnungs_eval.py (Zuordnung und Kennzahlen)."""
import os
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path.insert(0, ROOT)

import zeichnungs_eval as ev  # noqa: E402
import zeichnungsgenerator as zg  # noqa: E402


class _S:
    """Minimaler Stempel-Ersatz."""
    def __init__(self, x, y, text=None):
        self.x_pdf, self.y_pdf, self.text = x, y, text


GT = {
    "masse": [
        {"id": 1, "typ": "laenge", "text": "120", "ausrichtung": 0, "bbox": [100, 100, 130, 110]},
        {"id": 2, "typ": "durchmesser", "text": "Ø40 H7", "ausrichtung": 90, "bbox": [200, 50, 210, 90]},
    ],
    "stoerer": [
        {"text": "16MnCr5", "kategorie": "schriftfeld", "bbox": [500, 500, 540, 510]},
    ],
    "neutral": [
        {"text": "A", "kategorie": "bezug", "bbox": [300, 300, 310, 310]},
    ],
}


class ZuordnungTests(unittest.TestCase):

    def test_treffer_und_verpasst(self):
        erg = ev.stempel_zuordnen([_S(115, 110, "120")], GT)
        self.assertEqual(len(erg["treffer"]), 1)
        self.assertEqual(erg["treffer"][0]["id"], 1)
        self.assertEqual(len(erg["verpasst"]), 1)
        self.assertEqual(erg["verpasst"][0]["id"], 2)
        self.assertEqual(erg["fp_stoerer"], [])
        self.assertEqual(erg["fp_sonstig"], [])

    def test_toleranz(self):
        # 5 pt neben der Box → mit Toleranz 6 Treffer, mit Toleranz 2 Fehlalarm
        self.assertEqual(len(ev.stempel_zuordnen([_S(135, 105)], GT, toleranz=6)["treffer"]), 1)
        erg = ev.stempel_zuordnen([_S(135, 105)], GT, toleranz=2)
        self.assertEqual(len(erg["treffer"]), 0)
        self.assertEqual(len(erg["fp_sonstig"]), 1)

    def test_doppelt(self):
        erg = ev.stempel_zuordnen([_S(110, 105), _S(125, 105)], GT)
        self.assertEqual(len(erg["treffer"]), 1)
        self.assertEqual(len(erg["doppelt"]), 1)

    def test_stoerer_und_neutral(self):
        erg = ev.stempel_zuordnen([_S(520, 505, "16MnCr5"), _S(305, 305, "A")], GT)
        self.assertEqual(len(erg["fp_stoerer"]), 1)
        self.assertEqual(erg["fp_stoerer"][0]["kategorie"], "schriftfeld")
        self.assertEqual(len(erg["neutral"]), 1)
        self.assertEqual(erg["fp_sonstig"], [])

    def test_dict_stempel(self):
        erg = ev.stempel_zuordnen([{"x_pdf": 205, "y_pdf": 88, "text": "Ø40"}], GT)
        self.assertEqual(erg["treffer"][0]["id"], 2)


class KennzahlTests(unittest.TestCase):

    def test_zaehler(self):
        z = ev.Zaehler()
        z.add({"treffer": [1, 2, 3], "verpasst": [1], "fp_stoerer": [1], "fp_sonstig": [], "doppelt": []})
        self.assertEqual(z.tp, 3)
        self.assertEqual(z.fp, 1)
        self.assertAlmostEqual(z.praezision, 0.75)
        self.assertAlmostEqual(z.recall, 0.75)
        self.assertAlmostEqual(z.f1, 0.75)
        leer = ev.Zaehler()
        self.assertEqual((leer.praezision, leer.recall, leer.f1), (0.0, 0.0, 0.0))


class EndeZuEndeTests(unittest.TestCase):
    """Generator → Eval mit einem perfekten und einem leeren Erkenner."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        zg.main(["--anzahl", "3", "--ausgabe", cls.tmp.name, "--seed", "300"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_perfekter_erkenner(self):
        import json

        def perfekt(pdf):
            with open(os.path.splitext(pdf)[0] + ".json", encoding="utf-8") as f:
                gt = json.load(f)
            return [_S(m["ankerpunkt"][0], m["ankerpunkt"][1], m["text"]) for m in gt["masse"]]

        erg = ev.ordner_auswerten(self.tmp.name, perfekt)
        self.assertEqual(erg["anzahl_zeichnungen"], 3)
        self.assertEqual(erg["gesamt"]["fn"], 0)
        self.assertEqual(erg["gesamt"]["fp_stoerer"] + erg["gesamt"]["fp_sonstig"] + erg["gesamt"]["doppelt"], 0)
        self.assertAlmostEqual(erg["gesamt"]["f1"], 1.0)
        text = ev.bericht(erg, details=True)
        self.assertIn("GESAMT", text)
        self.assertIn("Recall nach Maßtyp", text)

    def test_leerer_erkenner(self):
        erg = ev.ordner_auswerten(self.tmp.name, lambda pdf: [])
        self.assertEqual(erg["gesamt"]["tp"], 0)
        self.assertEqual(erg["gesamt"]["recall"], 0.0)

    def test_cli_min_f1(self):
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ev.main([self.tmp.name, "--erkenner", "tests.test_zeichnungs_eval:leerer_erkenner",
                          "--min-f1", "0.5"])
        self.assertEqual(rc, 1)


def leerer_erkenner(pdf):
    return []


if __name__ == "__main__":
    unittest.main()
