# CYVORA Deployment Guide (Render + Vercel)

> **Status:** Configuration prepared only. No cloud services have been created and nothing has been deployed.

## Overview

| Component | Platform | Root Directory | Build / Entry |
| :--- | :--- | :--- | :--- |
| Backend API + ML | Render (Web Service) | `.` (repo root) | `render.yaml` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) |
| Frontend SPA | Vercel | `frontend` | `frontend/vercel.json` (`npm run build` → `dist`) |
| Database | Managed PostgreSQL 16/17 | External provider | TLS required (`?sslmode=require`) |

> **Why keep Render `rootDir` at repo root?**  
> `backend/requirements.txt` references `../ml/requirements.txt`, and `python -m ml.training.build_model` runs from the repository root so `ml/models/cyvora_logreg_v1.joblib` is built into the exact path loaded by `backend/app/services/ml_service.py` at runtime.

---

## Required Environment Variables

### Backend (Render Dashboard → Environment)

| Variable | Example / Requirement | Secret? |
| :--- | :--- | :---: |
| `APP_ENV` | `production` (already set in `render.yaml`) | No |
| `APP_NAME` | `CYVORA API` (already set in `render.yaml`) | No |
| `APP_VERSION` | `0.3.0-sprint3` (already set in `render.yaml`) | No |
| `PYTHON_VERSION` | `3.12.8` (already set in `render.yaml`) | No |
| `MODEL_ARTIFACT` | `cyvora_logreg_v1.joblib` (already set in `render.yaml`) | No |
| `EXPECTED_MODEL_VERSION` | `cyvora-logreg-v1.0.0` (already set in `render.yaml`) | No |
| `JWT_ALGORITHM` | `HS256` (already set in `render.yaml`) | No |
| `JWT_EXPIRE_MINUTES` | `60` (already set in `render.yaml`) | No |
| `AUTH_RATE_LIMIT` | `10/minute` (already set in `render.yaml`) | No |
| `REDIS_REQUIRED_IN_PRODUCTION` | `true` (refuses silent in-memory fallback in production) | No |
| `REDIS_URL` | `rediss://default:<pass>@<host>:<port>` (TLS recommended; required in production) | **Yes** |
| `TOKEN_CLEANUP_ENABLED` | `true` (runs periodic advisory-locked cleanup in app lifespan) | No |
| `TOKEN_CLEANUP_INTERVAL_MINUTES` | `60` | No |
| `DATABASE_URL` | `postgresql+psycopg://<user>:<pass>@<host>:5432/<db>?sslmode=require` | **Yes** |
| `JWT_SECRET_KEY` | Random secret ≥ 32 chars (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) | **Yes** |
| `CORS_ORIGINS` | Exact HTTPS Vercel origin(s), comma-separated (e.g. `https://cyvora.vercel.app`) | No (env-specific) |

### Provisioning Redis Later (Without Paid Auto-Creation)

No Redis service is created by `render.yaml`. When ready for production:
1. Provision a managed TLS-enabled Redis instance (e.g. **Upstash Redis**, **Render Key Value**, or **Redis Cloud**).
2. Copy the `rediss://...` connection string into Render Dashboard → **Environment** → `REDIS_URL` (never commit it).
3. On startup, the backend pings Redis once (3 s timeout) and fails fast if unreachable — it never silently falls back to in-memory storage when `APP_ENV=production`.
4. Leave `REDIS_URL` empty in local `backend/.env` to continue using in-memory rate limiting for development.

### Expired Revoked-Token Cleanup

- Automatically runs on startup and every `TOKEN_CLEANUP_INTERVAL_MINUTES` minutes inside the FastAPI lifespan.
- Guarded by a PostgreSQL advisory lock (`pg_try_advisory_lock`) so multiple workers/instances never duplicate cleanup simultaneously.
- Deletes only rows where `expires_at < now_utc` (active/unexpired revoked tokens remain enforced).
- Optional standalone cron command (if running cleanup externally via Render Cron Job and setting `TOKEN_CLEANUP_ENABLED=false`):
  `cd backend && python -m app.services.token_cleanup`

> Do **not** reuse local development secrets or passwords, do **not** put `JWT_SECRET_KEY` or `DATABASE_URL` in frontend env vars, and do **not** use wildcard `*` in `CORS_ORIGINS` (it is stripped automatically when credentials are allowed).

### Frontend (Vercel Dashboard → Project Settings → Environment Variables)

| Variable | Production Value |
| :--- | :--- |
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com/api` *(no trailing slash; never `localhost` in production)* |

---

## PostgreSQL Requirements

1. Provision a managed PostgreSQL database (Render PostgreSQL, Neon, Supabase, or RDS) with automated daily backups enabled.
2. Enforce TLS in `DATABASE_URL` by appending `?sslmode=require` (the backend normalizes `postgres://` and `postgresql://` prefixes to `postgresql+psycopg://`).
3. Keep development/test databases strictly separate from production (`TEST_DATABASE_URL` should **not** be set on the production Render service).
4. Ensure migrations run on every release:
   - **Paid Render plans:** `preDeployCommand: cd backend && python -m alembic upgrade head` in `render.yaml` executes migrations once before switching traffic.
   - **Free Render plan:** Render does not run `preDeployCommand` on Free web services. Run `cd backend && python -m alembic upgrade head` manually against the production DB using a one-off local shell with `DATABASE_URL` set, **or** temporarily update `startCommand` to `cd backend && python -m alembic upgrade head && python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT` (single-instance only).

