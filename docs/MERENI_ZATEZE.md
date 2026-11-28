# Měření zátěže počítače

Změřeno 2026-11-28 skriptem `nastroje/zmer_zatez.py` (popis metody je v jeho hlavičce). Z těchto čísel vychází sekce „Zátěž počítače“ v README. Platí pro tento počítač a toto video – jinde se budou lišit; nic tu není odhad, pokud to u čísla není výslovně napsané.

## Počítač a video

```
kupcake.studio 1.0.0-beta.3 (sestaveno 2026-11-16) – ze zdrojového kódu
Windows: Windows 11 Home 26H2 (build 26300.10075)
Procesor: 12th Gen Intel(R) Core(TM) i7-12700KF (20 vláken)
Grafická karta: NVIDIA GeForce RTX 4070 SUPER, 12.0 GB VRAM (9.4 GB volné)
Ovladač NVIDIA: 621.40
CUDA: ano (1 zařízení, CTranslate2 4.8.4)
Přepis by běžel na: cuda / float16
Python 3.12.4, PySide6 6.12.0
RAM: 31,8 GB
ffmpeg version 9.0.2-full_build-www.gyan.dev
```

Testovací video: 1920×1080, 30,00 fps, 189,0 s, h264, 220,5 MB, řeč: cs. Každá fáze 2× (časy medián, špičky maximum).

## Na grafické kartě

Počítač těsně před měřením, bez měřené práce (ostatní běžící programy): procesor 9 % (špička 19 %), grafická karta 18 % (špička 57 %), příkon grafické karty 27 W. O tolik jsou čísla níže zkreslená.

### Přepis, časování, oddělení hlasu

| Fáze | Běží na | Doba | Rychlost proti délce videa | VRAM špička (MB) | VRAM po skončení (MB) | VRAM po uvolnění (MB) | RAM špička (MB) | RAM po skončení (MB) | RAM po uvolnění (MB) | Procesor prům. / špička | GPU prům. / špička | Příkon GPU špička | Teplota GPU max. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Přepis – Nejpřesnější (large-v3) | gpu float16 | 10,3 s | 18,4× | 4503 | 4227 | 263 | 3146 | 805 | 787 | 19 / 46 % | 75 / 97 % | 125 W | 54 °C |
| Přepis – Rychlá (turbo) | gpu float16 | 3,6 s | 52,3× | 2448 | 2385 | 190 | 1734 | 803 | 786 | 19 / 23 % | 57 / 98 % | 122 W | 54 °C |
| Přepis – Úsporná (medium) | gpu float16 | 7,2 s | 26,3× | 2344 | 2143 | 210 | 1705 | 804 | 786 | 19 / 30 % | 66 / 86 % | 110 W | 52 °C |
| Přesné časování (wav2vec2) | gpu | 1,0 s | 182,2× | 2145 | 2068 | 152 | 2113 | 1182 | 1182 | 8 / 11 % | 46 / 76 % | 143 W | 55 °C |
| Oddělení hlasu (Demucs) | gpu | 3,3 s | 56,5× | 951 | 951 | 227 | 1869 | 1522 | 1522 | 58 / 66 % | 64 / 92 % | 153 W | 54 °C |
| Celý přepis: Nejpřesnější + přesné časování (výchozí) | gpu | 19,0 s | 10,0× | 4282 | 2167 | 252 | 3167 | 1690 | 1690 | 14 / 32 % | 47 / 96 % | 143 W | 61 °C |
| Celý přepis: Rychlá + přesné časování | gpu | 11,7 s | 16,2× | 2419 | 1996 | 255 | 2650 | 1694 | 1694 | 12 / 28 % | 26 / 96 % | 129 W | 62 °C |
| Celý přepis: Úsporná + přesné časování | gpu | 14,4 s | 13,1× | 2291 | 2227 | 247 | 2644 | 1694 | 1694 | 12 / 23 % | 39 / 96 % | 131 W | 70 °C |
| Celý přepis: Nejpřesnější + časování + oddělení hlasu | gpu | 22,2 s | 8,5× | 4341 | 1773 | 245 | 4412 | 2094 | 2094 | 20 / 66 % | 50 / 96 % | 156 W | 69 °C |
| Celý přepis: Nejpřesnější + časování, modely držet v paměti (uvolňování vypnuté) | gpu | 18,6 s | 10,2× | 6065 | 6065 | 245 | 3193 | 1710 | 1703 | 13 / 30 % | 47 / 98 % | 134 W | 64 °C |
| Přepis large-v3 zrušený v průběhu | gpu float16 | 3,8 s | – | 4275 | 4083 | 179 | 3190 | 804 | 787 | 14 / 25 % | 63 / 89 % | 128 W | 54 °C |

