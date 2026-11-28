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
         "exportpanel.zatez.cpu", "zatez.prvni_po_startu")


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


class TestPostupneUvolnovani(unittest.TestCase):
    """prepis.prepis zahodí model každého kroku, jakmile dopracuje – Whisper není v paměti zároveň s časováním."""

    def _prepis(self, uvolnovat, volna_vram):
        from unittest import mock
        stav = {}

        def falesny_prepis(audio, zarizeni, cesta, jazyk, progress, compute=None):
            prepis._modely["whisper"] = Model()
            return {"slova": [{"text": "ahoj", "start": 0.0, "end": 0.5}], "useky": [(0.0, 0.5, [0])],
                    "jazyk": "cs", "rozpoznano": False}

        def falesne_zarovnani(slova, *a, **k):
            stav["whisper_pri_casovani"] = bool(prepis._modely)
            return slova
        hw = hardware.Hardware(gpu="NVIDIA Test", vram_celkem=12, vram_volna=10, cuda=True, cpu="CPU", vlakna=8)
        import model as modely
        import numpy as np
        with mock.patch.object(hardware, "zjisti", lambda: hw),                 mock.patch.object(hardware, "volna_vram_gb", lambda: volna_vram),                 mock.patch.object(modely, "je_pripraven", lambda k="large-v3": True),                 mock.patch.object(modely, "priprav_model", lambda *a, **k: "cesta"),                 mock.patch.object(prepis, "nacti_zvuk", lambda v: np.zeros(16000, dtype=np.float32)),                 mock.patch.object(prepis, "posun_zvuku", lambda v: 0.0),                 mock.patch.object(prepis, "_prepis", falesny_prepis),                 mock.patch.object(zarovnani, "ma_model", lambda j: True),                 mock.patch.object(zarovnani, "zarovnej", falesne_zarovnani):
            vys = prepis.prepis("video.mp4", "cs", log=lambda t: None, uvolnovat=uvolnovat)
        self.assertTrue(vys["zarovnano"])
        prepis.uvolni_pamet()
        zarovnani.nastav_zarizeni(None)
        return stav["whisper_pri_casovani"]

    def test_uvolnovani_zapnute(self):
        self.assertFalse(self._prepis(True, 10.0))

    def test_vypnute_drzi_model_kdyz_je_misto(self):
        self.assertTrue(self._prepis(False, 10.0))

    def test_vypnute_ale_malo_volne_vram(self):
        self.assertFalse(self._prepis(False, hardware.ZAROVNANI_VRAM_GB - 0.1))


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
    def test_prahy_nad_zmerenou_spickou_celeho_prepisu(self):
        """Změřené špičky celého přepisu s přesným časováním (docs/MERENI_ZATEZE.md), float16 / int8_float16."""
        for model, spicky in (("large-v3", (4.3, 2.5)), ("turbo", (2.4, 2.1)), ("medium", (2.3, 2.3))):
            for prah, spicka in zip(hardware.PRAHY[model], spicky):
                self.assertGreater(prah, spicka, model)

        def volba(volna):
            hw = hardware.Hardware(gpu="NVIDIA Test", vram_celkem=12, vram_volna=volna, cuda=True)
            return hardware.volba("large-v3", "auto", hw)
        self.assertEqual(volba(6.0), ("cuda", "float16"))
        self.assertEqual(volba(5.9), ("cuda", "int8_float16"))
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

    def test_prvni_prepis_po_startu_pocitace(self):
        import sys
        import time
        from unittest import mock
        hw = hardware.Hardware(cpu="Test CPU", vlakna=8)
        veta = i18n.t("zatez.prvni_po_startu")
        with mock.patch.dict(sys.modules), mock.patch.object(hardware, "start_pocitace", lambda: time.time() - 3600):
            sys.modules.pop("torch", None)
            i18n.nastaveni().remove("prepis/knihovny_nacteny")
            self.assertTrue(dialogy.prvni_po_startu())
            self.assertIn(veta, dialogy.popis_prepisu("large-v3", 60, True, hw))
            self.assertNotIn(veta, dialogy.popis_prepisu("large-v3", 60, False, hw))  # bez časování není co načítat
            dialogy.uloz_prepis("prepis/knihovny_nacteny", str(int(time.time()) - 7200))  # před startem počítače
            self.assertTrue(dialogy.prvni_po_startu())
            sys.modules["torch"] = object()
            dialogy.zapis_nacteni_knihoven()  # načteno teď → od startu už ne poprvé
            sys.modules.pop("torch")
            self.assertFalse(dialogy.prvni_po_startu())
            self.assertNotIn(veta, dialogy.popis_prepisu("large-v3", 60, True, hw))
        self.assertGreater(time.time() - hardware.start_pocitace(), 0)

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
