@echo off
REM SmartStudy - PostgreSQL ile calistir (Windows). Veriler pgAdmin'de gorunur.
REM Ilk seferde smartstudy_django veritabanini olusturur ve db.sqlite3 icindeki verileri tasir.
cd /d "%~dp0"
set USE_SQLITE=
title SmartStudy (PostgreSQL)

set "PY="
py -3 --version >nul 2>nul && set "PY=py"
if not defined PY (
  python --version >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo.
  echo [HATA] Python bulunamadi.
  echo python.org/downloads adresinden Python 3.13 kurun.
  echo Kurulumun ilk ekraninda "Add python.exe to PATH" kutusunu MUTLAKA isaretleyin.
  echo Kurulumdan sonra bu dosyaya tekrar cift tiklayin.
  echo.
  pause
  exit /b 1
)

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import django" >nul 2>nul && goto installed
  echo.
  echo Bu klasordeki sanal ortam baska bir bilgisayardan kopyalanmis, bu bilgisayarda calismiyor.
  echo Yeniden kuruluyor...
  rmdir /s /q .venv
)
echo.
echo === Ilk kurulum: sanal ortam olusturuluyor ===
if "%PY%"=="py" (
  py -3.13 -m venv .venv 2>nul || py -3.12 -m venv .venv 2>nul || py -3 -m venv .venv
) else (
  python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo [HATA] Sanal ortam olusturulamadi.
  pause
  exit /b 1
)
echo === Paketler indiriliyor (internet gerekir, 1-3 dakika) ===
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo [HATA] Paketler yuklenemedi. Internet baglantinizi kontrol edip tekrar deneyin.
  rmdir /s /q .venv
  pause
  exit /b 1
)

:installed
echo.
echo === PostgreSQL ===
if defined DB_PASSWORD goto havepass
echo pgAdmin'e girerken kullandiginiz PostgreSQL sifresini yazin.
echo (Yazarken ekranda gorunmez, yazip Enter'a basin.)
for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "$s = Read-Host 'Sifre' -AsSecureString; [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"`) do set "DB_PASSWORD=%%p"
:havepass
".venv\Scripts\python.exe" database\postgre_hazirla.py
if errorlevel 1 (
  set DB_PASSWORD=
  echo.
  pause
  exit /b 1
)

if /i "%~1"=="ag" goto network
if /i "%~1"=="tunel" goto tunnel
echo.
echo ==========================================================
echo  Site aciliyor: http://127.0.0.1:8000   (veritabani: PostgreSQL)
echo  pgAdmin: Servers ^> PostgreSQL ^> Databases ^> smartstudy_django
echo           ^> Schemas ^> public ^> Tables
echo  Kapatmak icin bu pencerede Ctrl+C yapin veya pencereyi kapatin.
echo ==========================================================
echo.
start "" cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000/"
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
pause
exit /b 0
:network
REM Ayni Wi-Fi'deki diger bilgisayarlarin baglanabilmesi icin siteyi aga acar.
set DJANGO_ALLOWED_HOSTS=*
echo.
echo ==========================================================
echo  SITE AGA ACILIYOR. Bu bilgisayar sunucu oldu.
echo.
echo  Ayni Wi-Fi'deki diger bilgisayarlar tarayiciya sunu yazsin:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
  for /f "tokens=* delims= " %%b in ("%%a") do echo      http://%%b:8000
)
echo.
echo  Birden fazla adres cikarsa genelde 192.168 ile baslayan dogrudur.
echo  Windows Guvenlik Duvari sorarsa "Erisime izin ver" deyin.
echo  Bu pencere acik kaldigi surece site calisir. Kapatmak icin Ctrl+C.
echo ==========================================================
echo.
start "" cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000/"
".venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000
pause
:tunnel
REM Lab 14 - Cloudflare Quick Tunnel: siteyi gecici bir https adresiyle internete acar.
REM Site bu bilgisayarda calisir; bu pencere ve tunel penceresi acik kaldigi surece link calisir.
set DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,.trycloudflare.com
set DJANGO_CSRF_TRUSTED_ORIGINS=https://*.trycloudflare.com
set DJANGO_PROXY_SSL=1
set "CF="
where cloudflared >nul 2>nul && set "CF=cloudflared"
if not defined CF if exist "%~dp0cloudflared.exe" set "CF=%~dp0cloudflared.exe"
if not defined CF if exist "%~dp0cloudflared.exe.exe" set "CF=%~dp0cloudflared.exe.exe"
if not defined CF (
  echo.
  echo [EKSIK] cloudflared bulunamadi.
  echo github.com/cloudflare/cloudflared/releases/latest adresinden
  echo cloudflared-windows-amd64.exe dosyasini indirin, adini cloudflared.exe yapin
  echo ve bu klasore koyun: %~dp0
  echo Sonra bu dosyaya tekrar cift tiklayin.
  echo.
  pause
  exit /b 1
)
echo.
echo ==========================================================
echo  TUNEL ACILIYOR (Cloudflare Quick Tunnel)
echo  Yeni acilan "Tunel" penceresinde kutunun icindeki
echo  https://....trycloudflare.com adresini kopyalayin.
echo  Bu adres her seferinde degisir. Kapatmak icin iki pencerede de Ctrl+C.
echo ==========================================================
echo.
start "Tunel" cmd /k ""%CF%" tunnel --protocol http2 --url http://127.0.0.1:8000"
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
pause
exit /b 0
