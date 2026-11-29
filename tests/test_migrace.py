# Cherrytop – Copyright (C) 2026 Tomáš Kupec
# SPDX-License-Identifier: GPL-3.0-only
"""Přejmenování aplikace: nastavení, modely a rozpracovaná práce se přesunou ze složek dřívějšího názvu."""
import _zaklad  # noqa: F401  – izolace a sys.path

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cesty


class TestMigraceZeStarychSlozek(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kupcake_migrace_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        roaming, lokalni = self.tmp / "roaming", self.tmp / "local"
        self.nastaveni, self.data = roaming / cesty.TECH_NAZEV, lokalni / cesty.TECH_NAZEV
        self.stare = [(roaming / n, lokalni / n) for n in cesty.STARE_NAZVY]
        for cil, hodnota in (("NASTAVENI_DIR", self.nastaveni), ("DATA_DIR", self.data), ("STARE_SLOZKY", self.stare)):
            zaplata = mock.patch.object(cesty, cil, hodnota)
            zaplata.start()
            self.addCleanup(zaplata.stop)

    def test_nazvy(self):
        self.assertEqual(cesty.NAZEV, "Cherrytop")
        self.assertEqual(cesty.TECH_NAZEV, "Cherrytop")
        self.assertEqual(cesty.STARE_NAZVY[0], "KupcakeStudio")   # nejnovější dřívější název má přednost
        self.assertNotIn(cesty.TECH_NAZEV, cesty.STARE_NAZVY)

    def test_presun_z_kupcakestudio(self):
        stare_nastaveni, stara_data = self.stare[0]
        self.assertEqual(stare_nastaveni.name, "KupcakeStudio")
        stare_nastaveni.mkdir(parents=True)
        (stare_nastaveni / "aplikace.ini").write_text("jazyk=cs", encoding="utf-8")
        (stare_nastaveni / "styl.json").write_text("{}", encoding="utf-8")
        (stare_nastaveni / ".migrace").write_text("stará značka", encoding="utf-8")
        for slozka, soubor in (("models", "model.bin"), ("autosave", "obnova.kupcake"), ("logs", "kupcake.log"),
                               ("tmp", "titulky.ass"), ("fonts", "pismo.ttf")):
            (stara_data / slozka).mkdir(parents=True)
            (stara_data / slozka / soubor).write_text("x", encoding="utf-8")

        cesty.migruj_stara_data()

        self.assertEqual((self.nastaveni / "aplikace.ini").read_text(encoding="utf-8"), "jazyk=cs")
        self.assertTrue((self.nastaveni / "styl.json").is_file())
        self.assertTrue((self.nastaveni / cesty.ZNACKA_MIGRACE).is_file())
        self.assertIn("KupcakeStudio", (self.nastaveni / cesty.ZNACKA_MIGRACE).read_text(encoding="utf-8"))
        self.assertTrue((self.data / "models" / "model.bin").is_file())
        self.assertTrue((self.data / "autosave" / "obnova.kupcake").is_file())
        self.assertTrue((self.data / "logs" / "kupcake.log").is_file())
        self.assertFalse(stare_nastaveni.exists())                 # prázdné staré složky zmizí
        self.assertFalse(stara_data.exists())

    def test_jen_jednou_a_nic_neprepise(self):
        stare_nastaveni, _ = self.stare[0]
        stare_nastaveni.mkdir(parents=True)
        (stare_nastaveni / "aplikace.ini").write_text("stare", encoding="utf-8")
        self.nastaveni.mkdir(parents=True)
        (self.nastaveni / "aplikace.ini").write_text("nove", encoding="utf-8")
        cesty.migruj_stara_data()
        self.assertEqual((self.nastaveni / "aplikace.ini").read_text(encoding="utf-8"), "nove")
        (stare_nastaveni / "presety.json").write_text("{}", encoding="utf-8")
        cesty.migruj_stara_data()                                   # značka už je → podruhé se nic nepřesouvá
        self.assertFalse((self.nastaveni / "presety.json").exists())


if __name__ == "__main__":
    unittest.main()
