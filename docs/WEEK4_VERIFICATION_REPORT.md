# Week 4 Verification Report


Verification recorded on 18 December 2026 for `main` at `6183d95`.
Live checks used the local PostgreSQL database `ott_week4_test` and local Redis.


## Automated test and regression results


The full SQLite regression suite reported **454 tests passed and 2 subtests passed** in 161.11 seconds. The run used `pytest tests --import-mode=importlib -q --tb=short` with third-party plugin autoload disabled.


## Live API testing


| Area | Verified result |
| --- | --- |
| Authentication | Registration returned 201. Login and authenticated profile returned 200. Missing and invalid tokens returned 401. |
| Movies | Created a movie through `/titles/` with HTTP 201. Movie search returned it, and the Web Series filter excluded it. |
| Web Series | Create, read, update, and filter passed through `/titles/`. The updated season count was persisted. |
| Genre and OTT Platform | Both records were created and linked to a title. Each filter returned the linked title. |
| Validation and permissions | Missing fields, zero seasons, and malformed IDs returned 422. A missing ID returned 404, a duplicate Web Series returned 409, and a regular-user delete returned 403. The title remained readable after the denied delete. |
| Admin deletion | Temporary title creation returned 201. Admin deletion returned 200 and public retrieval afterward returned 404. The temporary QA admin was removed. |
| Kids Mode | With a maximum age of 7, the kids catalog showed the 7+ title and hid the 13+ title. Both were visible in the normal catalog. |


## PostgreSQL verification


- Alembic reported `a17c92d4e805 (head)`. `alembic check` reported `No new upgrade operations detected`.
- Inspected public tables, columns, primary keys, foreign keys, and reported unique constraints.
- Confirmed that `profiles.user_id` references `users.id`, and that `title_genres` and `title_platforms` reference the catalog and their respective lookup tables.
- Confirmed the title identity uniqueness constraint on `title`, `content_type`, `release_year`, and `language`.
- Queried PostgreSQL directly and confirmed the API-created QA title `4` was stored.


## Redis verification


- Two identical catalog requests increased Redis `keyspace_hits` from `0` to `1`.
- A search initially returned an empty result. After creating matching title `4`, the same search returned the new title. Live cache invalidation after creation passed.


## Bug tracking


| Issue | Reproduction | Expected | Actual before fix | Priority | Status |
| --- | --- | --- | --- | --- | --- |
| Redundant index on `profiles.id` | Apply migrations to PostgreSQL and run `alembic check`. | No pending schema operations. | Alembic proposed creating `ix_profiles_id`. | Medium | Fixed and verified. |


Fix commit `768b2a0` removed the redundant ORM index flag from the primary-key column. PostgreSQL schema comparison passed afterward.


## Remaining submission checks


- Record any remaining endpoint cases required beyond the matrix above.
- Review the current README and API documentation against the final routes. Confirm that environment files and credentials are excluded from the submission.
- Attach demonstration evidence to PR #37 and record the final repository submission link once submitted.

