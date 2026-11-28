# kupcake.studio – Copyright (C) 2026 Tomáš Kupec
# SPDX-License-Identifier: GPL-3.0-only
"""Rozpoznání hardwaru pro přepis a volba výpočtu.

GPU: NVIDIA s CUDA – název a volná VRAM přes NVML (knihovna ovladače NVIDIA, bez načítání PyTorch),
použitelnost CUDA podle CTranslate2. Procesor: název z registru Windows.

Volba (Whisper large-v3): NVIDIA s ≥ 6 GB volné VRAM → float16, 4–6 GB → int8_float16, méně nebo bez
NVIDIA → procesor (int8). Menší modely (turbo, medium) potřebují méně VRAM. Uživatel může výpočet vynutit
na procesor (Nastavení → Přepis počítat na), pro testy i proměnnými prostředí:
  KUPCAKE_CPU=1        – jako by žádná NVIDIA GPU nebyla (přepis, zarovnání i export na procesoru),
  KUPCAKE_VRAM_GB=4.5  – předstíraná volná VRAM (vyzkoušení prahů na silné kartě).
"""
import ctypes
import os
from dataclasses import dataclass

# model → (min. volná VRAM pro float16, min. pro int8_float16) v GB. Změřené špičky celého přepisu s přesným
# časováním (docs/MERENI_ZATEZE.md): large-v3 4,3 / 2,5 GB, turbo 2,4 / 2,1 GB, medium 2,3 / 2,3 GB – všechny
# prahy jsou nad nimi. S modely drženými v paměti zároveň (vypnuté uvolňování) má large-v3 float16 špičku 6,1 GB;
# když by se pak časování nevešlo, prepis.py model přepisu před časováním zahodí (ZAROVNANI_VRAM_GB).
PRAHY = {"large-v3": (6.0, 4.0), "turbo": (3.5, 2.5), "medium": (3.5, 2.5)}
# tolik volné VRAM potřebuje přesné časování (změřená špička 2,1 GB + rezerva); když tolik volné není a model
# přepisu má zůstat v paměti, prepis.py ho před časováním přece jen zahodí
ZAROVNANI_VRAM_GB = 2.5
# rychlost přepisu jako násobek reálného času – změřeno na RTX 4070 SUPER a i7-12700KF (20 vláken),
# 60 s souvislé řeči (150 slov), beam 5; na jiném hardwaru jen odhad (procesor se škáluje podle vláken)
RYCHLOST = {
    ("cuda", "float16"): {"large-v3": 12.0, "turbo": 39.0, "medium": 20.0},
    ("cuda", "int8_float16"): {"large-v3": 11.0, "turbo": 35.0, "medium": 16.5},
    ("cpu", "int8"): {"large-v3": 1.2, "turbo": 3.1, "medium": 1.9},
}
VLAKNA_MERENI = 20
ZAROVNANI = {"cuda": 65.0, "cpu": 8.0}      # přesné časování jako násobek reálného času
# Načítání (s) – změřeno 28. 11. 2026 na stejném počítači (docs/MERENI_ZATEZE.md), zaokrouhleno nahoru. Se zapnutým
# „Uvolnit paměť grafické karty po přepisu“ (výchozí) se modely načítají před každým přepisem. Platí pro soubor
# modelu, který už má Windows v mezipaměti; první načtení po startu počítače čte z disku a trvá déle.
NACTENI_S = {"cuda": {"large-v3": 3.5, "turbo": 2.0, "medium": 2.0},   # model přepisu (na GPU i knihovny CUDA) + zvuk
             "cpu": {"large-v3": 5.5, "turbo": 3.0, "medium": 3.0}}
NACTENI_ZAROVNANI_S = {"cuda": 6.0, "cpu": 5.5}  # model přesného časování + PyTorch (ten jen poprvé po spuštění)
ZVUK_S = 0.5                                # jen zvuk z videa – model přepisu je ještě v paměti z minula
DEMUCS = {"cuda": 56.0, "cpu": 3.9}         # oddělení hlasu jako násobek reálného času (změřeno tamtéž)
NACTENI_DEMUCS_S = 2.0                      # model Demucs a jeho knihovny


