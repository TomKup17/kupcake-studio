# Cherrytop

**English** | [Čeština](README.cs.md)

An app by kupcake.studio, the creative studio of Tomáš Kupec (iamtom.kup). The name is always written
`Cherrytop`, in the app and in files and folders alike. Earlier working names: Spellcast, tkStudio,
kupcake.studio (up to 1.0.0-beta.6; that name now belongs to the studio, and the repository keeps its
address `kupcake-studio`).

> **Name and logo:** the name **Cherrytop**, its logo and icon (a cherry on a caption), the cupcake logo and icon of kupcake.studio and the kupcake.studio and iamtom.kup brands
> **are not covered by the code licence** – they must not be used for modified versions or other projects
> without the author's consent. **The official version is only available from the author's website
> [tomkup.cz](https://tomkup.cz) and from this repository** (Releases); installers from other sources may have been modified. Report security issues as described in
> [SECURITY.md](SECURITY.md).

Automatic subtitles from video: speech transcription (faster-whisper large-v3 on the GPU), a subtitle editor
with a word-level timeline, live preview in the mpv player and burning the subtitles into the video with
FFmpeg (NVENC).

## Beta version

This is a **public test version** (`1.0.0-beta.6`). The app works, but it **may contain bugs** and some
features may still change. On first launch a welcome window shows this notice – you continue only after
ticking **"I understand"** (it shows again only for a new major version, e.g. the move to 1.0).

- Save your work regularly (Ctrl+S); on top of that the project is saved automatically every 2 minutes
  and the app offers to restore it after a crash.
- **The original video is never overwritten** – the app blocks exporting into the same file. Backups are
  still recommended.
- **How to report a bug:** Help → Report a bug / Feedback (or the link in the welcome window). When the app
  shows an error window, click **"Copy report"** and paste it into your message – it contains the version,
  the system and the error trace, not your videos. A description of the steps that led to the error helps
  too, as does the log from `%LOCALAPPDATA%\Cherrytop\logs`.

## No warranty

Cherrytop is free and **provided as is, without any warranty** – express or implied, including the
warranty of merchantability or fitness for a particular purpose. The author is not liable for damage caused
by using it, to the extent permitted by law. See sections 15 and 16 of the
[GNU GPL v3](https://www.gnu.org/licenses/gpl-3.0.html) licence (full text in [LICENSE](LICENSE)).
In the app: About → "Provided without warranty · GPL-3.0". The complete **Terms of Use** are in
[TERMS.md](TERMS.md) (Czech: [TERMS.cs.md](TERMS.cs.md)); the app shows them in About and in the welcome
window, the installer on its licence page.

## Privacy

Everything is processed **only on your computer** – transcription, word timing, voice separation, preview,
playback and export. Videos, audio, transcripts, subtitles, projects and settings are **never sent anywhere**
and the app **collects no data**: no telemetry, no accounts, no analytics, no identifiers. We can't claim
that the app never talks to the internet, though – it connects in exactly these cases:

| When | Where | What is sent | How to turn it off |
|---|---|---|---|
| **Checking for a new version** – 5 s after start, at most once every 24 h | `api.github.com` (GitHub, Microsoft) | a normal HTTPS request for the list of releases; header `User-Agent: Cherrytop/<version>`. Like any server, GitHub sees your IP address. Nothing else. | Settings → **Check for new versions** |
| **Downloading a model** – only after your consent in a dialog (name, size, source), the first time a given transcription accuracy, timing language or voice separation is used | `huggingface.co` (+ its CDN `*.hf.co`, `*.huggingface.co`); Demucs from `dl.fbaipublicfiles.com` (Meta) | an HTTPS request for the specific model files + `User-Agent` as above. The server sees your IP address and **which model** you download (so e.g. that you are timing a Czech video). No video, audio or text. | don't give consent (transcription then won't run, or runs without that step) |
| **Installing with the small installer** `Cherrytop-Setup.exe` (not the app itself) – only while it runs | `github.com` (the installer parts of the same release); the AI models you tick on its options page from `huggingface.co` / `dl.fbaipublicfiles.com` | HTTPS requests for those files; the servers see your IP address and which files you download. Each file is checked against its SHA-256. | use the full installer (`.exe` + `.bin` parts), or untick the models – the app then asks before downloading them |
| **Links** – Help → Report a bug, buttons in About, "Download" for a new version | **your browser** opens the page from `links.py`, or the release page on `github.com` | nothing – a page just opens; the app itself **never downloads or runs an installer** | click only when you want to |

What the app also does so that nothing "leaks" on its own:

- the Hugging Face libraries (`transformers`, `huggingface_hub`) are forced **offline** with telemetry off
  (`HF_HUB_OFFLINE`, `HF_HUB_DISABLE_TELEMETRY` in `cesty.py`); models are downloaded only by `stahovani.py`
  and never without asking,
- downloads and redirects may only go over HTTPS and only to the hosts above; every file is checked against
  its **SHA-256** from `manifest_modelu.py` – a different file is deleted (see [SECURITY.md](SECURITY.md)),
- FFmpeg and mpv may read **local files only** (`-protocol_whitelist file`, mpv without youtube-dl, without
  scripts and config from the user profile) – a "video" that is really a playlist of internet addresses
  downloads nothing,
- PyTorch, CTranslate2, faster-whisper, Demucs, onnxruntime and Qt don't touch the network in the app
  (verified by a code audit, [docs/BEZPECNOSTNI_AUDIT.md](docs/BEZPECNOSTNI_AUDIT.md), in Czech).

What stays only on your disk (and what you should know before sending it to anyone):

- the **log** `%LOCALAPPDATA%\Cherrytop\logs\cherrytop.log` – progress and errors; it may contain the
  **names and paths of your videos and projects** and FFmpeg error texts; no transcripts or subtitle content,
- the **error report** ("Copy report") – app version, Windows version, CPU, graphics card and driver,
  error text; paths into your profile are replaced with `%LOCALAPPDATA%`, so it doesn't contain your user name,
- **settings** `%APPDATA%\Cherrytop\aplikace.ini` – among other things the list of recent projects (paths)
  and the last export options; **`.kupcake` projects** – the absolute path to the video, the transcript
  (words with times) and the subtitles.

Outside the app: Windows SmartScreen may contact Microsoft on its own the first time an unsigned installer
runs – that's a Windows feature, not the app.

## System requirements

| | Minimum | Recommended |
|---|---|---|
| System | Windows 10 or 11, 64-bit | Windows 11 |
| CPU | 4 cores (x64) | 8 or more cores |
| Memory | 8 GB RAM | 16 GB RAM |
| Graphics card | – (transcription and export run on the CPU, much slower) | NVIDIA with 6 GB VRAM or more, current driver (CUDA 12) |
| Disk space | app about 7 GB + model 1.5–3 GB | 15 GB free (more models, exports) |
| Internet | for installing with the small installer and for the first transcription (model download) | – |

Approximate transcription speed (60 s of continuous speech): RTX 4070 SUPER about 5 s, i7-12700KF CPU about
50 s (Most accurate), with Fast accuracy about 1.5 s / 20 s.

## Hardware load

Transcription and export are compute-heavy and the computer works hard during them – that is the point, not
a bug. Here is exactly what the app loads and how much. The numbers were **measured** on 28 Nov 2026 with
`nastroje/zmer_zatez.py` on one computer (RTX 4070 SUPER 12 GB, driver 621.40, i7-12700KF with 20 threads,
32 GB RAM, Windows 11) on a 1920×1080, 30 fps, 3 min 9 s video. They will differ on another computer and with
another video. Full tables, method and raw data (in Czech): [docs/MERENI_ZATEZE.md](docs/MERENI_ZATEZE.md).

| Activity | What it loads | How much | How long (3 min 9 s video) |
|---|---|---|---|
| Editing subtitles, window idle | almost nothing | CPU under 1%, RAM 0.35 GB, VRAM 0.2 GB (video loaded) | while you work |
| Preview playback | graphics card (mpv) | graphics card 17% on average, 66% peak; CPU about 1%; RAM 0.4 GB | while playing |
| Transcription on the graphics card (Most accurate) | graphics card, partly CPU | graphics card 75% on average, 97% peak, up to 125 W; VRAM 4.5 GB; CPU 19%; RAM peak 3.1 GB | 10 s + 3 s model loading |
| Transcription on the CPU (Most accurate) | CPU | CPU 96% on average, 99% peak; RAM 3.2 GB; graphics card nothing | 100 s + 5 s model loading |
| Precise timing | graphics card, or CPU | card: 46% on average, 76% peak, VRAM 2.1 GB · CPU: 62% on average, RAM 2.3 GB | card 1 s, CPU 13 s; loading the model and PyTorch about 6 s |
| Voice separation (Demucs) | graphics card and CPU | card: 64% on average, 92% peak, CPU 58%, VRAM 1.0 GB · CPU only: 62% on average, RAM 2.3 GB | card 3 s, CPU 49 s |
| **Whole transcription** – Most accurate + precise timing (default) | as in the rows above | card: VRAM peak **4.3 GB**, up to 143 W, 61 °C · CPU: 83% on average, 97% peak, RAM 3.1 GB | card 19 s, CPU 2 min 3 s |
| Whole transcription + voice separation | as in the rows above | card: VRAM 4.3 GB, RAM 4.4 GB, up to 156 W, 69 °C · CPU: 79% on average, RAM 5.2 GB | card 22 s, CPU 2 min 52 s |
| H.264 / H.265 export on the graphics card (NVENC) | the card's encoder, partly CPU | encoder 100%, the card's compute part 6–7%, up to 58 W; CPU 16–19% (reading the video and subtitles); VRAM 0.3 GB | 20 s / 16 s |
| H.264 export on the CPU (x264) | CPU | 93% on average, 99% peak; RAM 1.3 GB | 41 s |
| H.265 export on the CPU (x265) | CPU | 68% on average, 86% peak; RAM 1.0 GB | 1 min 48 s |
| MOV ProRes export / transparent subtitles ProRes 4444 | CPU, disk | 99% / 94% on average, 100% peak; file 4.6 GB / 1.2 GB | 61 s / 69 s |

CPU percentages cover all cores together (100% = all cores fully busy) and include other running programs –
the computer alone, without the app, was at 7–9% during the measurement (graphics card 0–18%).

**Memory of the individual models** (peak while working, measured):

| Model | VRAM, float16 | VRAM, economical int8_float16 | RAM when computing on the CPU | On disk |
|---|---|---|---|---|
| Transcription, Most accurate (large-v3) | 4.5 GB | 2.4 GB | 3.2 GB | 2.9 GB |
| Transcription, Fast (large-v3-turbo) | 2.4 GB | 1.4 GB | 1.8 GB | 1.5 GB |
| Transcription, Economical (medium) | 2.3 GB | 1.4 GB | 1.8 GB | 1.5 GB |
| Precise timing (wav2vec2, Czech) | 2.1 GB | – | 2.3 GB | 1.2 GB |
| Voice separation (Demucs) | 1.0 GB | – | 2.3 GB | 0.08 GB |

A model is loaded onto the graphics card through RAM, so RAM jumps to 3.1 GB (Most accurate) even when
transcribing on the card. During a whole transcription the app drops each step's model as soon as it is done
(voice separation → transcription → timing), so the models are not in memory at the same time and the peak is
set by the largest one: 4.3 GB VRAM for Most accurate, 2.4 GB for Fast, 2.3 GB for Economical. With freeing
turned off (see below) they stay together: 6.1 GB. Repeated measurements of the same thing differ by up to
0.2 GB. Precise-timing models for languages other than Czech have not been measured; judging by file
size (0.4–1.3 GB) similar values can be expected – that is an estimate.

**How the app chooses the computation** (`hardware.py`, by free VRAM before transcription):

| Accuracy | float16 | int8_float16 | CPU (int8) |
|---|---|---|---|
| Most accurate | 6 GB of free VRAM or more | 4–6 GB | less than 4 GB, or no NVIDIA card |
| Fast, Economical | 3.5 GB or more | 2.5–3.5 GB | less than 2.5 GB, or no NVIDIA card |

All thresholds are above the measured peak of a whole transcription with precise timing: Most accurate 4.3 GB
(float16) and 2.5 GB (int8_float16), Fast 2.4 and 2.1 GB, Economical 2.3 and 2.3 GB. With freeing turned off
the models are in memory together (Most accurate 6.1 GB, just above the 6 GB threshold): if the timing would
then not fit on the card (less than 2.5 GB free), the app drops the transcription model before timing anyway.
If the graphics card runs out of memory during transcription, it finishes on the CPU and the app tells you.

**What stays in memory after transcription.** By default (Settings → **Free graphics card memory after
transcription**, on) the app drops the models after transcription – also after an error or a cancel. Measured:
of 4.3 GB VRAM everything is returned except 0.2–0.3 GB; that rest is the CUDA working context, which the
graphics card keeps until you close the app. With the option off, 6.1 GB VRAM stays occupied until you close
the app (the next transcription then does not have to load the models and starts about 4 s sooner). RAM is not
fully returned even with freeing: the measuring process held 1.7–2.1 GB after transcription (1.2–2.4 GB after
transcription on the CPU) until it ended – PyTorch and CTranslate2 keep part of the memory.

**Disk.** The app takes 7.1 GB, models as in the table above. While working the app writes only small
temporary files (`%LOCALAPPDATA%\Cherrytop\tmp`) and a log; it keeps the video's audio in RAM (about 4 MB
per minute). An export can be large: ProRes from a three-minute 1080p video is 4.6 GB.

