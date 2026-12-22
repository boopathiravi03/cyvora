"""Safe, explicitly-confirmed PostgreSQL restore & verification script for CYVORA.

Safety controls:
- Never runs automatically at application startup.
- Requires explicit `--target-db` AND matching `--confirm-restore`.
- Refuses to restore into the primary/configured `DATABASE_URL` database unless
  BOTH `--allow-primary-db-restore` AND a matching `CYVORA_RESTORE_APPROVAL_TOKEN`
  environment variable / `--primary-db-approval-token` flag are supplied.
- Never drops/overwrites existing objects unless `--drop-existing` is explicitly passed.
- Verifies archive integrity (size > 0, `pg_restore --list`, companion SHA-256) before restoring.
- Verifies restored tables, Alembic revision, and row counts (zero PII printed) after restoring.

Usage:
    python -m scripts.backup.restore_db \\
      --backup-file backups/cyvora_cyvora_test_20261223T000000Z.dump \\
      --target-url-env RESTORE_DATABASE_URL \\
      --target-db cyvora_restore_test \\
      --confirm-restore cyvora_restore_test
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from scripts.backup.common import (
    EXPECTED_TABLES,
    ToolNotFoundError,
    extract_db_name,
    load_env_value,
    parse_db_connection,
    resolve_pg_tool,
    verify_dump_file,
)


def _check_primary_db_guard(
    target_db: str,
    primary_db_name: str | None,
    *,
    allow_primary: bool,
    approval_token: str | None,
) -> None:
    app_env = load_env_value("APP_ENV").lower()
    is_primary = bool(primary_db_name and target_db.lower() == primary_db_name.lower())
    is_prod_named = app_env == "production" and target_db.lower() == "cyvora"

    if not (is_primary or is_prod_named):
        return

    env_approval = os.environ.get("CYVORA_RESTORE_APPROVAL_TOKEN", "").strip()
    if not (allow_primary and approval_token and env_approval and approval_token == env_approval):
        raise PermissionError(
            f"Refusing to restore into protected primary/production database '{target_db}'. "
            "Restore into a new empty database first, or provide both --allow-primary-db-restore "
            "and a matching CYVORA_RESTORE_APPROVAL_TOKEN approval."
        )


def verify_restored_database(target_url: str, *, psql_bin: str | None = None) -> dict:
    """Verify restored schema tables, Alembic version, and aggregate row counts (no PII)."""
    db_name, pg_env = parse_db_connection(target_url)
    tool = psql_bin or resolve_pg_tool("psql")

    tables_sql = (
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' ORDER BY table_name;"
    )
    t_proc = subprocess.run(
        [tool, "-At", "-c", tables_sql],
        env=pg_env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if t_proc.returncode != 0:
        raise RuntimeError(f"Post-restore table verification failed for database '{db_name}'.")

    found_tables = {line.strip() for line in t_proc.stdout.splitlines() if line.strip()}
    missing_tables = sorted(EXPECTED_TABLES - found_tables)
    if missing_tables:
        raise RuntimeError(f"Restored database missing expected tables: {missing_tables}")

    rev_proc = subprocess.run(
        [tool, "-At", "-c", "SELECT version_num FROM alembic_version;"],
        env=pg_env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    alembic_revisions = [line.strip() for line in rev_proc.stdout.splitlines() if line.strip()]

    row_counts: dict[str, int] = {}
    for table in sorted(EXPECTED_TABLES - {"alembic_version"}):
        c_proc = subprocess.run(
            [tool, "-At", "-c", f'SELECT count(*) FROM "{table}";'],
            env=pg_env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if c_proc.returncode == 0 and c_proc.stdout.strip().isdigit():
            row_counts[table] = int(c_proc.stdout.strip())

    return {
        "database_name": db_name,
        "tables_verified": sorted(found_tables & EXPECTED_TABLES),
        "missing_tables": missing_tables,
        "alembic_revisions": alembic_revisions,
        "row_counts": row_counts,
    }


def run_restore(
    backup_file: Path,
    target_url: str,
    target_db: str,
    confirm_restore: str,
    *,
    primary_db_url: str | None = None,
    allow_primary: bool = False,
    approval_token: str | None = None,
    drop_existing: bool = False,
    pg_restore_bin: str | None = None,
    psql_bin: str | None = None,
) -> dict:
    if not target_db or not target_db.strip():
        raise ValueError("Explicit target database name is required.")
    if confirm_restore != target_db:
        raise PermissionError(
            "Confirmation failed: --confirm-restore must exactly match --target-db."
        )

    actual_target_db, pg_env = parse_db_connection(target_url)
    if actual_target_db != target_db:
        raise ValueError(
            f"Target DB mismatch: --target-db is '{target_db}' but target URL points to '{actual_target_db}'."
        )

    primary_db_name: str | None = None
    if primary_db_url and "YOUR_PASSWORD" not in primary_db_url:
        try:
            primary_db_name = extract_db_name(primary_db_url)
        except ValueError:
            primary_db_name = None

    _check_primary_db_guard(
        target_db,
        primary_db_name,
        allow_primary=allow_primary,
        approval_token=approval_token,
    )

    restore_tool = pg_restore_bin or resolve_pg_tool("pg_restore")
    integrity = verify_dump_file(backup_file, pg_restore_bin=restore_tool)

    # Verify SHA-256 against companion manifest if present
    manifest_path = backup_file.resolve().parent / (backup_file.stem + ".manifest.json")
    manifest_checked = False
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected_sha = manifest.get("sha256")
        if expected_sha and integrity["sha256"] != expected_sha:
            raise ValueError("Backup integrity check failed: SHA-256 does not match manifest.")
        manifest_checked = True

    cmd = [
        restore_tool,
        "--format=custom",
        "--no-owner",
        "--no-acl",
        "--exit-on-error",
        "--dbname",
        actual_target_db,
    ]
    if drop_existing:
        cmd.extend(["--clean", "--if-exists"])
    cmd.append(str(backup_file))

    proc = subprocess.run(
        cmd,
        env=pg_env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"pg_restore failed with exit code {proc.returncode} for target database '{actual_target_db}'."
        )

    verification = verify_restored_database(target_url, psql_bin=psql_bin)
    return {
        "status": "restored_and_verified",
        "backup_filename": integrity["filename"],
        "backup_sha256": integrity["sha256"],
        "manifest_verified": manifest_checked,
        **verification,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Safely restore a CYVORA PostgreSQL backup.")
    parser.add_argument("--backup-file", type=Path, required=True, help="Path to `.dump` backup file.")
    parser.add_argument(
        "--target-url-env",
        required=True,
        help="Environment variable name holding the TARGET PostgreSQL DSN.",
    )
    parser.add_argument(
        "--target-db",
        required=True,
        help="Explicit target database name (must match DSN).",
    )
    parser.add_argument(
        "--confirm-restore",
        required=True,
        help="Must exactly match --target-db to confirm restoration.",
    )
    parser.add_argument(
        "--drop-existing",
        action="store_true",
        help="Pass --clean --if-exists to pg_restore before restoring objects.",
    )
    parser.add_argument(
        "--allow-primary-db-restore",
        action="store_true",
        help="Explicit override to permit restoring into the configured primary database.",
    )
    parser.add_argument(
        "--primary-db-approval-token",
        default=None,
        help="Must match CYVORA_RESTORE_APPROVAL_TOKEN env var when restoring into primary DB.",
    )
    args = parser.parse_args(argv)

    target_url = load_env_value(args.target_url_env)
    if not target_url:
        print(f"ERROR: Target URL env var '{args.target_url_env}' is not set.", file=sys.stderr)
        return 1

    primary_url = load_env_value("DATABASE_URL")
    try:
        report = run_restore(
            backup_file=args.backup_file,
            target_url=target_url,
            target_db=args.target_db,
            confirm_restore=args.confirm_restore,
            primary_db_url=primary_url or None,
            allow_primary=args.allow_primary_db_restore,
            approval_token=args.primary_db_approval_token,
            drop_existing=args.drop_existing,
        )
        print(json.dumps(report, indent=2))
        return 0
    except PermissionError as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 3
    except ToolNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR: Restore failed ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
