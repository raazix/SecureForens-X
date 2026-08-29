# Analysis Pipeline Hardening (Phase 21)

## Overview
Phase 21 introduces significant hardening to the analytical pipeline of SecureForens-X. It ensures forensic correctness, determinism, performance, failure isolation, and provenance tracking across the entire analysis lifecycle.

## Pipeline Architecture
The analysis pipeline executes synchronously within a Celery task but is monitored asynchronously by the frontend. The stages are strictly sequential:
1. **Canonical Source Selection**: Resolves the highest-fidelity source available (`EVIDENCE_IMAGE` > `RAW_EVIDENCE`).
2. **Pre-scan Integrity Gate**: Ensures the source hash matches the registered acquisition/evidence hash before proceeding.
3. **Filesystem Detection & Analysis**: Parses NTFS (or other filesystems) for MFT records and data extents.
4. **Signature Scan (Carving)**: Scans for raw byte signatures (JPEG, PNG, PDF, etc.).
5. **Candidate Merging & Deduplication**: Merges findings from both filesystem and signature scanning using a deterministic deduplication key based on `evidence_id`, physical offset, logical offset, and file format.
6. **Confidence Scoring**: Assigns a deterministic, algorithmic confidence score based on structural and filesystem metadata.
7. **Final Integrity Check**: Ensures the source was not mutated during analysis.

## Key Hardening Features

### 1. Canonical Source Resolution
The pipeline explicitly resolves the source and logs it to the `ScanJob` model:
- `source_type`: `EVIDENCE_IMAGE` or `RAW_EVIDENCE`.
- `evidence_image_id`: Foreign key reference.
- `source_size`: Target length in bytes.
- `source_path`: The physical location analyzed.

### 2. Deterministic Deduplication
Multiple discovery methods (e.g., MFT parse vs raw signature scan) will often find the same artifact.
- Instead of creating duplicates, the system generates a deterministic `deduplication_key` using a SHA-256 hash of `(evidence_id, physical_offset, logical_offset, format)`.
- The database enforces a `UniqueConstraint('scan_job_id', 'deduplication_key')`.

### 3. Explainable Confidence Scoring
Confidence scores are no longer heuristic. They are strictly calculated based on the presence of validation criteria:
- Valid signature (+60%)
- Structural validation pass (+20%)
- Valid filesystem MFT entry (+90% baseline)
The reason is stringified and saved to the candidate for explainability.

### 4. Malformed Input Safety
All operations on the NTFS driver are wrapped in `try-except` blocks. In the event of catastrophic parser failure (invalid runlists, out-of-bounds reads), the error is caught, an audit event is emitted, and the pipeline continues to the signature scanning phase safely.

### 5. Resource Limits
- `MAX_CANDIDATES`: Limited to 100,000 per scan. If exceeded, the results are truncated and a `RESOURCE_LIMIT_EXCEEDED` audit event is emitted.
- **Celery Limits**: `soft_time_limit=3600` and `time_limit=3700` are applied to the `execute_scan` task to prevent infinite loops.

## Audit and Provenance
The pipeline writes sequentially-ordered events to the cryptographic audit chain:
- `SCAN_STARTED`
- `SOURCE_INTEGRITY_VERIFIED`
- `FILESYSTEM_DETECTION_STARTED`
- `FILESYSTEM_IDENTIFIED`
- `FILESYSTEM_ANALYSIS_STARTED`
- `FILESYSTEM_ANALYSIS_COMPLETED`
- `SIGNATURE_SCAN_STARTED`
- `CANDIDATES_MERGED`
- `CANDIDATE_CREATED`
- `SCAN_COMPLETED` / `SCAN_FAILED`
