import json
import logging
import os
import time
from typing import Any

try:
    import redis
except ImportError:  # redis package not installed
    redis = None

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() == "true"
DEFAULT_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))
RETRY_AFTER_SECONDS = 30

_client = None
_down_until = 0.0


def _get_client():
    """Return a Redis client, or None if Redis is unavailable."""
    global _client, _down_until

    if not CACHE_ENABLED or redis is None:
        return None
    if time.monotonic() < _down_until:
        return None

    if _client is None:
        try:
            client = redis.Redis.from_url(
                REDIS_URL,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
                decode_responses=True,
            )
            client.ping()
            _client = client
        except Exception as exc:
            logger.warning("Redis unavailable, cache disabled: %s", exc)
            _down_until = time.monotonic() + RETRY_AFTER_SECONDS
            return None
    return _client


def _mark_down(exc: Exception) -> None:
    global _client, _down_until
    logger.warning("Redis error, cache bypassed: %s", exc)
    _client = None
    _down_until = time.monotonic() + RETRY_AFTER_SECONDS


def get_cached(key: str) -> Any | None:
    """Cache hit -> decoded JSON value. Cache miss or Redis down -> None."""
    client = _get_client()
    if client is None:
        return None
    try:
        raw = client.get(key)
    except Exception as exc:
        _mark_down(exc)
        return None
    if raw is None:
        logger.debug("cache MISS %s", key)
        return None
    logger.debug("cache HIT %s", key)
    return json.loads(raw)


def set_cached(key: str, value: Any, ttl: int = DEFAULT_TTL_SECONDS) -> None:
    client = _get_client()
    if client is None:
        return
    try:
        client.setex(key, ttl, json.dumps(value, default=str))
    except Exception as exc:
        _mark_down(exc)


def invalidate_prefix(*prefixes: str) -> None:
    """Delete every cached key that starts with one of the prefixes."""
    client = _get_client()
    if client is None:
        return
    try:
        for prefix in prefixes:
            keys = list(client.scan_iter(match=f"{prefix}*"))
            if keys:
                client.delete(*keys)
    except Exception as exc:
        _mark_down(exc)
