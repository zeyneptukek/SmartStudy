"""SmartStudy - PostgreSQL hazirlama (CALISTIR_POSTGRE.bat bunu calistirir).

1. smartstudy_django veritabani yoksa olusturur.
2. Django tablolarini kurar (migrate).
3. Ilk seferde, klasordeki db.sqlite3 icindeki verileri PostgreSQL'e tasir
   (kullanicilar, gruplar, mesajlar, kayitlar...). db.sqlite3 yoksa demo veriler yuklenir.
4. 02_postgresql_features.sql dosyasini (view, fonksiyon, trigger) calistirir.

Her calistirmada guvenle tekrar calisabilir; veriler sadece ilk seferde tasinir.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import psycopg
from psycopg import sql as pg_sql

BASE = Path(__file__).resolve().parent.parent
NAME = os.getenv('DB_NAME', 'smartstudy_django')
CONN = dict(user=os.getenv('DB_USER', 'postgres'), password=os.getenv('DB_PASSWORD', ''),
            host=os.getenv('DB_HOST', '127.0.0.1'), port=os.getenv('DB_PORT', '5432'))


def manage(*args, sqlite=False, capture=False):
    env = dict(os.environ)
    env.pop('USE_SQLITE', None)
    if sqlite:
        env['USE_SQLITE'] = '1'
    result = subprocess.run([sys.executable, str(BASE / 'manage.py'), *args], cwd=BASE, env=env,
                            capture_output=capture, text=True)
    if result.returncode:
        if capture:
            print(result.stdout, result.stderr)
        sys.exit(f'[HATA] manage.py {args[0]} basarisiz oldu.')
    return result.stdout if capture else None


def main():
    try:
        with psycopg.connect(dbname='postgres', autocommit=True, connect_timeout=5, **CONN) as c:
            if not c.execute('SELECT 1 FROM pg_database WHERE datname = %s', [NAME]).fetchone():
                c.execute(pg_sql.SQL('CREATE DATABASE {}').format(pg_sql.Identifier(NAME)))  # name quoted safely
                print(f'Veritabani olusturuldu: {NAME}')
    except psycopg.OperationalError as e:
        text = str(e)
        if 'password' in text.lower() or 'sifre' in text.lower() or 'parola' in text.lower():
            sys.exit('[HATA] PostgreSQL sifresi yanlis. pgAdmin\'e girerken kullandiginiz sifreyi yazin.')
        sys.exit('[HATA] PostgreSQL\'e baglanilamadi. PostgreSQL servisi calisiyor mu?\n'
                 '(Baslat menusu > "Hizmetler" > postgresql-x64-18 > Baslat)\n\n' + text)

    with psycopg.connect(dbname=NAME, **CONN) as c:
        fresh = c.execute("SELECT to_regclass('public.study_course') IS NULL").fetchone()[0]

    print('Tablolar hazirlaniyor...')
    manage('migrate', '-v', '0')

    sqlite_db = BASE / 'db.sqlite3'
    if fresh and sqlite_db.exists():
        print('Ilk kurulum: db.sqlite3 icindeki veriler PostgreSQL\'e tasiniyor...')
        dump = Path(tempfile.gettempdir()) / 'smartstudy_veri.json'
        manage('migrate', '-v', '0', sqlite=True)  # SQLite kopyasini da son tablo yapisina getir
        manage('dumpdata', '--natural-foreign', '--natural-primary',
               '-e', 'contenttypes', '-e', 'auth.permission', '-e', 'sessions',
               '--indent', '0', '-o', str(dump), sqlite=True)
        manage('loaddata', str(dump))
        dump.unlink(missing_ok=True)
        reset = manage('sqlsequencereset', 'study', 'auth', 'admin', capture=True)
        with psycopg.connect(dbname=NAME, **CONN) as c:
            c.execute(reset)
        print('Veriler tasindi.')

    manage('seed_demo')

    sql = (BASE / 'database' / '02_postgresql_features.sql').read_text(encoding='utf-8')
    with psycopg.connect(dbname=NAME, **CONN) as c:
        c.execute(sql)
    print('View, fonksiyon ve triggerlar kuruldu.')


if __name__ == '__main__':
    main()
