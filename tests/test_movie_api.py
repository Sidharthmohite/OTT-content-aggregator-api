import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.core.database import Base, get_db
from src.core.security import create_access_token
from src.main import app
from src.models.user import User


class TestMovieAPI(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(bind=self.engine)

        self.TestSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
        )

        def override_get_db():
            with self.TestSessionLocal() as db:
                yield db

        previous_overrides = app.dependency_overrides.copy()

        def restore_overrides():
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)

        self.addCleanup(restore_overrides)
        app.dependency_overrides[get_db] = override_get_db

        # Use the temporary database for authentication lookups too.
        session_patch = patch(
            "src.core.database.SessionLocal",
            self.TestSessionLocal,
        )
        session_patch.start()
        self.addCleanup(session_patch.stop)

        # The existing CRUD tests include DELETE, which requires a superuser.
        token = self.create_user_token("movie_test", is_superuser=True)
        self.client = TestClient(
            app,
            headers={"Authorization": f"Bearer {token}"},
        )
        self.addCleanup(self.client.close)

    def create_user_token(self, username, *, is_superuser):
        with self.TestSessionLocal() as db:
            user = User(
                email=f"{username}@example.com",
                username=username,
                hashed_password="unused-in-these-tests",
                is_active=True,
                is_superuser=is_superuser,
            )
            db.add(user)
            db.commit()
            return create_access_token({"sub": str(user.id)})

    def create_movie(self, title="Inception", year=2010, language="English"):
        return self.client.post(
            "/movies/",
            json={
                "title": title,
                "release_year": year,
                "language": language,
                "duration_minutes": 148,
            },
        )

    def test_create_movie(self):
        response = self.create_movie()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["title"], "Inception")

    def test_get_all_movies(self):
        self.create_movie()
        response = self.client.get("/movies/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

    def test_get_movie_by_id(self):
        created = self.create_movie()
        movie_id = created.json()["id"]

        response = self.client.get(f"/movies/{movie_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], movie_id)

    def test_update_movie(self):
        created = self.create_movie()
        movie_id = created.json()["id"]

        response = self.client.patch(
            f"/movies/{movie_id}",
            json={"title": "Inception Updated"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Inception Updated")

    def test_delete_movie(self):
        created = self.create_movie()
        movie_id = created.json()["id"]

        response = self.client.delete(f"/movies/{movie_id}")
        self.assertEqual(response.status_code, 200)

        missing = self.client.get(f"/movies/{movie_id}")
        self.assertEqual(missing.status_code, 404)

    def test_movie_not_found(self):
        response = self.client.get("/movies/99999")
        self.assertEqual(response.status_code, 404)

    def test_empty_title_validation(self):
        response = self.client.post(
            "/movies/",
            json={
                "title": "",
                "release_year": 2010,
                "language": "English",
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_missing_required_fields(self):
        response = self.client.post("/movies/", json={"title": "Inception"})
        self.assertEqual(response.status_code, 422)

    def test_invalid_release_year(self):
        response = self.client.post(
            "/movies/",
            json={
                "title": "Old Movie",
                "release_year": 1800,
                "language": "English",
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_invalid_duration(self):
        response = self.client.post(
            "/movies/",
            json={
                "title": "Invalid Movie",
                "release_year": 2020,
                "language": "English",
                "duration_minutes": 0,
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_duplicate_movie_create(self):
        first = self.create_movie()
        second = self.create_movie()

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json()["detail"], "Movie already exists")

    def test_duplicate_movie_update(self):
        first = self.create_movie("Interstellar", 2014)
        self.assertEqual(first.status_code, 201)
        second = self.create_movie("The Matrix", 1999)
        self.assertEqual(second.status_code, 201)
        movie_id = second.json()["id"]

        response = self.client.patch(
            f"/movies/{movie_id}",
            json={
                "title": "Interstellar",
                "release_year": 2014,
                "language": "English",
            },
        )
        self.assertEqual(response.status_code, 409)

    def test_duplicate_movie_case_insensitive(self):
        self.create_movie("Inception", 2010, "English")

        response = self.create_movie("INCEPTION", 2010, "ENGLISH")
        self.assertEqual(response.status_code, 409)

    def test_duplicate_check_treats_title_wildcards_as_literal(self):
        original = self.create_movie("Action", 2026, "English")
        self.assertEqual(original.status_code, 201)

        distinct = self.create_movie("Act%", 2026, "English")
        self.assertEqual(distinct.status_code, 201)

        item_id = distinct.json()["id"]
        updated = self.client.patch(
            f"/movies/{item_id}",
            json={"title": "Act_on"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["title"], "Act_on")

        duplicate = self.create_movie("ACT_ON", 2026, "ENGLISH")
        self.assertEqual(duplicate.status_code, 409)

    def test_create_movie_without_token_returns_401(self):
        with TestClient(app) as anonymous_client:
            response = anonymous_client.post(
                "/movies/",
                json={
                    "title": "Inception",
                    "release_year": 2010,
                    "language": "English",
                },
            )

        self.assertEqual(response.status_code, 401)

    def test_delete_movie_as_regular_user_returns_403(self):
        created = self.create_movie()
        self.assertEqual(created.status_code, 201)
        movie_id = created.json()["id"]
        token = self.create_user_token("movie_regular", is_superuser=False)

        response = self.client.delete(
            f"/movies/{movie_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.get(f"/movies/{movie_id}").status_code, 200)


if __name__ == "__main__":
    unittest.main()