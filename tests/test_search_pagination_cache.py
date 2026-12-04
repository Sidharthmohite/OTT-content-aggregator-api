import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.core.database import Base, get_db
from src.main import app
from src.models.genre import Genre
from src.models.movie import Movie
from src.models.title import Title
from src.models.web_series import WebSeries


class TestPaginationAndCache(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(bind=self.engine)
        self.TestSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )

        def override_get_db():
            with self.TestSessionLocal() as db:
                yield db

        previous = app.dependency_overrides.copy()

        def restore():
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous)

        self.addCleanup(restore)
        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.seed()

    def seed(self):
        with self.TestSessionLocal() as db:
            db.add_all([
                Movie(title="Inception", release_year=2010, language="English", duration_minutes=148),
                Movie(title="Interstellar", release_year=2014, language="English", duration_minutes=169),
                Movie(title="Insomnia", release_year=2002, language="English", duration_minutes=118),
                WebSeries(title="Dark", release_year=2017, language="German", number_of_seasons=3),
            ])
            scifi = Genre(name="Sci-Fi", description="Science fiction")
            db.add(scifi)
            for i in range(3):
                t = Title(title=f"Movie {i}", content_type="movie",
                          release_year=2000 + i, language="English",
                          duration_minutes=100)
                t.genres.append(scifi)
                db.add(t)
            db.commit()
            self.scifi_id = scifi.id

    # ---- pagination ----
    def test_limit_restricts_results_and_reports_total(self):
        r = self.client.get("/movies/search", params={"title": "in", "limit": 2})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 2)
        self.assertEqual(r.headers["X-Total-Count"], "3")

    def test_offset_returns_next_page(self):
        first = self.client.get("/movies/search", params={"title": "in", "limit": 2}).json()
        second = self.client.get("/movies/search", params={"title": "in", "limit": 2, "offset": 2}).json()
        self.assertEqual(len(second), 1)
        self.assertNotIn(second[0]["id"], [m["id"] for m in first])

    def test_offset_past_end_returns_empty_list_not_404(self):
        r = self.client.get("/movies/search", params={"title": "in", "offset": 50})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_invalid_limit_and_offset_rejected(self):
        for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
            r = self.client.get("/movies/search", params={"title": "in", **params})
            self.assertEqual(r.status_code, 422, params)

    def test_genre_content_pagination(self):
        r = self.client.get(f"/genres/{self.scifi_id}/content", params={"limit": 2})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["movies"]), 2)

    # ---- cache (fake in-memory store, no Redis needed) ----
    def _fake_cache(self):
        store = {}

        def fake_get(key):
            return store.get(key)

        def fake_set(key, value, ttl=300):
            store[key] = json.loads(json.dumps(value, default=str))

        return store, fake_get, fake_set

    def test_movie_search_miss_then_hit(self):
        store, fake_get, fake_set = self._fake_cache()
        with patch("src.core.cache.get_cached", side_effect=fake_get), \
             patch("src.core.cache.set_cached", side_effect=fake_set):
            first = self.client.get("/movies/search", params={"title": "Inception"})
            second = self.client.get("/movies/search", params={"title": "inception"})
        self.assertEqual(first.headers["X-Cache"], "MISS")
        self.assertEqual(second.headers["X-Cache"], "HIT")
        self.assertEqual(first.json(), second.json())
        self.assertEqual(second.headers["X-Total-Count"], "1")

    def test_genre_miss_then_hit(self):
        store, fake_get, fake_set = self._fake_cache()
        with patch("src.core.cache.get_cached", side_effect=fake_get), \
             patch("src.core.cache.set_cached", side_effect=fake_set):
            first = self.client.get(f"/genres/{self.scifi_id}/content")
            second = self.client.get(f"/genres/{self.scifi_id}/content")
        self.assertEqual(first.headers["X-Cache"], "MISS")
        self.assertEqual(second.headers["X-Cache"], "HIT")
        self.assertEqual(first.json(), second.json())

    def test_not_found_is_not_cached(self):
        store, fake_get, fake_set = self._fake_cache()
        with patch("src.core.cache.get_cached", side_effect=fake_get), \
             patch("src.core.cache.set_cached", side_effect=fake_set):
            r = self.client.get("/movies/search", params={"title": "zzzzzz"})
        self.assertEqual(r.status_code, 404)
        self.assertEqual(store, {})

    def test_api_works_when_redis_unavailable(self):
        # CACHE_ENABLED=false (tests/conftest.py) behaves like Redis being down
        r = self.client.get("/movies/search", params={"title": "Inception"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["X-Cache"], "MISS")


if __name__ == "__main__":
    unittest.main()
