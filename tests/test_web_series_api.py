import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.core.database import Base, get_db
from src.core.security import create_access_token
from src.main import app
from src.models.user import User
from tests.auth_test_helpers import authenticated_test_client


class TestWebSeriesAPI(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        Base.metadata.create_all(bind=self.engine)

        self.TestSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
        )

        def override_get_db():
            db = self.TestSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = self.enterContext(
            authenticated_test_client(app, self.TestSessionLocal)
        )

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def create_web_series(
        self,
        title="Dark",
        year=2017,
        language="German",
        seasons=3,
    ):
        return self.client.post(
            "/web-series/",
            json={
                "title": title,
                "release_year": year,
                "language": language,
                "number_of_seasons": seasons,
            },
        )

    def test_create_web_series(self):
        response = self.create_web_series()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["title"], "Dark")

    def test_get_all_web_series(self):
        self.create_web_series()
        response = self.client.get("/web-series/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

    def test_get_web_series_by_id(self):
        created = self.create_web_series()
        series_id = created.json()["id"]

        response = self.client.get(f"/web-series/{series_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], series_id)

    def test_update_web_series(self):
        created = self.create_web_series()
        series_id = created.json()["id"]

        response = self.client.patch(
            f"/web-series/{series_id}",
            json={
                "title": "Dark Updated",
                "number_of_seasons": 4,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Dark Updated")
        self.assertEqual(response.json()["number_of_seasons"], 4)

    def test_delete_web_series(self):
        created = self.create_web_series()
        series_id = created.json()["id"]

        response = self.client.delete(f"/web-series/{series_id}")
        self.assertEqual(response.status_code, 200)

        missing = self.client.get(f"/web-series/{series_id}")
        self.assertEqual(missing.status_code, 404)

    def test_web_series_not_found(self):
        response = self.client.get("/web-series/99999")
        self.assertEqual(response.status_code, 404)

    def test_empty_title_validation(self):
        response = self.client.post(
            "/web-series/",
            json={
                "title": "",
                "release_year": 2017,
                "language": "German",
                "number_of_seasons": 3,
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_missing_required_fields(self):
        response = self.client.post(
            "/web-series/",
            json={"title": "Dark"},
        )
        self.assertEqual(response.status_code, 422)

    def test_invalid_release_year(self):
        response = self.client.post(
            "/web-series/",
            json={
                "title": "Old Series",
                "release_year": 1800,
                "language": "English",
                "number_of_seasons": 2,
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_invalid_number_of_seasons(self):
        response = self.client.post(
            "/web-series/",
            json={
                "title": "Invalid Series",
                "release_year": 2020,
                "language": "English",
                "number_of_seasons": 0,
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_duplicate_web_series_create(self):
        first = self.create_web_series()
        second = self.create_web_series()

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(
            second.json()["detail"],
            "Web Series already exists",
        )

    def test_duplicate_web_series_update(self):
        self.create_web_series("Breaking Bad", 2008)
        second = self.create_web_series("Money Heist", 2017)
        series_id = second.json()["id"]

        response = self.client.patch(
            f"/web-series/{series_id}",
            json={
                "title": "Breaking Bad",
                "release_year": 2008,
                "language": "German",
            },
        )

        self.assertEqual(response.status_code, 409)

    def test_duplicate_web_series_case_insensitive(self):
        self.create_web_series("Dark", 2017, "German")

        response = self.create_web_series("DARK", 2017, "GERMAN")
        self.assertEqual(response.status_code, 409)

    def test_duplicate_check_treats_title_wildcards_as_literal(self):
        original = self.create_web_series("Action", 2026, "English")
        self.assertEqual(original.status_code, 201)

        distinct = self.create_web_series("Act%", 2026, "English")
        self.assertEqual(distinct.status_code, 201)

        item_id = distinct.json()["id"]
        updated = self.client.patch(
            f"/web-series/{item_id}",
            json={"title": "Act_on"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["title"], "Act_on")

        duplicate = self.create_web_series("ACT_ON", 2026, "ENGLISH")
        self.assertEqual(duplicate.status_code, 409)

    def test_anonymous_reads_are_public(self):
        created = self.create_web_series()
        self.assertEqual(created.status_code, 201)
        series_id = created.json()["id"]

        with TestClient(app) as client:
            self.assertEqual(client.get("/web-series/").status_code, 200)
            self.assertEqual(
                client.get(f"/web-series/{series_id}").status_code,
                200,
            )

    def test_anonymous_writes_return_401(self):
        created = self.create_web_series()
        self.assertEqual(created.status_code, 201)
        series_url = f"/web-series/{created.json()['id']}"

        with TestClient(app) as client:
            response = client.post(
                "/web-series/",
                json={
                    "title": "Another Series",
                    "release_year": 2020,
                    "language": "English",
                    "number_of_seasons": 1,
                },
            )
            self.assertEqual(response.status_code, 401)
            self.assertEqual(
                client.patch(
                    series_url,
                    json={"title": "New Title"},
                ).status_code,
                401,
            )
            self.assertEqual(client.delete(series_url).status_code, 401)

        self.assertEqual(self.client.get(series_url).json()["title"], "Dark")

    def test_regular_user_can_write_but_cannot_delete(self):
        with self.TestSessionLocal() as db:
            user = User(
                email="series-regular@example.com",
                username="series_regular",
                hashed_password="unused-in-these-tests",
                is_active=True,
                is_superuser=False,
            )
            db.add(user)
            db.commit()
            token = create_access_token({"sub": str(user.id)})

        with TestClient(
            app,
            headers={"Authorization": f"Bearer {token}"},
        ) as client:
            created = client.post(
                "/web-series/",
                json={
                    "title": "Regular User Series",
                    "release_year": 2020,
                    "language": "English",
                    "number_of_seasons": 1,
                },
            )
            self.assertEqual(created.status_code, 201)
            series_url = f"/web-series/{created.json()['id']}"

            updated = client.patch(
                series_url,
                json={"number_of_seasons": 2},
            )
            self.assertEqual(updated.status_code, 200)
            self.assertEqual(updated.json()["number_of_seasons"], 2)
            self.assertEqual(client.delete(series_url).status_code, 403)
            self.assertEqual(client.get(series_url).status_code, 200)

    def test_list_series_with_unknown_season_count(self):
        created = self.client.post(
            "/titles/",
            json={
                "title": "Unknown Season Count",
                "content_type": "web_series",
                "release_year": 2024,
                "language": "English",
            },
        )
        self.assertEqual(created.status_code, 201)

        response = self.client.get("/web-series/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertIsNone(response.json()[0]["number_of_seasons"])


if __name__ == "__main__":
    unittest.main()