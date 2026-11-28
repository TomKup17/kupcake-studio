# kupcake.studio – Copyright (C) 2026 Tomáš Kupec
# SPDX-License-Identifier: GPL-3.0-only
"""Změří, jak moc aplikace zatěžuje počítač: přepis (large-v3, turbo, medium), přesné časování, oddělení
hlasu (Demucs), export (NVENC, x264, x265, ProRes) a editor s přehráváním. Výsledek: docs/MERENI_ZATEZE.md
a docs/MERENI_ZATEZE.json – z nich vychází sekce „Zátěž počítače“ v README.

Spouští vývojář, ne aplikace:  .venv\\Scripts\\python.exe -X utf8 nastroje\\zmer_zatez.py video.mp4 --jazyk cs
  --rezimy gpu,cpu     jednou s grafickou kartou, jednou s KUPCAKE_CPU=1 (vše na procesoru); gpu-int8 = přepis
                       v úsporné přesnosti int8_float16 (předstíraná malá volná VRAM, KUPCAKE_VRAM_GB)
  --pridat             výsledky přidat k uloženému JSON (nahradí jen znovu změřené fáze)
  --faze a,b           jen vybrané fáze (viz FAZE)
  --jen-zprava         nic neměřit, jen znovu sestavit MERENI_ZATEZE.md z uloženého JSON

Jak se měří: každá fáze běží ve vlastním procesu (čistý stav paměti), funkcemi aplikace (prepis.py,
zarovnani.py, hlas.py, export.py). Vlákno 10× za sekundu čte
- paměť grafické karty, její vytížení, vytížení kodéru, příkon a teplotu – NVML (knihovna ovladače NVIDIA),
- vytížení procesoru celého počítače (GetSystemTimes) a procesorový čas měřeného procesu a jeho potomků (FFmpeg),
- paměť RAM měřeného procesu a jeho potomků (pracovní sada a soukromá paměť, GetProcessMemoryInfo).
Paměť grafické karty je za celý počítač (po procesech ji Windows přes NVML nehlásí): uvádí se rozdíl proti
stavu před fází, takže ji mírně ovlivní i jiné běžící programy. Nic se nestahuje – fáze, kterým chybí model,
se přeskočí. Bez dalších závislostí (jen ctypes a to, co aplikace už má).
"""
import argparse
import ctypes
import datetime
import json
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOREN))
MB = 2**20
INTERVAL = 0.1
PRESNOSTI = ("large-v3", "turbo", "medium")
EXPORTY = ("h264_nvenc", "hevc_nvenc", "libx264", "libx265", "prores", "pruhledne")
FAZE = (["pozadi"] + [f"prepis:{m}" for m in PRESNOSTI] + ["casovani", "demucs", "cely", "cely:turbo", "cely:medium", "cely_hlas", "cely_drzet",
                                                       "zruseni"]
        + [f"export:{k}" for k in EXPORTY] + ["editor"])
# s KUPCAKE_CPU=1 se neopakuje to, co na grafické kartě nezávisí (export na procesoru, editor)
JEN_GPU = {"zruseni", "cely_drzet", "export:h264_nvenc", "export:hevc_nvenc", "export:libx264", "export:libx265",
           "export:prores", "export:pruhledne", "editor"}
USPORNE_GB = {"prepis:large-v3": "4.5", "prepis:turbo": "3.0", "prepis:medium": "3.0",
              "cely": "4.5", "cely:turbo": "3.0", "cely:medium": "3.0"}  # mezi prahy hardware.PRAHY
V_IZOLACI = ("export:", "editor")  # fáze, které zapisují do složek aplikace → běží v dočasném profilu


# ---------- čtení stavu počítače (ctypes) ----------
class Nvml:
    """Grafická karta přes NVML (stejná knihovna jako hardware.py). Bez NVIDIA vrací všechno None."""

    class _Pamet(ctypes.Structure):
        _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]

    class _Vytizeni(ctypes.Structure):
        _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]

    def __init__(self):
        self.dll, self.h = None, ctypes.c_void_p()
        for cesta in ("nvml.dll", os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                                               "NVIDIA Corporation", "NVSMI", "nvml.dll")):
            try:
                dll = ctypes.WinDLL(cesta)
                if dll.nvmlInit_v2() == 0 and dll.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(self.h)) == 0:
                    self.dll = dll
                    return
            except (OSError, AttributeError):
                continue

    def _cislo(self, funkce, *pred):
        x = ctypes.c_uint()
        try:
            return x.value if getattr(self.dll, funkce)(self.h, *pred, ctypes.byref(x)) == 0 else None
        except (OSError, AttributeError):
            return None

    def vzorek(self):
        """(paměť použitá MB, vytížení %, vytížení kodéru %, příkon W, teplota °C)"""
        if self.dll is None:
            return None, None, None, None, None
        p, v, perioda = self._Pamet(), self._Vytizeni(), ctypes.c_uint()
        pamet = p.used / MB if self.dll.nvmlDeviceGetMemoryInfo(self.h, ctypes.byref(p)) == 0 else None
        gpu = v.gpu if self.dll.nvmlDeviceGetUtilizationRates(self.h, ctypes.byref(v)) == 0 else None
        kod = ctypes.c_uint()
        try:
            koder = kod.value if self.dll.nvmlDeviceGetEncoderUtilization(
                self.h, ctypes.byref(kod), ctypes.byref(perioda)) == 0 else None
        except (OSError, AttributeError):
            koder = None
        prikon = self._cislo("nvmlDeviceGetPowerUsage")
        return pamet, gpu, koder, (prikon / 1000 if prikon is not None else None), \
            self._cislo("nvmlDeviceGetTemperature", 0)

    def celkem_mb(self):
        p = self._Pamet()
        if self.dll is None or self.dll.nvmlDeviceGetMemoryInfo(self.h, ctypes.byref(p)) != 0:
            return None
        return p.total / MB


