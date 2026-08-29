# Cryptographic Audit Chain (Phase 11)

This document details the tamper-evident cryptographic audit chain implemented in SecureForens-X. The objective is to make forensic events independently verifiable, fully offline, without requiring an external blockchain service.

## 1. Audit Architecture
The audit system operates as an append-only chain built natively inside the PostgreSQL database using the `audit_logs` table.

## 2. Event Structure
Each event captures:
- `operation_type` (e.g., FORENSIC_ANALYSIS, SANITIZATION)
- `event_type` (e.g., SCAN_CREATED, RECONSTRUCTION_STARTED)
- `event_data` (JSON payload of contextual metadata)
- `operator` (Identity of the actor, defaults to SYSTEM)
- `case_id`, `device_id`
- `timestamp`

## 3. Canonical Serialization
Before hashing, the event payload is serialized into a deterministic string representation. 
We use Python's `json.dumps()` with:
- `sort_keys=True`
- `separators=(",", ":")`
- `ensure_ascii=False`

This guarantees that identical payloads always produce the identical byte-sequence across platforms.

## 4. SHA-256 Algorithm
The chain utilizes the `SHA-256` hashing algorithm. All hashes are stored and presented as 64-character lowercase hexadecimal strings.

## 5. Genesis
The chain originates from a documented fixed Genesis value rather than random generation.
Genesis Hash: `SHA256(b"SECUREFORENS-X_GENESIS_EVENT_V1")`

## 6. Previous Hash
Each new event stores the `current_hash` of the immediately preceding event in the database, establishing the chain link. For the very first event in an empty database, the `previous_hash` is the Genesis hash.

## 7. Current Hash
The `current_hash` for an event is computed as:
`SHA256( canonical_event_payload_bytes + previous_hash_bytes )`

## 8. Append-Only Model
The API intentionally omits `PUT`, `PATCH`, and `DELETE` methods for the `/api/audit` route. Application logic strictly uses `INSERT` operations.

## 9. Verification
Verification traverses the entire chain from Genesis forward. For every event:
1. It confirms the `previous_hash` matches the previously computed `current_hash`.
2. It recalculates the `current_hash` and compares it to the stored `current_hash`.

## 10. Tamper Detection
- **Payload/Timestamp/Type Modification**: Recalculating the `current_hash` will yield a mismatch against the stored `current_hash`.
- **Event Insertion/Deletion/Reordering**: The `previous_hash` link will break for subsequent events, causing an immediate verification failure.

## 11. Offline Export
The `/api/audit/export` endpoint provides a structured JSON dump containing all events and metadata required to re-verify the chain.

## 12. Independent Verification
A standalone Python script (`backend/audit/verify_chain.py`) exists to verify the JSON export. It depends only on standard Python libraries (`json`, `hashlib`), proving the chain's integrity offline.

## 13. Evidence Hash vs. Audit Hash
- **Evidence Hash**: Validates the physical integrity of binary evidence files.
- **Audit Hash**: Validates the sequential integrity of the application's historical metadata.
Binary file contents are NOT hashed into the audit chain—only the metadata events (which themselves may contain file hashes).

## 14. Limitations
The system detects modifications via hash-chain verification, but as the database is locally hosted, a sophisticated attacker with direct raw PostgreSQL access could theoretically drop the table and recreate a new valid chain. The chain provides *tamper-evidence*, not *tamper-prevention*.

## 15. Why Blockchain is Not Required
Blockchain provides decentralized consensus, which is unnecessary for a localized, offline forensic workbench. The hash chain provides sufficient mathematical tamper-evidence for independent offline verification by a judge. Future iterations could notarize periodic chain heads to an external blockchain, but it is not required for the core model.
