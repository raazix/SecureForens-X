# Chain of Custody and Governance

This document describes the Enterprise Chain of Custody and Final Investigation Governance mechanisms introduced in Phase 31 of the SecureForens-X forensic platform.

## Chain of Custody

The Chain of Custody subsystem provides a deterministic, sequence-based cryptographic ledger tracking the state transitions and evidence interactions within a forensic case. 

### Authoritative Ordering

Unlike traditional systems relying on timestamps (which can be vulnerable to clock drift or tampering), SecureForens-X relies entirely on the `sequence_number` of the core `AuditLog`. The `sequence_number` provides strict monotonic ordering globally across the database. Custody events are strongly bound to an underlying AuditLog event through this sequence number.

### Event Structure

A Chain of Custody event consists of:
- `organization_id`: Organization boundary isolation.
- `case_id`: The forensic case.
- `event_type`: Standardized event classifications (e.g. `EVIDENCE_ACQUIRED`, `EVIDENCE_SEALED`, `CASE_ARCHIVED`).
- `actor_type` & `actor_id`: The entity (User or Agent) triggering the event.
- `sequence_number`: The strict sequence identifier tying this event to a cryptographic Audit Log.
- `metadata_json`: Contextual information regarding the event.
- `previous_event_hash` & `event_hash`: Cryptographic hashes.

### Deterministic Hashing

To ensure determinism and verifiable integrity, the `event_hash` is computed as:
```
SHA-256(previous_event_hash + CANONICAL_JSON(metadata_json))
```

This constructs a verifiable Hash Chain. Tampering with any payload or sequence number breaks the chain, yielding a `HASH_MISMATCH` or `AUDIT_REFERENCE_MISMATCH`.

## Case Governance

The Case Governance layer enforces readiness gates before sensitive lifecycle transitions, such as Case Archiving. Archiving an enterprise forensic case demands strict compliance prerequisites.

### Prerequisites for Case Archive
1. **Evidence Sealed**: All acquired evidence must be explicitly marked as `SEALED`. No unsealed, active acquisitions can exist.
2. **Certificates Verified**: Every single piece of evidence must have a generated, immutable Forensic Certificate, and its verification status must be `VERIFIED` or `GENERATED`.
3. **Artifacts Reviewed**: Every discovered artifact candidate must have a corresponding final `ArtifactReview`. No pending unreviewed artifacts can remain.
4. **Custody Chain Valid**: The Chain of Custody cryptographic hash chain must mathematically verify end-to-end, with no missing audit sequence references.

If any of these conditions fail, the Governance Gate blocks the transition to `ARCHIVED`, ensuring that an incomplete or unverified case cannot be formally closed.

### Governance API

- `GET /api/cases/{case_id}/governance`
Evaluates and returns the status of all four compliance gates for the specified case.

## Offline Verification

The `verify_custody.py` offline tool allows external auditors to cryptographically verify the exported `custody_chain.json` alongside the `audit_chain.json` and `governance.json`, ensuring the exact same determinism and integrity as the active platform.
