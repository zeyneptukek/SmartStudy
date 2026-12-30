@echo off
REM SmartStudy - Week 2 (Sprint 1) demo. smartstudy_week2 veritabanini SIFIRDAN kurar:
REM migrate + 01_schema_updated.sql + 02_seed.sql, sonra siteyi bu veritabaniyla acar.
REM Sitenin asil veritabani smartstudy_django'ya DOKUNMAZ.
REM Sadece siteyi acmak (veriyi silmeden): HAFTA2_CALISTIR.bat devam
cd /d "%~dp0"
set USE_SQLITE=
title SmartStudy Week 2 (smartstudy_week2)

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
if exist ".env" goto havepass
if defined DB_PASSWORD goto havepass
echo pgAdmin'e girerken kullandiginiz PostgreSQL sifresini yazin.
echo (Yazarken ekranda gorunmez, yazip Enter'a basin.)
for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "$s = Read-Host 'Sifre' -AsSecureString; [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"`) do set "DB_PASSWORD=%%p"
:havepass
set DB_NAME=smartstudy_week2
if /i "%~1"=="devam" goto run
".venv\Scripts\python.exe" database\week2_kur.py
if errorlevel 1 (
  echo.
  pause
  exit /b 1
)
:run
echo.
echo ==========================================================
echo  Site aciliyor: http://127.0.0.1:8000   (veritabani: smartstudy_week2)
echo  Giris: zeynep.tukek  /  SmartStudy2026!
echo  Admin: smartstudy.admin  /  SmartStudy2026!   (http://127.0.0.1:8000/admin/)
echo  pgAdmin: Servers ^> PostgreSQL ^> Databases ^> smartstudy_week2
echo           (gorunmuyorsa Databases'e sag tik ^> Refresh)
echo  Kapatmak icin bu pencerede Ctrl+C yapin veya pencereyi kapatin.
echo ==========================================================
echo.
start "" cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000/"
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
pause
exit /b 0
