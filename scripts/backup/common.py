"""Shared safe helpers for PostgreSQL backup, verification, and restore scripts.

Never prints or logs database passwords, full connection strings, or personal data.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

EXPECTED_TABLES = {
    "alembic_version",
    "revoked_tokens",
    "scan_history",
    "user_preferences",
    "users",
}


class ToolNotFoundError(RuntimeError):
    """Raised when required PostgreSQL client tools (pg_dump/pg_restore/psql) are missing."""


def resolve_pg_tool(tool_name: str, *, allow_fallback_dirs: bool = True) -> str:
    """Resolve pg_dump, pg_restore, or psql cleanly across Windows and Linux."""
    found = shutil.which(tool_name)
    if found:
        return found

    if allow_fallback_dirs and os.name == "nt":
        pg_root = Path(r"C:\Program Files\PostgreSQL")
        if pg_root.exists():
            candidates = sorted(pg_root.glob(f"*/bin/{tool_name}.exe"), reverse=True)
            if candidates:
                return str(candidates[0])

    raise ToolNotFoundError(
        f"Required PostgreSQL tool '{tool_name}' was not found on PATH. "
        "Install PostgreSQL client tools and retry."
    )


def parse_db_connection(raw_url: str) -> tuple[str, dict[str, str]]:
    """Convert a SQLAlchemy/PostgreSQL DSN into (db_name, pg_env_vars).

    Passwords are placed ONLY in the subprocess environment dictionary (`PGPASSWORD`),
    never on CLI arguments and never logged.
    """
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("Database URL is empty.")
    # Strip SQLAlchemy dialect suffix for urlparse compatibility
    normalized = cleaned.replace("postgresql+psycopg://", "postgresql://").replace(
        "postgres://", "postgresql://"
    )
    parsed = urlparse(normalized)
    if parsed.scheme not in ("postgresql",):
        raise ValueError("Database URL must use postgresql://, postgres://, or postgresql+psycopg://.")

    db_name = unquote((parsed.path or "").lstrip("/"))
    if not db_name:
        raise ValueError("Database URL must specify a database name.")

    env = os.environ.copy()
    if parsed.hostname:
        env["PGHOST"] = parsed.hostname
    if parsed.port:
        env["PGPORT"] = str(parsed.port)
    if parsed.username:
        env["PGUSER"] = unquote(parsed.username)
    if parsed.password is not None:
        env["PGPASSWORD"] = unquote(parsed.password)

    query = parse_qs(parsed.query)
    if "sslmode" in query and query["sslmode"]:
        env["PGSSLMODE"] = query["sslmode"][0]

    env["PGDATABASE"] = db_name
    return db_name, env


def extract_db_name(raw_url: str) -> str:
    db_name, _env = parse_db_connection(raw_url)
    return db_name


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_dump_file(dump_path: Path, *, pg_restore_bin: str | None = None) -> dict:
    """Verify backup file exists, is non-empty, and passes `pg_restore --list`."""
    if not dump_path.exists() or not dump_path.is_file():
        raise ValueError(f"Backup file does not exist: {dump_path.name}")

    size_bytes = dump_path.stat().st_size
    if size_bytes <= 0:
        raise ValueError(f"Backup file is empty (0 bytes): {dump_path.name}")

    tool = pg_restore_bin or resolve_pg_tool("pg_restore")
    proc = subprocess.run(
        [tool, "--list", str(dump_path)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        raise ValueError(f"pg_restore --list rejected backup '{dump_path.name}' as invalid.")

    entries = [
        line for line in proc.stdout.splitlines() if line.strip() and not line.strip().startswith(";")
    ]
    if not entries:
        raise ValueError(f"Backup archive '{dump_path.name}' contains no restorable entries.")

    return {
        "filename": dump_path.name,
        "size_bytes": size_bytes,
        "sha256": sha256_file(dump_path),
        "toc_entry_count": len(entries),
    }


def load_env_value(env_name: str, env_file: Path | None = None) -> str:
    """Read an environment variable from process env, falling back to backend/.env."""
    val = os.environ.get(env_name, "").strip()
    if val:
        return val
    target = env_file or (Path(__file__).resolve().parents[2] / "backend" / ".env")
    if target.exists():
        for raw_line in target.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == env_name:
                return v.strip().strip('"').strip("'")
    return ""
