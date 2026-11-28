# kupcake.studio – Copyright (C) 2026 Tomáš Kupec
# SPDX-License-Identifier: GPL-3.0-only
"""Zátěž počítače: uvolnění modelů z paměti po přepisu (i po chybě a zrušení), odhad doby s načtením modelu,
upozornění na zátěž v dialogu přepisu a texty ve všech jazycích."""
import _zaklad  # noqa: F401  – izolace a sys.path

import gc
import json
import unittest
import weakref

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])

import dialogy  # noqa: E402
import hardware  # noqa: E402
import hlas  # noqa: E402
import i18n  # noqa: E402
import main  # noqa: E402
import prepis  # noqa: E402
import zarovnani  # noqa: E402
from _zaklad import KOREN  # noqa: E402

KLICE = ("pamet.nastaveni", "zatez.gpu.uvolni", "zatez.gpu.drzi", "zatez.cpu.uvolni", "zatez.cpu.drzi",
         "exportpanel.zatez.cpu")


class Model:
    """Náhrada modelu v paměti."""


class TestUvolneniPameti(unittest.TestCase):
    def setUp(self):
        dialogy.uloz_prepis("prepis/uvolnit_pamet", "true")

    def tearDown(self):
        prepis.uvolni_pamet()

    def _napln(self):
        prepis._modely[("cuda", "float16", "cesta")] = Model()
        zarovnani._zarovnavace["repo"] = Model()
        hlas._model = Model()

    def test_zahodi_vsechny_modely(self):
        self._napln()
        self.assertTrue(prepis.je_nacten("cuda", "cesta", "float16"))
        self.assertTrue(prepis.uvolni_pamet())
        self.assertEqual((prepis._modely, zarovnani._zarovnavace, hlas._model), ({}, {}, None))
        self.assertFalse(prepis.je_nacten("cuda", "cesta", "float16"))
        self.assertFalse(prepis.uvolni_pamet())  # už nebylo co uvolnit

    def test_vychozi_zapnuto_a_vypnuti(self):
        i18n.nastaveni().remove("prepis/uvolnit_pamet")
        self.assertTrue(dialogy.uvolnit_pamet())
        dialogy.uloz_prepis("prepis/uvolnit_pamet", "false")
        self.assertFalse(dialogy.uvolnit_pamet())
        self._napln()
        main.uvolni_po_praci()  # vypnuto = dosavadní chování, modely zůstanou
        self.assertTrue(prepis._modely and zarovnani._zarovnavace and hlas._model is not None)
        dialogy.uloz_prepis("prepis/uvolnit_pamet", "true")
        main.uvolni_po_praci()
        self.assertFalse(prepis._modely or zarovnani._zarovnavace or hlas._model)

    def _uloha(self, konec):
        """Úloha, která si model drží v místní proměnné (jako přepis) a skončí podle `konec`. Vrátí, jestli byl
        model v okamžiku úklidu opravdu pryč z paměti (nedrží ho ani zásobník zpracované výjimky)."""
        from prubeh import Zruseno
        odkaz, stav = [], {}

        def prace(progress, log):
            model = Model()
            prepis._modely["klic"] = model
            odkaz.append(weakref.ref(model))
            if konec == "chyba":
                raise RuntimeError("selhalo")
            if konec == "zruseno":
                raise Zruseno()
            return "hotovo"

        def nakonec():
            main.uvolni_po_praci()
            gc.collect()
            stav["pryc"] = odkaz[0]() is None
        u = main.Uloha(prace, nakonec)
        udalosti = []
        u.hotovo.connect(lambda v: udalosti.append("hotovo"))
        u.chyba.connect(lambda t: udalosti.append("chyba"))
        u.zruseno.connect(lambda: udalosti.append("zruseno"))
        u.run()  # přímo v tomto vlákně
        return stav.get("pryc"), udalosti

    def test_po_dokonceni_chybe_i_zruseni(self):
        import logging
        logging.getLogger("kupcake").disabled = True  # chyba úlohy se schválně vyvolává
        try:
            for konec in ("hotovo", "chyba", "zruseno"):
                with self.subTest(konec=konec):
                    pryc, udalosti = self._uloha(konec)
                    self.assertEqual(udalosti, [konec])
                    self.assertTrue(pryc, "model zůstal v paměti")
        finally:
            logging.getLogger("kupcake").disabled = False


