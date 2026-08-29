# Enterprise Compliance and Operational Readiness

This document outlines the architecture, reporting mechanics, and guarantees provided by the Phase 32 Compliance subsystem within SecureForens-X.

## Compliance Architecture

The Compliance engine is fundamentally a **READ-ONLY, derived reporting layer**. It computes deterministic compliance intelligence strictly by aggregating the authoritative forensic records (Cases, Evidence, Audits, Custody Events) stored in PostgreSQL.

*Compliance reports are derived from authoritative forensic records and do not replace them.*
*AuditLog remains the authoritative audit chronology.*
*ChainOfCustodyEvent remains the authoritative custody lineage.*

## Compliance Controls Matrix

The deterministic engine dynamically verifies the following controls at runtime:

- **EVIDENCE_SEALING**: Validates that all evidence within a case is strictly `SEALED`. Unsealed evidence results in a CRITICAL failure.
- **CHAIN_OF_CUSTODY**: Cryptographically validates the case custody hash-chain mathematically.
- **CERTIFICATE_VERIFICATION**: Checks that every piece of evidence possesses a valid offline certificate.
- **GOVERNANCE**: Queries the Case Governance gate logic to determine if the investigation passed archiving thresholds.
- **RETENTION_POLICY & LEGAL_HOLD**: Checks for existence of legal preservation tags.
- **EVIDENCE_INTEGRITY, ACQUISITION_INTEGRITY, STORAGE_IMMUTABILITY, AUDIT_CHAIN, RBAC, TPI, OFFLINE_VERIFICATION, AGENT_AUTHENTICATION, EXPORT_INTEGRITY**: Inherited controls validated via backend invariants and systemic health.

## Deterministic Scoring

The compliance score (0-100) is deterministically calculated through fixed deductions:
- **CRITICAL**: -40 points
- **HIGH**: -20 points
- **MEDIUM**: -10 points
- **WARNING**: -20 (if critical subsystem), else minor.

The final payload structure and sorting guarantees an invariant `report_hash`, allowing auditors to reproducibly compute identical scores at any temporal moment containing the same database state. 

## Operational Readiness

The `/api/compliance/readiness` endpoint provides abstracted heartbeat logic without exposing internal routing strings, credentials, or filesystem topologies:
- Evaluates SQLAlchemy DB pings.
- Verifies Celery broker availability via Redis checks.
- Confirms the active `StorageProvider`.
- Asserts that Migrations are active (via `alembic_version`).

## Case Export & Offline Verification

Exports (`backend/worker/export_tasks.py`) now dynamically evaluate and inject `compliance.json`, `controls.json`, and `integrity.json` into the `compliance/` ZIP subspace.
The offline verifier (`backend/certificates/verify_compliance.py`) recalculates the `report_hash` using strict Canonical JSON (sorted keys, no spaces) to detect tampering outside the secured backend enclave.

## Security Constraints

Phase 32 introduces no physical disk destruction or hardware write capability. All integrations are read-only views over existing forensic datasets, honoring Organization Isolation (`org_ids` filtering) and RBAC barriers seamlessly.