@dataclass
class Hardware:
    gpu: str = ""            # název NVIDIA karty, "" = žádná
    vram_celkem: float = 0.0  # GB
    vram_volna: float = 0.0   # GB
    cuda: bool = False        # CTranslate2 vidí CUDA zařízení
    cpu: str = ""
    vlakna: int = 1


def _nvml():
    """(název, VRAM celkem, VRAM volná) první NVIDIA karty, nebo None."""
    try:
        nvml = ctypes.WinDLL("nvml.dll")
    except OSError:
        try:
            nvml = ctypes.WinDLL(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                                              "NVIDIA Corporation", "NVSMI", "nvml.dll"))
        except OSError:
            return None

    class Pamet(ctypes.Structure):
        _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]
    try:
        if nvml.nvmlInit_v2() != 0:
            return None
        try:
            zarizeni = ctypes.c_void_p()
            if nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(zarizeni)) != 0:
                return None
            jmeno = ctypes.create_string_buffer(96)
            nvml.nvmlDeviceGetName(zarizeni, jmeno, 96)
            pamet = Pamet()
            if nvml.nvmlDeviceGetMemoryInfo(zarizeni, ctypes.byref(pamet)) != 0:
                return None
            return jmeno.value.decode(errors="replace"), pamet.total / 2**30, pamet.free / 2**30
        finally:
            nvml.nvmlShutdown()
    except (OSError, AttributeError):
        return None


def start_pocitace():
    """Kdy naposledy nastartoval Windows (čas jako time.time())."""
    import time
    tiky = ctypes.windll.kernel32.GetTickCount64
    tiky.restype = ctypes.c_ulonglong
    return time.time() - tiky() / 1000


def volna_vram_gb():
    """Právě volná paměť grafické karty v GB, nebo None (bez NVIDIA / vynucený procesor)."""
    if vynuceny_procesor():
        return None
    gpu = _nvml()
    return gpu[2] if gpu else None


def _cpu():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return " ".join(winreg.QueryValueEx(k, "ProcessorNameString")[0].split())
    except OSError:
        return ""


