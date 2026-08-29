# Forensic Evidence Registration & Integrity (Phase 7)

This document outlines the architecture, constraints, and mechanisms for registering and maintaining the integrity of forensic evidence within the SecureForens-X prototype.

## 1. Scope & Constraints
Phase 7 establishes the foundation for forensic processing by ensuring all evidence is securely registered, immutably hashed, and protected against unauthorized modifications before any analysis begins.

- **No physical device access**: Live acquisition is simulated using synthetic files and directories.
- **No data alteration**: The original evidence files are treated as strictly read-only.
- **Output separation**: Any output generated from evidence is placed in a separate directory (`demo/forensic_output/`).

## 2. Evidence Root & Path Safety
To protect the host system, all registered evidence must reside within the strict confines of the prototype's demonstration evidence directory:
`[PROJECT_ROOT]/demo/evidence/`

### Path Validations
- Absolute paths are canonicalized (`Path.resolve()`).
- Traversal attempts (`../`) and symbolic link escapes outside the root are strictly rejected.
- Windows-specific protected directories (`C:\Windows`, `C:\Program Files`) are globally blocked to prevent system contamination.

## 3. SHA-256 Hashing Implementation
To provide mathematical certainty of data integrity, the system employs **streaming SHA-256 hashing**.

### Why Streaming?
Instead of loading entire files into memory, the backend reads files in fixed-size chunks (e.g., 64KB). This guarantees that even significantly large forensic artifacts will not cause out-of-memory errors on the server.

### Directory Hashing
For directories, a deterministic hashing scheme is used. The system recursively discovers all files, sorts them by relative path, and streams their content sequentially into a single SHA-256 context.

## 4. Evidence Integrity Lifecycle
Evidence must be registered before scanning can occur. The system tracks the lifecycle of evidence via the `acquisition_status` field.

- `READY_FOR_ANALYSIS`: The file was safely located, its metadata was captured, and its SHA-256 hash was generated.
- `INTEGRITY_FAILED`: A verification check found that the observed SHA-256 hash no longer matches the expected hash stored during registration.

## 5. Verification Mechanism
Before any scan job is created, or at any time via user request, the backend can re-evaluate the SHA-256 hash of the source file.

1. **MATCH**: The observed hash matches the registered hash. Evidence is pristine.
2. **MISMATCH**: The observed hash differs. The evidence has been tampered with or corrupted. The status drops to `INTEGRITY_FAILED` and all subsequent scanning is blocked.

## 6. Case & Scan Job Relationship
- **Forensic Case**: Evidence must be attached to a specific `ForensicCase` (via `case_id`).
- **Scan Job**: A `ScanJob` can only be scheduled for evidence that holds a `READY_FOR_ANALYSIS` status. Scan jobs are instantiated in a `CREATED` state and wait for execution processing.

## 7. Future Processing & Output Separation
Future phases will implement file carving and scanning. To honor the read-only guarantee of the evidence directory, all carving output, recovery candidates, and reports will be saved exclusively in:
`[PROJECT_ROOT]/demo/forensic_output/`
