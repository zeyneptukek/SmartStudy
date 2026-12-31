# SmartStudy — Week 2 (Sprint 1: Core Prototype)

SmartStudy is a study and collaboration web app for university students (Django 5.2 + PostgreSQL).
Team: Ceyda Mavili (230201057), Zeynep Meliha Tükek (230201067), Ceren Yemen (230201074).
Repository: https://github.com/zeyneptukek/SmartStudy

## Quick start (Windows, PostgreSQL)

1. Install Python 3.12/3.13 and PostgreSQL (pgAdmin).
2. Copy `.env.example` to `.env` and write your PostgreSQL password in `DB_PASSWORD`.
   Database credentials are read from `.env` (or environment variables); they are never written in the code.
3. Double-click **`HAFTA2_CALISTIR.bat`**. It creates the virtual environment, installs the packages, and then:
   1. drops and creates the test database **`smartstudy_week2`** (the site database `smartstudy_django` is not touched),
   2. runs `python manage.py migrate` (Django's own tables: sessions, migrations, admin log),
   3. runs `database/01_schema_updated.sql` (our 23 tables, keys, UNIQUE and CHECK constraints, triggers, views),
   4. runs `database/02_seed.sql` (realistic test data in all tables) and prints the row counts,
   5. opens the site at http://127.0.0.1:8000.
4. Log in with **`zeynep.tukek` / `SmartStudy2026!`** (every seeded account has this password; admin: `smartstudy.admin`).
5. `HAFTA2_DEVAM.bat` opens the site again **without** rebuilding the data.

## Manual setup (any OS)

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt          # Windows: .venv\Scripts\pip
cp .env.example .env                                # then edit DB_PASSWORD; set DB_NAME=smartstudy_week2
psql -U postgres -c "CREATE DATABASE smartstudy_week2"
python manage.py migrate
psql -U postgres -d smartstudy_week2 -v ON_ERROR_STOP=1 -f database/01_schema_updated.sql
psql -U postgres -d smartstudy_week2 -v ON_ERROR_STOP=1 -f database/02_seed.sql
python manage.py runserver
```

Fresh rebuild test (no Django tables needed): on a new empty database run only the two SQL files.
Both files can be run again at any time (schema drops and recreates our tables; seed empties them first).

## Week 2 checklist

| Requirement | Where |
|---|---|
| Schema builds with 0 errors and 0 warnings | `database/01_schema_updated.sql` |
| Realistic, repeatable seed in foreign-key order (lookup → core → junction) | `database/02_seed.sql` |
| Credentials outside the code | `.env` / `.env.example`, read in `smartstudy/settings.py` |
| Driver / ORM | psycopg 3 + Django ORM |
| Parameterized queries only | Django ORM builds every query with parameters; no SQL text is joined with user input |
| Database errors shown as readable messages | `study/db_errors.py` (`friendly()` + `DatabaseErrorMiddleware`), used in `save_form()` in `study/views.py` |
| CRUD for core tables + M:N | Study groups, sessions, tasks, exams/goals; M:N membership (join/leave/role) and enrollment (profile courses) |
| Tests | `python manage.py test study` (43 tests) |

## What SmartStudy does

| Feature | Where in the app |
| --- | --- |
| Profile, courses and free hours | Profile & availability |
| Partner matching (common courses, free hours, study style) and requests | Find partners, Requests & invites |
| Private partner space: chat, meetings, to-dos | Partner page |
| Study groups: chat, polls, sessions, attendance, tasks, resources, members | Study groups, group room |
| Focus timer and focus-together sessions (shared Pomodoro) | Focus timer |
| Exams and study goals with progress | Calendar & goals |
| Statistics, badges and weekly leaderboard | Statistics & badges, Leaderboard |
| Live notifications, Turkish / English interface, dark theme, mobile layout | Every page |

## Project structure

| Path | Contents |
| --- | --- |
| `smartstudy/settings.py` | Settings; database credentials are read from `.env` |
| `study/models.py` | The tables as Django models, with UNIQUE and CHECK constraints |
| `study/forms.py` | Forms and their validation |
| `study/views.py` | Page logic; `save_form()` saves through the ORM and catches database errors |
| `study/db_errors.py` | Turns constraint names into readable messages; last-safety-net middleware |
| `study/urls.py` | Page addresses and the JSON endpoints |
| `study/templates/`, `study/static/` | HTML templates, CSS and JavaScript |
| `study/tests.py` | Automated tests |
| `database/01_schema_updated.sql` | DDL: 23 tables, keys, constraints, indexes, triggers, views |
| `database/02_seed.sql` | Realistic, repeatable test data |
| `database/gen_seed.py` | Python script that generated 02_seed.sql (fixed random seed, so it always writes the same file) |
| `database/week2_kur.py` | Rebuilds `smartstudy_week2` (used by `HAFTA2_CALISTIR.bat`) |
| `docs/week1/` | Week 1 deliverables: ERD, data dictionary and 3NF, wireframes and JAD log |

## Tests

```bash
python manage.py test study
```

43 tests (models, constraints, views, live endpoints, database error handling).

## Other ways to run

- `CALISTIR_POSTGRE.bat`: runs the site on the main database `smartstudy_django`.
- `CALISTIR.bat`: quick start with SQLite, for trying the interface without PostgreSQL. Not used for the database course.
- The public demo on PythonAnywhere uses SQLite, because the free plan has no PostgreSQL. All database work (schema, seed, tests) is done on PostgreSQL.

A detailed setup guide in Turkish is in `docs/KURULUM.md`.
