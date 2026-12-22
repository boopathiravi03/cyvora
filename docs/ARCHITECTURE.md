# CYVORA Architecture (Sprint 1)

## Overview

CYVORA uses a clean monorepo separating the web UI (`frontend/`), REST API (`backend/`), and future AI/ML modules (`ml/`).

## Sprint 1 Design Principles

- **Transparency:** Every demo response includes `is_demo: true` and an explicit label so sample data is never confused with trained AI output or live telemetry.
- **Separation of Concerns:** API routes delegate business logic to `backend/app/services/scanner.py` and typed contracts in `backend/app/schemas/models.py`. In Sprint 2, the deterministic demo engine can be swapped for a Scikit-learn / PyTorch inference service behind the same response schema.
- **Security by Default:** No hardcoded secrets, strict CORS allowlist driven by environment variables, safe URL validation without fetching arbitrary remote hosts, and strict TypeScript typing on the frontend.

## Environment Variables

### Backend (`backend/.env`)
- `APP_NAME=CYVORA API`
- `APP_ENV=development`
- `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`

### Frontend (`frontend/.env`)
- `VITE_API_BASE_URL=http://localhost:8000/api`
