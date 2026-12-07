"""Optional Redis cache for the shared title catalog."""

import hashlib
import json
import logging
from collections.abc import Mapping, Sequence

from pydantic import ValidationError
from redis import Redis
from redis.exceptions import RedisError

from src.core.config import settings
from src.schemas.title import TitleResponse


logger = logging.getLogger(__name__)

TITLE_LIST_CACHE_PREFIX = "ott:titles:list:v1"
TITLE_LIST_CACHE_VERSION_KEY = "ott:titles:list:version"
TITLE_LIST_CACHE_TTL_SECONDS = 300

redis_client = Redis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=0.25,
    socket_timeout=0.25,
)


def make_titles_list_cache_key(params: Mapping[str, object]) -> str | None:
    """Create a distinct cache key for a filter and pagination combination.

    Returning ``None`` means Redis could not be reached, so callers should
    bypass the cache and read from the database.
    """
    try:
        version = redis_client.get(TITLE_LIST_CACHE_VERSION_KEY) or "0"
    except RedisError as exc:
        logger.warning("Redis cache unavailable; bypassing title cache: %s", exc)
        return None

    normalized_params = json.dumps(
        params,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    digest = hashlib.sha256(normalized_params.encode("utf-8")).hexdigest()
    return f"{TITLE_LIST_CACHE_PREFIX}:{version}:{digest}"


def get_cached_titles(cache_key: str) -> list[dict] | None:
    """Return a cached JSON title list, or ``None`` on a miss/error."""
    try:
        cached = redis_client.get(cache_key)
    except RedisError as exc:
        logger.warning("Redis cache read failed; using database: %s", exc)
        return None

    if cached is None:
        return None

    try:
        payload = json.loads(cached)
    except (json.JSONDecodeError, TypeError) as exc:
        logger.warning("Invalid Redis title cache entry; using database: %s", exc)
        return None

    if not isinstance(payload, list):
        logger.warning("Unexpected Redis title cache format; using database")
        return None

    try:
        return [
            TitleResponse.model_validate(item).model_dump(mode="json")
            for item in payload
        ]
    except (TypeError, ValueError, ValidationError) as exc:
        logger.warning("Invalid cached title data; using database: %s", exc)
        return None


def cache_titles(cache_key: str, titles: Sequence[object]) -> bool:
    """Store response-ready title data with a short expiration."""
    try:
        payload = [
            TitleResponse.model_validate(title).model_dump(mode="json")
            for title in titles
        ]
        redis_client.setex(
            cache_key,
            TITLE_LIST_CACHE_TTL_SECONDS,
            json.dumps(payload, separators=(",", ":")),
        )
    except (RedisError, TypeError, ValueError, ValidationError) as exc:
        logger.warning("Redis cache write failed; returning database result: %s", exc)
        return False

    return True


def invalidate_titles_list_cache() -> None:
    """Invalidate all title-list variants after a successful catalog change."""
    try:
        redis_client.incr(TITLE_LIST_CACHE_VERSION_KEY)
    except RedisError as exc:
        # Redis is an optimization; an outage must never fail a database write.
        logger.warning("Redis cache invalidation failed: %s", exc)
