# Forensic Signature Scanner (Phase 8)

This document outlines the architecture, capabilities, and constraints of the read-only signature scanner used to detect artifact candidates within the SecureForens-X evidence directory.

## 1. Scanner Architecture
The Phase 8 scanner is a lightweight, read-only analytical tool. It streams forensic evidence in fixed-size chunks (65,536 bytes) with an overlapping buffer to detect file signatures, ensuring low memory usage and accurate boundary-spanning detection. 

The scanner logic explicitly operates separately from the final recovery phase. Detected signatures are treated strictly as **Artifact Candidates**, requiring further processing for extraction or reconstruction.

## 2. Supported Formats and Signatures
The current scanner supports P0 detection of the following formats through explicit byte-level signatures:

- **JPEG**: `FF D8 FF`
- **PNG**: `89 50 4E 47 0D 0A 1A 0A`
- **PDF**: `%PDF-`
- **ZIP**: `50 4B 03 04` (and `05 06`, `07 08` variants)

## 3. Structural Validation & Classification
While a signature provides a high probability of a file's existence, the scanner employs lightweight structural validation to distinguish basic file containers from specific document types.

### DOCX and XLSX Classification
Both DOCX and XLSX files are ZIP archives. When a ZIP signature is detected, the scanner performs a localized forward read to check the central directory or local file headers.
- If `word/` and `[Content_Types].xml` are found, the ZIP candidate is structurally classified as **DOCX**.
- If `xl/` and `[Content_Types].xml` are found, the ZIP candidate is structurally classified as **XLSX**.

## 4. Confidence Scoring Model
The scanner calculates a deterministic confidence score (0.0 to 1.0) and assigns a readable tier (`LOW`, `MEDIUM`, `HIGH`, `VERY_HIGH`). 
- **Base Score**: A valid signature generates a base score (e.g., 0.7 for strong signatures like PNG, 0.5 for generic ZIPs).
- **Structural Bump**: Successful structural validation (e.g., finding the `word/` folder in a ZIP) bumps the confidence score to 0.9 or 0.95.

Every artifact candidate record includes a human-readable `reason` list explaining the score.

## 5. False Positives & Deduplication
To manage false positives naturally found in large datasets, the scanner does not treat every signature as a recovered file. Bare signatures without structural validation are marked as `CANDIDATE` rather than `STRUCTURALLY_VALID`. 

Duplicate detection is enforced logically by tracking the combination of `evidence_id`, `source_offset`, and `signature`.

## 6. Evidence Integrity & Read-Only Guarantee
To comply with strict forensic constraints:
1. **Pre-Scan Validation**: The source evidence SHA-256 hash is recalculated and compared against the stored hash before scanning begins. A mismatch halts the scan (`INTEGRITY_FAILED`).
2. **Post-Scan Validation**: The hash is verified again after the scan completes to guarantee no writes occurred during processing.
3. **Output Separation**: Artifact candidates are stored only in the PostgreSQL database. No files are extracted or written into the `demo/evidence/` directory.

## 7. Current Limitations & Future Phases
Phase 8 does **not** implement file extraction, fragmented file carving, or physical disk access. It serves exclusively as the detection and classification engine. The extraction of complete files into `demo/forensic_output/` will be handled in subsequent reconstruction phases.
