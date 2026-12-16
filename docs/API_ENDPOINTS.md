# API Endpoint Documentation

See the [Week 1 verification](WEEK1_FINAL_VERIFICATION.md) and [Week 2 verification](WEEK2_GENRES_PLATFORMS.md) for test evidence.

## App basics

| Method | Endpoint | Success | Purpose |
| --- | --- | --- | --- |
| GET | `/` | 200 | Returns the welcome message |
| GET | `/health` | 200 | Reports application liveness with `{"status": "healthy"}` |

## Profiles and age-filtered browsing

| Method | Endpoint | Access | Success | Errors |
| --- | --- | --- | --- | --- |
| GET | `/profiles/` | Authenticated | 200, current account profiles | 401 |
| POST | `/profiles/` | Authenticated | 201, create profile (up to 5 per account) | 401, 409, 422 |
| GET | `/profiles/{profile_id}` | Authenticated owner | 200, profile | 401, 404 |
| PATCH | `/profiles/{profile_id}` | Authenticated owner | 200, updated profile | 401, 404, 409, 422 |
| DELETE | `/profiles/{profile_id}` | Authenticated owner | 200, deleted message | 401, 404, 409 |
| GET | `/profiles/{profile_id}/titles` | Authenticated owner | 200, titles at or below profile age limit | 401, 404 |

Profiles support age limits of 0, 7, 13, 16, or 18. Kids profiles are limited
to a maximum age limit of 13. Use the profile-scoped title endpoint for
age-filtered browsing; public catalog endpoints remain general metadata
endpoints.

## Movies and Web Series, owner M4

The titles router in `src/api/titles.py` manages movie and web-series entries in the shared catalog. The application registers the router in `src/main.py`.

The `/movies` and `/web-series` CRUD routes and the title-search routes now use
the same `titles` table. A migration copies legacy movie and series records into
that catalog and retains the original tables during this transition. IDs returned
by those compatibility routes are shared catalog IDs and may differ from IDs
issued before the migration.

| Method | Endpoint | Access | Success | Errors |
| --- | --- | --- | --- | --- |
| GET | `/titles/` | Public | 200, list of titles | 422 invalid query |
| GET | `/titles/{title_id}` | Public | 200 | 404 missing title, 422 invalid ID |
| POST | `/titles/` | Authenticated user | 201 | 401, 409 duplicate identity, 422 invalid input |
| PATCH | `/titles/{title_id}` | Authenticated user | 200 | 401, 404 missing title, 409 duplicate identity, 422 invalid input |
| DELETE | `/titles/{title_id}` | Superuser | 200 | 401, 403, 404 missing title, 422 invalid ID |

For protected catalog routes, a missing or invalid token returns `401`. A signed-in user without superuser privileges receives `403` on superuser-only operations.

### Search, filters, and pagination

All query parameters on `GET /titles/` are optional.

| Parameter | Purpose |
| --- | --- |
| `q` | Search by title text, 1–100 characters |
| `year` | Filter by release year, 1888–2100 |
| `language` | Filter by language, up to 100 characters |
| `content_type` | Filter by `movie` or `web_series` |
| `genre_id` | Filter by a positive genre ID |
| `platform_id` | Filter by a positive platform ID |
| `platform_name` | Filter by exact, case-sensitive platform name, 1 to 150 characters. If both platform filters are supplied, they must match the same platform. |
| `skip` | Number of records to skip, default `0` |
| `limit` | Number of records to return, default `20`, maximum `100` |

Example request:

```http
GET /titles/?q=inception&content_type=movie&limit=10
```

The `GET /titles/` response is cached in Redis for five minutes. Each distinct
filter and pagination combination has its own entry. Successful title, genre,
platform, and title association changes invalidate the list cache. If Redis is
unavailable, the endpoint continues by reading from the database.

### Genre and platform associations

Use the link endpoints to attach genres and platforms to an existing title. These operations return the updated title with HTTP `200`.

| Method | Endpoint | Purpose | Access |
| --- | --- | --- | --- |
| PUT | `/titles/{title_id}/genres/{genre_id}` | Attach a genre | Authenticated user |
| DELETE | `/titles/{title_id}/genres/{genre_id}` | Remove a genre link | Superuser |
| PUT | `/titles/{title_id}/platforms/{platform_id}` | Attach a platform | Authenticated user |
| DELETE | `/titles/{title_id}/platforms/{platform_id}` | Remove a platform link | Superuser |

