# kupcake.studio – Terms of Use

**English** | [Čeština](TERMS.cs.md)

Last updated: 28 November 2026

These terms apply to the kupcake.studio app. By installing or using the app you agree to them.

## 1. Who provides the app

kupcake.studio is provided by **Tomáš Kupec (iamtom.kup)**.
Contact: <https://tomkup.cz> or [GitHub Issues](https://github.com/TomKup17/kupcake-studio/issues).

## 2. Price and licence

The app is **free**. Its source code is published under the **GNU General Public License, version 3**
(`GPL-3.0-only`, file `LICENSE`, with the additional permission in `ADDITIONAL_PERMISSION.md`). You may use,
study, modify and share it under that licence.

The app also contains third-party programs and libraries (for example FFmpeg, mpv, Qt, PyTorch and the NVIDIA
and Intel runtime libraries). Each of them has its own licence, listed in `THIRD_PARTY_LICENSES.md`; the
NVIDIA, Intel and Microsoft libraries are proprietary and are not covered by the GPL. The name kupcake.studio
and its logo are not part of the code licence.

The NVIDIA libraries (CUDA, cuDNN) are provided by NVIDIA under its own licence agreements; their full texts
are in the `licenses` folder. You may use these libraries only together with this app. You must not distribute
them separately, modify them or reverse engineer them.

## 3. No warranty

The app is provided **"as is", without warranty of any kind**, to the extent permitted by law. This is a test
(beta) version: it may contain bugs and features may change. Save your work, keep backups of your videos and
check the result before you publish it.

Transcription and export load the graphics card, CPU, memory and disk. How much, and what stays in memory
afterwards, is described with measured numbers in the [Hardware load](README.md#hardware-load) section of
the README.

The app uses the computer's performance in an ordinary way, does not interfere with hardware protections and
settings, and, to the extent permitted by law, the provider is not liable for the effects of already existing
defects in the hardware, cooling or power supply (details in
[Is it safe for my computer?](README.md#is-it-safe-for-my-computer) in the README).

To the extent permitted by law, the provider is not liable for damage caused by using the app or by being
unable to use it. Nothing in these terms excludes or limits liability or rights that cannot be excluded or
limited under the applicable law (for example mandatory consumer rights).

## 4. Transcription may be inaccurate

Subtitles are created by automatic speech recognition. The transcript and the timing **may contain mistakes**:
misheard or missing words, wrong names, numbers or punctuation, text where nobody speaks. Always read the
subtitles before using them. The app is not suitable where an error could cause harm (for example legal,
medical or safety-critical texts) unless a person checks the result.

## 5. Your content is your responsibility

You decide which videos, music, voices and fonts you process. **You are responsible for having the rights to
them** – copyright and related rights to videos and music, the consent of people who are seen or heard, and
licences for your own fonts if you use them for subtitles. The app does not check any of this. Your videos,
subtitles and projects stay yours.

## 6. Models

Speech models are not part of the installer. The app downloads them only after you agree, directly from
Hugging Face and Meta. They have their own licences (`THIRD_PARTY_LICENSES.md`, section 6):

- Whisper (transcription) – MIT; wav2vec2 (precise word timing) – Apache 2.0; Demucs (voice separation) – MIT,
- **Meta MMS** (precise word timing for other languages) – **CC BY-NC 4.0, non-commercial use only**. It is
  switched off by default. If you switch it on in Settings, you confirm that you use it only for
  non-commercial purposes; complying with that licence is your responsibility.

## 7. When the app connects to the internet

Videos, audio, transcripts and subtitles are processed **only on your computer** and are not sent anywhere.
The app has no telemetry, accounts or analytics. It connects to the internet only in these cases:

- **checking for a new version** – once a day it asks GitHub (`api.github.com`) for the list of releases;
  you can turn this off in Settings → Check for new versions,
- **downloading a model** – only after your consent, from `huggingface.co` (and its CDN) and
  `dl.fbaipublicfiles.com`,
- **links** – when you click a link, the page opens in your browser.

In these cases the server sees your IP address, as with any website. Details are in the README, section
Privacy.

## 8. Third-party trademarks

ProRes (Apple), TikTok, Instagram, YouTube, DaVinci Resolve, Premiere (Adobe), CapCut, NVIDIA, CUDA and other
names are trademarks of their respective owners. They are used only to describe compatibility. kupcake.studio
is **not affiliated with, endorsed by or sponsored by** any of these companies.

## 9. Governing law

These terms are governed by the law of the **Czech Republic**. If you are a consumer, this does not take away
the protection given to you by the mandatory rules of the country where you live.

## 10. Changes

The terms may change with a new version of the app. The current text is always in the repository
<https://github.com/TomKup17/kupcake-studio> and in the app (About → Terms of Use).
