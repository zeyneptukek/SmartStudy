# SmartStudy - PythonAnywhere WSGI dosyasi (Lab 14, Task 3, adim E).
# Web sekmesi > Code > WSGI configuration file linkine tiklayin, ICINDEKI HER SEYI silin,
# bu dosyanin tamamini yapistirin ve Save deyin.
# kur.sh bu dosyanin kullanici adi ve gizli anahtari doldurulmus halini wsgi_HAZIR.py olarak yazar; onu kullanin.
import os
import sys

USERNAME = "USERNAME"                      # <-- PythonAnywhere kullanici adiniz
path = f"/home/{USERNAME}/SmartStudy_Django"  # manage.py dosyasinin oldugu klasor
if path not in sys.path:
    sys.path.append(path)

# Production ayarlari (Lab 14 deployment checklist). settings.py bu degerleri buradan okur.
os.environ["DJANGO_SETTINGS_MODULE"] = "smartstudy.settings"
os.environ["DJANGO_DEBUG"] = "0"                                   # DEBUG = False
DOMAIN = f"{USERNAME.lower()}.pythonanywhere.com"  # site adresi hep kucuk harf
os.environ["DJANGO_ALLOWED_HOSTS"] = DOMAIN
os.environ["DJANGO_CSRF_TRUSTED_ORIGINS"] = f"https://{DOMAIN}"
os.environ["DJANGO_PROXY_SSL"] = "1"                               # site https ile aciliyor
os.environ["USE_SQLITE"] = "1"                                     # ucretsiz hesapta PostgreSQL yok
os.environ["DJANGO_SECRET_KEY"] = "BURAYA-UZUN-RASTGELE-BIR-YAZI-YAZIN"  # <-- degistirin

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