U jednotlivých kroků je doba čistá práce bez načítání, u celého přepisu všechno dohromady. Načítání (jednou, u zapnutého uvolňování paměti před každým přepisem):

| Fáze | Knihovny (PyTorch) – jen poprvé po spuštění | Načtení modelu | Načtení zvuku z videa |
|---|---|---|---|
| Přepis – Nejpřesnější (large-v3) | – | 2,7 s | 0,3 s |
| Přepis – Rychlá (turbo) | – | 1,5 s | 0,2 s |
| Přepis – Úsporná (medium) | – | 1,4 s | 0,2 s |
| Přesné časování (wav2vec2) | 4,6 s | 1,2 s | – |
| Oddělení hlasu (Demucs) | 1,6 s | 0,4 s | – |
| Přepis large-v3 zrušený v průběhu | – | 2,5 s | 0,2 s |

### Export

Kvalita Vysoká, původní rozlišení a fps, zvuk AAC, titulky vypálené do obrazu.

| Kodér | Doba | Rychlost proti délce videa | Snímků za sekundu | Procesor prům. / špička | GPU prům. / špička | Kodér GPU špička | VRAM špička (MB) | RAM špička (MB, FFmpeg + měřicí proces) | Příkon GPU špička | Velikost souboru |
|---|---|---|---|---|---|---|---|---|---|---|
| H.264 – grafická karta (h264_nvenc) | 19,6 s | 9,7× | 290 | 16 / 22 % | 6 / 10 % | 100 % | 273 | 540 | 55 W | 249,5 MB |
| H.265 – grafická karta (hevc_nvenc) | 15,6 s | 12,1× | 364 | 19 / 26 % | 7 / 27 % | 100 % | 271 | 526 | 58 W | 169,1 MB |
| H.264 – procesor (libx264) | 41,0 s | 4,6× | 138 | 93 / 99 % | 1 / 44 % | 0 % | 130 | 1265 | 21 W | 151,0 MB |
| H.265 – procesor (libx265) | 108,2 s | 1,7× | 52 | 68 / 86 % | 1 / 99 % | 0 % | 319 | 1046 | 38 W | 83,3 MB |
| MOV ProRes 422 HQ (prores_ks) | 60,9 s | 3,1× | 93 | 99 / 100 % | 1 / 89 % | 0 % | 83 | 476 | 36 W | 4563,1 MB |
| Průhledné titulky ProRes 4444 | 69,0 s | 2,7× | 82 | 94 / 100 % | 0 / 3 % | 0 % | 0 | 1209 | 21 W | 1249,7 MB |

### Editor a přehrávání

| Stav | Procesor celého počítače prům. / špička | Procesor – jen aplikace | GPU prům. / špička | VRAM (MB) | RAM (MB) | Příkon GPU prům. |
|---|---|---|---|---|---|---|
| Okno otevřené, bez videa | 8 / 11 % | 0,7 % | 8 / 10 % | 21 | 204 | 22 W |
| Video a titulky načtené, nic se neděje | 7 / 8 % | 0,4 % | 0 / 0 % | 193 | 351 | 21 W |
| Přehrávání s titulky | 8 / 12 % | 1,2 % | 17 / 66 % | 190 | 382 | 23 W |

## Na grafické kartě s málo volnou VRAM – úsporná přesnost výpočtu int8_float16

### Přepis, časování, oddělení hlasu