**What the app does not do** (verified in the code and in `installer/*.iss`):

- it does not change power settings, clock speeds, voltages, power limits, fan speeds or drivers, and it does not
  change process priority; it uses the graphics card and CPU only through standard libraries (CUDA, FFmpeg, mpv).
  Only during preview playback the player (mpv) temporarily keeps the computer from going to sleep and the screen
  from turning off; pausing ends it,
- it does not start with Windows – the installer adds no startup entry, service or scheduled task (only
  shortcuts, optionally a right-click menu item and the `.kupcake` file type),
- nothing runs in the background after you close the window – no tray icon, no helper process; during
  transcription and export you can minimize the window and the work continues (progress shows on the taskbar).
  Windows slows a minimized app down: transcription took about 40% longer in the measurement (76–80 s instead of
  54 s); export has not been measured. The Cancel button or Esc stops the work, and the close button or Alt+F4 asks first, then cancels the work and
  closes the app,
- when idle it does not load the graphics card or CPU; it loads the transcription libraries right after start
  (RAM only) and the models only when transcribing.

**The first transcription after turning the computer on takes longer.** Libraries and models are read from
disk for the first time. In the first measurement, loading the PyTorch library before timing took 42.9 s instead
of the usual 4.6 s – measured once; it will differ on another disk. The time estimate in the app does not
include this; the transcription dialog warns about it in that case.

