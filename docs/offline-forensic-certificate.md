# Phase 12 - Offline Forensic Certificate & Verifiable Evidence Report

## Architecture

The SecureForens-X certificate system generates a cryptographically verifiable proof package that links an entire forensic workflow (case creation -> evidence registration -> scanning -> sanitization -> audit trail). 

Unlike traditional reporting which only produces a PDF, this system generates a JSON-based canonical manifest that can be verified independently without requiring the database, the backend, the React frontend, or any network connection.

### Core Components

1. **`generator.py`**
   - Retrieves case, evidence, scan, and reconstruction data.
   - Verifies the internal audit chain for consistency.
   - Extracts and canonically serializes the complete event log for the specific case.
   - Constructs a deterministic `certificate.json` containing metadata and hashes of evidence.
   - Exports all components to `demo/certificates/CERT-<uuid>/`.

2. **`verify_certificate.py`**
   - A standalone Python script with *zero external dependencies* (no `pip install` required, uses standard library only).
   - Reads `certificate.json`, `manifest.json`, and `audit_chain.json`.
   - Re-hashes the canonical structures to ensure integrity.
   - Iterates the `audit_chain.json` offline, validating every `previous_hash` to `current_hash` link.
   - Returns `[PASS] CERTIFICATE VALID` or `[FAIL] CERTIFICATE INVALID` with the specific tamper reason.

3. **`models.py` Updates**
   - The `Certificate` model was extended to store the `audit_chain_hash`, `evidence_hash`, and a canonical string output path.
   - All components are tied to a `Case` and `SanitizationJob`.

4. **Frontend Integration**
   - Users can generate certificates from the Case Workspace (under Evidence).
   - The new **Certificates Tab** displays all generated proofs.
   - In the frontend, clicking `VERIFY` triggers an API route that shells out to `verify_certificate.py` locally and parses its output, visually displaying a pass/fail banner to demonstrate the standalone capabilities of the verifier.

## Cryptographic Guarantees

The package guarantees that:
- The evidence was not modified post-registration (Evidence Hash matches).
- No audit events were fabricated, reordered, or deleted (Audit Chain is intact).
- The certificate itself was not modified (Certificate Hash matches canonical serialization).
- The report generation timestamp is immutable.

This satisfies the project's strict requirement for an offline, verifiable evidence chain without blockchains.
