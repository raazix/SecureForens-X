# Phase 14 Operational Hardening

## Overview

This document describes the actual implementation of Phase 14 Operational Hardening.

### 1. Audit Sequence
- **Implementation**: The cryptographic ordering dependency on `time.sleep` was removed. We now use an auto-incrementing `sequence_number` (BigInteger) in the PostgreSQL `audit_logs` table.
- **Ordering**: The sequence number acts as a strictly increasing counter for cryptographic ordering, solving high concurrency serialization issues.

### 2. Audit V2
- **V2 Format**: Events now include an explicit `algorithm_version: V2` and `sequence_number` in the canonical JSON payload prior to hashing.
- **Backwards Compatibility**: The system still successfully parses V1 chains if present, but newly generated events are natively V2.

### 3. Concurrency
- The 50-worker concurrency stress test succeeds without lock contention timeouts. No duplicates exist in the sequence. `sleep()` is strictly forbidden in the core audit chain module.

### 4. API Security & CORS
- Added `allow_origins=settings.CORS_ORIGINS` dynamically generated from environment configuration, replacing the hardcoded `["*"]`.
- The following security headers were added globally:
    - `X-Content-Type-Options: nosniff`
    - `X-Frame-Options: DENY`
    - `Referrer-Policy: strict-origin-when-cross-origin`

### 5. Path Isolation
- Strict demo root validation via `is_safe_evidence_path()` blocking relative path traversal (`../`) and unauthorized system paths like `C:\Windows` and `C:\Program Files`.
- Unsafe file targets like System Drive (`C:`) are automatically flagged as `SYSTEM DISK` and the action is safely `BLOCKED` before execution.

### 6. Subprocess Hardening
- Validated all subprocess calls. We avoided `shell=True` and string concatenation for the `diskpart` or `clean` scripts. All external actions use explicit arrays via `subprocess.run()`.

### 7. Certificates and Verification
- The offline verification script `verify_certificate.py` correctly parses and verifies the V2 payloads without requiring adjustments, natively supporting both generations. The certificate payload uses `algorithm: SHA-256`.

## End-to-End Safety
- Frontend is strictly isolated. All rules (e.g., system disk protection, missing evidence constraints) are independently checked in the backend, meaning API bypasses cannot compromise machine safety. 
- E2E tests have confirmed the execution, chaining, and offline validation workflows remain stable with deterministic identifiers.