**What is normal during transcription and export:** louder fans, higher temperature and power draw (the
graphics card reached at most 70 °C and 156 W in the measurement), faster battery drain on a laptop and slower
other programs – mainly games and other apps that want the same graphics card or CPU. Battery consumption, CPU
temperature and power, and behaviour on laptops have **not been measured**. The computation loads the
components the same way a game or a render does; their cooling and protection are managed by the computer, not
by the app.

**How to reduce the load:**

- **Fast** accuracy – 2.4 GB VRAM instead of 4.3 GB and a third of the transcription time (3.6 s instead of
  10 s),
- turn off **precise timing** and **voice separation** – shorter work (13 s and 49 s less on the CPU); it does
  not lower the VRAM peak for Most accurate, which is set by the transcription model,
- keep **Free graphics card memory after transcription** on,
- export with **Graphics card (NVENC)** – CPU 16–19% instead of 93%; ProRes and H.265 on the CPU are the most
  demanding,
- **Settings → Run transcription on → CPU only** leaves the graphics card free (for a game, say), but the CPU
  will run at close to full load for 2–3 minutes,
- a longer video means proportionally longer load; the app shows a time estimate before transcription.

### Is it safe for my computer?

Transcription and export load the computer with the same kind of work as playing games or rendering video. The
CPU and the graphics card have protection built into the hardware: at high temperature they slow themselves
down, and in an extreme case the computer shuts down. Power limits are enforced by the graphics driver and the
BIOS.