class _Proces32(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


class _PametProcesu(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t)]


class _PametSystemu(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
        (n, ctypes.c_ulonglong) for n in ("ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                                          "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]


class Windows:
    """Procesor celého počítače a paměť + procesorový čas stromu procesů (tento proces a potomci)."""

    def __init__(self):
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Proces32)]
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        k.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PametProcesu), wintypes.DWORD]
        k.GetSystemTimes.argtypes = [ctypes.POINTER(wintypes.FILETIME)] * 3
        self.pid = os.getpid()
        self.handly = {}     # pid → handle
        self.cas_cpu = {}    # pid → poslední známý procesorový čas (s); ukončený potomek o svůj čas nepřijde

    @staticmethod
    def _s(ft):
        return ((ft.dwHighDateTime << 32) | ft.dwLowDateTime) / 1e7

    def procesor(self):
        """(vytížený čas, celkový čas) všech jader od startu systému v sekundách."""
        necinny, jadro, uzivatel = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
        self.k.GetSystemTimes(ctypes.byref(necinny), ctypes.byref(jadro), ctypes.byref(uzivatel))
        celkem = self._s(jadro) + self._s(uzivatel)  # čas jádra zahrnuje i nečinnost
        return celkem - self._s(necinny), celkem

    def _strom(self):
        snimek = self.k.CreateToolhelp32Snapshot(0x2, 0)
        rodic = {}
        p = _Proces32()
        p.dwSize = ctypes.sizeof(_Proces32)
        ok = self.k.Process32FirstW(snimek, ctypes.byref(p))
        while ok:
            rodic[p.th32ProcessID] = p.th32ParentProcessID
            ok = self.k.Process32NextW(snimek, ctypes.byref(p))
        self.k.CloseHandle(snimek)
        strom, zmena = {self.pid}, True
        while zmena:
            zmena = False
            for pid, r in rodic.items():
                if r in strom and pid not in strom:
                    strom.add(pid)
                    zmena = True
        return strom

    def strom(self):
        """(pracovní sada MB, soukromá paměť MB, procesorový čas s) tohoto procesu a všech potomků."""
        ws = soukroma = 0
        for pid in self._strom():
            h = self.handly.get(pid)
            if h is None:
                h = self.handly[pid] = self.k.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
            if not h:
                continue
            pm = _PametProcesu()
            pm.cb = ctypes.sizeof(_PametProcesu)
            if self.k.K32GetProcessMemoryInfo(h, ctypes.byref(pm), pm.cb):
                ws += pm.WorkingSetSize
                soukroma += pm.PrivateUsage
            a, b, jadro, uzivatel = (wintypes.FILETIME() for _ in range(4))
            if self.k.GetProcessTimes(h, ctypes.byref(a), ctypes.byref(b), ctypes.byref(jadro), ctypes.byref(uzivatel)):
                self.cas_cpu[pid] = self._s(jadro) + self._s(uzivatel)
        return ws / MB, soukroma / MB, sum(self.cas_cpu.values())

    def ram_celkem_gb(self):
        m = _PametSystemu()
        m.dwLength = ctypes.sizeof(_PametSystemu)
        self.k.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullTotalPhys / 2**30