| Fáze | Běží na | Doba | Rychlost proti délce videa | VRAM špička (MB) | VRAM po skončení (MB) | VRAM po uvolnění (MB) | RAM špička (MB) | RAM po skončení (MB) | RAM po uvolnění (MB) | Procesor prům. / špička | GPU prům. / špička | Příkon GPU špička | Teplota GPU max. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Přepis – Nejpřesnější (large-v3) | gpu int8_float16 | 10,1 s | 18,8× | 2419 | 2160 | 176 | 3405 | 806 | 788 | 15 / 26 % | 67 / 93 % | 115 W | 61 °C |
| Přepis – Rychlá (turbo) | gpu int8_float16 | 3,3 s | 57,9× | 1395 | 1267 | 179 | 1864 | 804 | 786 | 18 / 29 % | 42 / 91 % | 114 W | 62 °C |
| Přepis – Úsporná (medium) | gpu int8_float16 | 7,3 s | 25,8× | 1363 | 1203 | 179 | 1899 | 805 | 788 | 16 / 26 % | 59 / 76 % | 102 W | 63 °C |
| Celý přepis: Nejpřesnější + přesné časování (výchozí) | gpu-int8 | 21,8 s | 8,7× | 2451 | 2161 | 245 | 3185 | 1709 | 1709 | 13 / 27 % | 37 / 100 % | 128 W | 60 °C |
| Celý přepis: Rychlá + přesné časování | gpu-int8 | 12,3 s | 15,3× | 2051 | 2051 | 245 | 2656 | 1708 | 1708 | 12 / 24 % | 22 / 100 % | 114 W | 58 °C |
| Celý přepis: Úsporná + přesné časování | gpu-int8 | 16,4 s | 11,5× | 2285 | 2285 | 247 | 2650 | 1712 | 1712 | 13 / 24 % | 33 / 88 % | 108 W | 57 °C |

U jednotlivých kroků je doba čistá práce bez načítání, u celého přepisu všechno dohromady. Načítání (jednou, u zapnutého uvolňování paměti před každým přepisem):

| Fáze | Knihovny (PyTorch) – jen poprvé po spuštění | Načtení modelu | Načtení zvuku z videa |
|---|---|---|---|
| Přepis – Nejpřesnější (large-v3) | – | 4,2 s | 0,2 s |
| Přepis – Rychlá (turbo) | – | 2,3 s | 0,2 s |
| Přepis – Úsporná (medium) | – | 2,2 s | 0,2 s |

## Jen na procesoru (`KUPCAKE_CPU=1`)

Počítač těsně před měřením, bez měřené práce (ostatní běžící programy): procesor 7 % (špička 9 %), grafická karta 0 % (špička 2 %), příkon grafické karty 21 W. O tolik jsou čísla níže zkreslená.

### Přepis, časování, oddělení hlasu

| Fáze | Běží na | Doba | Rychlost proti délce videa | VRAM špička (MB) | VRAM po skončení (MB) | VRAM po uvolnění (MB) | RAM špička (MB) | RAM po skončení (MB) | RAM po uvolnění (MB) | Procesor prům. / špička | GPU prům. / špička | Příkon GPU špička | Teplota GPU max. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Přepis – Nejpřesnější (large-v3) | cpu int8 | 100,0 s | 1,9× | 0 | 0 | 0 | 3171 | 1801 | 204 | 96 / 99 % | 0 / 2 % | 21 W | 44 °C |
| Přepis – Rychlá (turbo) | cpu int8 | 38,2 s | 5,0× | 0 | 0 | 0 | 1803 | 1086 | 203 | 92 / 96 % | 0 / 0 % | 21 W | 43 °C |
| Přepis – Úsporná (medium) | cpu int8 | 60,8 s | 3,1× | 0 | 0 | 0 | 1764 | 1010 | 184 | 92 / 98 % | 0 / 0 % | 21 W | 42 °C |
| Přesné časování (wav2vec2) | cpu | 12,8 s | 14,7× | 0 | 0 | 0 | 2285 | 2257 | 1078 | 62 / 66 % | 0 / 0 % | 21 W | 42 °C |
| Oddělení hlasu (Demucs) | cpu | 48,9 s | 3,9× | 0 | 0 | 0 | 2300 | 2058 | 2016 | 62 / 69 % | 0 / 0 % | 21 W | 42 °C |
| Celý přepis: Nejpřesnější + přesné časování (výchozí) | cpu | 122,8 s | 1,5× | 0 | 0 | 0 | 3088 | 2331 | 1152 | 83 / 97 % | 0 / 5 % | 22 W | 39 °C |
| Celý přepis: Rychlá + přesné časování | cpu | 59,1 s | 3,2× | 0 | 0 | 0 | 2358 | 2318 | 1138 | 76 / 97 % | 0 / 13 % | 21 W | 40 °C |
| Celý přepis: Úsporná + přesné časování | cpu | 81,1 s | 2,3× | 0 | 0 | 0 | 2377 | 2339 | 1159 | 80 / 96 % | 0 / 2 % | 21 W | 41 °C |
| Celý přepis: Nejpřesnější + časování + oddělení hlasu | cpu | 171,7 s | 1,1× | 0 | 0 | 0 | 5166 | 3616 | 2413 | 79 / 96 % | 0 / 2 % | 21 W | 42 °C |

