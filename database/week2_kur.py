"""SmartStudy - Week 2 test database (HAFTA2_CALISTIR.bat runs this).

Builds the database smartstudy_week2 from zero, in this order:
  1. drops and creates smartstudy_week2 (only this name; the site database smartstudy_django is never touched)
  2. python manage.py migrate      -> Django's own tables (sessions, migrations, admin log ...)
  3. 01_schema_updated.sql         -> our 23 tables, constraints, indexes, triggers, views
  4. 02_seed.sql                   -> realistic test data in all tables
Then it prints the row count of every table.
Connection values come from environment variables or the .env file (see .env.example).
"""
import os
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql as pg_sql

BASE = Path(__file__).resolve().parent.parent
NAME = 'smartstudy_week2'  # fixed on purpose: this script deletes and rebuilds this database


def read_env_file():
    env_file = BASE / '.env'
    if env_file.exists():
        for line in env_file.read_text(encoding='utf-8').splitlines():
            key, sep, value = line.partition('=')
            if sep and key.strip() and not key.strip().startswith('#'):
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main():
    read_env_file()
    conn = dict(user=os.getenv('DB_USER', 'postgres'), password=os.getenv('DB_PASSWORD', ''),
                host=os.getenv('DB_HOST', '127.0.0.1'), port=os.getenv('DB_PORT', '5432'))
    try:
        with psycopg.connect(dbname='postgres', autocommit=True, connect_timeout=5, **conn) as c:
            c.execute(pg_sql.SQL('DROP DATABASE IF EXISTS {} WITH (FORCE)').format(pg_sql.Identifier(NAME)))
            c.execute(pg_sql.SQL('CREATE DATABASE {}').format(pg_sql.Identifier(NAME)))
    except psycopg.OperationalError as e:
        sys.exit('[HATA] PostgreSQL\'e baglanilamadi (sifre veya servis).\n' + str(e))
    print(f'1/4 Veritabani sifirdan olusturuldu: {NAME}')

    env = dict(os.environ, DB_NAME=NAME)
    env.pop('USE_SQLITE', None)
    if subprocess.run([sys.executable, str(BASE / 'manage.py'), 'migrate', '-v', '0'], cwd=BASE, env=env).returncode:
        sys.exit('[HATA] migrate basarisiz oldu.')
    print('2/4 Django tablolari kuruldu (migrate)')

    with psycopg.connect(dbname=NAME, **conn) as c:
        for step, file in [(3, '01_schema_updated.sql'), (4, '02_seed.sql')]:
            c.execute((BASE / 'database' / file).read_text(encoding='utf-8'))
            print(f'{step}/4 {file} calisti: 0 hata')
        rows = c.execute("""SELECT relname, n_live_tup FROM pg_stat_user_tables WHERE relname LIKE 'study_%' OR relname = 'auth_user'
                            ORDER BY relname""").fetchall()
        print('\nTablo satir sayilari:')
        for name in [r[0] for r in rows]:
            count = c.execute(pg_sql.SQL('SELECT COUNT(*) FROM {}').format(pg_sql.Identifier(name))).fetchone()[0]
            print(f'  {name:<22}{count}')


if __name__ == '__main__':
    main()