def _windows():
    """„Windows 11 Home 25H2 (build 26300.1234)“ – registr hlásí u Windows 11 pořád „Windows 10“, opraví se podle buildu."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            def hodnota(jmeno, vychozi=""):
                try:
                    return winreg.QueryValueEx(k, jmeno)[0]
                except OSError:
                    return vychozi
            nazev, build = str(hodnota("ProductName", "Windows")), str(hodnota("CurrentBuild", "?"))
            if build.isdigit() and int(build) >= 22000:
                nazev = nazev.replace("Windows 10", "Windows 11")
            return f"{nazev} {hodnota('DisplayVersion')} (build {build}.{hodnota('UBR', 0)})"
    except OSError:
        import platform
        return platform.platform()


def _ovladac_nvidia():
    try:
        nvml = ctypes.WinDLL("nvml.dll")
        if nvml.nvmlInit_v2() != 0:
            return ""
        try:
            verze = ctypes.create_string_buffer(80)
            return verze.value.decode() if nvml.nvmlSystemGetDriverVersion(verze, 80) == 0 else ""
        finally:
            nvml.nvmlShutdown()
    except (OSError, AttributeError):
        return ""


def info_o_systemu():
    """Text pro hlášení chyb: verze aplikace, Windows, procesor, grafická karta, ovladač, CUDA, volby přepisu."""
    import platform
    import sys

    from PySide6 import __version__ as pyside
    from version import DATUM, VERZE
    hw = zjisti()
    try:
        import ctranslate2
        cuda = ctranslate2.get_cuda_device_count()
        cuda_text = f"ano ({cuda} zařízení, CTranslate2 {ctranslate2.__version__})" if cuda else "ne"
    except Exception as e:
        cuda_text = f"nelze zjistit ({e})"
    if vynuceny_procesor():
        cuda_text += " – vynucen procesor (KUPCAKE_CPU)"
    radky = [
        f"kupcake.studio {VERZE} (sestaveno {DATUM}){'' if getattr(sys, 'frozen', False) else ' – ze zdrojového kódu'}",
        f"Windows: {_windows()}",
        f"Procesor: {hw.cpu or '?'} ({hw.vlakna} vláken)",
        f"Grafická karta: {f'{hw.gpu}, {hw.vram_celkem:.1f} GB VRAM ({hw.vram_volna:.1f} GB volné)' if hw.gpu else 'NVIDIA nenalezena'}",
        f"Ovladač NVIDIA: {_ovladac_nvidia() or '–'}",
        f"CUDA: {cuda_text}",
        f"Přepis by běžel na: {' / '.join(volba('large-v3', hw=hw))}",
        f"Python {platform.python_version()}, PySide6 {pyside}",
    ]
    return "\n".join(radky)


def vynuceny_procesor():
    return os.environ.get("KUPCAKE_CPU", "") not in ("", "0")


def zjisti():
    """Aktuální stav (volná VRAM se mění – volá se před každým přepisem)."""
    hw = Hardware(cpu=_cpu(), vlakna=os.cpu_count() or 1)
    if vynuceny_procesor():
        return hw
    gpu = _nvml()
    if gpu:
        hw.gpu, hw.vram_celkem, hw.vram_volna = gpu
    try:
        import ctranslate2
        hw.cuda = ctranslate2.get_cuda_device_count() > 0
    except Exception:
        hw.cuda = False
    if os.environ.get("KUPCAKE_VRAM_GB"):
        hw.vram_volna = float(os.environ["KUPCAKE_VRAM_GB"])
    return hw


def volba(model="large-v3", rezim="auto", hw=None):
    """(zařízení, compute_type) pro přepis. rezim: "auto" nebo "cpu" (vynutit procesor)."""
    hw = hw or zjisti()
    plne, usporne = PRAHY.get(model, PRAHY["large-v3"])
    if rezim != "cpu" and hw.gpu and hw.cuda:
        if hw.vram_volna >= plne:
            return "cuda", "float16"
        if hw.vram_volna >= usporne:
            return "cuda", "int8_float16"
    return "cpu", "int8"


def popis(zarizeni, hw=None):
    """„NVIDIA GeForce RTX 4070 SUPER (12 GB)“ / „procesor Intel Core i7-12700KF (20 vláken)“."""
    from i18n import t
    hw = hw or zjisti()
    if zarizeni == "cuda" and hw.gpu:
        return f"{hw.gpu} ({hw.vram_celkem:.0f} GB)"
    return t("hw.procesor", cpu=hw.cpu or "CPU", vlakna=hw.vlakna)


def odhad_s(delka, model, zarizeni, compute, presne=True, vlakna=None, nacteny=False, oddelit_hlas=False):
    """Odhad doby přepisu (s) videa o délce delka (s) – počítá se souvislou řečí (ticho jde rychleji).
    nacteny = model přepisu ještě drží paměť z minula (vypnuté „Uvolnit paměť grafické karty po přepisu“),
    takže se nenačítá znovu; jinak se s načtením počítá u každého přepisu. oddelit_hlas = navíc Demucs."""
    rychlost = RYCHLOST.get((zarizeni, compute), RYCHLOST[("cpu", "int8")]).get(model, 1.0)
    zarovnani, demucs = ZAROVNANI[zarizeni], DEMUCS[zarizeni]
    if zarizeni == "cpu":  # slabší procesor = pomaleji (zhruba úměrně počtu vláken, s rezervou)
        k = min(max((vlakna or os.cpu_count() or 4) / VLAKNA_MERENI, 0.15), 1.0) ** 0.8
        rychlost, zarovnani, demucs = rychlost * k, zarovnani * k, demucs * k
    nacteni = NACTENI_S[zarizeni]
    cas = (ZVUK_S if nacteny else nacteni.get(model, nacteni["large-v3"])) + delka / rychlost
    if presne:
        cas += (0 if nacteny else NACTENI_ZAROVNANI_S[zarizeni]) + delka / zarovnani
    if oddelit_hlas:
        cas += (0 if nacteny else NACTENI_DEMUCS_S) + delka / demucs
    return cas
