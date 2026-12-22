"""Safe, idempotent cleanup for expired JWT revocation records.

Uses a PostgreSQL advisory lock (`pg_try_advisory_lock`) so concurrent backend
workers/instances never execute duplicate cleanup runs simultaneously.
Never logs token identifiers (`jti`) or secret values.

CLI usage (for external cron jobs such as Render Cron Jobs):
    cd backend && python -m app.services.token_cleanup
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import RevokedToken
from app.db.session import get_session_factory

logger = logging.getLogger(__name__)

# Fixed 64-bit PostgreSQL advisory lock key unique to CYVORA token cleanup.
CLEANUP_ADVISORY_LOCK_ID = 7419283650112


def cleanup_expired_revoked_tokens(db: Session, *, now: datetime | None = None) -> dict[str, Any]:
    """Delete only expired rows from `revoked_tokens` (`expires_at < now_utc`).

    Idempotent, transaction-safe, and guarded by a PostgreSQL advisory lock so
    only one worker performs cleanup at a time across multiple instances.
    """
    cutoff = now or datetime.now(timezone.utc)
    if cutoff.tzinfo is None:
        cutoff = cutoff.replace(tzinfo=timezone.utc)

    dialect_name = db.bind.dialect.name if db.bind is not None else ""
    is_pg = dialect_name == "postgresql"
    lock_acquired = False

    try:
        if is_pg:
            lock_acquired = bool(
                db.execute(
                    text("SELECT pg_try_advisory_lock(:lock_id)"),
                    {"lock_id": CLEANUP_ADVISORY_LOCK_ID},
                ).scalar()
            )
            if not lock_acquired:
                logger.info("Revoked-token cleanup skipped (another worker holds advisory lock).")
                return {
                    "ran": False,
                    "skipped_locked": True,
                    "deleted_count": 0,
                }

        result = db.execute(
            delete(RevokedToken).where(RevokedToken.expires_at < cutoff)
        )
        deleted_count = int(result.rowcount or 0)
        db.commit()
        logger.info("Revoked-token cleanup completed: deleted_count=%d", deleted_count)
        return {
            "ran": True,
            "skipped_locked": False,
            "deleted_count": deleted_count,
        }
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Revoked-token cleanup failed due to database error.")
        raise
    finally:
        if is_pg and lock_acquired:
            try:
                db.execute(
                    text("SELECT pg_advisory_unlock(:lock_id)"),
                    {"lock_id": CLEANUP_ADVISORY_LOCK_ID},
                )
                db.commit()
            except Exception:
                db.rollback()
                logger.warning("Failed to release PostgreSQL advisory lock cleanly.")


def run_cleanup_once() -> dict[str, Any]:
    factory = get_session_factory()
    if factory is None:
        logger.info("Revoked-token cleanup skipped (database not configured).")
        return {"ran": False, "skipped_no_db": True, "deleted_count": 0}
    db = factory()
    try:
        return cleanup_expired_revoked_tokens(db)
    finally:
        db.close()


async def periodic_token_cleanup_loop(interval_minutes: int) -> None:
    """Async background loop running inside FastAPI lifespan."""
    interval_seconds = max(60, int(interval_minutes) * 60)
    while True:
        try:
            await asyncio.to_thread(run_cleanup_once)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Scheduled revoked-token cleanup run failed.")
        await asyncio.sleep(interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(run_cleanup_once()))