U jednotlivých kroků je doba čistá práce bez načítání, u celého přepisu všechno dohromady. Načítání (jednou, u zapnutého uvolňování paměti před každým přepisem):

| Fáze | Knihovny (PyTorch) – jen poprvé po spuštění | Načtení modelu | Načtení zvuku z videa |
|---|---|---|---|
| Přepis – Nejpřesnější (large-v3) | – | 4,8 s | 0,2 s |
| Přepis – Rychlá (turbo) | – | 2,4 s | 0,2 s |
| Přepis – Úsporná (medium) | – | 2,3 s | 0,2 s |
| Přesné časování (wav2vec2) | 4,4 s | 0,9 s | – |
| Oddělení hlasu (Demucs) | 1,5 s | 0,2 s | – |

## Místo na disku

| Co | Velikost |
|---|---|
| Whisper large-v3 | 2948 MB |
| Whisper turbo | 1547 MB |
| Whisper medium | 1460 MB |
| časování cs (comodoro/wav2vec2-xls-r-300m-cs-250) | 1204 MB |
| Demucs htdemucs | 80 MB |
| sestavená aplikace (dist\KupcakeStudio) | 7089 MB |

## Jak čísla číst

- **VRAM** je paměť grafické karty za celý počítač jako rozdíl proti stavu těsně před fází. Jiné programy (prohlížeč, Windows) ji během měření mohou o desítky MB změnit.
- **VRAM po skončení** = modely zůstaly načtené (vypnuté „Uvolnit paměť grafické karty po přepisu“). **VRAM po uvolnění** = po zahození modelů (výchozí nastavení); zbytek je pracovní kontext CUDA, který grafická karta drží, dokud proces běží.
- **RAM** je pracovní sada měřicího procesu (Python s knihovnami přepisu, bez okna aplikace) a jeho potomků (FFmpeg). Okno aplikace samotné je v tabulce „Editor a přehrávání“.
- **Procesor** je vytížení všech jader celého počítače (100 % = všechna jádra naplno), tedy včetně ostatních programů; „jen aplikace“ je procesorový čas měřeného procesu a jeho potomků.
- **GPU** je vytížení hlášené ovladačem (NVML), **Kodér GPU** vytížení hardwarového kodéru NVENC.
- **RAM po uvolnění** neklesne na výchozí stav: část paměti si knihovny (PyTorch, CTranslate2) nechávají a systému ji vrátí až při zavření aplikace. Nejvíc je to vidět po oddělení hlasu na procesoru.
- První načtení modelu nebo knihoven po startu Windows čte soubory z disku a trvá déle než další načtení (soubor už je v mezipaměti systému). Při úplně prvním běhu tohoto měření (28. 11. 2026) trvalo načtení PyTorch před časováním 42,9 s místo obvyklých 4–5 s.
- Rychlost přepisu závisí na obsahu: testovací video je reklama s hudbou a pauzami, souvislá řeč jde pomaleji (z ní vychází odhad doby v aplikaci, `hardware.RYCHLOST`).
