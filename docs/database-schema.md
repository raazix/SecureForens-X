# SecureForens-X Database Schema

This document details the PostgreSQL schema designed for the SecureForens-X platform in Phase 2.

## 1. Entity List
- `devices`
- `forensic_cases`
- `evidence`
- `scan_jobs`
- `recovered_files`
- `sanitization_jobs`
- `verification_results`
- `audit_logs`
- `certificates`

## 2. Purpose of Each Entity
- **devices**: Represents physical or logical storage targets subject to scanning or sanitization.
- **forensic_cases**: Logical grouping of evidence and investigations for a specific operation.
- **evidence**: Represents a forensic source, associated with a case and a source device.
- **scan_jobs**: Tracks the state machine and configuration of a forensic carving/scanning process.
- **recovered_files**: Represents individual forensic artifacts recovered during a scan job.
- **sanitization_jobs**: Tracks the state machine, method, and results of a secure wipe process.
- **verification_results**: Stores independent verification observations for sanitization and other operations.
- **audit_logs**: Immutable ledger of operations, supporting a cryptographic hash chain.
- **certificates**: Represents the generated certificates of sanitization, linking to audit roots.

## 3. Relationships & 9. Provenance Chain
The schema relies heavily on structured relationships to guarantee provenance tracking.

**Forensics Provenance:**
`devices` -> `forensic_cases` -> `evidence` -> `scan_jobs` -> `recovered_files`

**Sanitization Provenance:**
`devices` -> `sanitization_jobs` -> `verification_results` -> `certificates` -> `audit_logs`

## 4. Important Fields & 5. Foreign Keys
- **devices**: `id` (UUID), `device_id` (String), `serial_number`, `physical_disk_identity`.
- **forensic_cases**: `id` (UUID), `case_id` (String), `device_id` (FK -> devices.id).
- **evidence**: `id` (UUID), `case_id` (FK -> forensic_cases.id), `source_device_id` (FK -> devices.id), `sha256`, `storage_path`.
- **scan_jobs**: `id` (UUID), `scan_job_id` (String), `evidence_id` (FK -> evidence.id), `status`.
- **recovered_files**: `id` (UUID), `scan_job_id` (FK -> scan_jobs.id), `case_id` (FK -> forensic_cases.id), `sha256`, `storage_path`.
- **sanitization_jobs**: `id` (UUID), `sanitization_job_id` (String), `device_id` (FK -> devices.id), `operation_status`.
- **verification_results**: `id` (UUID), `sanitization_job_id` (FK -> sanitization_jobs.id).
- **audit_logs**: `id` (UUID), `case_id` (FK -> forensic_cases.id), `device_id` (FK -> devices.id), `previous_hash`, `current_hash`.
- **certificates**: `id` (UUID), `sanitization_job_id` (FK -> sanitization_jobs.id), `device_id` (FK -> devices.id).

## 6. Indexes
Indexes are implemented on high-frequency query targets and foreign keys to ensure performance:
- `devices.serial_number`
- `devices.physical_disk_identity`
- `forensic_cases.case_id`
- `evidence.case_id`
- `scan_jobs.evidence_id`
- `recovered_files.scan_job_id`
- `sanitization_jobs.device_id`
- `verification_results.sanitization_job_id`
- `audit_logs.timestamp`
- `certificates.sanitization_job_id`

## 7. What is stored in PostgreSQL
PostgreSQL acts purely as the **system of record for structured metadata**. It stores:
- Provenance linkages (IDs and Foreign Keys).
- Hashes and cryptographic signatures (SHA-256).
- Audit trail events.
- Job state machine progress (CREATED, SCANNING, COMPLETED, etc.).
- Metadata associated with devices, evidence, and recovered files.

## 8. What remains on filesystem
The database does **NOT** store binary data. The controlled filesystem exclusively stores:
- Entire forensic disk images.
- Raw device contents.
- Recovered binary files (artifacts).
- Confidential evidence files.
- Generated PDF Certificates (the DB stores the `file_path`).

## 10. Security Considerations
- The schema uses UUIDs for internal primary keys to prevent enumeration.
- Cryptographic hash fields are separated for audit logs to support independent external validation (hash chaining).
- Evidence and recovered files strictly use path referencing; no binary bloat can compromise database performance or confidentiality.
- Timezone-aware timestamps (`TIMESTAMP WITH TIME ZONE`) are strictly enforced for reliable forensic timestamping.