---

## Recommended Deployment Order

1. **Provision PostgreSQL** and note the TLS-enabled connection string (`?sslmode=require`).
2. **Push the repository** (after initializing Git and verifying `.gitignore` excludes `.env` and `ml/models/*.joblib`).
3. **Create the Render backend service** from `render.yaml` (Blueprint or manual Web Service using the exact commands in `render.yaml`):
   - Set `DATABASE_URL`, `JWT_SECRET_KEY`, and a temporary placeholder `CORS_ORIGINS` (or update right after step 4).
   - Confirm build installs `backend/requirements.txt` (including `../ml/requirements.txt`) and completes `python -m ml.training.build_model` with `"status": "built_and_verified"`.
   - Confirm Alembic revision `0001_initial_schema` is applied to the production database.
4. **Create the Vercel frontend project**:
   - Set **Root Directory** to `frontend`.
   - Confirm `frontend/vercel.json` is detected (Vite build command `npm run build`, output directory `dist`, SPA rewrite `/(.*) -> /index.html`).
   - Set `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api` for Production (and Preview if desired).
   - Deploy and note the assigned HTTPS Vercel URL.
5. **Update `CORS_ORIGINS` on Render** to the exact HTTPS Vercel origin(s) (no trailing slash) and trigger a service reload.

---

## Health-Check & Post-Deploy Verification

1. `GET https://<your-render-service>.onrender.com/api/health` must return HTTP `200` with:
   - `"status": "ok"`
   - `"mode": "sprint3-production-ready"`
   - `"model_loaded": true`
   - `"model_version": "cyvora-logreg-v1.0.0"`
   - `"database_connected": true`
2. `GET https://<your-render-service>.onrender.com/api/model/info` returns `"label": "AI MODEL – SYNTHETIC DATA TRAINED"`.
3. Open the Vercel HTTPS URL and verify direct browser refresh (`F5`) returns HTTP `200` on `/login`, `/register`, `/app`, `/app/scanner`, `/app/history`, `/app/analytics`, and `/app/settings`.
4. Register a test account, run one genuine & one fraudulent scan, sign out, confirm revoked token returns `401`, and verify scan persists after reload.

---

## Common Deployment Errors & Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `Could not open requirements file: ../ml/requirements.txt` | Render Root Directory was set to `backend` instead of repo root. | Clear `Root Directory` (keep at repo root `.`) and use the commands in `render.yaml`. |
| `POST /api/scan/message` returns `503` | ML artifact missing, corrupted, or `EXPECTED_MODEL_VERSION` mismatch. | Check build log for `python -m ml.training.build_model` output (`"status": "built_and_verified"`). |
| Startup fails: `JWT_SECRET_KEY must be at least 32 characters in production.` | Missing, placeholder, or short `JWT_SECRET_KEY` with `APP_ENV=production`. | Generate a 48-byte URL-safe key and set it in Render Environment Variables. |
| `database_connected: false` / SSL error | Wrong `DATABASE_URL` or missing `?sslmode=require`. | Verify the managed PG DSN, credentials, firewall/IP allowlist, and TLS query parameter. |
| `relation "users" does not exist` | Alembic migrations did not run (common on Render Free tier ignoring `preDeployCommand`). | Run `cd backend && python -m alembic upgrade head` against the production DB. |
| Browser CORS error calling Render API | `CORS_ORIGINS` missing exact Vercel origin, wrong scheme (`http` vs `https`), or trailing slash. | Set `CORS_ORIGINS=https://<exact-vercel-domain>` with no trailing slash. |
| `404` when refreshing `/app/history` or `/login` on Vercel | `frontend/vercel.json` missing or Vercel Root Directory not set to `frontend`. | Set Root Directory to `frontend` and verify `vercel.json` rewrite exists. |
| Frontend calls `http://localhost:8000/api` in production | `VITE_API_BASE_URL` unset at Vercel **build time**. | Set `VITE_API_BASE_URL` in Vercel env vars and trigger a **redeploy** (Vite inlines env vars at build time). |
| Render Free tier cold starts / rate-limit resets | Free instances spin down when idle and `slowapi` uses in-memory storage. | Expect ~30–60s cold starts; configure Redis-backed `slowapi` before scaling past 1 worker/instance. |

---

## Remaining Production Items (Outside Task 3)

- Provision managed TLS PostgreSQL, TLS Redis (`REDIS_URL`), and automated DB backups with a tested restore drill.
- Initialize Git / CI and run Python CVE audit (`pip-audit`).
- Optional migration of frontend JWT storage from `localStorage` to `HttpOnly; Secure; SameSite` cookies and Vite/Recharts code-splitting.
