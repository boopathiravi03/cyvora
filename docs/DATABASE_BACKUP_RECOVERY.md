# CYVORA — PostgreSQL Backup & Disaster Recovery Runbook

CYVORA stores `users`, `scan_history`, `user_preferences`, `revoked_tokens`, and `alembic_version` in PostgreSQL. This runbook defines the backup scripts, verification controls, recovery steps, retention policy, and recommended targets.

---

## 1. Backup Architecture

- **Scripts:**
  - `scripts/backup/common.py` — safe DSN parsing (credentials passed solely via `PGPASSWORD` subprocess env, never CLI args or logs), tool resolution, SHA-256 checksum, and `pg_restore --list` validation.
  - `scripts/backup/backup_db.py` — produces timestamped PostgreSQL **custom-format** (`.dump`) archives, verifies integrity immediately, writes a credential-free `.manifest.json`, and deletes expired `cyvora_*.dump` / `.manifest.json` files **only** inside the designated `--backup-dir`.
  - `scripts/backup/restore_db.py` — explicitly confirmed restore tool with primary-database protection, checksum verification, and post-restore table/Alembic/row-count verification.
- **Git safety:** `backups/`, `*.dump`, and `*.manifest.json` are excluded via `.gitignore`. Never commit database dumps.
- **No automatic restore:** Backups are never restored automatically during application startup.

---

## 2. Create & Inspect Backups

### Create a backup (uses `DATABASE_URL` from env or `backend/.env`)

```powershell
cd A:\cyvora
python -m scripts.backup.backup_db --db-url-env DATABASE_URL --backup-dir backups --retention-days 14
```

Output is a JSON summary (zero credentials, zero PII) showing `status`, `filename`, `size_bytes`, `sha256`, `toc_entry_count`, and `expired_files_removed`. Exit code is non-zero if `pg_dump` or verification fails.

### Inspect backup contents (without restoring)

```powershell
"C:\Program Files\PostgreSQL\17\bin\pg_restore.exe" --list backups\cyvora_<db>_<timestamp>.dump
```

Verify the SHA-256 checksum against the companion `.manifest.json`:

```powershell
Get-FileHash backups\cyvora_<db>_<timestamp>.dump -Algorithm SHA256
```

---

## 3. Restore Instructions (Empty Database First — Recommended)

Always restore into a **new, empty database** first, verify data and API health, and only then plan a controlled cutover.

### Step 1: Create an empty target database

```sql
CREATE DATABASE cyvora_restore_staging;
```

### Step 2: Set target DSN in your shell (never commit passwords)

```powershell
$env:RESTORE_DATABASE_URL = "postgresql+psycopg://postgres:<PASSWORD>@127.0.0.1:5432/cyvora_restore_staging"
```

### Step 3: Run the confirmed restore script

```powershell
cd A:\cyvora
python -m scripts.backup.restore_db `
  --backup-file backups\cyvora_<db>_<timestamp>.dump `
  --target-url-env RESTORE_DATABASE_URL `
  --target-db cyvora_restore_staging `
  --confirm-restore cyvora_restore_staging
```

### Primary / Production Database Protection

`restore_db.py` **refuses** to restore into the database referenced by `DATABASE_URL` (or named `cyvora` when `APP_ENV=production`) unless **both** are explicitly supplied:
1. `--allow-primary-db-restore`
2. `--primary-db-approval-token <token>` matching the `CYVORA_RESTORE_APPROVAL_TOKEN` environment variable.

Pass `--drop-existing` only when intentionally replacing objects in a confirmed target database.

---

## 4. Recovery Verification Checklist

- [ ] Backup `.dump` exists, size > 0, and `pg_restore --list` succeeds.
- [ ] SHA-256 matches `.manifest.json`.
- [ ] Restored DB contains all 5 tables: `users`, `scan_history`, `user_preferences`, `revoked_tokens`, `alembic_version`.
- [ ] `alembic_version` matches the expected revision (`0001_initial_schema`).
- [ ] Aggregate row counts match pre-incident expectations (no personal data logged).
- [ ] Point a staging backend at the restored DB and check:
  - `GET /api/health` returns `database_connected: true` and `model_loaded: true`.
  - Existing test user can sign in and view only their own scan history.
  - Running `cd backend && python -m alembic upgrade head` reports no errors.

---

## 5. Scheduling Recommendations (Do Not Auto-Create)

### Local Development — Windows Task Scheduler
1. Open **Task Scheduler** → **Create Basic Task** → Daily (e.g., `02:00 AM`).
2. Action: **Start a program**
   - Program: `python`
   - Arguments: `-m scripts.backup.backup_db --db-url-env DATABASE_URL --backup-dir A:\cyvora\backups --retention-days 14`
   - Start in: `A:\cyvora`
3. Restrict ACL permissions on `A:\cyvora\backups` to your Windows user account.

### Production — Managed PostgreSQL & Render Cron Job
- **Primary layer (recommended):** Enable managed PostgreSQL automated daily backups and Point-in-Time Recovery (PITR) on Render PostgreSQL / Neon / Supabase / RDS.
- **Secondary off-site layer:** Run a Render Cron Job (`0 3 * * *`) executing `python -m scripts.backup.backup_db` and uploading encrypted archives to private object storage (S3 / R2) with separate access credentials.

---

## 6. Recommended Objectives & Retention Policy

> *These are realistic recommended targets for a small SaaS/hackathon deployment — **not** contractual guarantees.*

| Metric | Recommended Target | Notes |
| :--- | :--- | :--- |
| **RPO** (Recovery Point Objective) | **24 hours** (daily `pg_dump`) / **≤ 5 min** (with managed PITR) | Daily snapshots lose up to 24h of new scans; PITR drastically reduces data loss. |
| **RTO** (Recovery Time Objective) | **30–60 minutes** | Time to provision empty DB, restore `.dump`, verify tables/health, and switch `DATABASE_URL`. |

**Recommended Retention Policy:**
- Daily backups: **14 days** (`--retention-days 14`).
- Weekly snapshots (Sunday): **8 weeks**.
- Monthly snapshots (1st of month): **6–12 months** in encrypted cold storage.
- Perform a **restore drill into an empty test DB** at least once per quarter (and after any schema migration).

---

## 7. Security Considerations

- Store backup archives encrypted at rest (disk encryption / S3 SSE / KMS) and restrict read access strictly.
- Backups contain user emails, bcrypt password hashes, and pasted scan messages — treat them as sensitive PII.
- Never place database passwords in CLI arguments, cron command strings, manifests, or logs.
- Keep `TEST_DATABASE_URL` and production `DATABASE_URL` isolated at all times.

---

## 8. Disaster Recovery Procedure (High Level)

1. **Assess & Contain:** Pause writes / put API in maintenance mode if corruption or accidental deletion occurred; preserve logs and current DB snapshot before overwriting anything.
2. **Select Backup:** Pick the latest verified `.dump` + `.manifest.json` from before the incident; verify SHA-256 checksum.
3. **Provision Clean DB:** Create a fresh PostgreSQL instance/database with TLS (`sslmode=require`).
4. **Restore & Verify:** Run `restore_db.py` into the fresh database and complete the Recovery Verification Checklist above.
5. **Run Migrations (if needed):** If restoring an older schema, run `cd backend && python -m alembic upgrade head`.
6. **Cutover & Monitor:** Update `DATABASE_URL` in Render Dashboard, redeploy/restart, verify `/api/health`, login, scanning, and history; record post-incident findings.
