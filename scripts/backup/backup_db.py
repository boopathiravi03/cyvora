"""Automated PostgreSQL custom-format backup & verification script for CYVORA.

Creates a timestamped `.dump` archive via `pg_dump`, verifies non-zero size and
structure via `pg_restore --list`, records a credential-free SHA-256 manifest,
and safely removes expired backups ONLY within the designated backup directory.

Never prints database passwords, connection strings, or personal data.

Usage:
    python -m scripts.backup.backup_db
    python -m scripts.backup.backup_db --db-url-env DATABASE_URL --backup-dir backups --retention-days 14
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.backup.common import (
    ToolNotFoundError,
    load_env_value,
    parse_db_connection,
    resolve_pg_tool,
    verify_dump_file,
)

DEFAULT_BACKUP_DIR = Path(__file__).resolve().parents[2] / "backups"


def cleanup_expired_backups(backup_dir: Path, retention_days: int, *, now: datetime | None = None) -> list[str]:
    """Delete only expired `cyvora_*.dump` and companion manifests inside `backup_dir`."""
    if retention_days < 0:
        raise ValueError("retention_days must be >= 0.")

    resolved_dir = backup_dir.resolve()
    if not resolved_dir.exists():
        return []

    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=retention_days)
    removed: list[str] = []

    for candidate in sorted(resolved_dir.glob("cyvora_*.dump")):
        resolved_file = candidate.resolve()
        try:
            resolved_file.relative_to(resolved_dir)
        except ValueError:
            continue
        if not resolved_file.is_file():
            continue

        mtime = datetime.fromtimestamp(resolved_file.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff:
            manifest = resolved_dir / (resolved_file.stem + ".manifest.json")
            resolved_file.unlink(missing_ok=True)
            removed.append(resolved_file.name)
            if manifest.exists() and manifest.resolve().parent == resolved_dir:
                manifest.unlink(missing_ok=True)
                removed.append(manifest.name)

    return removed


def run_backup(
    db_url: str,
    backup_dir: Path = DEFAULT_BACKUP_DIR,
    retention_days: int = 14,
    *,
    pg_dump_bin: str | None = None,
    pg_restore_bin: str | None = None,
) -> dict:
    if not db_url or "YOUR_PASSWORD" in db_url:
        raise ValueError("Database URL is missing or still contains placeholder credentials.")

    db_name, pg_env = parse_db_connection(db_url)
    dump_tool = pg_dump_bin or resolve_pg_tool("pg_dump")
    restore_tool = pg_restore_bin or resolve_pg_tool("pg_restore")

    resolved_dir = backup_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    safe_db = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in db_name)
    dump_path = resolved_dir / f"cyvora_{safe_db}_{stamp}.dump"
    manifest_path = resolved_dir / f"cyvora_{safe_db}_{stamp}.manifest.json"

    try:
        proc = subprocess.run(
            [
                dump_tool,
                "--format=custom",
                "--no-owner",
                "--no-acl",
                "--file",
                str(dump_path),
                db_name,
            ],
            env=pg_env,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if proc.returncode != 0:
            dump_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"pg_dump failed with exit code {proc.returncode} for database '{db_name}'."
            )

        integrity = verify_dump_file(dump_path, pg_restore_bin=restore_tool)
    except Exception:
        # Remove partial/corrupt dump file if backup or verification failed
        dump_path.unlink(missing_ok=True)
        raise

    manifest = {
        "status": "verified",
        "format": "postgresql-custom",
        "database_name": db_name,
        "filename": integrity["filename"],
        "created_at_utc": now.isoformat(),
        "size_bytes": integrity["size_bytes"],
        "sha256": integrity["sha256"],
        "toc_entry_count": integrity["toc_entry_count"],
        "retention_days": retention_days,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    removed = cleanup_expired_backups(resolved_dir, retention_days, now=now)
    manifest["manifest_file"] = manifest_path.name
    manifest["expired_files_removed"] = removed
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create and verify a CYVORA PostgreSQL backup.")
    parser.add_argument(
        "--db-url-env",
        default="DATABASE_URL",
        help="Environment variable name containing the PostgreSQL DSN (default: DATABASE_URL).",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=DEFAULT_BACKUP_DIR,
        help="Destination directory for `.dump` archives and manifests.",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=14,
        help="Delete expired `cyvora_*.dump` files older than this many days (default: 14).",
    )
    args = parser.parse_args(argv)

    db_url = load_env_value(args.db_url_env)
    if not db_url:
        print(f"ERROR: Environment variable '{args.db_url_env}' is not set.", file=sys.stderr)
        return 1

    try:
        report = run_backup(db_url, backup_dir=args.backup_dir, retention_days=args.retention_days)
        print(json.dumps(report, indent=2))
        return 0
    except ToolNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR: Backup failed ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
