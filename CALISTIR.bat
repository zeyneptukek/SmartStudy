@echo off
REM SmartStudy - tek tikla calistir (Windows). Ilk seferde kurulum yapar, sonra sadece siteyi acar.
cd /d "%~dp0"
set USE_SQLITE=1
title SmartStudy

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
echo === Veritabani hazirlaniyor ===
".venv\Scripts\python.exe" manage.py migrate
if errorlevel 1 (
  echo [HATA] Veritabani olusturulamadi. Yukaridaki mesaji kontrol edin.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" manage.py seed_demo
if errorlevel 1 (
  echo [HATA] Demo veriler yuklenemedi. Yukaridaki mesaji kontrol edin.
  pause
  exit /b 1
)

if /i "%~1"=="ag" goto network
echo.
echo ==========================================================
echo  Site aciliyor: http://127.0.0.1:8000
echo  Giris: alex_demo  /  DemoStudy2026!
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
