# CYVORA — Python Dependency Security Audit Report

**Audit Date:** 2026-12-22  
**Tool:** `pip-audit 2.10.1`  
**Status:** **PARTIAL — 2 unresolved upstream vulnerabilities remain in `backend/requirements.txt` (`ml/requirements.txt` is clean).**

## Reproducible Commands

```powershell
python -m pip install pip-audit
python -m pip_audit -r backend/requirements.txt
python -m pip_audit -r ml/requirements.txt
python -m pip check
```

## Summary

| Manifest | Before Remediation | After Remediation |
| :--- | :--- | :--- |
| `ml/requirements.txt` | **0 vulnerabilities** (`7` packages) | **0 vulnerabilities** (`7` packages) |
| `backend/requirements.txt` | **5 advisory entries in 3 packages** (`pytest`, `python-jose`, `ecdsa`) | **3 advisory entries in 2 packages** (`python-jose`, `ecdsa`) |
| `pip check` | `No broken requirements found.` | `No broken requirements found.` |

## Resolved Vulnerability

| Package | Old Resolved Version | New Constraint / Resolved | Vulnerability ID / Aliases | Fix Version | Action Taken |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `pytest` | `8.4.2` | `pytest>=9.0.3,<10.0.0` (resolved `9.2.0`) | `PYSEC-2026-1845` (`CVE-2025-71176`, `GHSA-6w46-j5rx-g56g`) | `>=9.0.3` | Updated `backend/requirements.txt` constraint. Matches locally installed `pytest 9.2.0`. |

## Unresolved Vulnerabilities (NOT Suppressed)

| Package | Resolved Version | Vulnerability ID / Aliases | Upstream Fix | Risk Context in CYVORA |
| :--- | :--- | :--- | :--- | :--- |
| `python-jose` | `3.5.0` | `PYSEC-2026-4298` (`CVE-2026-85394`, `GHSA-3qf3-8w2g-rqmx`) | None (`fix_versions: []`) | Affects DER-encoded asymmetric public keys passed to HMAC verification when algorithms are not restricted. CYVORA uses symmetric `HS256` with an explicit `algorithms=[settings.jwt_algorithm]` allowlist and does not accept asymmetric keys — risk is reduced but **not resolved** until migrating off `python-jose`. |
| `ecdsa` *(transitive via `python-jose`)* | `0.19.2` | `PYSEC-2026-1325` (`CVE-2024-23342`, `GHSA-wj6h-64fc-37mp`) *(listed twice by `pip-audit`)* | None (upstream marks side-channel attacks out of scope) | Minerva timing attack on P-256 `ecdsa.SigningKey.sign_digest()`. CYVORA does not perform ECDSA P-256 signing (uses `HS256`). Still flagged because the package remains installed via `python-jose`. |

## Recommended Remediation

- **Replace `python-jose[cryptography]` with `PyJWT[crypto]`** in a dedicated, tested auth refactor task. That removes both `python-jose` and the transitive `ecdsa` dependency, clearing both remaining `pip-audit` findings cleanly.
- Until that migration completes, GitHub Actions' `security-audit` job will **intentionally keep flagging** these 2 packages (no `--ignore-vuln` suppressions are applied).

## Notes

- Zero vulnerabilities were found in `scikit-learn`, `numpy`, `scipy`, `joblib`, `fastapi`, `uvicorn`, `pydantic`, `SQLAlchemy`, `alembic`, `psycopg`, `bcrypt`, `slowapi`, `redis`, `cryptography`, or `starlette`.
- `pip-audit` returns a non-zero exit code when known vulnerabilities are detected; CI keeps these visible rather than suppressing them.