### Title creation fields

| Field | Type | Required | Rules |
| --- | --- | --- | --- |
| `title` | string | yes | 1 to 255 characters |
| `description` | string or null | no | Optional description |
| `content_type` | string | yes | `movie` or `web_series` |
| `release_year` | integer | yes | 1888 to 2100, inclusive |
| `language` | string | yes | Trimmed and must contain non-whitespace characters |
| `duration_minutes` | integer or null | no | Greater than zero when supplied. Must be null or omitted for web series. |
| `number_of_seasons` | integer or null | no | Greater than zero when supplied. Must be null or omitted for movies. |

`TitleResponse` includes these fields plus `id` and `created_at`.

### Create a movie

Send an authenticated `POST /titles/` request:

```json
{
  "title": "Inception",
  "description": "A thief enters dreams.",
  "content_type": "movie",
  "release_year": 2010,
  "language": "English",
  "duration_minutes": 148
}
```

A successful request returns HTTP `201` and the created title.

### Create a web series

Send an authenticated `POST /titles/` request:

```json
{
  "title": "Stranger Things",
  "content_type": "web_series",
  "release_year": 2016,
  "language": "English",
  "number_of_seasons": 4
}
```

### Partial updates

`PATCH /titles/{title_id}` accepts the fields to change. Title length is limited to 1–255 characters on both creation and update.

The service combines the incoming fields with the stored record and validates the result before saving. Conflicting movie and web-series fields return HTTP `422`.

For example, update a movie's duration:

```json
{
  "duration_minutes": 95
}
```

When changing content type, clear the conflicting field in the same request. For example, convert a movie entry into a web-series entry:

```json
{
  "content_type": "web_series",
  "duration_minutes": null,
  "number_of_seasons": 1
}
```

Rejected validation and duplicate updates preserve the stored record. Existing records that violate the content-specific rules require the conflicting fields to be corrected in the same PATCH request.

### Duplicate titles

A duplicate has the same case-sensitive combination of `title`, `content_type`, `release_year`, and `language`. Different release years are allowed, supporting remakes with the same name.

Migration `9e811ea57f63` adds the database constraint `uq_titles_identity`.

Duplicate POST and PATCH requests return HTTP `409`:

```json
{
  "detail": "A title with the same name, content type, release year, and language already exists."
}
```

The service rolls back a duplicate-write transaction before returning the error.

### Missing titles

Requests for a missing title return HTTP `404`:

```json
{
  "detail": "Title not found"
}
```

### Deletion

A successful superuser `DELETE /titles/{title_id}` returns HTTP `200`:

```json
{
  "message": "Title deleted successfully"
}
```

### Dedicated Movie endpoints

The `/movies/` and `/movies/{movie_id}` read endpoints are public. Creating or updating a movie requires an authenticated user. Deleting a movie requires a superuser.
### Dedicated Web Series endpoints

`GET /web-series/` and `GET /web-series/{series_id}` are public. Creating or updating a web series requires an authenticated user. Deleting a web series requires a superuser.

Write requests without a token return HTTP `401`. A regular user who attempts to delete a web series receives HTTP `403`, and the series remains available.
## Users and Authentication, owner M2

The authentication router is defined in `src/api/auth.py` and registered in the main application.

| Method | Endpoint | Success | Errors | Purpose |
| --- | --- | --- | --- | --- |
| POST | `/auth/register` | 201, public user data | 409 duplicate email or username, 422 invalid input | Register a user |
| POST | `/auth/login` | 200, bearer token | 401 invalid credentials, 403 inactive account, 422 invalid input | Log in using JSON |
| POST | `/auth/token` | 200, bearer token | 401 invalid credentials, 403 inactive account, 422 invalid input | OAuth2 password-form login |
| GET | `/auth/me` | 200, public user data | 401 invalid or expired token, 403 inactive account, 404 missing user | Retrieve the authenticated profile |
| PATCH | `/auth/me` | 200, updated public user data | 401 unauthorized, 409 duplicate email or username, 422 invalid input | Update the authenticated profile |

Protected profile routes use bearer-token authentication.

### Registration fields

