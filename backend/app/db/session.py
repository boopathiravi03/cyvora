"""SQLAlchemy engine and session management for PostgreSQL."""

from __future__ import annotations

import logging
from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def _normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def get_engine() -> Engine | None:
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine
    settings = get_settings()
    if not settings.database_url or "YOUR_PASSWORD" in settings.database_url:
        return None
    db_url = _normalize_database_url(settings.database_url)
    _engine = create_engine(db_url, pool_pre_ping=True, future=True)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return _engine


def configure_engine(db_url: str) -> Engine:
    """Explicitly configure engine (used by tests with isolated TEST_DATABASE_URL)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    normalized = _normalize_database_url(db_url)
    _engine = create_engine(normalized, pool_pre_ping=True, future=True)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return _engine


def get_session_factory() -> sessionmaker[Session] | None:
    if _SessionLocal is None:
        get_engine()
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    factory = get_session_factory()
    if factory is None:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=503,
            detail="PostgreSQL database is not configured. Set DATABASE_URL in backend/.env.",
        )
    db = factory()
    try:
        yield db
    finally:
        db.close()


def check_database_health() -> tuple[bool, str | None]:
    try:
        engine = get_engine()
        if engine is None:
            return False, "DATABASE_URL is not configured in backend/.env."
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:
        logger.warning("Database health check failed: %s", exc)
        return False, "Database connection failed. Check PostgreSQL status and DATABASE_URL."