class Mereni:
    """Vzorkuje stav 10× za sekundu; úseky (zacni/skonci nebo `with usek()`) z vzorků spočítají špičky a průměry."""

    def __init__(self):
        self.nvml, self.win = Nvml(), Windows()
        self.jadra = os.cpu_count() or 1
        self.vzorky, self.zamek, self.bezi = [], threading.Lock(), True
        self.otevrene, self.useky = {}, {}
        self._vzorek()
        time.sleep(0.5)
        self.zaklad = self.klid(1.0, rozdil=False)  # stav před fází: paměť GPU celého počítače, RAM procesu
        threading.Thread(target=self._smycka, daemon=True).start()

    def _vzorek(self):
        with self.zamek:
            vram, gpu, koder, prikon, teplota = self.nvml.vzorek()
            vytizeny, celkem = self.win.procesor()
            ws, soukroma, cas = self.win.strom()
            v = {"t": time.perf_counter(), "vram": vram, "gpu": gpu, "koder": koder, "prikon": prikon,
                 "teplota": teplota, "cpu_vytizeny": vytizeny, "cpu_celkem": celkem, "ram": ws,
                 "ram_soukroma": soukroma, "cas_procesu": cas}
            self.vzorky.append(v)
            return v

    def _smycka(self):
        while self.bezi:
            time.sleep(INTERVAL)
            self._vzorek()

    def klid(self, doba=2.0, rozdil=True):
        """Ustálený stav: medián paměti za `doba` s. rozdil=True → paměť GPU jako rozdíl proti stavu před fází."""
        od = time.perf_counter()
        time.sleep(doba)
        if not self.bezi or len(self.vzorky) < 3:
            for _ in range(5):
                self._vzorek()
                time.sleep(INTERVAL)
        with self.zamek:
            okno = [v for v in self.vzorky if v["t"] >= od] or self.vzorky[-3:]
        vram = [v["vram"] for v in okno if v["vram"] is not None]
        stav = {"vram_mb": statistics.median(vram) if vram else None,
                "ram_mb": statistics.median(v["ram"] for v in okno),
                "ram_soukroma_mb": statistics.median(v["ram_soukroma"] for v in okno)}
        if rozdil and stav["vram_mb"] is not None:
            stav["vram_mb"] -= self.zaklad["vram_mb"]
        return stav

    def zacni(self, nazev):
        self.otevrene[nazev] = self._vzorek()

    def skonci(self, nazev):
        od, do = self.otevrene.pop(nazev), self._vzorek()
        with self.zamek:
            okno = [v for v in self.vzorky if od["t"] <= v["t"] <= do["t"]]

        def rada(klic):
            return [v[klic] for v in okno if v[klic] is not None]

        def po_pul_sekunde():  # vytížení procesoru po půlsekundových oknech (jednotlivé vzorky jsou moc hrubé)
            hodnoty, a = [], okno[0]
            for v in okno[1:]:
                if v["t"] - a["t"] >= 0.5 and v["cpu_celkem"] > a["cpu_celkem"]:
                    hodnoty.append(100 * (v["cpu_vytizeny"] - a["cpu_vytizeny"]) / (v["cpu_celkem"] - a["cpu_celkem"]))
                    a = v
            return hodnoty
        doba = do["t"] - od["t"]
        celkem = do["cpu_celkem"] - od["cpu_celkem"]
        cpu = 100 * (do["cpu_vytizeny"] - od["cpu_vytizeny"]) / celkem if celkem > 0 else None
        spicky = po_pul_sekunde()
        u = {"s": doba,
             "vram_spicka_mb": max(rada("vram")) - self.zaklad["vram_mb"] if rada("vram") else None,
             "ram_spicka_mb": max(rada("ram")), "ram_soukroma_spicka_mb": max(rada("ram_soukroma")),
             "cpu_prumer": cpu, "cpu_spicka": max(spicky) if spicky else cpu,
             "cpu_procesu": 100 * (do["cas_procesu"] - od["cas_procesu"]) / (doba * self.jadra) if doba > 0 else None,
             "gpu_prumer": statistics.fmean(rada("gpu")) if rada("gpu") else None,
             "gpu_spicka": max(rada("gpu")) if rada("gpu") else None,
             "koder_spicka": max(rada("koder")) if rada("koder") else None,
             "prikon_prumer_w": statistics.fmean(rada("prikon")) if rada("prikon") else None,
             "prikon_spicka_w": max(rada("prikon")) if rada("prikon") else None,
             "teplota_max_c": max(rada("teplota")) if rada("teplota") else None}
        self.useky[nazev] = u
        return u

    def usek(self, nazev):
        mereni = self

        class Usek:
            def __enter__(self):
                mereni.zacni(nazev)

            def __exit__(self, *chyba):
                mereni.skonci(nazev)
                return False
        return Usek()


# ---------- měřené fáze (běží ve vlastním procesu) ----------
class Preskoceno(Exception):
    """Fázi nejde změřit (chybí model, NVENC…) – do výsledků jde s důvodem, nic se nestahuje."""


def _bez_stahovani():
    import i18n
    import stahovani
    i18n.nastav("cs")  # texty aplikace (názvy modelů) česky

    def odmitni(popis, velikost, zdroj):
        raise Preskoceno(f"model není stažený ({popis}, {velikost / 1e6:.0f} MB) – měření nic nestahuje")
    stahovani.nastav_souhlas(odmitni)


def _zvuk(video):
    import prepis
    return prepis.normalizuj(prepis.nacti_zvuk(video))


def _po_praci(mer):
    """Stav po skončení (modely ještě v paměti) a po prepis.uvolni_pamet() – jako po přepisu v aplikaci."""
    import prepis
    po = mer.klid()
    with mer.usek("uvolneni"):
        prepis.uvolni_pamet()
    return po, mer.klid()


def faze_prepis(mer, a, klic, zrusit=False):
    import hardware
    import model as modely
    import prepis
    from prubeh import Zruseno
    _bez_stahovani()
    hw = hardware.zjisti()
    zarizeni, compute = hardware.volba(klic, "auto", hw)
    cesta = modely.priprav_model(klic)  # stažený model jen ověří; chybějící = Preskoceno
    with mer.usek("zvuk"):
        audio = _zvuk(a.video)
    with mer.usek("nacteni"):
        prepis.nacti_model(zarizeni, cesta, compute)

    def prubeh(p):
        if zrusit and p > 0.3:
            raise Zruseno()

    def prace():  # jako main.Uloha: výjimka se zpracuje uvnitř, úklid přijde až po ní
        try:
            with mer.usek("prepis"):
                return prepis._prepis(audio, zarizeni, cesta, a.jazyk, prubeh, compute)
        except Zruseno:
            return None
    vys = prace()
    extra = {"zarizeni": zarizeni, "compute": compute, "delka_s": len(audio) / prepis.SAMPLE_RATE}
    if vys:
        extra.update(slov=len(vys["slova"]), jazyk=vys["jazyk"])
        if a.slova and not Path(a.slova).exists():  # pro fáze časování a export
            Path(a.slova).write_text(json.dumps({k: vys[k] for k in ("slova", "useky", "jazyk")}), encoding="utf-8")
    po, po_uvolneni = _po_praci(mer)
    return {"po": po, "po_uvolneni": po_uvolneni, "extra": extra}


