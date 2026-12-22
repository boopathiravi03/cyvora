"""Rate limiter configuration for authentication endpoints.

Uses Redis storage when REDIS_URL is configured (required in production unless
explicitly disabled), and preserves in-memory storage for local development.
Never logs or exposes Redis credentials or connection URLs.
"""

from __future__ import annotations

import logging

import redis
from limits.storage import storage_from_string
from limits.strategies import MovingWindowRateLimiter
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

_STORAGE_OPTIONS = {
    "socket_connect_timeout": 3,
    "socket_timeout": 3,
}


def verify_redis_connection(redis_url: str) -> None:
    """Ping Redis without printing or exposing the connection URL or credentials."""
    client = None
    try:
        client = redis.Redis.from_url(
            redis_url,
            socket_connect_timeout=3,
            socket_timeout=3,
        )
        client.ping()
    except Exception as exc:
        logger.error("Redis connectivity check failed (%s).", type(exc).__name__)
        raise RuntimeError(
            "Unable to connect to Redis rate-limit store. Verify REDIS_URL and server availability."
        ) from exc
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def create_limiter(settings: Settings | None = None) -> Limiter:
    cfg = settings or get_settings()
    backend = cfg.validate_rate_limit_config()
    if backend == "redis":
        return Limiter(
            key_func=get_remote_address,
            storage_uri=cfg.effective_redis_url,
            storage_options=_STORAGE_OPTIONS,
        )
    return Limiter(key_func=get_remote_address, storage_uri="memory://")


def configure_limiter(target: Limiter, settings: Settings | None = None, *, verify_connection: bool = True) -> str:
    """Reconfigure the shared SlowAPI Limiter storage according to settings.

    Raises RuntimeError if production lacks REDIS_URL or Redis connectivity fails.
    """
    cfg = settings or get_settings()
    backend = cfg.validate_rate_limit_config()

    if backend == "redis":
        redis_url = cfg.effective_redis_url
        if verify_connection:
            verify_redis_connection(redis_url)
        storage = storage_from_string(redis_url, **_STORAGE_OPTIONS)
        target._storage_uri = redis_url  # type: ignore[attr-defined]
        target._storage = storage  # type: ignore[attr-defined]
        target._limiter = MovingWindowRateLimiter(storage)  # type: ignore[attr-defined]
        logger.info("Rate limiter configured with Redis storage.")
        return "redis"

    storage = storage_from_string("memory://")
    target._storage_uri = "memory://"  # type: ignore[attr-defined]
    target._storage = storage  # type: ignore[attr-defined]
    target._limiter = MovingWindowRateLimiter(storage)  # type: ignore[attr-defined]
    logger.warning("Rate limiter using in-memory storage (development mode only).")
    return "memory"


def get_rate_limit_backend(target: Limiter | None = None) -> str:
    lim = target or limiter
    uri = str(getattr(lim, "_storage_uri", "memory://"))
    return "redis" if uri.startswith(("redis://", "rediss://")) else "memory"


# Import-time default instance bound by @limiter.limit decorators.
# Uses safe in-memory default if REDIS_URL is absent; production startup in main.py
# strictly calls configure_limiter() and fails fast if REDIS_URL is missing or unreachable.
try:
    _init_settings = get_settings()
    limiter = Limiter(
        key_func=get_remote_address,
        storage_uri=_init_settings.effective_redis_url if _init_settings.effective_redis_url else "memory://",
        storage_options=_STORAGE_OPTIONS if _init_settings.effective_redis_url else {},
    )
except RuntimeError:
    limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")
