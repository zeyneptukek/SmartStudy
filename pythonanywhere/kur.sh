#!/bin/bash
# SmartStudy - PythonAnywhere kurulum scripti (Lab 14, Task 3).
# Kullanim (PythonAnywhere Bash konsolunda):  bash ~/SmartStudy_Django/pythonanywhere/kur.sh
set -e
cd "$(dirname "$0")/.."
export USE_SQLITE=1            # PythonAnywhere ucretsiz hesapta PostgreSQL yok; SQLite kullanilir
export DJANGO_DEBUG=0
echo "=== 1/4 Sanal ortam ve paketler (birkac dakika surer) ==="
if [ ! -d "$HOME/.virtualenvs/smartstudy-venv" ]; then
  python3.13 -m venv "$HOME/.virtualenvs/smartstudy-venv"
fi
source "$HOME/.virtualenvs/smartstudy-venv/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet "Django>=5.2,<5.3"
echo "=== 2/4 Veritabani tablolari (migrate) ==="
python manage.py migrate --noinput
echo "=== 3/4 Demo veriler (alex_demo, mina_demo, robin_demo, demo_admin) ==="
python manage.py seed_demo || true
echo "=== 4/4 Statik dosyalar (collectstatic) ==="
python manage.py collectstatic --noinput
mkdir -p private_uploads

# Kullanici adi ve rastgele gizli anahtar doldurulmus WSGI dosyasi
SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(50))")
sed -e "s/USERNAME = \"USERNAME\"/USERNAME = \"$USER\"/" \
    -e "s/BURAYA-UZUN-RASTGELE-BIR-YAZI-YAZIN/$SECRET/" \
    pythonanywhere/wsgi_pythonanywhere.py > pythonanywhere/wsgi_HAZIR.py
LOWER=$(echo "$USER" | tr "[:upper:]" "[:lower:]")
WSGI="/var/www/${LOWER}_pythonanywhere_com_wsgi.py"
if [ -f "$WSGI" ]; then
  cp pythonanywhere/wsgi_HAZIR.py "$WSGI"
  echo "WSGI dosyasi otomatik yazildi: $WSGI"
else
  echo "Web app henuz yok. Web app'i olusturduktan sonra bu scripti tekrar calistirin"
  echo "ya da pythonanywhere/wsgi_HAZIR.py icerigini WSGI dosyasina yapistirin."
fi

echo
echo "=== demo_admin sifresi ==="
echo "Site herkese acik oldugu icin demo_admin icin YENI bir sifre belirleyin (yazarken gorunmez)."
python manage.py changepassword demo_admin || true

echo
echo "TAMAM. Web sekmesinde yesil Reload dugmesine basin ve https://$USER.pythonanywhere.com adresini acin." | sed "s/$USER.pythonanywhere/$LOWER.pythonanywhere/"
