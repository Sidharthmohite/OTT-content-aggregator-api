"""Unit tests for the optional Redis title-list cache."""

from redis.exceptions import RedisError

from src.core import cache


class MemoryRedis:
    def __init__(self):
        self.values = {}
        self.version = 0

    def get(self, key):
        if key == cache.TITLE_LIST_CACHE_VERSION_KEY:
            return str(self.version) if self.version else None
        return self.values.get(key)

    def setex(self, key, ttl, value):
        assert ttl == cache.TITLE_LIST_CACHE_TTL_SECONDS
        self.values[key] = value

    def incr(self, key):
        assert key == cache.TITLE_LIST_CACHE_VERSION_KEY
        self.version += 1
        return self.version


def test_cache_key_changes_for_filters_and_invalidation(monkeypatch):
    redis = MemoryRedis()
    monkeypatch.setattr(cache, "redis_client", redis)

    all_titles_key = cache.make_titles_list_cache_key({"q": None, "skip": 0})
    filtered_key = cache.make_titles_list_cache_key({"q": "Dune", "skip": 0})
    assert all_titles_key != filtered_key

    cache.invalidate_titles_list_cache()
    assert cache.make_titles_list_cache_key({"q": None, "skip": 0}) != all_titles_key


def test_cache_round_trip_and_bad_payload(monkeypatch):
    redis = MemoryRedis()
    monkeypatch.setattr(cache, "redis_client", redis)
    title_data = {
        "id": 1,
        "title": "Dune",
        "description": None,
        "content_type": "movie",
        "release_year": 2021,
        "language": "English",
        "duration_minutes": 155,
        "number_of_seasons": None,
        "minimum_age": 0,
        "created_at": "2026-01-01T00:00:00",
        "genres": [],
        "platforms": [],
    }

    assert cache.cache_titles("key", [title_data])
    assert cache.get_cached_titles("key") == [title_data]
    redis.values["broken"] = "{}"
    assert cache.get_cached_titles("broken") is None


def test_redis_outage_bypasses_cache(monkeypatch):
    class OfflineRedis:
        def get(self, _key):
            raise RedisError("offline")

    monkeypatch.setattr(cache, "redis_client", OfflineRedis())
    assert cache.make_titles_list_cache_key({"skip": 0}) is None
    assert cache.get_cached_titles("key") is None