class TestOdhad(unittest.TestCase):
    def test_nacteni_modelu_se_pocita_jen_kdyz_neni_v_pameti(self):
        for zarizeni, compute in (("cuda", "float16"), ("cpu", "int8")):
            with self.subTest(zarizeni=zarizeni):
                znovu = hardware.odhad_s(60, "large-v3", zarizeni, compute, True, 20)
                v_pameti = hardware.odhad_s(60, "large-v3", zarizeni, compute, True, 20, nacteny=True)
                self.assertAlmostEqual(znovu - v_pameti, hardware.NACTENI_S[zarizeni]["large-v3"] - hardware.ZVUK_S
                                       + hardware.NACTENI_ZAROVNANI_S[zarizeni])
                self.assertGreater(v_pameti, 0)
                s_hlasem = hardware.odhad_s(60, "large-v3", zarizeni, compute, True, 20, oddelit_hlas=True)
                self.assertAlmostEqual(s_hlasem - znovu, hardware.NACTENI_DEMUCS_S + 60 / hardware.DEMUCS[zarizeni])
                # neznámý model = jako Nejpřesnější
                self.assertGreater(hardware.odhad_s(60, "jiny", zarizeni, compute), 0)


class TestPrahy(unittest.TestCase):
    def test_float16_az_nad_zmerenou_spickou_celeho_prepisu(self):
        """Celý přepis Nejpřesnější + přesné časování má změřenou špičku 6,1 GB VRAM (docs/MERENI_ZATEZE.md)."""
        def volba(volna):
            hw = hardware.Hardware(gpu="NVIDIA Test", vram_celkem=12, vram_volna=volna, cuda=True)
            return hardware.volba("large-v3", "auto", hw)
        self.assertGreater(hardware.PRAHY["large-v3"][0], 6.1)
        self.assertEqual(volba(6.1), ("cuda", "int8_float16"))
        self.assertEqual(volba(6.5), ("cuda", "float16"))
        self.assertEqual(volba(4.0), ("cuda", "int8_float16"))
        self.assertEqual(volba(3.9), ("cpu", "int8"))


class TestUpozorneni(unittest.TestCase):
    def setUp(self):
        i18n.nastav("cs")

    def test_dialog_prepisu_rika_zarizeni_a_pamet(self):
        hw = hardware.Hardware(gpu="NVIDIA Test", vram_celkem=12, vram_volna=10, cuda=True, cpu="Test CPU", vlakna=8)
        for uvolnit, stav in (("true", "uvolni"), ("false", "drzi")):
            dialogy.uloz_prepis("prepis/uvolnit_pamet", uvolnit)
            self.assertIn(i18n.t(f"zatez.gpu.{stav}"), dialogy.popis_prepisu("large-v3", 60, True, hw))
            bez_gpu = hardware.Hardware(cpu="Test CPU", vlakna=8)
            self.assertIn(i18n.t(f"zatez.cpu.{stav}"), dialogy.popis_prepisu("large-v3", 60, True, bez_gpu))
        dialogy.uloz_prepis("prepis/uvolnit_pamet", "true")

    def test_texty_ve_vsech_jazycich(self):
        for jazyk in ("cs", "sk", "en", "de", "es"):
            texty = json.loads((KOREN / "locales" / f"{jazyk}.json").read_text(encoding="utf-8"))
            for klic in KLICE:
                self.assertTrue(texty.get(klic), f"{jazyk}: {klic}")


class TestDokumentace(unittest.TestCase):
    def test_sekce_zateze_a_odkazy(self):
        for soubor, text in (("README.cs.md", "## Zátěž počítače"), ("README.md", "## Hardware load"),
                             ("TERMS.cs.md", "README.cs.md#zátěž-počítače"), ("TERMS.md", "README.md#hardware-load"),
                             ("README.cs.md", "docs/MERENI_ZATEZE.md"), ("CHANGELOG.md", "Zátěž počítače")):
            with self.subTest(soubor=soubor):
                self.assertTrue(text in (KOREN / soubor).read_text(encoding="utf-8"), f"chybí „{text}“")
        self.assertTrue((KOREN / "docs" / "MERENI_ZATEZE.md").is_file())


if __name__ == "__main__":
    unittest.main()
