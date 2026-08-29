# SecureForens-X SIH Demo Runbook

## 1. Startup
Run the following script to prepare the deterministic environment:
```powershell
backend\.venv\Scripts\python.exe scripts\wipe_db.py
backend\.venv\Scripts\python.exe scripts\reset_demo.py
backend\.venv\Scripts\python.exe scripts\seed_demo.py
```

Start the backend:
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Start the frontend (in a new terminal):
```powershell
cd frontend
npm run dev -- --port 5173
```

## 2. Windows Safety Demo (2 mins)
1. Navigate to **Evidence -> Register New Evidence**.
2. Select a target on the `C:\` drive (e.g., `C:\Windows\System32\cmd.exe`).
3. Click **Register**. The system will **block** the operation.
4. Show the code `forensic_engine.py:is_safe_evidence_path()` to prove it isn't just a UI trick.

## 3. Evidence Registration & Integrity (2 mins)
1. Select the seeded synthetic file: `demo/evidence/synthetic_forensic_sample.bin`.
2. Click **Register**.
3. View the Evidence details and note the SHA-256 hash.
4. Click **Verify Integrity**. Ensure it shows `MATCH`.

## 4. Tamper Demonstration (3 mins)
1. Using the provided Tamper script, modify the hash in the file:
```powershell
python scripts\demo_tamper.py demo\certificates\CERT-<id> audit
```
2. Run the offline verifier tool:
```powershell
python backend\certificates\verify_certificate.py demo\certificates\CERT-<id>
```
3. Observe the `[FAIL] CERTIFICATE INVALID` output and the cryptographic broken link detection.

## 5. Forensic Recovery (3 mins)
1. Navigate to **Analysis -> Start Scan**.
2. Select the registered synthetic evidence.
3. Observe the scanning phase detecting ZIP, PDF, JPEG signatures.
4. Navigate to **Candidates**.
5. Select a ZIP candidate and click **Attempt Recovery**.
6. Observe the `RECOVERED` status and high Confidence Score.

## 6. Offline Certificate Generation (1 min)
1. Navigate to **Certificates**.
2. Click **Certify Export** for the latest case.
3. Show the resulting `demo/certificates/` directory containing the `certificate.json`, `audit_chain.json`, and `manifest.json`.

## Conclusion
The system successfully guarantees safety, integrity, and offline cryptographic verification.
