# Phase 20: Forensic Evidence Acquisition

## Overview
Phase 20 introduces a robust, read-only evidence acquisition layer for SecureForens-X. It ensures that registered evidence is safely cloned into an `EvidenceImage` via an asynchronous `AcquisitionJob` before any destructive or scanning operations occur. The architecture strongly relies on Celery for processing and the Audit V2 log for cryptographic integrity preservation.

## Key Abstractions

### 1. `AcquisitionJob` and `EvidenceImage` Models
- **AcquisitionJob**: Tracks the status and progress of creating an evidence image. It captures start/stop times, bytes processed, and pre/post hashes to prevent undetected mutations.
- **EvidenceImage**: Represents a successfully acquired evidence clone that is cryptographically verified to match its source. This provides isolation between the source evidence and the forensic processing engine.

### 2. Evidence Source Abstraction (`RawImageSource`)
The `EvidenceSource` abstraction enforces read-only access (opened in `rb` mode) and handles streaming data in chunks (`65536` bytes by default).
- Strict bounds checking prevents symlink and traversal attacks.
- `PhysicalDrive` and `/dev/*` access is strictly banned at the application level to prevent accidental irreversible system mutations.

### 3. Asynchronous Pipeline Integration
- E2E flow: React ➔ FastAPI `POST /api/acquisition/start` ➔ Celery Worker `acquire_evidence_task` ➔ PostgreSQL (Job updates & Image registration) ➔ Audit V2 (Hash Verification).
- Downstream tasks, specifically the `execute_scan` task, dynamically prioritize scanning the `EvidenceImage` over the original `Evidence`.

### 4. Integrity and Cryptographic Audit
The acquisition process generates several audit events:
- `ACQUISITION_STARTED`
- `SOURCE_HASH_CREATED`
- `IMAGE_CREATED`
- `IMAGE_HASH_CREATED`
- `IMAGE_VERIFIED`
- `ACQUISITION_COMPLETED` (or `ACQUISITION_FAILED`)

Any hash mismatch during this stage will abort the pipeline and block subsequent forensic scans.

## Verification
Full E2E verification completes successfully:
- Synthetic deterministic evidence is acquired into `demo/acquisitions`.
- The acquisition hash perfectly matches the initial source hash.
- Forensic reconstruction occurs strictly on the acquired `EvidenceImage`.
- Final offline verification successfully binds the `EvidenceImage` metadata into the forensic certificate payload.
