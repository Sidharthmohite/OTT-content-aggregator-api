# Week 2: Genre and OTT Platform Management

## Implemented endpoints

Both `/genres/` and `/platforms/` support the following operations. Item routes use the genre or platform ID.

| Method | Path | Access | Success | Errors |
| --- | --- | --- | --- | --- |
| GET | Collection | Public | 200 | |
| POST | Collection | Authenticated user | 201 | 401, 409, 422 |
| GET | `/{id}` | Public | 200 | 404, 422 |
| PATCH | `/{id}` | Authenticated user | 200 | 401, 404, 409, 422 |
| DELETE | `/{id}` | Superuser | 200 | 401, 403, 404, 422 |
| GET | `/{id}/titles` | Public | 200 | 404, 422 |

Protected routes return `401` for missing or invalid credentials. Superuser-only operations return `403` when the authenticated user lacks that role.

## Behavior

- Names are trimmed and must not be blank. Genre names allow up to 100 characters, and platform names allow up to 150.
- Name uniqueness is case-sensitive.
- Optional platform URLs must use HTTP or HTTPS and can contain up to 500 characters.
- PATCH preserves omitted fields. Explicit null clears a description or platform URL. Explicit null for a name returns `422`.
- Duplicate updates return `409` and preserve the stored record.
- Deleting a genre or platform removes its title links and preserves the titles.
- OpenAPI declares the applicable not-found and duplicate responses.

### Title associations

| Method | Endpoint | Access |
| --- | --- | --- |
| PUT | `/titles/{title_id}/genres/{genre_id}` | Authenticated user |
| PUT | `/titles/{title_id}/platforms/{platform_id}` | Authenticated user |
| DELETE | `/titles/{title_id}/genres/{genre_id}` | Superuser |
| DELETE | `/titles/{title_id}/platforms/{platform_id}` | Superuser |

See the [API reference](API_ENDPOINTS.md#genres-and-ott-platforms-owner-m2) for endpoint details.

## Acceptance checklist

| Requirement | Expected result | Evidence |
| --- | --- | --- |
| Create, list, read, update, and delete | Both resources return the documented status codes when called with the required permissions | [Collection API tests](../tests/test_genres_platforms_api.py) and [CRUD tests](../tests/test_genres_platforms_crud.py) |
| Reject invalid changes | Blank or null names return `422`, duplicate names return `409`, and stored data is preserved | [CRUD tests](../tests/test_genres_platforms_crud.py) |
| Preserve omitted fields and clear optional values | PATCH preserves omitted values and accepts null for descriptions and platform URLs | [CRUD tests](../tests/test_genres_platforms_crud.py) |
| Maintain title associations | Invalid foreign keys are rejected. Deleting a linked genre or platform removes its links and preserves the title | [Relationship tests](../tests/test_genres_platforms_crud.py) and the live PostgreSQL results below |
| Publish errors in OpenAPI | Item operations declare the applicable `404` and `409` responses | [CRUD tests](../tests/test_genres_platforms_crud.py) and [API reference](API_ENDPOINTS.md#genres-and-ott-platforms-owner-m2) |

## Reproduce the automated checks

Run these commands from the repository root in PowerShell with the project virtual environment active.

```powershell
python -m pip install -r requirements.txt
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:DATABASE_URL = 'sqlite://'
$env:SECRET_KEY = python -c 'import secrets; print(secrets.token_hex(32))'
git rev-parse --short HEAD
python -m pytest tests/test_genres_platforms_api.py tests/test_genres_platforms_crud.py tests/test_m3_relationships.py --import-mode=importlib -q
python -m pytest tests --import-mode=importlib -q -rx
```

These environment variables configure the SQLite test run. Use a separate PowerShell session for live PostgreSQL checks.

## Authorization regression verification

The full SQLite suite passed **420 tests without warnings** on the `fix/auth-crud-regression` branch. The 16 Movie API tests include these authorization checks.

| Check | Result |
| --- | --- |
| Create a movie without a token | HTTP `401` |
| Delete a movie as a regular user | HTTP `403`, and the movie remains available |

The CRUD test setup was updated to use authenticated requests where required. The test dependency was updated to `httpx2`, and the Starlette TestClient deprecation warning did not appear in the final run.

## Earlier automated verification

The Week 2 baseline on 28 November 2026 used Python 3.14 on Windows with SQLite and third-party pytest plugin autoload disabled.

| Check on `eacb21f` | Result |
| --- | --- |
| Focused Genre, Platform, and relationship suites | 68 passed |
| Full repository suite under `tests/` | 416 passed, with one Starlette TestClient deprecation warning |
| Repository migration head | `1fdd48ea065c` |

The 68 focused tests are included in the 416-test total. The original Week 2 baseline recorded 258 passing tests, including 27 initial Genre and Platform API checks and 35 additional CRUD and relationship checks. The relationship tests enabled SQLite foreign-key enforcement.

The [M1 verification](../tests/M1_TEST_RESULTS.md) records 26 tests for the Movie and Web Series API modules. See the [M3 integration report](M3_INTEGRATION_REPORT.md) for the earlier regression result and migration history.

## Recorded PostgreSQL verification

Live Genre and Platform CRUD checks ran on 23 November 2026 against local PostgreSQL using a temporary Uvicorn server on port 8011. The database was at `9e811ea57f63`, and Alembic reported no new upgrade operations for that checkout.

Both resources passed creation and retrieval, duplicate PATCH rejection with `409`, null and blank name rejection with `422`, record preservation after rejected updates, successful updates, and deletion followed by `404` on subsequent GET, PATCH, and DELETE requests. Platform URL updates and clearing with null also passed.

The earlier six create, duplicate, and list checks on port 8010 also passed. The temporary records were removed. The results were recorded from terminal output.

### Live PostgreSQL relationship verification

Six relationship checks ran against PostgreSQL 18.7 using code based on `89741ad`. The isolated test schema was built through Alembic revision `1fdd48ea065c`. The delete requests ran through FastAPI TestClient against PostgreSQL.

| Check | Genre | Platform |
| --- | --- | --- |
| Insert an association with a nonexistent title ID | Rejected | Rejected |
| Insert an association with a nonexistent related ID | Rejected | Rejected |
| Delete a linked record through the API | HTTP `200`, link removed, title preserved | HTTP `200`, link removed, title preserved |

All six checks passed. The transaction was rolled back, and the temporary schema was confirmed absent afterward.

## Post-merge integration verification

The Movie and Web Series migration landed on `main` in `c3f51c1`. On an isolated PostgreSQL schema, `alembic upgrade head` passed, `alembic current` reported `d04e7f16fe37 (head)`, and `alembic check` reported no new upgrade operations. The temporary schema was rolled back.

The Movie and Web Series duplicate checks compare normalized titles and languages for equality. Percent (`%`) and underscore (`_`) characters are treated literally. Regression tests cover creation, updates, and case-insensitive rejection of actual duplicates. That run passed **418 SQLite tests** with one Starlette TestClient deprecation warning.

Genre and platform names remain case-sensitive.