The app does not interfere with these protections and limits (verified in the code and in the installers):

- it only reads the state of the graphics card through NVML (an NVIDIA driver library) and sets nothing in it,
- it does not change clock speeds, voltages, power limits, fan speeds or Windows power settings,
- it does not change process priority,
- it does not start with Windows, and nothing runs in the background after you close it.

The only effect on power management is temporary: during preview playback the player (mpv) keeps the computer
from going to sleep and the screen from turning off. Pausing ends it, and the saved power settings do not change.

If the computer shuts down, restarts or overheats during transcription or export, or the app crashes, it usually
points to clogged cooling, old thermal paste, a weak or faulty power supply, unstable overclocking or
undervolting, or covered laptop fans. The load from the app reveals such a problem but does not cause it. If only
the app crashes and other demanding programs run fine, it may also be a bug in the app – report it via **Help →
Report a bug**.

What to try:

- choose **Fast** accuracy and turn off **voice separation**,
- move the load elsewhere: trouble when exporting on the CPU → export with **Graphics card (NVENC)**; trouble
  when transcribing on the graphics card → **Settings → Run transcription on → CPU only**,
- clean the cooling and the fans,
- return clock speeds and voltages to their defaults,
- put a laptop on a hard surface and plug it in.

## Installation

**Recommended – one file:** from the author's website **[tomkup.cz](https://tomkup.cz)** or from this
repository's **Releases** (the official version isn't distributed anywhere else), download **`Cherrytop-Setup.exe`** (about 2 MB) and run it. On its options page you can
tick the AI models to download right away (speech model 2.9 GB, precise timing about 1.2 GB per language,
voice separation 80 MB). It then downloads the full installer parts below from the same release (about
3.1 GB), checks their SHA-256, installs the app with them and downloads the ticked models, each checked
against its SHA-256. It needs an internet connection the whole time and installs without administrator
rights. Models you don't tick are downloaded by the app later, after asking you.

