# kupcake.studio – Copyright (C) 2026 Tomáš Kupec
# SPDX-License-Identifier: GPL-3.0-only
"""Zavření okna během práce: dotaz na neuložené změny, konec bez pádu a bez hlášek, export bez zbytků."""
import _zaklad  # noqa: F401  – izolace a sys.path

import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtGui import QCloseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget  # noqa: E402

app = QApplication.instance() or QApplication([])

import export  # noqa: E402
import logy  # noqa: E402
import main  # noqa: E402
import prekryti  # noqa: E402
import projekt  # noqa: E402
from prubeh import Zruseno  # noqa: E402


class Zaslepka:
    """Cokoli, co closeEvent jen zavolá."""

    def __getattr__(self, _):
        return lambda *a, **k: None


class Okno:
    """Jen to, co closeEvent potřebuje – bez přehrávače a panelů (hlavní okno se v testech nestaví)."""
    ZAVRENI_LIMIT_S = 0.3
    closeEvent = main.Okno.closeEvent
    zaneprazdneno = main.Okno.zaneprazdneno
    _neulozene_ok = main.Okno._neulozene_ok
    zrusit_export = main.Okno.zrusit_export

    def __init__(self, uloha=None, neulozeno=False):
        self._zavira_se, self.uloha, self.neulozeno = False, uloha, neulozeno
        self.nahled_uloha = self.vlna_uloha = self.prehravac = self.export = self.projekt_cesta = None
        self.video = Path("video.mp4")
        self.autosave_timer = self.prekryti = Zaslepka()
        self.kroky, self.uloz_vysledek = [], True

    def uloz_projekt(self, jako=False, i_behem_prace=False):
        self.kroky.append(("ulozit", i_behem_prace))
        return self.uloz_vysledek

    def uloz_rozlozeni(self):
        self.kroky.append("rozlozeni")

    def hide(self):
        self.kroky.append("skryt")


class TestZavreni(unittest.TestCase):
    def setUp(self):
        self.ulohy = []
        projekt.AUTOSAVE.parent.mkdir(parents=True, exist_ok=True)
        projekt.AUTOSAVE.write_text("{}", encoding="utf-8")
        self.addCleanup(projekt.AUTOSAVE.unlink, missing_ok=True)

    def tearDown(self):
        for u in self.ulohy:
            u.zrus()
            u.wait(10000)

    def _uloha(self, fn):
        u = main.Uloha(fn)
        self.ulohy.append(u)
        u.start()
        return u

    def _zavri(self, okno, *odpovedi):
        e = QCloseEvent()
        with mock.patch.object(main.QMessageBox, "question", side_effect=odpovedi) as dotaz, \
                mock.patch.object(main, "ukonci_proces") as konec:
            okno.closeEvent(e)
        self.assertEqual(dotaz.call_count, len(odpovedi))
        return e.isAccepted(), konec.called

    @staticmethod
    def _rusitelna(progress, log):
        while True:
            progress(0.1)
            time.sleep(0.01)

    def test_neulozene_zmeny_se_nabidnou_i_behem_prace(self):
        okno = Okno(self._uloha(self._rusitelna), neulozeno=True)
        self.assertEqual(self._zavri(okno, QMessageBox.Yes, QMessageBox.Save), (True, False))
        self.assertIn(("ulozit", True), okno.kroky)
        self.assertFalse(projekt.AUTOSAVE.exists())

    def test_zustat_nezrusi_praci_ani_zalohu(self):
        for odpovedi, ulozeno in (((QMessageBox.No,), True), ((QMessageBox.Yes, QMessageBox.Cancel), True),
                                  ((QMessageBox.Yes, QMessageBox.Save), False)):
            uloha = self._uloha(self._rusitelna)
            okno = Okno(uloha, neulozeno=True)
            okno.uloz_vysledek = ulozeno
            prijato, _ = self._zavri(okno, *odpovedi)
            self.assertFalse(prijato)
            self.assertTrue(uloha.isRunning() and not uloha._zrusit and not okno._zavira_se)
            self.assertTrue(projekt.AUTOSAVE.exists())

    def test_nezrusitelny_krok_ukonci_proces_rizene(self):
        okno = Okno(self._uloha(lambda progress, log: time.sleep(1.5)))
        zacatek = time.monotonic()
        self.assertEqual(self._zavri(okno, QMessageBox.Yes), (True, True))
        self.assertLess(time.monotonic() - zacatek, 1.2)
        self.assertEqual(okno.kroky, ["rozlozeni", "skryt"])  # uložit a skrýt dřív, než se čeká

    def test_po_zavreni_zadny_signal_ani_hlaska(self):
        okno, prislo = Okno(self._uloha(self._rusitelna)), []
        for signal in (okno.uloha.zruseno, okno.uloha.chyba, okno.uloha.hotovo):
            signal.connect(lambda *a: prislo.append(a))
        self._zavri(okno, QMessageBox.Yes)
        app.processEvents()
        self.assertEqual(prislo, [])
        with mock.patch.object(logy, "hlaseni", side_effect=AssertionError("hláška se nesmí ukázat")):
            logy.ukaz_chybu(okno, "chyba")

    def test_v_klidu_bez_dotazu(self):
        self.assertEqual(self._zavri(Okno()), (True, False))

    def test_ukonci_proces_skonci_bez_padu(self):
        kod = subprocess.run([sys.executable, "-c", "import main; main.ukonci_proces(); raise SystemExit(5)"],
                             cwd=_zaklad.KOREN, timeout=60).returncode
        self.assertEqual(kod, 0)


