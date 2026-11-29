# Cherrytop – Copyright (C) 2026 Tomáš Kupec
# SPDX-License-Identifier: GPL-3.0-only
"""Ikona Cherrytop (třešeň na titulku): PNG náhled a export do .ico. Kresba je v tresen.py.

  python ikona/ikona.py nahledy  -> icon_drafts/cherrytop.svg + .png
  python ikona/ikona.py export   -> cherrytop.ico (16–256 px), ikona/cherrytop.svg, cherrytop_16/24.svg,
                                    cherrytop_256.png

U 16 a 24 px je motiv zjednodušený na třešeň nad jedním pruhem (tresen.MALE).
Cupcake studia kupcake.studio (kupcake.py, kupcake.ico, ikona/kupcake*.svg) se tímhle skriptem nemění.
"""
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

KOREN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOREN))
import tresen  # noqa: E402

VELIKOSTI = [16, 24, 32, 48, 64, 128, 256]
NAZEV = "cherrytop"


def vykresli(svg_text, n):
    img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(svg_text.encode())).render(p, QRectF(0, 0, n, n))
    p.end()
    return img


def png_bytes(img):
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def nahled(cil):
    """Náhledový list: velká ikona, značka bez pozadí, skutečné velikosti na tmavém i světlém pruhu, malé zvětšené."""
    W, H = 900, 420
    list_ = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    list_.fill(QColor("#111214"))
    p = QPainter(list_)
    p.drawImage(24, 24, vykresli(tresen.svg(256), 256))
    p.drawImage(24, 300, vykresli(tresen.svg(256, False), 96))
    p.setPen(QColor(tresen.SVETLA))
    p.setFont(QFont("Segoe UI", 15, QFont.DemiBold))
    p.drawText(300, 46, "Cherrytop – třešeň na titulku")
    p.setPen(QColor("#8A8F98"))
    p.setFont(QFont("Segoe UI", 9))
    p.drawText(300, 66, "oranžová třešeň sedí na řádku titulků, modré slovo je to vybrané")
    p.drawText(130, 344, "bez pozadí")
    p.drawText(130, 362, "(záhlaví, animace)")
    for i, (pozadi, popis) in enumerate((("#202020", "hlavní panel – tmavý"), ("#F3F3F3", "hlavní panel – světlý"))):
        y = 84 + i * 90
        p.fillRect(300, y, 576, 76, QColor(pozadi))
        x = 316
        for n in (64, 48, 32, 24, 16):
            p.drawImage(x, y + (76 - n) // 2, vykresli(tresen.svg(n), n))
            x += n + 22
        p.setPen(QColor("#8A8F98"))
        p.drawText(640, y + 44, popis)
    p.drawText(420, 292, "16, 24 a 32 px zvětšené:")
    x = 420
    for n in (16, 24, 32):
        p.drawImage(x, 304, vykresli(tresen.svg(n), n).scaled(96, 96, Qt.IgnoreAspectRatio, Qt.FastTransformation))
        x += 130
    p.end()
    list_.save(str(cil))


def export_ico():
    obrazky = [(n, png_bytes(vykresli(tresen.svg(n), n))) for n in VELIKOSTI]
    # ICO: hlavička + adresář + PNG data (Windows Vista+ podporuje PNG ve všech velikostech)
    data = struct.pack("<HHH", 0, 1, len(obrazky))
    offset = 6 + 16 * len(obrazky)
    adresar, telo = b"", b""
    for n, png in obrazky:
        adresar += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(png), offset + len(telo))
        telo += png
    (KOREN / f"{NAZEV}.ico").write_bytes(data + adresar + telo)
    (KOREN / "ikona" / f"{NAZEV}.svg").write_text(tresen.svg(256), encoding="utf-8")
    for n in tresen.MALE:
        (KOREN / "ikona" / f"{NAZEV}_{n}.svg").write_text(tresen.svg(n), encoding="utf-8")
    vykresli(tresen.svg(256), 256).save(str(KOREN / "ikona" / f"{NAZEV}_256.png"))


if __name__ == "__main__":
    app = QGuiApplication(sys.argv[:1])
    if sys.argv[1] == "nahledy":
        slozka = KOREN / "icon_drafts"
        slozka.mkdir(exist_ok=True)
        (slozka / f"{NAZEV}.svg").write_text(tresen.svg(256), encoding="utf-8")
        nahled(slozka / f"{NAZEV}.png")
        print("náhledy:", slozka)
    elif sys.argv[1] == "export":
        export_ico()
        print("ikona:", KOREN / f"{NAZEV}.ico")
