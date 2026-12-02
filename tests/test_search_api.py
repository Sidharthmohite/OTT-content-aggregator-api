import unittest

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


class TestSearchAndGenreAPI(unittest.TestCase):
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

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        self.seed()

    def seed(self):
        with self.TestSessionLocal() as db:
            db.add_all([
                Movie(title="Inception", release_year=2010,
                      language="English", duration_minutes=148),
                Movie(title="Interstellar", release_year=2014,
                      language="English", duration_minutes=169),
                Movie(title="The Matrix", release_year=1999,
                      language="English", duration_minutes=136),
                WebSeries(title="Breaking Bad", release_year=2008,
                          language="English", number_of_seasons=5),
                WebSeries(title="Dark", release_year=2017,
                          language="German", number_of_seasons=3),
            ])

            scifi = Genre(name="Sci-Fi", description="Science fiction")
            empty = Genre(name="Western", description="Cowboys")
            db.add_all([scifi, empty])

            inception = Title(title="Inception", content_type="movie",
                              release_year=2010, language="English",
                              duration_minutes=148)
            dark = Title(title="Dark", content_type="web_series",
                         release_year=2017, language="German",
                         number_of_seasons=3)
            inception.genres.append(scifi)
            dark.genres.append(scifi)
            db.add_all([inception, dark])
            db.commit()

            self.scifi_id = scifi.id
            self.empty_id = empty.id

    # ---- Movie search ----
    def test_movie_search_partial_match(self):
        r = self.client.get("/movies/search", params={"title": "inter"})
        self.assertEqual(r.status_code, 200)
        titles = [m["title"] for m in r.json()]
        self.assertEqual(titles, ["Interstellar"])

    def test_movie_search_returns_all_matches(self):
        r = self.client.get("/movies/search", params={"title": "in"})
        self.assertEqual(r.status_code, 200)
        titles = [m["title"] for m in r.json()]
        self.assertIn("Inception", titles)
        self.assertIn("Interstellar", titles)

    def test_movie_search_case_insensitive(self):
        r = self.client.get("/movies/search", params={"title": "MATRIX"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()[0]["title"], "The Matrix")

    def test_movie_search_not_found(self):
        r = self.client.get("/movies/search", params={"title": "zzzzzz"})
        self.assertEqual(r.status_code, 404)

    def test_movie_search_blank_title(self):
        r = self.client.get("/movies/search", params={"title": "   "})
        self.assertEqual(r.status_code, 400)

    def test_movie_search_empty_or_missing_title(self):
        self.assertEqual(
            self.client.get("/movies/search", params={"title": ""}).status_code,
            422,
        )
        self.assertEqual(self.client.get("/movies/search").status_code, 422)

    def test_movie_search_wildcard_is_literal(self):
        r = self.client.get("/movies/search", params={"title": "%"})
        self.assertEqual(r.status_code, 404)

    def test_movie_by_id_route_still_works(self):
        r = self.client.get("/movies/1")
        self.assertEqual(r.status_code, 200)

    # ---- Web series search ----
    def test_series_search_partial_match(self):
        r = self.client.get("/web-series/search", params={"title": "break"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()[0]["title"], "Breaking Bad")

    def test_series_search_case_insensitive(self):
        r = self.client.get("/web-series/search", params={"title": "DARK"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()[0]["title"], "Dark")

    def test_series_search_not_found(self):
        r = self.client.get("/web-series/search", params={"title": "zzzzzz"})
        self.assertEqual(r.status_code, 404)

    def test_series_search_blank_title(self):
        r = self.client.get("/web-series/search", params={"title": "  "})
        self.assertEqual(r.status_code, 400)

    def test_series_search_missing_title(self):
        self.assertEqual(self.client.get("/web-series/search").status_code, 422)

    # ---- Genre filtering ----
    def test_genre_content_by_id(self):
        r = self.client.get(f"/genres/{self.scifi_id}/content")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["genre_name"], "Sci-Fi")
        self.assertEqual([m["title"] for m in body["movies"]], ["Inception"])
        self.assertEqual([s["title"] for s in body["web_series"]], ["Dark"])

    def test_genre_content_by_name_distinguishes_capitalization(self):
        with self.TestSessionLocal() as db:
            upper = Genre(name="Action")
            lower = Genre(name="action")
            db.add_all([upper, lower])
            db.commit()
            expected_ids = {"Action": upper.id, "action": lower.id}

        for name, expected_id in expected_ids.items():
            with self.subTest(name=name):
                response = self.client.get(
                    "/genres/content/by-name", params={"name": name}
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["genre_id"], expected_id)

        response = self.client.get(
            "/genres/content/by-name", params={"name": "ACTION"}
        )
        self.assertEqual(response.status_code, 404)

    def test_genre_without_content_returns_empty_lists(self):
        r = self.client.get(f"/genres/{self.empty_id}/content")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["movies"], [])
        self.assertEqual(r.json()["web_series"], [])

    def test_genre_invalid_id_returns_404(self):
        r = self.client.get("/genres/99999/content")
        self.assertEqual(r.status_code, 404)

    def test_genre_non_numeric_id_returns_422(self):
        r = self.client.get("/genres/abc/content")
        self.assertEqual(r.status_code, 422)

    def test_genre_unknown_name_returns_404(self):
        r = self.client.get("/genres/content/by-name", params={"name": "Nope"})
        self.assertEqual(r.status_code, 404)

    def test_genre_blank_name_returns_400(self):
        r = self.client.get("/genres/content/by-name", params={"name": "  "})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
