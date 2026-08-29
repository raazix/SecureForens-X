# Final Repository Inventory

## 1. Directory Structure & Purpose
- `backend/`: Core FastAPI logic, database models, forensic processing engines, and API endpoints.
- `frontend/`: React + Vite UI dashboard for real-time demonstration.
- `scripts/`: Operational tools for environment setup, data seeding, automated testing, and E2E validation.
- `docs/`: Technical specifications, architectural rules, safety contracts, and historical documentation.
- `demo/`: Storage root for synthetic demo artifacts (evidence, targets, recovery outputs, and exported certificates).

## 2. Important Files
- `docker-compose.yml`: Spins up the dedicated `secureforens_db` PostgreSQL container.
- `backend/app/main.py`: Entry point for FastAPI, managing routes and CORS.
- `backend/alembic/versions/*`: Immutable database schemas.
- `backend/audit/chain.py`: Cryptographic chain construction for tamper evidence.
- `backend/forensic_engine/scanner.py`: Byte-level format verification and bounding.
- `backend/windows_agent/safety_engine.py`: Strict execution restrictions to prevent drive corruption.

## 3. Generated Files
- `demo/evidence/*.bin`: Deterministic synthetic forensic blobs.
- `demo/sanitization_targets/*.bin`: Safe, synthetic targets used during sanitization demos.
- `demo/certificates/CERT-*/`: Exported cryptographic audit bundles and manifest hashes.
- `demo/BACKUP_DEMO_CERTIFICATE/`: A pre-generated fallback artifact for live offline verification.

## 4. Ignored Files
- `.env`: Local environment configurations and passwords.
- `__pycache__/`, `.pytest_cache/`: Python compilation artifacts.
- `frontend/node_modules/`: Javascript dependencies.

## 5. Files Safe to Commit
- `.env.example`: Safe configuration template without real credentials.
- `backend/requirements.txt`, `frontend/package.json`: Dependency manifests.
- All files in `scripts/`, `docs/`, `backend/`, and `frontend/` except explicitly ignored environments.

## 6. Files That Must Remain Local
- **NEVER COMMIT** `.env` with live database passwords.
- **NEVER COMMIT** any real hardware evidence blobs into `demo/evidence/`. Only the synthetic generation scripts may exist in the repo.