def _slova(a, delka):
    """Slova z fáze přepisu; bez ní náhradní (dvě slova za sekundu) – export tak jde měřit i samostatně."""
    if a.slova and Path(a.slova).exists():
        return json.loads(Path(a.slova).read_text(encoding="utf-8"))
    slova = [{"text": "slovo", "start": i * 0.5, "end": i * 0.5 + 0.4} for i in range(int(delka * 2))]
    return {"slova": slova, "useky": [(0.0, delka, list(range(len(slova))))], "jazyk": a.jazyk or "cs"}


def faze_casovani(mer, a):
    import prepis
    import zarovnani
    _bez_stahovani()
    audio = _zvuk(a.video)
    data = _slova(a, len(audio) / prepis.SAMPLE_RATE)
    if not zarovnani.ma_model(data["jazyk"]):
        raise Preskoceno(f"pro jazyk {data['jazyk']} není model přesného časování")
    with mer.usek("knihovny"):  # PyTorch a transformers – v aplikaci se načtou při prvním časování
        import torch
        __import__("transformers").Wav2Vec2ForCTC  # líný import – vyžádáním třídy se knihovna opravdu načte
    with mer.usek("nacteni"):
        zarovnani.zarovnavac(data["jazyk"])
    with mer.usek("casovani"):
        zarovnani.zarovnej(data["slova"], [tuple(u) for u in data["useky"]], audio, data["jazyk"])
    extra = {"zarizeni": zarovnani.zarizeni(), "model": zarovnani.repo_pro(data["jazyk"]),
             "delka_s": len(audio) / prepis.SAMPLE_RATE, "slov": len(data["slova"]), "torch": torch.__version__}
    po, po_uvolneni = _po_praci(mer)
    return {"po": po, "po_uvolneni": po_uvolneni, "extra": extra}


def faze_demucs(mer, a):
    import hlas
    import prepis
    import zarovnani
    _bez_stahovani()
    with mer.usek("knihovny"):
        __import__("torch")
        __import__("demucs.apply")
    with mer.usek("nacteni"):
        hlas._nacti(lambda t: None)
    with mer.usek("demucs"):
        audio = hlas.oddel_hlas(a.video, prepis.SAMPLE_RATE)
    extra = {"zarizeni": zarovnani.zarizeni(), "delka_s": len(audio) / prepis.SAMPLE_RATE}
    po, po_uvolneni = _po_praci(mer)
    return {"po": po, "po_uvolneni": po_uvolneni, "extra": extra}


def faze_cely(mer, a, oddelit_hlas, klic="large-v3", uvolnovat=True):
    """Celý přepis tak, jak ho spouští aplikace (prepis.prepis): přepis + přesné časování, volitelně i oddělení
    hlasu. uvolnovat=True (výchozí nastavení aplikace) zahodí model každého kroku, jakmile dopracuje;
    False = modely zůstávají v paměti zároveň (vypnuté „Uvolnit paměť grafické karty po přepisu“)."""
    import prepis
    _bez_stahovani()
    with mer.usek("cely"):
        vys = prepis.prepis(a.video, a.jazyk, presne=True, oddelit_hlas=oddelit_hlas, model=klic, uvolnovat=uvolnovat)
    extra = {"zarizeni": vys["zarizeni"], "delka_s": len(vys["audio"]) / prepis.SAMPLE_RATE,
             "slov": len(vys["slova"]), "zarovnano": vys["zarovnano"], "varovani": vys["varovani"]}
    del vys
    po, po_uvolneni = _po_praci(mer)
    return {"po": po, "po_uvolneni": po_uvolneni, "extra": extra}


def faze_pozadi(mer, a):
    """Počítač bez měřené práce – co v tu chvíli dělají ostatní programy (o to jsou ostatní čísla zkreslená)."""
    with mer.usek("pozadi"):
        time.sleep(15)
    return {"extra": {}}


def faze_export(mer, a, kodek):
    import cesty
    cesty.priprav()  # dočasný profil: složky a fonty pro FFmpeg
    import export as ex
    from titulky import Styl, seskup, video_fps, video_info, vytvor_ass
    volby = {"h264_nvenc": ex.Volby(format="h264"), "libx264": ex.Volby(format="h264", nvenc=False),
             "hevc_nvenc": ex.Volby(format="h265"), "libx265": ex.Volby(format="h265", nvenc=False),
             "prores": ex.Volby(format="mov"), "pruhledne": ex.Volby(co="pruhledne")}[kodek]
    skutecny = ex.kodek(volby)
    if kodek.endswith("_nvenc") and skutecny != kodek:
        raise Preskoceno("NVENC není k dispozici")
    info, fps = video_info(a.video), video_fps(a.video)
    W, H, delka = info
    styl = Styl()
    ass = vytvor_ass(seskup(_slova(a, delka)["slova"], styl), styl, W, H)
    vystup = Path(tempfile.mkdtemp(prefix="kupcake_mereni_")) / f"export{volby.pripona()}"
    try:
        with mer.usek("export"):
            ex.Export().vypal(a.video, ass, vystup, delka, volby=volby, info=info, fps_zdroj=fps)
        velikost = vystup.stat().st_size
    finally:
        vystup.unlink(missing_ok=True)
        vystup.parent.rmdir()
    return {"po": mer.klid(1.0), "extra": {"kodek": skutecny, "velikost_mb": velikost / MB, "delka_s": delka,
                                           "rozliseni": f"{W}×{H}", "fps": fps, "kvalita": volby.kvalita}}