**Full installer – without internet during installation:**

1. From this repository's **Releases**, download
   **all** installer files into one folder: `Cherrytop-Setup-<version>.exe` and its parts
   `Cherrytop-Setup-<version>-1.bin`, `-2.bin`… GitHub only allows files up to 2 GB, so the installer
   is split; it won't run without the `.bin` parts. Size: about **3.1 GB** in total, about **6.9 GB** after
   installation (it includes PyTorch with CUDA, FFmpeg and mpv), plus a speech model of **1.5–3.1 GB**
   on the first transcription, depending on the chosen accuracy.
2. Optionally verify the checksums – they must match the `Cherrytop-Setup-<version>.sha256` file in the
   release: `Get-FileHash .\Cherrytop-Setup-* -Algorithm SHA256` (PowerShell in the download folder).
3. Run `Cherrytop-Setup-<version>.exe` – it installs **without administrator rights**, for you only
   (`%LOCALAPPDATA%\Programs\Cherrytop`).

**Windows SmartScreen:** the installer isn't digitally signed yet, so Windows may show "Windows protected
your PC" on first launch. Click **More info → Run anyway**. Only do this for a file downloaded from this
repository's Releases with a matching SHA-256.

**Uninstalling:** Settings → Apps → Cherrytop. The uninstaller asks whether to also delete the
downloaded models and settings; `.kupcake` projects and exported videos always stay.

## Licence

Copyright (C) 2026 Tomáš Kupec

The Cherrytop source code is free software under the **GNU General Public License, version 3 only**
(`GPL-3.0-only`) – full text in [LICENSE](LICENSE). Every source file carries the copyright line and the
`SPDX-License-Identifier: GPL-3.0-only` header.

Additional permission (also in [ADDITIONAL_PERMISSION.md](ADDITIONAL_PERMISSION.md)):

> Additional permission under GNU GPL version 3 section 7: If you modify this Program, or any covered work, by linking or combining it with the NVIDIA CUDA and cuDNN runtime libraries or the Intel Math Kernel Library (or modified versions of those libraries), containing parts covered by the terms of their respective licenses, the licensors of this Program grant you additional permission to convey the resulting work.

**What the GPL does not cover** – these parts have their own terms:

- **third-party programs, libraries, fonts and models.** Each has its own licence. The list with exact
  versions is in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) (in Czech), full texts are in the
  `licenses/` folder (also bundled with the installation), and the complete list of bundled Python packages
  is in [licenses/PYTHON_PACKAGES.md](licenses/PYTHON_PACKAGES.md),
- in particular the **NVIDIA** (CUDA, cuDNN) and **Intel** (oneMKL, OpenMP) runtime libraries. They are
  proprietary, they are **not under the GPL** and may be used and redistributed only under their own licences,
- the **name Cherrytop and the logo** (see the note at the top of this page).