class TestAltF4(unittest.TestCase):
    """Alt+F4 při přepisu a exportu přijde překrytí, ne hlavnímu oknu."""

    def _prekryti(self, zavrit):
        class Hlavni(QWidget):
            _zavira_se = False
            volani = 0

            def closeEvent(self, e):
                self.volani += 1
                e.setAccepted(zavrit)
        okno = Hlavni()
        okno.show()
        p = prekryti.Prekryti(okno)
        p.show()
        self.addCleanup(p.hide)
        self.addCleanup(okno.hide)
        return okno, p

    def test_odmitnute_zavreni_necha_prekryti(self):
        okno, p = self._prekryti(False)
        self.assertFalse(p.close())
        self.assertEqual((okno.volani, p.isVisible()), (1, True))

    def test_potvrzene_zavreni_zavre_okno(self):
        okno, p = self._prekryti(True)
        self.assertTrue(p.close())
        self.assertEqual((okno.volani, okno.isVisible()), (1, False))

    def test_okno_neni_zamcene_a_vstup_do_editoru_se_zahazuje(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtWidgets import QLineEdit
        okno, p = self._prekryti(False)
        pole = QLineEdit(okno)
        pole.show()

        def napis():
            pole.clear()
            for typ in (QEvent.KeyPress, QEvent.KeyRelease):
                app.sendEvent(pole, QKeyEvent(typ, Qt.Key_A, Qt.NoModifier, "a"))
            return pole.text()
        self.assertEqual(napis(), "a")
        p.spust()
        self.assertEqual(p.windowModality(), Qt.NonModal)  # záhlaví okna (minimalizace, křížek) zůstává funkční
        self.assertTrue(okno.isEnabled())
        self.assertEqual(napis(), "")                       # editor je po dobu práce zamčený
        with mock.patch.object(p, "_potvrd_zruseni") as zruseni:
            app.sendEvent(pole, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
            app.sendEvent(p.btn, QKeyEvent(QEvent.KeyPress, Qt.Key_A, Qt.NoModifier, "a"))
        zruseni.assert_called_once()
        p.zavri()
        self.assertEqual(napis(), "a")

    def test_pri_zavirani_se_neptat_znovu(self):
        okno, p = self._prekryti(False)
        okno._zavira_se = True
        self.assertTrue(p.close())
        self.assertEqual(okno.volani, 0)


class TestZrusenyExport(unittest.TestCase):
    def _vypal(self, exp, progress):
        tmp = Path(tempfile.mkdtemp(prefix="kupcake_zavreni_"))
        (tmp / "a.mp4").write_bytes(b"x")
        vystup = tmp / "b.mp4"
        vystup.write_bytes(b"pulka")
        prikaz = [sys.executable, "-u", "-c", "import time; print('out_time_us=1000', flush=True); time.sleep(30)"]
        zacatek = time.monotonic()
        with mock.patch.object(export, "sestav_prikaz", lambda *a: prikaz), self.assertRaises(Exception) as chyba:
            exp.vypal(tmp / "a.mp4", "", vystup, 1.0, progress, volby=export.Volby(), info=(16, 16, 1.0))
        self.assertLess(time.monotonic() - zacatek, 15)
        self.assertIsNotNone(exp.proc.poll())   # proces FFmpeg neběží dál
        self.assertFalse(vystup.exists())       # a nezůstala půlka souboru
        return chyba.exception

    def test_zruseni_z_prubehu(self):
        def progress(p):
            raise Zruseno()
        self.assertIsInstance(self._vypal(export.Export(), progress), Zruseno)

    def test_zruseno_pred_startem_ffmpeg(self):
        exp = export.Export()
        exp.zrus()
        self.assertIsInstance(self._vypal(exp, lambda p: None), RuntimeError)


if __name__ == "__main__":
    unittest.main()
