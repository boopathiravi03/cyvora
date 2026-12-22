"""Isolated PostgreSQL backup & disaster recovery integration tests (Sprint 4, Task 4).

Strictly uses TEST_DATABASE_URL (`cyvora_test`) as the backup source and creates/drops
a temporary scratch database (`cyvora_restore_tmp_test`) for actual restore verification.
NEVER accesses, modifies, backs up, or deletes the development `cyvora` database.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import Base, RevokedToken, ScanHistory, User, UserPreferences
from app.db.session import configure_engine, get_session_factory
from scripts.backup.backup_db import cleanup_expired_backups, run_backup
from scripts.backup.common import (
    ToolNotFoundError,
    extract_db_name,
    resolve_pg_tool,
    sha256_file,
    verify_dump_file,
)
from scripts.backup.restore_db import run_restore

RESTORE_TEMP_DB = "cyvora_restore_tmp_test"


def _get_test_db_url() -> str:
    settings = get_settings()
    raw = os.environ.get("TEST_DATABASE_URL") or settings.test_database_url
    if not raw or "YOUR_PASSWORD" in raw:
        return ""
    if settings.database_url and raw.strip() == settings.database_url.strip():
        pytest.fail("TEST_DATABASE_URL must be separate from DATABASE_URL.")
    return raw


TEST_DB_URL = _get_test_db_url()
requires_postgres = pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL PostgreSQL database is not configured in backend/.env.",
)


def _replace_db_name(raw_url: str, new_db: str) -> str:
    base = raw_url.replace("postgresql+psycopg://", "postgresql://")
    head, _sep, query = base.partition("?")
    prefix = head.rsplit("/", 1)[0]
    suffix = f"?{query}" if query else ""
    return f"{prefix}/{new_db}{suffix}"


def test_empty_and_invalid_backup_rejected(tmp_path: Path):
    empty_dump = tmp_path / "cyvora_empty.dump"
    empty_dump.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        verify_dump_file(empty_dump)

    bad_dump = tmp_path / "cyvora_corrupt.dump"
    bad_dump.write_bytes(b"not a valid postgresql custom dump archive")
    with pytest.raises(ValueError, match="invalid"):
        verify_dump_file(bad_dump)


def test_missing_pg_tools_fails_cleanly():
    with patch("scripts.backup.common.shutil.which", return_value=None):
        with pytest.raises(ToolNotFoundError, match="pg_dump"):
            resolve_pg_tool("pg_dump", allow_fallback_dirs=False)


def test_retention_cleanup_only_removes_expired_backups(tmp_path: Path):
    now = datetime.now(timezone.utc)
    old_dump = tmp_path / "cyvora_test_20250101T000000Z.dump"
    old_manifest = tmp_path / "cyvora_test_20250101T000000Z.manifest.json"
    fresh_dump = tmp_path / "cyvora_test_20261222T000000Z.dump"
    fresh_manifest = tmp_path / "cyvora_test_20261222T000000Z.manifest.json"
    unrelated = tmp_path / "keep_me.txt"

    for f in (old_dump, old_manifest, fresh_dump, fresh_manifest, unrelated):
        f.write_text("sample", encoding="utf-8")

    old_ts = (now - timedelta(days=30)).timestamp()
    fresh_ts = (now - timedelta(days=2)).timestamp()
    os.utime(old_dump, (old_ts, old_ts))
    os.utime(old_manifest, (old_ts, old_ts))
    os.utime(fresh_dump, (fresh_ts, fresh_ts))
    os.utime(fresh_manifest, (fresh_ts, fresh_ts))
    os.utime(unrelated, (old_ts, old_ts))

    removed = cleanup_expired_backups(tmp_path, retention_days=14, now=now)
    assert set(removed) == {old_dump.name, old_manifest.name}
    assert not old_dump.exists() and not old_manifest.exists()
    assert fresh_dump.exists() and fresh_manifest.exists()
    assert unrelated.exists()


@requires_postgres
def test_real_backup_manifest_checksum_and_restore_to_isolated_db(tmp_path: Path):
    assert extract_db_name(TEST_DB_URL) != "cyvora", "Safety guard: never test against primary `cyvora` DB."

    # 1. Prepare schema & seed representative test data in `cyvora_test`
    os.environ["DATABASE_URL"] = TEST_DB_URL
    get_settings.cache_clear()
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")

    engine = configure_engine(TEST_DB_URL)
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))

    factory = get_session_factory()
    assert factory is not None
    with factory() as db:
        u = User(
            full_name="Backup Verify User",
            email="backup-verify@example.com",
            password_hash=hash_password("VerifyPass123!"),
            role="user",
            is_active=True,
        )
        u.preferences = UserPreferences(theme="obsidian", highlight_enabled=True, show_explanations=True)
        db.add(u)
        db.flush()
        db.add(
            ScanHistory(
                user_id=u.id,
                original_message="Congrats you won a test prize!",
                channel="SMS",
                category="Prize & Lottery",
                risk_score=95,
                verdict="high_risk",
                classification="fraudulent",
                fraud_probability=0.95,
                model_version="cyvora-logreg-v1.0.0",
                explanation="Backup integration test scan.",
                highlights=[],
                rule_indicators=[],
                model_evidence=[],
            )
        )
        db.add(RevokedToken(jti="backup-test-jti", expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        db.commit()

    # 2. Run backup against `cyvora_test`
    backup_report = run_backup(TEST_DB_URL, backup_dir=tmp_path, retention_days=14)
    dump_path = tmp_path / backup_report["filename"]
    manifest_path = tmp_path / backup_report["manifest_file"]

    assert backup_report["status"] == "verified"
    assert dump_path.exists() and dump_path.stat().st_size > 0
    assert backup_report["toc_entry_count"] > 0
    assert backup_report["sha256"] == sha256_file(dump_path)

    # Manifest must contain ZERO credentials or personal data
    manifest_text = manifest_path.read_text(encoding="utf-8")
    manifest_data = json.loads(manifest_text)
    assert manifest_data["status"] == "verified"
    assert "backup-verify@example.com" not in manifest_text
    assert "VerifyPass123!" not in manifest_text
    assert "PGPASSWORD" not in manifest_text

    # 3. Verify primary/production restore guards reject accidental overwrites
    with pytest.raises(PermissionError, match="Confirmation failed"):
        run_restore(
            backup_file=dump_path,
            target_url=_replace_db_name(TEST_DB_URL, RESTORE_TEMP_DB),
            target_db=RESTORE_TEMP_DB,
            confirm_restore="wrong_db_name",
        )

    with pytest.raises(PermissionError, match="protected primary/production database"):
        run_restore(
            backup_file=dump_path,
            target_url=TEST_DB_URL,
            target_db=extract_db_name(TEST_DB_URL),
            confirm_restore=extract_db_name(TEST_DB_URL),
            primary_db_url=TEST_DB_URL,
            allow_primary=False,
        )

    # 4. Create temporary empty database, restore into it, verify tables/Alembic/counts, then drop temp DB
    admin_url = _replace_db_name(TEST_DB_URL, "postgres")
    restore_url = _replace_db_name(TEST_DB_URL, RESTORE_TEMP_DB)

    with psycopg.connect(admin_url, autocommit=True) as admin_conn:
        admin_conn.execute(f'DROP DATABASE IF EXISTS "{RESTORE_TEMP_DB}"')
        admin_conn.execute(f'CREATE DATABASE "{RESTORE_TEMP_DB}"')

    try:
        restore_report = run_restore(
            backup_file=dump_path,
            target_url=restore_url,
            target_db=RESTORE_TEMP_DB,
            confirm_restore=RESTORE_TEMP_DB,
            primary_db_url=TEST_DB_URL,
        )
        assert restore_report["status"] == "restored_and_verified"
        assert restore_report["manifest_verified"] is True
        assert restore_report["missing_tables"] == []
        assert "0001_initial_schema" in restore_report["alembic_revisions"]
        assert restore_report["row_counts"]["users"] == 1
        assert restore_report["row_counts"]["scan_history"] == 1
        assert restore_report["row_counts"]["user_preferences"] == 1
        assert restore_report["row_counts"]["revoked_tokens"] == 1

        # Tampered manifest SHA-256 MUST fail verification before restore
        tampered = json.loads(manifest_text)
        tampered["sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(tampered), encoding="utf-8")
        with pytest.raises(ValueError, match="SHA-256 does not match"):
            run_restore(
                backup_file=dump_path,
                target_url=restore_url,
                target_db=RESTORE_TEMP_DB,
                confirm_restore=RESTORE_TEMP_DB,
                primary_db_url=TEST_DB_URL,
            )
    finally:
        with psycopg.connect(admin_url, autocommit=True) as admin_conn:
            admin_conn.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (RESTORE_TEMP_DB,),
            )
            admin_conn.execute(f'DROP DATABASE IF EXISTS "{RESTORE_TEMP_DB}"')
        with engine.begin() as conn:
            for table in reversed(Base.metadata.sorted_tables):
                conn.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))
