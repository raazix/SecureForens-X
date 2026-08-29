# V2 Architecture Review

## 1. Forensic Engine Scalability
**CURRENT:** Fully synchronous, in-memory processing of small synthetic blobs.
**PROBLEM:** Multi-gigabyte forensic images will block FastAPI threads and exhaust system memory.
**PROPOSED:** Implement asynchronous streaming workers (e.g., Celery/Redis) with bounded chunk processing.
**WHY:** Required to process real-world forensic loads without crashing the web service.
**RISK:** Increased operational complexity and infrastructure overhead.
**MIGRATION STRATEGY:** Move `scanner.py` to run inside a separate worker process. Introduce job IDs and polling/WebSocket for progress tracking.

## 2. Hardware Access Isolation
**CURRENT:** Windows-specific agent executing PowerShell subprocesses directly on the backend host.
**PROBLEM:** Monolithic design limits deployment. Backend must run on the target Windows machine.
**PROPOSED:** Split into a lightweight, cross-platform OS agent (Go/Rust/Python) and a central backend server. 
**WHY:** Enables remote acquisition and cross-platform (Linux/macOS) analysis. 
**RISK:** Network communication security (TLS/Authentication) must be implemented for agent-to-server.
**MIGRATION STRATEGY:** Refactor `WindowsDeviceInventory` into a standalone gRPC/REST agent. Maintain local execution for fallback.

## 3. Database Scalability & Evidence Storage
**CURRENT:** Binary evidence stored locally, metadata in PostgreSQL.
**PROBLEM:** Local disk storage doesn't scale horizontally. No immutable WORM (Write Once Read Many) guarantees natively.
**PROPOSED:** Abstract evidence storage to S3-compatible backend (MinIO/AWS S3) with immutable bucket policies.
**WHY:** Ensures cryptographically verifiable evidence immutability at the storage layer.
**RISK:** S3 dependency introduces network latency during byte-level scanning.
**MIGRATION STRATEGY:** Implement `StorageProvider` abstraction. Migrate local disk I/O to streamed S3 requests.

## 4. Confidence Engine & AI
**CURRENT:** Deterministic rule-based structural checking.
**PROBLEM:** Rigid. Might miss partially valid reconstructions that a human/AI could classify.
**PROPOSED:** Keep deterministic engine as primary. Add explainable ML inference as a secondary *advisory* overlay.
**WHY:** Enhances artifact recovery rates without poisoning the deterministic forensic chain.
**RISK:** ML hallucination, loss of verifiable determinism.
**MIGRATION STRATEGY:** Defer ML. V2.0 focuses entirely on expanding deterministic format coverage (MP4, SQLite, etc.).

## 5. Security & Authorization
**CURRENT:** Single-user demo mode, no authentication or RBAC.
**PROBLEM:** Unusable in enterprise SOC/forensic lab environments.
**PROPOSED:** Implement OAuth2/OIDC with fine-grained RBAC and Two-Person Control for destructive actions.
**WHY:** Required for legal compliance and chain of custody.
**RISK:** High complexity in access management logic.
**MIGRATION STRATEGY:** Introduce `user_id` and `organization_id` to models. Implement JWT middlewares.
