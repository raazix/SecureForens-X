# Forensic Case Export & Reporting Architecture

## 1. Overview
The Case Export architecture enables investigators to generate offline-verifiable, deterministic cryptographic packages of forensic case data without modifying the source evidence.

## 2. Export Types
- **Metadata Only (Default)**: Contains case definition, generated evidence intelligence, agent metadata, scan job summaries, and audit logs.
- **Full Evidence**: Contains all the above plus the actual forensic evidence data files, providing a complete package for external ingestion.

## 3. Storage Strategy
All generated exports are packaged as standard ZIP files and stored using the existing `StorageProvider` architecture (S3/WORM-ready or local immutable storage).
The structure of an export within the storage provider is:
`organization/<org_id>/case/<case_id>/exports/<export_id>/export.zip`

## 4. Deterministic Manifest & Hashes
Upon gathering all case metadata and evidence artifacts, the export system produces a strictly ordered JSON manifest using `sort_keys=True` and no indentation. This deterministic JSON is then hashed via SHA-256. This ensures identical forensic case states produce identical export hashes, preserving cryptographically verifiable continuity.

## 5. Security & Isolation
- **RBAC**: Only users with the `INVESTIGATOR` role can generate or download case exports.
- **Organization Isolation**: Investigators can only generate exports for cases belonging to their own organization. Attempting to export cases from other organizations yields a `404 Not Found`.
- **Filesystem Paths**: The system strictly abstains from absolute OS path concatenation and solely utilizes the `StorageProvider` abstraction for IO. No destructive operations (`shutil`, `os.remove`, etc.) are used.

## 6. Offline Verification
The generated export bundle can be validated using a provided Python script (`verify_export.py`), which checks the structural integrity of the ZIP file, reconstructs the deterministic manifest hash, and validates the cryptographic audit chain.
