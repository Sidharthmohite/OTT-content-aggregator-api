# OTT Content Aggregator API

A backend REST API that brings movie and web-series information into **one searchable catalog**. A user can search a single catalog to see a title's type, release year, genres and the OTT platform(s) it is listed on.

> **Scope note:** Background synchronization only *simulates* fetching data from external OTT platforms. No real OTT integrations or live availability data are used.

Age limits are catalog metadata values (0, 7, 13, 16, or 18) used for profile
filtering. They are not official content certifications. Profile-scoped browsing
is available through `/profiles/{profile_id}/titles`; public catalog endpoints
remain general metadata endpoints and do not authorize playback.

The `titles` table is the canonical catalog for movie and web-series APIs. The
legacy `movies` and `web_series` tables remain as a safety archive during the
transition. The migration copies their records into `titles` without deleting
the original rows. Imported records receive shared title IDs, so clients must
use the IDs returned by the catalog after upgrading.

## Features

- One shared `titles` catalog with `/movies` and `/web-series` compatibility endpoints
- Search by title name, with filters for release year, language, content type, genre and platform
- Account-owned profiles with age limits and profile-filtered title browsing
- Pagination (`skip`, `limit`)
- Link and unlink titles to genres and OTT platforms
- User registration and login with hashed passwords
- JWT authentication; protected write routes
- Role check: only superusers can delete
- Alembic database migrations
- Interactive Swagger UI at `/docs`
- Automated tests with Pytest

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python 3.10+ | Main language |
| FastAPI | REST endpoints and interactive docs |
| PostgreSQL | Data storage |
| SQLAlchemy 2.0 | ORM / database models |
| Pydantic v2 | Request and response validation |
| Alembic | Database migrations |
| PyJWT | Token creation and verification |
| passlib (bcrypt) | Password hashing |
| Pytest + HTTPX | Automated API tests |
| Redis | Optional 5-minute cache for title list responses; database reads continue if Redis is unavailable |

## Folder Structure

    .
    ├── alembic/                 # Database migrations
    │   ├── env.py
    │   └── versions/
    ├── alembic.ini
    ├── src/
    │   ├── main.py              # FastAPI app entry point
    │   ├── api/                 # Route files
    │   │   ├── auth.py          # register, login, token, profile
    │   │   ├── titles.py        # search, filters, CRUD, platform/genre links
    │   │   ├── movies.py
    │   │   ├── web_series.py
    │   │   ├── genres.py
    │   │   └── platforms.py
    │   ├── core/
    │   │   ├── config.py        # settings from .env
    │   │   ├── database.py      # engine, session, Base
    │   │   └── security.py      # hashing, JWT, auth dependencies
    │   ├── models/              # SQLAlchemy models
    │   ├── schemas/             # Pydantic schemas
    │   └── services/            # business logic
    ├── tests/                   # Pytest test suite
    ├── docs/                    # Reports and endpoint documentation
    ├── sample_data/
    ├── .env.example
    └── requirements.txt

## Installation

    git clone https://github.com/Sidharthmohite/OTT-content-aggregator-api.git
    cd OTT-content-aggregator-api

    python -m venv .venv
    .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt

### Environment variables

Copy the template and fill in your own values (**never commit `.env`**):

    cp .env.example .env

    DATABASE_URL=postgresql://<user>:<password>@localhost:5432/ott_aggregator
    SECRET_KEY=<long-random-string, at least 32 characters>
    ALGORITHM=HS256
    ACCESS_TOKEN_EXPIRE_MINUTES=30
    REDIS_URL=redis://localhost:6379/0

Generate a key with:

    python -c "import secrets; print(secrets.token_urlsafe(48))"

### Database setup

1. Install and start PostgreSQL, then create the database:

       psql -U postgres
       CREATE DATABASE ott_aggregator;

2. Apply the migrations:

       python -m alembic upgrade head

3. Useful Alembic commands:

       python -m alembic current      # current revision
       python -m alembic heads        # latest revision(s)
       python -m alembic check        # models and database in sync?
       python -m alembic downgrade -1 # roll back one migration

## Running the API

    uvicorn src.main:app --reload

- Base URL: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Use the **Authorize** button in Swagger (username and password) to call protected routes.

## Authentication and Access Rules

| Action | Who can do it |
| --- | --- |
| GET (read) any resource | Anyone, no login needed |
| POST, PATCH, PUT (create, update, link) | Any logged-in user |
| DELETE (including unlinking) | Superusers only |

Send the token as `Authorization: Bearer <token>`. Missing or invalid tokens return `401`; a non-superuser delete returns `403`.

To make a user a superuser (run in your SQL client):

    UPDATE users SET is_superuser = true WHERE username = '<username>';

## API Overview

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/token`, `GET /auth/me`, `PATCH /auth/me` |
| Titles | `GET /titles/` (search and filters), `GET/POST/PATCH/DELETE /titles/{id}` |
| Title links | `PUT/DELETE /titles/{id}/platforms/{platform_id}`, `PUT/DELETE /titles/{id}/genres/{genre_id}` |
| Platforms | CRUD on `/platforms/`, `GET /platforms/{id}/titles` |
| Genres | CRUD on `/genres/`, `GET /genres/{id}/titles` |
| Movies | CRUD on `/movies/` |
| Web series | CRUD on `/web-series/` |
| Health | `GET /`, `GET /health` |

### Search and filter example

    GET /titles/?q=incep&year=2010&language=English&content_type=movie&platform_id=3&genre_id=3&skip=0&limit=20

All parameters are optional and can be combined. `limit` is 1 to 100.

Title list responses are cached in Redis for five minutes. Filter and pagination
parameters get separate cache entries. Successful title, genre, platform, and
title-link changes invalidate the cached catalog. Redis is optional for local
development: if it is unavailable, requests read directly from the database.

Detailed endpoint notes are in [docs/API_ENDPOINTS.md](docs/API_ENDPOINTS.md).

## Running Tests

    python -m pytest -q

## Four-Week Roadmap

| Week | Work | Status |
| --- | --- | --- |
| 1 | Scaffolding, models, schemas, database setup, Alembic | Done |
| 2 | JWT authentication, registration/login, catalog CRUD, protected routes | Done |
| 3 | Filtering by genre/year/platform (done early), Redis caching | Implemented; verify with Redis running |
| 4 | Background sync, expanded Pytest/HTTPX tests | Planned |

## Team Workflow

- Work on feature branches, not directly on `main`.
- Make small commits with clear messages; review via pull requests.
- Pull the latest `main` before starting new work.
- Never commit passwords, secret keys, database credentials or `.env` files.

## Week 4 verification

See the [Week 4 verification report](docs/WEEK4_VERIFICATION_REPORT.md) for automated tests, live API checks, PostgreSQL, Redis, and the bug fix.