def faze_editor(mer, a):
    """Okno aplikace v dočasném profilu: v klidu bez videa, s načteným videem a titulky, při přehrávání."""
    import cesty
    cesty.priprav()
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    import main as m
    from titulky import video_info
    app = QApplication(sys.argv[:1])
    m.tmavy_motiv(app)
    __import__("prepis")  # aplikace knihovny přepisu načítá hned po spuštění, patří do její paměti
    okno = m.Okno()
    okno.zobraz()
    info = video_info(a.video)
    hraje = max(min(20.0, info[2] - 2.0), 3.0)
    kroky = []

    def cekej(s):  # krok = (kolik ms po něm počkat, co udělat)
        kroky.append((s * 1000, lambda: None))

    def usek(nazev, s):
        kroky.append((s * 1000, lambda: mer.zacni(nazev)))
        kroky.append((0, lambda: mer.skonci(nazev)))

    def nacti():
        okno._nacti_video(Path(a.video), info)
        okno.slova = _slova(a, info[2])["slova"]
        okno.preskupit()
        okno.nastav_ovladani(True)

    def prehraj():
        if okno.prehravac:
            okno.prehravac.skoc(0.0)
            okno.prehravac.prepni()

    def konec():
        if okno.prehravac and okno.prehravac.hraje():
            okno.prehravac.prepni()
        okno.neulozeno = False
        okno.close()
        app.quit()
    cekej(4)
    usek("klid_bez_videa", 10)
    kroky.append((0, nacti))
    cekej(6)
    usek("klid_s_videem", 10)
    kroky.append((0, prehraj))
    cekej(1)
    usek("prehravani", hraje - 1)
    kroky.append((0, konec))

    def dalsi():
        if kroky:
            ms, fn = kroky.pop(0)
            fn()
            QTimer.singleShot(int(ms), dalsi)
    QTimer.singleShot(0, dalsi)
    app.exec()
    return {"extra": {"prehravac": bool(okno.prehravac), "rozliseni": f"{info[0]}×{info[1]}", "delka_s": info[2]}}