**Source code of the bundled programs:** exact versions and links to the source code of FFmpeg, mpv, the
FFmpeg inside PyAV, Qt, Qt-ADS and LAME are in
[THIRD_PARTY_LICENSES.md, section 2](THIRD_PARTY_LICENSES.md#2-zdrojové-kódy-přibalených-programů).
I will provide the source code on request.

**Meta MMS model** (precise word timing for languages without their own model) is CC BY-NC 4.0 –
non-commercial use only. It is switched off by default; it can be turned on in Settings after confirming
the licence notice.

### Trademarks and patents

ProRes, TikTok, Instagram, YouTube, DaVinci Resolve, Premiere, CapCut, NVIDIA and other product names
mentioned here are trademarks of their respective owners. They are used only to describe compatibility;
Cherrytop is not affiliated with, endorsed by or sponsored by any of them. The H.264, H.265 and AAC
codecs may be subject to patent licences in some countries.

## Features (version 1.0.0-beta.6)

- `.kupcake` projects (File → Save project, Ctrl+S / Ctrl+O, Recent projects, double-click the file),
  unsaved-changes warning (also when closing during export), automatic save every 2 minutes and recovery after a crash (`projekt.py`),
- speech transcription on the GPU with per-word timing, speech language detected automatically or chosen
  manually (100 languages); during transcription and export a full-screen overlay with the app mark filling up,
  real progress, time estimate and a Cancel button (`prekryti.py`, progress also on the Windows taskbar),
- frees graphics card memory after transcription (Settings → Free graphics card memory after transcription)
  and says in advance what transcription and export will load; measured numbers are in
  [Hardware load](#hardware-load),
- works without a graphics card too: `hardware.py` picks the GPU (float16 / int8_float16 depending on free
  VRAM) or the CPU, and falls back to the CPU when VRAM runs out; transcription accuracy large-v3 /
  large-v3-turbo / medium (`model.py`), time estimate before transcription; testing without a GPU:
  `set KUPCAKE_CPU=1`, then `run_dev.bat`,
- precise timing: aligning words to the audio (wav2vec2, `zarovnani.py`), optionally separating the voice
  from music (Demucs, `hlas.py`); subtitle offset and lead-in in Settings → Timing, Re-align selection
  (Ctrl+Shift+A),
- subtitle editor, word-level timeline (groups, cuts, ripple delete, loop, markers, J/K/L…;
  **F1** shows all shortcuts),
- the subtitle can be grabbed with the mouse right in the video: drag to move it, drag a corner of the
  frame to resize it (`uchop.py`),
- style panel made of tiles (`dlazdice.py` – each one shows what it changes) with live preview in the
  player and named presets (`presety.py`, `presety.json` in the settings folder); a dot next to a group
  shows that it differs from the preset,
- after export, a notification in the corner of the window with an Open folder button (`notifikace.py`),
- freely movable and detachable panels with saved layouts (see below),
- interface in 5 languages,
- export through a panel with options (`export_panel.py`, FFmpeg commands in `export.py`): video with
  burned-in subtitles (H.264/H.265 via NVENC or the CPU, MOV ProRes), subtitles as SRT/VTT/ASS, transparent
  subtitles (ProRes 4444 with alpha), presets for TikTok/Reels and YouTube, a video range, loudness
  normalisation,
- look in the brand colours with the cherry-on-a-caption mark in the logo and an animation while working (see below).

## Look

Everything is in `theme.py` – don't hard-code colours anywhere else. Background `#080808`, panels
`#111214`, borders `#1F2226`, text `#F2EFEA`, secondary text `#8A8F98`. The brand colours have two roles
that never mix:

- **blue `#00B4FF`** (`theme.AKCENT`) – selection and focus: selected words and rows, the active field, tabs,
  checkboxes and toggles,
- **orange `#FF6A00`** (`theme.AKCE`) – "now" and "action": the playhead, markers, loop, the Play button,
  the player's seek bar and time, the subtitle currently playing, spin box arrows, the snapping magnet,
  locks on the timeline, the line of the panel you're working in, the pulsing logo dot while processing,
  notifications and the main buttons (`objectName` `primary`: Export video, Save preset). Nowhere else.

Contrast: dark text on orange and orange text on the background are 7 : 1 (`theme.kontrast()`). The main
buttons are "pills" (`primary` orange, `sekundarni` outlined), panel headers are JetBrains Mono in capitals
with a blue dot.

The video area is a native window (mpv draws into it); `prehravac.py` therefore sets
`Qt.AA_DontCreateNativeWidgetSiblings`, otherwise Qt would make the controls next to it native as well and
they would stay in the old place when a panel is moved. Don't use graphics effects (`QGraphicsEffect`) –
glow is drawn in `paint()`/`paintEvent`.

The app mark – an orange cherry sitting on a line of captions, with one word highlighted in blue – is drawn
by **`tresen.py`**: one drawing for the icon, the logo and the animation; at 16 and 24 px it is simplified
to a cherry above a single bar. `tresen.Animace` (the cherry bounces, blue sparkles flash around it,
1.2 s loop) sits next to the status text during transcription and export, in the empty preview, on the
welcome card and in About. Icon: `python ikona/ikona.py nahledy` (draft in `icon_drafts/`),
`python ikona/ikona.py export` → `cherrytop.ico`.
The cupcake in `kupcake.py` and `kupcake.ico` is the mark of the studio, kupcake.studio; the app no longer
shows it, `tresen.py` only reuses its colours, sparkles and animation.

The list of changes by version is in [CHANGELOG.md](CHANGELOG.md) (in Czech).

## How the app is made

I design Cherrytop, decide how it works and looks, direct its development and test it myself. The code
is written with the help of an AI assistant (Claude Code).

## Development

- **`run_dev.bat`** – runs Cherrytop straight from the source code. Just save changes in the `.py`
  files and start the app again, nothing is built. The console window shows any errors.
  You can pass a video directly: `run_dev.bat video.mp4`.
- The version run from source and the installed version share the same settings and model.
- Dependencies are in **`requirements.txt`** (new environment:
  `py -3.12 -m venv .venv` and `.venv\Scripts\python.exe -m pip install -r requirements.txt`).
- **libmpv** (the player) isn't in the repository – `libmpv-2.dll` is over 100 MB, more than GitHub allows.
  Download the archive `mpv-dev-x86_64-<date>-git-<hash>.7z` from
  [shinchiro/mpv-winbuild-cmake → Releases](https://github.com/shinchiro/mpv-winbuild-cmake/releases)
  and extract `libmpv-2.dll` into the `mpv\` folder. The app also starts from source without it, but the
  preview then shows single frames without playback (`nahled.py`); building the installer needs it.
  The released installer uses the build of 21 October 2026 (`mpv-dev-x86_64-20261021-git-e471496c56.7z`);
  if you bundle a different one, update its version and source link in `THIRD_PARTY_LICENSES.md`.
- **Licence list:** after changing dependencies (ideally after a build) run
  `.venv\Scripts\python.exe licenses\prenes_licence.py` – it regenerates
  `licenses/PYTHON_PACKAGES.md` and the licence texts in `licenses/python/` from what is really in the build.
  `nastroje\podminky_txt.py` turns `TERMS.cs.md` into the installer's terms page (`build.bat` runs it).
- **Security tests** in the `tests/` folder (downloads and redirects, model integrity, projects, FFmpeg,
  updates, privacy; they download nothing and don't touch the user's settings):
  `.venv\Scripts\python.exe -m unittest discover -s tests -v` (`python -m pytest tests` works too).
  Audit results and findings: [docs/BEZPECNOSTNI_AUDIT.md](docs/BEZPECNOSTNI_AUDIT.md) (in Czech).

## How to release a new version

1. Check the changes with `run_dev.bat`.
2. Run **`build.bat`** and enter the new version as `X.Y.Z` when asked
   (e.g. `1.0.1` – fixes, `1.1.0` – new features). Enter keeps the current one.
   Without asking: `build.bat 1.0.1`.
3. Wait about 10 minutes. The result in the `dist` folder: **`Cherrytop-Setup-X.Y.Z.exe`**, the parts
   `Cherrytop-Setup-X.Y.Z-1.bin`, `-2.bin` (each under 2 GB), `Cherrytop-Setup-X.Y.Z.sha256`
   with the checksums of all files, and the small installer **`Cherrytop-Setup.exe`**
   (`installer\Cherrytop-Web.iss`, data from `nastroje\web_instalator.py`). It downloads the parts from
   the release with tag `vX.Y.Z` and checks them against the checksums of this very build – so it only works
   with the files from the same `build.bat` run. `build.bat` lists all five at the end.
4. Run the installer – it installs over the old version (also over Spellcast and tkStudio). Settings and the
   model stay.
5. Add what's new to `CHANGELOG.md`.
6. Push the changes to GitHub: `git add -A`, `git commit -m "Version X.Y.Z"`, `git push`.
7. On GitHub: **Releases → Draft a new release**, tag **`vX.Y.Z`** (the update check uses it to recognise
   a new version), description from `CHANGELOG.md`, and attach **all** files from step 3 (all five,
   including `Cherrytop-Setup.exe`). Mark beta versions
   (`1.0.0-beta.2`) as **Set as a pre-release** – they are offered only to beta users, stable versions
   won't get them.

The version number lives only in **`version.py`** – `build.bat` writes it there and from there it goes into
the app (About), into `Cherrytop.exe` (Properties → Details) and into the installer name.

## Languages

The interface is available in Czech, English, German, Spanish and Slovak (**Settings → Language**,
switches immediately). On first launch the language follows Windows; an unsupported language = English.

### How to add a new language

1. Copy `locales\en.json` (or `cs.json`) as `locales\<code>.json` – ISO 639-1 code,
   e.g. `pl.json` for Polish.
2. At the top, set `"_jazyk"` to the language's own name (`"Polski"`) and `"_poradi"`
   to its position in the menu.
3. Translate the values (texts on the right). **Don't change the keys on the left** and keep
   `{parameters}` in curly braces, e.g. `"Words deleted: {n}"` → `"Usunięto słów: {n}"`. `&` in menu names
   marks the Alt+key letter.
4. Done – the new language appears in the menu by itself, no code changes needed. Missing texts are shown
   in Czech. For the installer run `build.bat` (the `locales` folder is bundled automatically).

The **speech** language for transcription is chosen separately after opening a video (the default is
automatic detection; the last choice is remembered).

## Panel layout

The Subtitles, Preview, Settings and Timeline panels can be grabbed by their header and dragged elsewhere
(Qt Advanced Docking System, `doky.py`; look in `theme.qss_doku()`):

- dropping on the edge of another panel = next to it, in the middle = as a tab, outside the window =
  a separate window (also on a second monitor; the ⧉ button in the header does the same),
- double-click a header = panel fills the whole window, another double-click restores the layout,
- **View → Panels** – show/hide individual panels (the cross in the header only hides the panel),
- **View → Saved layouts** – named layouts (e.g. "Timing", "Style"),
- **View → Lock layout** and **Restore default layout**.

The layout, including separate windows, is saved on close and restored on the next launch.
Third-party library licences: `THIRD_PARTY_LICENSES.md` and the `licenses` folder.

## Where things are

| What | Where |
|---|---|
| Installed app | `%LOCALAPPDATA%\Programs\Cherrytop` (since 1.6 without admin rights; up to 1.5 `C:\Program Files\Cherrytop`) |
| Settings (saved style) | `%APPDATA%\Cherrytop\styl.json` |
| Interface and speech language | `%APPDATA%\Cherrytop\aplikace.ini` |
| Window layout / saved layouts | `%APPDATA%\Cherrytop\rozlozeni.ini`, `rozvrzeni_vlastni.ini` |
| Speech model (~3 GB, downloaded on the first transcription) | `%LOCALAPPDATA%\Cherrytop\models` |
| Precise-timing models (~1.2 GB per language) and Demucs | `…\models\zarovnani`, `…\models\demucs` |
| Temporary files | `%LOCALAPPDATA%\Cherrytop\tmp` |

On first launch, settings, layout, style and the downloaded model are moved automatically from the
`tkStudio` and `Spellcast` folders (`cesty.migruj_stara_data`; if both exist, the newer tkStudio wins);
the `.migrace` marker in the settings makes sure it happens only once.

The installer has a fixed `AppId` (in `installer\Cherrytop.iss`) – **never change it**, otherwise a new
version would install next to the old one instead of over it. Thanks to it, a new version also replaces an
installed Spellcast or tkStudio (it removes the old folder, shortcuts and context menu entry).

## Tools needed to build

- `.venv` with Python 3.12 (already exists)
- FFmpeg in PATH – bundled into the app (`winget install Gyan.FFmpeg`)
- Inno Setup 6 – creates the installer (`winget install JRSoftware.InnoSetup`)
