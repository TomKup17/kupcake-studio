# Cherrytop – Copyright (C) 2026 Tomáš Kupec
# SPDX-License-Identifier: GPL-3.0-only
"""Třešeň na titulku – značka aplikace Cherrytop: kresba (SVG) pro ikonu, logo i animaci.

Oranžová třešeň s tmavým obrysem sedí na řádku titulků: světlé slovo a modré (vybrané) slovo. Stejný kreslený
styl a barvy jako cupcake studia kupcake.studio (kupcake.py), odkud se berou i barvy, jiskřičky a animace.
Vše v plátně 256 × 256; ikona přidá tmavý zaoblený čtverec, animace kreslí bez pozadí.
"""
import kupcake
from kupcake import JISKRY, MODRA, ORANZOVA, POZADI, SVETLA, vykresli  # noqa: F401 – JISKRY a vykresli pro prekryti.py

MALE = (16, 24)          # u nich jen třešeň se stopkou nad jedním pruhem
STRED = (108, 118)       # střed třešně
POLOMER = 52
OBRYS = 9
jiskra = kupcake._jiskra


def telo(n=256):
    """Řádek titulků (bez třešně)."""
    if n in MALE:
        return f'<rect x="28" y="182" width="200" height="50" rx="25" fill="{SVETLA}"/>'
    return (f'<rect x="34" y="172" width="118" height="44" rx="22" fill="{SVETLA}"/>'
            f'<rect x="164" y="172" width="58" height="44" rx="22" fill="{MODRA}"/>')


def tresen(n=256, dy=0.0):
    """Třešeň se stopkou; dy = posun nahoru při poskakování (v jednotkách plátna)."""
    if n in MALE:
        return (f'<path d="M128,{62 - dy} Q134,{30 - dy} 166,{22 - dy}" fill="none" stroke="{SVETLA}" '
                f'stroke-width="20" stroke-linecap="round"/>'
                f'<circle cx="128" cy="{112 - dy}" r="56" fill="{ORANZOVA}"/>')
    x, y = STRED[0], STRED[1] - dy
    return (f'<path d="M{x},{y - 48} Q{x + 6},{y - 82} {x + 40},{y - 92}" fill="none" stroke="{SVETLA}" '
            f'stroke-width="11" stroke-linecap="round"/>'
            # tmavý obrys odděluje třešeň od slova, na kterém sedí
            f'<circle cx="{x}" cy="{y}" r="{POLOMER + OBRYS}" fill="{POZADI}"/>'
            f'<circle cx="{x}" cy="{y}" r="{POLOMER}" fill="{ORANZOVA}"/>'
            # jediný jemný odlesk
            f'<path d="M{x - 34},{y - 6} Q{x - 30},{y - 30} {x - 8},{y - 38}" fill="none" stroke="{SVETLA}" '
            f'stroke-opacity="0.7" stroke-width="9" stroke-linecap="round"/>')


def svg(n=256, pozadi=True, casti=("telo", "tresen"), dy=0.0):
    obsah = ""
    if "telo" in casti:
        obsah += telo(n)
    if "tresen" in casti:
        obsah += tresen(n, dy)
    if pozadi:
        obsah = f'<rect width="256" height="256" rx="56" fill="{POZADI}"/>' + obsah
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n}" height="{n}" viewBox="0 0 256 256">'
            f'{obsah}</svg>')


def pixmapa(velikost, pozadi=False):
    """Statická značka (logo v záhlaví, splash); ostrá i na displejích s vyšším DPI."""
    pix = vykresli(svg(24 if velikost <= 24 else 256, pozadi), velikost * 2)  # malá = zjednodušená kresba
    pix.setDevicePixelRatio(2)
    return pix


class Kresba(kupcake.Kresba):
    """Předkreslené vrstvy (řádek titulků, třešeň) – třešeň poskakuje, kolem probliknou modré jiskřičky."""

    def __init__(self, velikost):
        super().__init__(velikost, kresli=lambda casti: svg(256, False, casti))


class Animace(kupcake.CupcakeAnimace):
    """Animovaná třešeň (přepis, export, prázdný náhled, uvítání, O aplikaci). Běží jen, když je vidět."""

    def __init__(self, velikost=24, parent=None):
        super().__init__(velikost, parent, kresba=Kresba(velikost))
