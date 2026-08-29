# SecureForens-X

Secure Data Sanitization & Digital Forensics platform for evidence integrity, hardware-safe analysis, and cryptographically verifiable auditing.

## 1. Project Overview
SecureForens-X provides an end-to-end workflow for analyzing digital evidence without compromising the host machine. It features a read-only forensic scanner, strict device isolation (blocking destructive commands), and an immutable, offline-verifiable V2 cryptographic audit chain ensuring provenance tracking.

## 2. Requirements
- Python 3.11+
- Node.js 18+ (for frontend)
- Git

## 3. Windows Requirements
- Windows 10/11 environment is strictly required for `windows_agent` functionality (uses WMI/PowerShell to query physical device capabilities).

## 4. Docker Requirement
- Docker Desktop or Docker Engine is required to run the PostgreSQL database locally.

## 5. PostgreSQL Setup
- Run `docker-compose up -d`
- This spins up a `postgres:16` container listening on host port `5433`.
- Volume `sih_secureforens_db_data` ensures persistence.

## 6. Environment Setup
- **Backend:**
  ```bash
  cd backend
  pip install -r requirements.txt
  ```
- **Frontend:**
  ```bash
  cd frontend
  npm install
  ```

## 7. Backend Startup
From the `backend` directory, start the FastAPI server:
```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
API docs available at: `http://127.0.0.1:8000/docs`

## 8. Frontend Startup
From the `frontend` directory, start Vite:
```bash
npm run dev
```
Dashboard available at: `http://localhost:5173`

## 9. Database Migration
Ensure the DB schema is up to date:
```bash
cd backend
alembic upgrade head
```

## 10. Demo Seeding
To initialize the deterministic demo data, run:
```bash
python scripts/reset_demo.py
python scripts/seed_demo.py
```

## 11. E2E Test
To automatically execute the entire forensic pipeline (must have backend running):
```bash
python scripts/test_e2e_workflow.py
```

## 12. Offline Certificate Verification
Certificates are generated in `demo/certificates/`. To verify one cryptographically without starting the server or database:
```bash
python backend/certificates/verify_certificate.py demo/certificates/CERT-<id>
```

## 13. Safety Limitations
- The system heavily limits execution paths. By default, it operates in `DEMO_MODE=True`.
- It dynamically blocks operations attempting to target system disks (`C:\`) or relative path traversals.

## 14. Hardware Sanitization Limitation
- Hardware-level wiping (e.g., executing `diskpart clean`) is strictly **DISABLED** in the codebase to prevent catastrophic data loss during demonstrations. It can only be re-enabled by overriding environment variables (`HARDWARE_SANITIZATION_ENABLED=True`) and modifying source code blocks intentionally.

## 15. One-Command Demo Startup (PowerShell)
For a rapid evaluation of the system, you can use the following unified command in a PowerShell terminal (must be run from project root):
```powershell
docker-compose up -d; Start-Sleep -Seconds 3; cd backend; alembic upgrade head; Start-Process powershell -ArgumentList "-NoExit -Command `"npm run dev --prefix ../frontend`""; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
