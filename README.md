# CYVORA — AI-Powered Cybersecurity Platform

**Tagline:** *Think Smart. Stay Secure.*

CYVORA is an AI-powered scam and phishing detection platform developed for the **Sprintathon C-I** problem statement, *"The Prize Message"*. It combines a React 19 + TypeScript frontend, a FastAPI backend, a Scikit-learn TF-IDF + Logistic Regression ML model trained on synthetic data, PostgreSQL persistence (SQLAlchemy 2.x + Alembic + psycopg), and real bcrypt/JWT multi-user authentication.

> **Experimental Disclaimer:** CYVORA's ML model (`cyvora-logreg-v1.0.0`) is trained strictly on synthetic English messages (`synthetic-v1.0`). Its predictions may be incorrect, and synthetic benchmark metrics do not represent real-world phishing accuracy. Verify suspicious messages through official channels.

## Project Structure

```text
cyvora/
├── frontend/                  # React 19 + TypeScript + Vite + Tailwind CSS + Recharts
│   └── src/
│       ├── assets/            # CYVORA SVG mark
│       ├── components/        # Reusable UI, ProtectedRoute, RiskGauge, HighlightedMessage
│       ├── hooks/             # Real JWT AuthProvider & DB-backed PreferencesProvider
│       ├── layouts/           # Collapsible obsidian/emerald dashboard shell
│       ├── pages/             # Landing, Auth, Overview, Scanner, URL, History, Analytics, Settings
│       ├── services/          # Typed API client with Bearer token injection
│       └── types/             # Strict TypeScript API contracts
├── backend/                   # FastAPI + SQLAlchemy 2.x + Alembic + psycopg + bcrypt/JWT
│   ├── alembic/               # Database migrations (0001_initial_schema)
│   ├── app/
│   │   ├── api/               # auth_routes.py, routes.py, deps.py
│   │   ├── core/              # config.py, security.py, limiter.py, sample_data.py
│   │   ├── db/                # models.py (User, ScanHistory, UserPreferences, RevokedToken), session.py
│   │   ├── schemas/           # Pydantic v2 contracts
│   │   ├── services/          # ml_service.py, risk_scoring.py, scanner.py
│   │   └── main.py
│   ├── tests/                 # test_api.py (ML/security) + test_sprint3.py (PostgreSQL/Auth)
│   ├── alembic.ini
│   ├── .env.example
│   └── requirements.txt
├── ml/                        # Synthetic dataset generator, training, evaluation, prediction
└── docs/ARCHITECTURE.md
```

## Setup & Installation

### 1. PostgreSQL Database Creation (PostgreSQL 17+)

Create two separate databases — one for development and one isolated database for automated tests:

```sql
CREATE DATABASE cyvora;
CREATE DATABASE cyvora_test;
```

### 2. Backend Environment Variables

Copy `backend/.env.example` to `backend/.env` (never commit `.env`):

```powershell
Copy-Item backend\.env.example backend\.env
```

Fill in:
- `DATABASE_URL=postgresql+psycopg://postgres:<YOUR_PASSWORD>@127.0.0.1:5432/cyvora`
- `TEST_DATABASE_URL=postgresql+psycopg://postgres:<YOUR_PASSWORD>@127.0.0.1:5432/cyvora_test`
- `JWT_SECRET_KEY=<output of: python -c "import secrets; print(secrets.token_urlsafe(48))">`

### 3. Install Dependencies & Run Migrations

`backend/requirements.txt` references `../ml/requirements.txt` directly, so a single install covers both backend and ML runtime dependencies without duplication.

```powershell
# Backend + ML runtime dependencies
python -m pip install -r backend/requirements.txt

# Apply Alembic migrations to PostgreSQL
cd backend
alembic upgrade head
```

### 4. Build & Verify ML Model Artifact (Clean Deployment Command)

```powershell
cd a:\cyvora
python -m ml.training.build_model            # builds if missing/invalid, then verifies SHA-256 & version
# Optional:
python -m ml.training.build_model --force    # regenerate dataset & retrain from scratch
python -m ml.training.build_model --verify-only
python -m ml.training.evaluate
```

### 5. Start Backend & Frontend

```powershell
# Backend
cd a:\cyvora\backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Frontend (new terminal)
cd a:\cyvora\frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

API docs: `http://127.0.0.1:8000/docs` · App: `http://127.0.0.1:5173`

## API Endpoints (Sprint 3)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/health` | Public | API status, ML model status/version, dataset type, PostgreSQL status |
| `GET` | `/api/model/info` | Public | Active ML model metadata |
| `GET` | `/api/samples` | Public | 10 curated unseen Sprintathon messages (5 genuine, 5 fraudulent) |
| `POST` | `/api/scan/url` | Public | Offline URL format & heuristic indicator checks |
| `POST` | `/api/auth/register` | Public (rate-limited) | Register user (bcrypt), create default preferences, issue JWT |
| `POST` | `/api/auth/login` | Public (rate-limited) | Verify credentials and issue expiring HS256 JWT |
| `GET` | `/api/auth/me` | Bearer JWT | Return current authenticated user profile |
| `POST` | `/api/auth/logout` | Bearer JWT | Server-side revoke active JWT (`jti` in `revoked_tokens`) |
| `POST` | `/api/scan/message` | Bearer JWT | Run trained ML model (`is_demo: false`) & auto-save scan to PostgreSQL |
| `GET` | `/api/scan/history` | Bearer JWT | Paginated, filtered (`verdict`, `channel`), searchable user scan history |
| `GET` | `/api/scan/history/{id}` | Bearer JWT | Single persisted scan detail (strictly owner-scoped) |
| `GET` | `/api/dashboard` | Bearer JWT | Live user-scoped KPIs, risk distribution, categories, and recent scans |
| `GET` | `/api/analytics` | Bearer JWT | Live user-scoped 7-day trends, categories, distribution, and channels |
| `GET` | `/api/settings` | Bearer JWT | Fetch authenticated user's profile & persisted preferences |
| `PUT` | `/api/settings` | Bearer JWT | Update authenticated user's name & preferences in PostgreSQL |

## Deployment & Backup

- Deployment configuration for **Render** ([render.yaml](render.yaml)) and **Vercel** ([frontend/vercel.json](frontend/vercel.json)): [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
- PostgreSQL backup, verification & disaster recovery runbook (`scripts/backup/`): [docs/DATABASE_BACKUP_RECOVERY.md](docs/DATABASE_BACKUP_RECOVERY.md).

## Tests & Checks

```powershell
# Backend unit + PostgreSQL integration tests (requires TEST_DATABASE_URL in backend/.env)
cd a:\cyvora\backend
python -m pytest -v

# Frontend typecheck & production build
cd a:\cyvora\frontend
npm run typecheck
npm run build
```
