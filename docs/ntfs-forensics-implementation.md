# Phase 18: NTFS Filesystem-Aware Forensic Analysis

This document outlines the Phase 18 implementation of filesystem-aware forensic analysis within SecureForens-X. This feature complements the existing byte-signature carving by parsing filesystem metadata to identify active and deleted files, extract precise data runs, and merge this data with signature analysis for higher confidence reconstructions.

## Objective
Extend SecureForens-X beyond pure byte-signature carving by introducing a safe, read-only, filesystem-aware forensic analysis layer, starting strictly with **NTFS**.

## Architecture & Integration

The implementation follows the established `FilesystemDriver` interface and integrates seamlessly with the existing `ArtifactDetector` and asynchronous job infrastructure.

1.  **FilesystemDriver Interface**: A generic abstract base class defining `identify()`, `enumerate_files()`, and `get_file_extents()` methods.
2.  **NTFSDriver**: The concrete implementation for NTFS. It safely parses the boot sector to locate the Master File Table (MFT), parses MFT records (validating `FILE` signatures), decodes `FILE_NAME` and `STANDARD_INFORMATION` attributes, and securely unpacks `DATA` attributes (both resident and non-resident runlists).
3.  **ArtifactCandidate Storage**: Filesystem-derived findings are stored using the `ArtifactCandidate` model.
    -   `metadata_json`: Stores JSON metadata (e.g., `{"filesystem": "NTFS", "mft_record": 4, "status": "DELETED"}`).
    -   `filesystem_extents`: Stores JSON arrays of data extents mapping logical file offsets to physical disk boundaries (`[{"logical_offset": 0, "physical_offset": 40960, "length": 4096}]`).
4.  **Scanner Integration (`scanner.py`)**:
    -   First, the evidence file is identified against the `NTFSDriver`.
    -   If identified, the filesystem is enumerated. Each MFT entry is evaluated and added to a list of `candidates_data`.
    -   Second, the byte-signature carving (`detect_artifacts`) runs normally.
    -   **Merge Strategy**: If a carved signature candidate exactly matches the physical start offset of a filesystem candidate, the findings are merged. The filesystem candidate is retained and boosted to `VERY HIGH` confidence (0.99), effectively deduplicating the candidates while enriching the provenance data.

## NTFS Parsing Specifics
*   **Boot Sector**: Validates the `NTFS    ` OEM ID and extracts `cluster_size` (bytes per sector * sectors per cluster) and `mft_record_size`. It calculates the physical offset of the MFT using the `mft_cluster` value.
*   **MFT Records**: Reads records iteratively. Safely decodes attributes dynamically by following the attribute list up to the `0xFFFFFFFF` terminator.
*   **Attributes**:
    *   `0x10` (`STANDARD_INFORMATION`): Parsed to get temporal metadata.
    *   `0x30` (`FILE_NAME`): Parsed for the filename string (UTF-16LE).
    *   `0x80` (`DATA`): Handled conditionally based on the `non-resident` flag. Resident data sets physical offsets relative to the MFT record. Non-resident data triggers a runlist decoder.
*   **Runlist Decoder**: Decodes the compressed runlist structure (offset and length byte counts) to build physical mapping extents.

## Security & Reliability Constraints

1.  **Read-Only Execution**: The `NTFSDriver` strictly opens evidence files in read-only binary mode (`"rb"`). No disk modifications occur.
2.  **Safety Limits**: To prevent resource exhaustion from malformed images, parsing is restricted by arbitrary, safe limits (e.g., maximum MFT records processed, maximum loop iterations in runlist decoding).
3.  **Bounds Checking**: All memory read offsets are bounds-checked against the file size to avoid `struct.error` exceptions from out-of-bounds reads.
4.  **Audit V2 Integration**: Granular audit events are dispatched for filesystem identification (`FILESYSTEM_IDENTIFIED`), MFT analysis stages (`MFT_ANALYSIS_STARTED`), and deleted artifact discovery (`DELETED_ARTIFACT_IDENTIFIED`).
5.  **Backward Compatibility**: The SIH version and pure signature-based analysis are untouched. If the evidence is not a valid NTFS volume, the system falls back gracefully to standard carving.

## Future Phases
- Support for exFAT, FAT32, EXT4.
- Recovery of non-contiguous fragments (reconstruction phase enhancements using `filesystem_extents`).
