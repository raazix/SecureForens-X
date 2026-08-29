# Fragment-Aware Artifact Reconstruction (Phase 9)

This document outlines the architecture, capabilities, and constraints of the forensic artifact reconstruction engine used to transition Artifact Candidates into Recovered Files.

## 1. Candidate vs. Recovered File
The SecureForens-X pipeline explicitly separates detection from recovery to maintain forensic integrity:
- **Artifact Candidate**: A structured record indicating that a known file signature was detected at a specific byte offset. This does *not* imply the file can be extracted.
- **Recovered File**: A validated, extracted payload that has successfully passed structural assembly, formatting verification, and output hashing.

## 2. Fragment Discovery & Compatibility
When reconstruction is requested, the engine attempts to establish a logical fragment sequence.
- **Discovery**: The engine reads forward from the candidate's source offset, searching for expected file structures or termination sequences.
- **Compatibility**: Fragments are evaluated based on format constraints. For example, a JPEG stream must not contain impossible marker sequences. A candidate is only built if the fragments form a structurally logical file.

## 3. Reconstruction Process & Supported Formats
The engine streams valid fragments into an assembled candidate in memory (or directly to disk for large files). 
- **JPEG**: Searches for `FF D9`. If found, extracts the contiguous block. If missing, attempts partial block extraction.
- **PNG**: Requires the `IEND` chunk. If missing, reconstruction explicitly FAILS to prevent corrupt image claims.
- **PDF**: Searches for `%%EOF`. If found, validates the PDF header and extracts. If missing, allows partial recovery.

## 4. Confidence Scoring & Explainability
Final reconstruction confidence uses deterministic logical scoring:
- **0.90–1.00 (VERY HIGH)**: Valid header, compatible continuation, expected end marker, valid structure.
- **0.70–0.89 (HIGH)**: Valid header, compatible continuation, structural validation passed (but perhaps minor corruption).
- **0.40–0.69 (MEDIUM)**: Missing end marker (Partial Recovery).
- **0.00–0.39 (LOW)**: Fragment incompatibility.

Every reconstruction attempt outputs a human-readable `reason` list (e.g., `"Valid JPEG header; Compatible continuation; Valid JPEG end marker"`).

## 5. Provenance & Integrity
- **Provenance**: Every `RecoveredFile` maintains a direct link (`source_candidate_id` and `source_fragments` JSON metadata) showing exactly which bytes from the original evidence were used.
- **Source Integrity**: The engine strictly enforces read-only operations. The evidence SHA-256 hash is validated both before and after reconstruction to guarantee zero tampering.
- **Output Integrity**: The newly extracted file in `demo/forensic_output/` is immediately hashed to freeze its state.

## 6. Limitations
This is a prototype implementation prioritizing explainability and deterministic logic over universal file carving. It currently assumes contiguous internal structures for the primary chunks and does not perform deep statistical gap-filling (anti-hallucination rule).