def jedna(a):
    """Jedna fáze v tomto procesu; výsledek jako JSON do a.vysledek."""
    mer = Mereni()
    vys = {"faze": a.jedna, "zaklad": mer.zaklad}
    try:
        druh, _, co = a.jedna.partition(":")
        if druh == "prepis":
            vys.update(faze_prepis(mer, a, co))
        elif druh == "zruseni":
            vys.update(faze_prepis(mer, a, "large-v3", zrusit=True))
        elif druh == "export":
            vys.update(faze_export(mer, a, co))
        else:
            vys.update({"casovani": faze_casovani, "demucs": faze_demucs, "editor": faze_editor,
                        "cely": lambda m, x: faze_cely(m, x, False, co or "large-v3"), "cely_hlas": lambda m, x: faze_cely(m, x, True),
                        "cely_drzet": lambda m, x: faze_cely(m, x, False, uvolnovat=False),
                        "pozadi": faze_pozadi}[druh](mer, a))
    except Preskoceno as e:
        vys["preskoceno"] = str(e)
    except Exception as e:
        cast = e.__cause__ or e.__context__
        if isinstance(cast, Preskoceno) or type(e).__name__ == "Odmitnuto":
            vys["preskoceno"] = str(cast or e)
        else:
            import traceback
            vys["chyba"] = traceback.format_exc()
    mer.bezi = False
    vys["useky"] = mer.useky
    Path(a.vysledek).write_text(json.dumps(vys, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------- řízení měření a zpráva ----------
def system_info():
    import hardware
    ffmpeg = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    return {"popis": hardware.info_o_systemu(), "ram_gb": Windows().ram_celkem_gb(), "vram_mb": Nvml().celkem_mb(),
            "ffmpeg": ffmpeg.split(" Copyright")[0], "ovladac": hardware._ovladac_nvidia(),
            "jadra": os.cpu_count()}


def velikosti_na_disku():
    """Kolik místa zabírají stažené modely a sestavená aplikace (jen co na tomhle počítači je)."""
    def slozka(p):
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / MB if p.is_dir() else None
    import model as modely
    import zarovnani
    from cesty import MODELY_DIR
    disk = {f"Whisper {k}": slozka(modely.slozka(k)) for k in PRESNOSTI}
    for jazyk, repo in zarovnani.MODELY.items():
        disk[f"časování {jazyk} ({repo})"] = slozka(MODELY_DIR / "zarovnani" / repo.replace("/", "--"))
    disk["Demucs htdemucs"] = slozka(MODELY_DIR / "demucs")
    disk["sestavená aplikace (dist\\KupcakeStudio)"] = slozka(KOREN / "dist" / "KupcakeStudio")
    return {k: v for k, v in disk.items() if v}


def zmer(a):
    from titulky import video_fps, video_info
    W, H, delka = video_info(a.video)
    kodek = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=codec_name", "-of", "csv=p=0", str(a.video)], capture_output=True, text=True)
    data = {"datum": datetime.date.today().isoformat(), "system": system_info(), "disk": velikosti_na_disku(),
            "video": {"rozliseni": f"{W}×{H}", "delka_s": delka, "fps": video_fps(a.video),
                      "kodek": kodek.stdout.strip(), "velikost_mb": Path(a.video).stat().st_size / MB,
                      "jazyk": a.jazyk or "rozpoznán automaticky"},
            "opakovani": a.opakovani, "mereni": {}}
    prace = Path(tempfile.mkdtemp(prefix="kupcake_mereni_"))
    for rezim in a.rezimy.split(","):
        data["mereni"][rezim] = {}
        slova = prace / f"slova_{rezim}.json"
        for faze in a.faze.split(","):
            if rezim == "cpu" and faze in JEN_GPU or rezim == "gpu-int8" and faze not in USPORNE_GB:
                continue
            behy = []
            for n in range(a.opakovani):
                print(f"[{rezim}] {faze} ({n + 1}/{a.opakovani}) …", flush=True)
                env = dict(os.environ, PYTHONUTF8="1")
                env.pop("KUPCAKE_CPU", None)
                env.pop("KUPCAKE_VRAM_GB", None)
                if rezim == "cpu":
                    env["KUPCAKE_CPU"] = "1"
                if rezim == "gpu-int8":
                    env["KUPCAKE_VRAM_GB"] = USPORNE_GB[faze]
                if faze.startswith(V_IZOLACI):  # tmp/titulky.ass, nastavení a rozvržení mimo profil uživatele
                    env["APPDATA"], env["LOCALAPPDATA"] = str(prace / "roaming"), str(prace / "local")
                vysledek = prace / "vysledek.json"
                vysledek.unlink(missing_ok=True)
                prikaz = [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), str(a.video), "--jedna", faze,
                          "--vysledek", str(vysledek), "--slova", str(slova)] + (["--jazyk", a.jazyk] if a.jazyk else [])
                with open(prace / "beh.log", "a", encoding="utf-8") as log:
                    kod = subprocess.run(prikaz, env=env, cwd=KOREN, stdout=log, stderr=log, timeout=3600).returncode
                if not vysledek.exists():
                    behy.append({"faze": faze, "chyba": f"proces skončil s kódem {kod}"})
                    print(f"    CHYBA – proces nevrátil výsledek, viz {prace / 'beh.log'}", flush=True)
                    break
                v = json.loads(vysledek.read_text(encoding="utf-8"))
                behy.append(v)
                if "preskoceno" in v or "chyba" in v:
                    print("    " + (v.get("preskoceno") or v["chyba"].strip().splitlines()[-1]), flush=True)
                    break
                print("    " + ", ".join(f"{k} {u['s']:.1f} s" for k, u in v["useky"].items()), flush=True)
                time.sleep(3)  # ať se paměť grafické karty ustálí před další fází
            data["mereni"][rezim][faze] = behy
    return data


def _sluc(behy):
    """Víc běhů jedné fáze → jeden: časy medián, špičky maximum, stavy po skončení medián."""
    if len(behy) == 1:
        return behy[0]
    def sluc(hodnoty, klic):
        hodnoty = [h for h in hodnoty if h is not None]
        if not hodnoty:
            return None
        return max(hodnoty) if "spicka" in klic or "max" in klic else statistics.median(hodnoty)
    vys = dict(behy[0])
    vys["useky"] = {n: {k: sluc([b["useky"][n][k] for b in behy], k) for k in u} for n, u in behy[0]["useky"].items()}
    for stav in ("po", "po_uvolneni", "zaklad"):
        if stav in vys:
            vys[stav] = {k: sluc([b[stav][k] for b in behy], k) for k in vys[stav]}
    return vys


def c(x, mist=0, jednotka=""):
    """Číslo po česku (desetinná čárka), None = „–“."""
    if x is None:
        return "–"
    return f"{x:.{mist}f}".replace(".", ",") + jednotka


def tabulka(hlavicka, radky):
    return "\n".join(["| " + " | ".join(hlavicka) + " |", "|" + "---|" * len(hlavicka)]
                     + ["| " + " | ".join(r) + " |" for r in radky])


NAZVY = {"prepis:large-v3": "Přepis – Nejpřesnější (large-v3)", "prepis:turbo": "Přepis – Rychlá (turbo)",
         "prepis:medium": "Přepis – Úsporná (medium)", "casovani": "Přesné časování (wav2vec2)",
         "demucs": "Oddělení hlasu (Demucs)", "cely": "Celý přepis: Nejpřesnější + přesné časování (výchozí)",
         "cely:turbo": "Celý přepis: Rychlá + přesné časování", "cely:medium": "Celý přepis: Úsporná + přesné časování",
         "cely_hlas": "Celý přepis: Nejpřesnější + časování + oddělení hlasu",
         "cely_drzet": "Celý přepis: Nejpřesnější + časování, modely držet v paměti (uvolňování vypnuté)", "zruseni": "Přepis large-v3 zrušený v průběhu",
         "export:h264_nvenc": "H.264 – grafická karta (h264_nvenc)", "export:hevc_nvenc": "H.265 – grafická karta (hevc_nvenc)",
         "export:libx264": "H.264 – procesor (libx264)", "export:libx265": "H.265 – procesor (libx265)",
         "export:prores": "MOV ProRes 422 HQ (prores_ks)", "export:pruhledne": "Průhledné titulky ProRes 4444"}
HLAVNI = {"prepis": "prepis", "zruseni": "prepis", "casovani": "casovani", "demucs": "demucs", "export": "export",
          "cely": "cely", "cely_hlas": "cely", "cely_drzet": "cely"}


def zprava(data):
    s, v = data["system"], data["video"]
    r = ["# Měření zátěže počítače", "",
         f"Změřeno {data['datum']} skriptem `nastroje/zmer_zatez.py` (popis metody je v jeho hlavičce). "
         "Z těchto čísel vychází sekce „Zátěž počítače“ v README. Platí pro tento počítač a toto video – jinde "
         "se budou lišit; nic tu není odhad, pokud to u čísla není výslovně napsané.", "",
         "## Počítač a video", "", "```", s["popis"], f"RAM: {c(s['ram_gb'], 1)} GB", s["ffmpeg"], "```", "",
         f"Testovací video: {v['rozliseni']}, {c(v['fps'], 2)} fps, {c(v['delka_s'], 1)} s, {v['kodek']}, "
         f"{c(v['velikost_mb'], 1)} MB, řeč: {v['jazyk']}. "
         + (f"Každá fáze {data['opakovani']}× (časy medián, špičky maximum)." if data["opakovani"] > 1
            else "Každá fáze jednou."), ""]
    for rezim, nadpis in (("gpu", "Na grafické kartě"),
                          ("gpu-int8", "Na grafické kartě s málo volnou VRAM – úsporná přesnost výpočtu int8_float16"),
                          ("cpu", "Jen na procesoru (`KUPCAKE_CPU=1`)")):
        zmerene = {f: _sluc(b) for f, b in sorted(data["mereni"].get(rezim, {}).items(),
                                                  key=lambda x: FAZE.index(x[0]) if x[0] in FAZE else 99) if b}
        if not zmerene:
            continue
        r += [f"## {nadpis}", ""]
        poz = zmerene.get("pozadi", {}).get("useky", {}).get("pozadi")
        if poz:
            r += [f"Počítač těsně před měřením, bez měřené práce (ostatní běžící programy): procesor {c(poz['cpu_prumer'])} % "
                  f"(špička {c(poz['cpu_spicka'])} %), grafická karta {c(poz['gpu_prumer'])} % (špička {c(poz['gpu_spicka'])} %), "
                  f"příkon grafické karty {c(poz['prikon_prumer_w'])} W. O tolik jsou čísla níže zkreslená.", ""]
        r += ["### Přepis, časování, oddělení hlasu", ""]
        radky, nacitani, preskocene = [], [], []
        for f, b in zmerene.items():
            druh = f.partition(":")[0]
            if druh in ("export", "editor", "pozadi"):
                continue
            if "preskoceno" in b or "chyba" in b:
                preskocene.append(f"- {NAZVY[f]}: " + (b.get("preskoceno") or "chyba – " + b["chyba"].strip().splitlines()[-1]))
                continue
            u, e = b["useky"][HLAVNI[druh]], b["extra"]
            bezi_na = rezim if druh.startswith("cely") else e["zarizeni"] + (f" {e['compute']}" if "compute" in e else "")
            radky.append([NAZVY[f], bezi_na.replace("cuda", "gpu"), c(u["s"], 1, " s"),
                          c(e["delka_s"] / u["s"], 1, "×") if druh != "zruseni" else "–",
                          c(max(x["vram_spicka_mb"] or 0 for x in b["useky"].values()) if u["vram_spicka_mb"] is not None else None),
                          c(b["po"]["vram_mb"]), c(b["po_uvolneni"]["vram_mb"]),
                          c(max(x["ram_spicka_mb"] for x in b["useky"].values())), c(b["po"]["ram_mb"]),
                          c(b["po_uvolneni"]["ram_mb"]),
                          f"{c(u['cpu_prumer'])} / {c(u['cpu_spicka'])} %", f"{c(u['gpu_prumer'])} / {c(u['gpu_spicka'])} %",
                          c(u["prikon_spicka_w"], 0, " W"), c(u["teplota_max_c"], 0, " °C")])
            if druh.startswith("cely"):
                continue  # doba celého přepisu už načítání obsahuje
            nacitani.append([NAZVY[f]] + [c(b["useky"][k]["s"], 1, " s") if k in b["useky"] else "–"
                                         for k in ("knihovny", "nacteni", "zvuk")])
        r += [tabulka(["Fáze", "Běží na", "Doba", "Rychlost proti délce videa", "VRAM špička (MB)", "VRAM po skončení (MB)",
                       "VRAM po uvolnění (MB)", "RAM špička (MB)", "RAM po skončení (MB)", "RAM po uvolnění (MB)",
                       "Procesor prům. / špička", "GPU prům. / špička", "Příkon GPU špička", "Teplota GPU max."], radky), ""]
        r += preskocene + ([""] if preskocene else [])
        r += ["U jednotlivých kroků je doba čistá práce bez načítání, u celého přepisu všechno dohromady. Načítání (jednou, u zapnutého uvolňování paměti před každým přepisem):", "",
              tabulka(["Fáze", "Knihovny (PyTorch) – jen poprvé po spuštění", "Načtení modelu", "Načtení zvuku z videa"], nacitani), ""]
        exporty = [(f, b) for f, b in zmerene.items() if f.startswith("export:")]
        if exporty:
            radky = []
            for f, b in exporty:
                if "preskoceno" in b or "chyba" in b:
                    radky.append([NAZVY[f], b.get("preskoceno") or "chyba"] + ["–"] * 9)
                    continue
                u, e = b["useky"]["export"], b["extra"]
                radky.append([NAZVY[f], c(u["s"], 1, " s"), c(e["delka_s"] / u["s"], 1, "×"),
                              c(e["delka_s"] * e["fps"] / u["s"], 0),
                              f"{c(u['cpu_prumer'])} / {c(u['cpu_spicka'])} %", f"{c(u['gpu_prumer'])} / {c(u['gpu_spicka'])} %",
                              c(u["koder_spicka"], 0, " %"), c(u["vram_spicka_mb"]), c(u["ram_spicka_mb"]),
                              c(u["prikon_spicka_w"], 0, " W"), c(e["velikost_mb"], 1, " MB")])
            r += ["### Export", "", "Kvalita Vysoká, původní rozlišení a fps, zvuk AAC, titulky vypálené do obrazu.", "",
                  tabulka(["Kodér", "Doba", "Rychlost proti délce videa", "Snímků za sekundu", "Procesor prům. / špička",
                           "GPU prům. / špička", "Kodér GPU špička", "VRAM špička (MB)", "RAM špička (MB, FFmpeg + měřicí proces)",
                           "Příkon GPU špička", "Velikost souboru"], radky), ""]
        ed = zmerene.get("editor")
        if ed and "useky" in ed and ed["useky"]:
            nazvy = {"klid_bez_videa": "Okno otevřené, bez videa", "klid_s_videem": "Video a titulky načtené, nic se neděje",
                     "prehravani": "Přehrávání s titulky"}
            r += ["### Editor a přehrávání", "",
                  tabulka(["Stav", "Procesor celého počítače prům. / špička", "Procesor – jen aplikace", "GPU prům. / špička",
                           "VRAM (MB)", "RAM (MB)", "Příkon GPU prům."],
                          [[nazvy[n], f"{c(u['cpu_prumer'])} / {c(u['cpu_spicka'])} %", c(u["cpu_procesu"], 1, " %"),
                            f"{c(u['gpu_prumer'])} / {c(u['gpu_spicka'])} %", c(u["vram_spicka_mb"]), c(u["ram_spicka_mb"]),
                            c(u["prikon_prumer_w"], 0, " W")] for n, u in ed["useky"].items() if n in nazvy]), ""]
    r += ["## Místo na disku", "", tabulka(["Co", "Velikost"], [[k, c(x, 0, " MB")] for k, x in data["disk"].items()]), "",
          "## Jak čísla číst", "",
          "- **VRAM** je paměť grafické karty za celý počítač jako rozdíl proti stavu těsně před fází. Jiné programy "
          "(prohlížeč, Windows) ji během měření mohou o desítky MB změnit.",
          "- **VRAM po skončení** = modely zůstaly načtené (vypnuté „Uvolnit paměť grafické karty po přepisu“). "
          "**VRAM po uvolnění** = po zahození modelů (výchozí nastavení); zbytek je pracovní kontext CUDA, který "
          "grafická karta drží, dokud proces běží.",
          "- **RAM** je pracovní sada měřicího procesu (Python s knihovnami přepisu, bez okna aplikace) a jeho potomků "
          "(FFmpeg). Okno aplikace samotné je v tabulce „Editor a přehrávání“.",
          "- **Procesor** je vytížení všech jader celého počítače (100 % = všechna jádra naplno), tedy včetně ostatních "
          "programů; „jen aplikace“ je procesorový čas měřeného procesu a jeho potomků.",
          "- **GPU** je vytížení hlášené ovladačem (NVML), **Kodér GPU** vytížení hardwarového kodéru NVENC.",
          "- **RAM po uvolnění** neklesne na výchozí stav: část paměti si knihovny (PyTorch, CTranslate2) nechávají "
          "a systému ji vrátí až při zavření aplikace. Nejvíc je to vidět po oddělení hlasu na procesoru.",
          "- První načtení modelu nebo knihoven po startu Windows čte soubory z disku a trvá déle než další načtení "
          "(soubor už je v mezipaměti systému). Při úplně prvním běhu tohoto měření (28. 11. 2026) trvalo načtení "
          "PyTorch před časováním 42,9 s místo obvyklých 4–5 s.",
          "- Rychlost přepisu závisí na obsahu: testovací video je reklama s hudbou a pauzami, souvislá řeč jde "
          "pomaleji (z ní vychází odhad doby v aplikaci, `hardware.RYCHLOST`).", ""]
    return "\n".join(r)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("video", nargs="?")
    p.add_argument("--jazyk", default=None, help="kód jazyka řeči (cs, en…); bez něj ho Whisper rozpozná")
    p.add_argument("--rezimy", default="gpu,cpu")
    p.add_argument("--faze", default=",".join(FAZE))
    p.add_argument("--opakovani", type=int, default=1)
    p.add_argument("--vystup", default=str(KOREN / "docs" / "MERENI_ZATEZE.md"))
    p.add_argument("--jen-zprava", action="store_true")
    p.add_argument("--pridat", action="store_true")
    p.add_argument("--jedna", help=argparse.SUPPRESS)
    p.add_argument("--vysledek", help=argparse.SUPPRESS)
    p.add_argument("--slova", help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.jedna:
        return jedna(a)
    vystup = Path(a.vystup)
    surova = vystup.with_suffix(".json")
    if a.jen_zprava:
        data = json.loads(surova.read_text(encoding="utf-8"))
    else:
        if not a.video or not Path(a.video).is_file():
            p.error("chybí video")
        a.video = str(Path(a.video).resolve())
        data = zmer(a)
        if a.pridat and surova.exists():
            nova, data = data, json.loads(surova.read_text(encoding="utf-8"))
            for rezim, faze in nova["mereni"].items():  # nahradí jen znovu změřené fáze
                data["mereni"].setdefault(rezim, {}).update(faze)
            data["datum_doplneni"] = nova["datum"]
        surova.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    text = zprava(data)
    vystup.write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
