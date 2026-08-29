# Phase 14 Pre-Modification Audit

## Current Architecture
The system consists of a React frontend communicating via REST to a FastAPI backend. The backend manages state in a PostgreSQL database containerized via Docker. Forensic tasks (scanning, hashing, recovery) and Windows-native operations (hardware inventory, WMI, logical sanitization) are executed by the Python backend directly on the host to ensure unfiltered access to hardware identifiers.

## Current Risks
1. **Audit Chain Cryptographic Ordering**: Currently relies on a forced 20ms Python `time.sleep` to ensure `datetime.utcnow()` evaluates monotonically to circumvent identical database transactional timestamps. This is an unreliable hack and fails under high concurrency. It must be replaced by a deterministic database sequence integer.
2. **Subprocess Calls**: Potential usage of `shell=True` or unstructured string concatenation in PowerShell script execution could lead to command injection.
3. **Path Validation**: Operations currently rely on UI-sent paths. Path traversal (`../`) and canonical boundary enforcement need a centralized security module.
4. **Error Handling**: API currently throws generic 500 errors or leaks Python `Exception` strings to the frontend instead of structured JSON error codes.
5. **CORS & Headers**: Broad `allow_origins=["*"]` used in development is unsafe. Missing security headers.
6. **Logging**: Print statements are used instead of structured, correlated application logs.

## Files Requiring Changes
* `backend/app/models.py` (Add sequence column to AuditLog)
* `backend/alembic/versions/` (New migration script)
* `backend/audit/chain.py` (Remove sleep, order by sequence_number)
* `backend/app/main.py` (CORS, Security Headers middleware, structured error handling)
* `backend/app/core/` (Create config.py, logger.py, security.py)
* `backend/app/api/routes/*.py` (Implement custom exception handling, idempotency checks)
* `backend/windows_agent/` (Remove shell=True, use structured subprocess args)
* `backend/certificates/verify_certificate.py` (Ensure portability)

## Files That Must Remain Untouched
* `frontend/` (Avoid breaking React UI, adapt backend to match existing contracts)
* `docker-compose.yml` (Keep secureforens_db and port 5433)
* `backend/app/database.py` (Maintain existing PostgreSQL connection logic)
* Core reconstruction byte-parsing logic in `backend/forensic_engine/`

## Database Migration Requirements
We must add a `sequence_number` auto-increment integer to `AuditLog`. This requires an Alembic migration that safely preserves existing rows by populating the sequence based on their current chronological timestamp.

## Security Concerns
* The frontend must never be able to toggle `HARDWARE_SANITIZATION_MODE`.
* File paths must be strictly chrooted to `demo/` folders.
* PowerShell commands must use explicit argument lists without string interpolation.
