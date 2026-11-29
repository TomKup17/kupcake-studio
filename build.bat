@echo off
chcp 65001 >nul
rem Cherrytop – Copyright (C) 2026 Tomáš Kupec
rem SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0"
rem Sestaví Cherrytop.exe (PyInstaller) a instalátor Cherrytop-Setup-<verze>.exe (Inno Setup).
rem Verze je v version.py; build.bat se na novou zeptá a zapíše ji tam.
rem Použití:  build.bat                 – zeptá se na verzi
rem           build.bat 1.2.0           – verzi nastaví bez ptaní
rem           build.bat 1.2.0 /nopause  – navíc na konci nečeká na klávesu (pro skripty)

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo [CHYBA] Chybí virtuální prostředí .venv – aplikace se sestavuje z něj.
    goto :chyba
)
set "PAUZA=1"
set "NOVA="
for %%a in (%*) do (
    if /i "%%~a"=="/nopause" (set "PAUZA=") else set "NOVA=%%~a"
)

for /f "delims=" %%v in ('%PY% version.py') do set "STARA=%%v"
if not defined NOVA (
    echo Aktuální verze: %STARA%
    set /p "NOVA=Nová verze (např. 1.0.1, Enter = ponechat %STARA%): "
)
if not defined NOVA set "NOVA=%STARA%"
rem version.py ověří tvar X.Y.Z a verzi do sebe zapíše
%PY% version.py %NOVA% >nul || goto :chyba
if not "%NOVA%"=="%STARA%" echo version.py: %STARA% → %NOVA%
set "VERZE=%NOVA%"
rem číselná část (1.0.0 z 1.0.0-beta.1) – údaje o verzi v .exe a instalátoru musí být jen čísla
for /f "delims=" %%v in ('%PY% version.py --cislo') do set "VERZE_CISLO=%%v"

echo ============================================
echo   Cherrytop %VERZE% – sestavení
echo ============================================

echo.
echo [1/3] Kontrola nástrojů
where ffmpeg >nul 2>&1 || (
    echo [CHYBA] FFmpeg není v PATH – přibaluje se do aplikace. Nainstaluj: winget install Gyan.FFmpeg
    goto :chyba
)
set "ISCC="
for %%p in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do (
    if exist %%p set "ISCC=%%~p"
)
if not defined ISCC (
    echo [POZOR] Inno Setup 6 nenalezen – sestavím jen aplikaci, instalátor ne.
    echo         Nainstaluj: winget install JRSoftware.InnoSetup
)
rem chybějící PyInstaller se doinstaluje v připnuté verzi z requirements.txt (ne „nejnovější z PyPI“)
"%PY%" -m PyInstaller --version >nul 2>&1 || "%PY%" -m pip install --disable-pip-version-check pyinstaller==6.22.3 || goto :chyba

echo.
echo [2/3] PyInstaller – dist\Cherrytop\Cherrytop.exe (může trvat několik minut)
"%PY%" -m PyInstaller Cherrytop.spec --noconfirm --clean --log-level WARN || goto :chyba

echo.
echo [3/3] Instalátor
if not defined ISCC (
    echo Přeskočeno – chybí Inno Setup. Aplikace je ve složce dist\Cherrytop.
    goto :konec
)
rem podmínky použití pro stránku instalátoru: prostý text z TERMS.cs.md
"%PY%" nastroje\podminky_txt.py || goto :chyba
rem staré části téže verze pryč – jinak by zbyla třeba -3.bin z dřívějšího většího sestavení
del /q "dist\Cherrytop-Setup-%VERZE%-*.bin" 2>nul
"%ISCC%" /Qp /DAppVersion=%VERZE% /DAppVersionNum=%VERZE_CISLO% "installer\Cherrytop.iss" || goto :chyba
rem kontrolní součty SHA-256 instalátoru i všech jeho částí .bin v jednom souboru (ke zveřejnění u vydání)
powershell -NoProfile -Command "Get-ChildItem 'dist\Cherrytop-Setup-%VERZE%.exe','dist\Cherrytop-Setup-%VERZE%-*.bin' | Sort-Object Name | ForEach-Object { (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower() + '  ' + $_.Name } | Out-File -Encoding ascii 'dist\Cherrytop-Setup-%VERZE%.sha256'" || goto :chyba
rem malý stahovací instalátor Cherrytop-Setup.exe: stáhne části výše z GitHub Releases (tag v%VERZE%)
rem a volitelně AI modely – seznam částí a modelů s SHA-256 připraví nastroje\web_instalator.py
echo.
echo Stahovací instalátor – dist\Cherrytop-Setup.exe
"%PY%" nastroje\web_instalator.py %VERZE% || goto :chyba
"%ISCC%" /Qp /DAppVersion=%VERZE% /DAppVersionNum=%VERZE_CISLO% "installer\Cherrytop-Web.iss" || goto :chyba
echo.
echo Hotovo – na GitHub Releases nahraj všechny tyto soubory:
dir /b "dist\Cherrytop-Setup.exe" "dist\Cherrytop-Setup-%VERZE%.exe" "dist\Cherrytop-Setup-%VERZE%-*.bin" "dist\Cherrytop-Setup-%VERZE%.sha256"
echo.
type "dist\Cherrytop-Setup-%VERZE%.sha256"
goto :konec

:chyba
echo.
echo Sestavení selhalo.
if defined PAUZA pause
exit /b 1

:konec
if defined PAUZA pause
exit /b 0