| Field | Required | Rules |
| --- | --- | --- |
| `email` | yes | Validated, trimmed, lowercased, maximum 255 characters, unique |
| `username` | yes | 3 to 50 characters, letters, numbers, underscores, and hyphens, unique |
| `password` | yes | 8 to 128 characters, including uppercase, lowercase, a digit, and a special character |
| `full_name` | no | Maximum 100 characters |
| `is_active` | no | Defaults to true |

The public user response contains `id`, `email`, `username`, `full_name`, `is_active`, `is_superuser`, `created_at`, and `updated_at`. Passwords and password hashes are excluded.

### JSON login

POST `/auth/login`

```json
{
  "username_or_email": "john_doe",
  "password": "SecurePass123!"
}
```

A successful login returns HTTP `200`:

```json
{
  "access_token": "<access_token>",
  "token_type": "bearer"
}
```

The token contains the user ID in `sub` and the username. `ACCESS_TOKEN_EXPIRE_MINUTES` controls expiration and defaults to 30 minutes. Inactive accounts are rejected with HTTP `403`.

### OAuth2 form login

`POST /auth/token` accepts password-form credentials in the `username` and `password` fields. This endpoint supports Swagger UI's **Authorize** flow.

### Authenticated profile

`GET /auth/me` requires this header:

```http
Authorization: Bearer <access_token>
```

Example successful response:

```json
{
  "id": 1,
  "email": "john@example.com",
  "username": "john_doe",
  "full_name": "John Doe",
  "is_active": true,
  "is_superuser": false,
  "created_at": "2026-11-18T14:30:00Z",
  "updated_at": null
}
```

`PATCH /auth/me` updates supported profile fields for the authenticated account.

## Genres and OTT Platforms, owner M2

Both collections use trailing slashes. Item paths use an integer ID.

| Method | Genre endpoint | Platform endpoint | Access | Success | Errors |
| --- | --- | --- | --- | --- | --- |
| GET | `/genres/` | `/platforms/` | Public | 200 | |
| GET | `/genres/{genre_id}` | `/platforms/{platform_id}` | Public | 200 | 404, 422 |
| GET | `/genres/{genre_id}/titles` | `/platforms/{platform_id}/titles` | Public | 200, list of linked titles | 404, 422 |
| POST | `/genres/` | `/platforms/` | Authenticated user | 201 | 401, 409, 422 |
| PATCH | `/genres/{genre_id}` | `/platforms/{platform_id}` | Authenticated user | 200 | 401, 404, 409, 422 |
| DELETE | `/genres/{genre_id}` | `/platforms/{platform_id}` | Superuser | 200 | 401, 403, 404, 422 |

On creation, supply a nonblank `name`. Names are trimmed and case-sensitive. The maximum length is 100 characters for genres and 150 for platforms. Both accept an optional `description`. Platforms also accept an optional HTTP or HTTPS `website_url` up to 500 characters.

PATCH preserves omitted fields. Explicit null clears `description` or `website_url`, where applicable. A null or blank name returns `422`. A duplicate name returns `409` and preserves the stored record. An integer ID with no matching record returns `404`; a non-integer ID returns `422`.

DELETE returns a success message and removes the genre or platform and its title links. The linked titles are preserved. See the [Week 2 verification](WEEK2_GENRES_PLATFORMS.md) for SQLite and PostgreSQL evidence.

## Background synchronization

| Method | Proposed endpoint | Status | Purpose |
| --- | --- | --- | --- |
| POST | `/sync` | Planned | Start a simulated catalog synchronization |

The final synchronization endpoint and implementation remain to be agreed.

## Testing and evidence

The latest SQLite regression run passed 420 tests without warnings.The 17 Web Series API tests cover public reads, anonymous write rejection, regular-user creation and updates, and superuser-only deletion.

- [Week 1 final verification](WEEK1_FINAL_VERIFICATION.md)
- [Week 2 verification](WEEK2_GENRES_PLATFORMS.md)
- [Week 1 testing report](WEEK1_TEST_REPORT.md)
- [Week 1 bug report](WEEK1_BUG_REPORT.md)
- [Week 1 live API evidence](WEEK1_API_EVIDENCE.md)

## OpenAPI follow-up

Genre and Platform item routes declare applicable `404` and `409` responses. The Week 2 CRUD suite checks these declarations.
