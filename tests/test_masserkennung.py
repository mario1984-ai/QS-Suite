# -*- coding: utf-8 -*-
"""
Tests für masserkennung.py — die Qt-freie Maßerkennung.
Der Regressionswert (Mindest-Recall) ist bewusst konservativ gewählt und
dokumentiert den Stand der Heuristik auf synthetischen Zeichnungen.
"""
import os
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path.insert(0, ROOT)


class ImportTests(unittest.TestCase):

    def test_import_ohne_qt(self):
        import masserkennung  # noqa: F401
        self.assertNotIn("PyQt6", sys.modules, "masserkennung darf PyQt6 nicht laden")

    def test_stempel_datenklasse(self):
        from masserkennung import Stempel
        s = Stempel(3, 10, 20, x_pdf=100.0, y_pdf=200.0, pdf_breite=842.0, pdf_hoehe=595.0, text="Ø40")
        self.assertEqual(s.nummer, 3)
        self.assertEqual(s.text, "Ø40")
        s.pixel_aktualisieren(1684, 1190)
        self.assertEqual((s.x, s.y), (200, 400))
        # Rückwärtskompatibel: text optional
        self.assertIsNone(Stempel(1, 0, 0).text)


class ErkennungTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import zeichnungsgenerator as zg
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pfade = []
        for seed in (11, 12, 13, 14):
            pfad = os.path.join(cls.tmp.name, f"welle_{seed}.pdf")
            zg.zeichnung_erzeugen(pfad, seed, "welle", "einfach")
            cls.pfade.append(pfad)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_liefert_stempel_mit_pdf_koordinaten(self):
        import contextlib, io
        from masserkennung import stempel_automatisch_erkennen, Stempel
        with contextlib.redirect_stdout(io.StringIO()):
            stempel = stempel_automatisch_erkennen(self.pfade[0])
        self.assertTrue(stempel)
        for s in stempel:
            self.assertIsInstance(s, Stempel)
            self.assertTrue(0 <= s.x_pdf <= s.pdf_breite)
            self.assertTrue(0 <= s.y_pdf <= s.pdf_hoehe)
            self.assertIsInstance(s.text, str)
        self.assertEqual([s.nummer for s in stempel], list(range(1, len(stempel) + 1)))

    def test_regression_recall_einfaches_profil(self):
        """Horizontale Maße einfacher Wellen müssen zum Großteil gefunden werden."""
        import zeichnungs_eval as ev
        from masserkennung import stempel_automatisch_erkennen
        erg = ev.ordner_auswerten(self.tmp.name, stempel_automatisch_erkennen)
        horizontal = erg["pro_ausrichtung"].get("0")
        self.assertIsNotNone(horizontal)
        self.assertGreaterEqual(horizontal["recall"], 0.6,
                                f"Recall horizontal eingebrochen: {horizontal}")
        self.assertGreaterEqual(erg["gesamt"]["praezision"], 0.5, erg["gesamt"])


if __name__ == "__main__":
    unittest.main()
