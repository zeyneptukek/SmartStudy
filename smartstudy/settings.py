import os
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
# Settings and database credentials come from environment variables or from the .env file
# (copy .env.example to .env). No password is written in the code.
ENV_FILE = BASE_DIR / '.env'
if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding='utf-8').splitlines():
        key, sep, value = line.partition('=')
        if sep and key.strip() and not key.strip().startswith('#'):
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
# Local development only. Configure production separately.
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'local-development-only-smartstudy-not-for-production')
DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS','127.0.0.1,localhost').split(',')
# Needed only when the site runs behind an HTTPS proxy (Cloudflare Tunnel, PythonAnywhere, Codespaces)
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o]
# Behind an HTTPS proxy the request reaches Django as http; the proxy tells the real scheme in this header.
if os.environ.get('DJANGO_PROXY_SSL') == '1':
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    if not DEBUG:
        SESSION_COOKIE_SECURE = True
        CSRF_COOKIE_SECURE = True
INSTALLED_APPS = ['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','study']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.locale.LocaleMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware','study.middleware.ProfileLanguageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware','study.db_errors.DatabaseErrorMiddleware']
ROOT_URLCONF = 'smartstudy.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages','django.template.context_processors.i18n','study.context_processors.unread']}}]
WSGI_APPLICATION = 'smartstudy.wsgi.application'
DATABASES = {'default': {'ENGINE':'django.db.backends.postgresql','NAME':os.getenv('DB_NAME','smartstudy_django'),'USER':os.getenv('DB_USER','postgres'),'PASSWORD':os.getenv('DB_PASSWORD',''),'HOST':os.getenv('DB_HOST','127.0.0.1'),'PORT':os.getenv('DB_PORT','5432')}}
if os.getenv('USE_SQLITE') == '1':
    DATABASES = {'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'db.sqlite3'}}
AUTH_PASSWORD_VALIDATORS = [{'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'},{'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},{'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'}]
LANGUAGE_CODE='en'
LANGUAGES=[('en','English'),('tr','Türkçe')]
LOCALE_PATHS=[BASE_DIR/'locale']
TIME_ZONE='Europe/Istanbul'
USE_I18N=True
USE_TZ=True
STATIC_URL='/static/'
# Production: "python manage.py collectstatic" copies all CSS/JS/images here; the web server sends them directly.
STATIC_ROOT=BASE_DIR/'staticfiles'
MEDIA_ROOT=BASE_DIR/'private_uploads'
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
LOGIN_URL='login'
LOGIN_REDIRECT_URL='dashboard'
LOGOUT_REDIRECT_URL='login'
DATA_UPLOAD_MAX_MEMORY_SIZE=7*1024*1024
