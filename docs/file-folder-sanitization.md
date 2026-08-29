# File & Folder Sanitization (Phase 6)

This document outlines the architecture, constraints, and implementation of the File & Folder logical sanitization capability within the SecureForens-X prototype.

## 1. Scope and Objective
The File & Folder Eraser provides targeted logical erasure of specific files or directories. Because SecureForens-X is a functional prototype built for a demonstration environment, this feature explicitly avoids raw physical disk access, partition modifications, or irreversible hardware destruction.

## 2. Demo-Root Restriction
To prevent accidental data loss on the host machine, the backend explicitly restricts all sanitization operations to a controlled demonstration directory:
`[PROJECT_ROOT]/demo/sanitization_targets/`

Any file or folder located outside of this canonical path is definitively blocked by the `FileSanitizer` module, irrespective of frontend inputs or execution modes.

## 3. Path Safety & System Protection
The system ensures robust defense-in-depth against malicious input:
- **Canonicalization**: All incoming paths are fully resolved to absolute, canonical paths.
- **Path Traversal**: `../` and relative directory tricks are neutralized during resolution.
- **System Defense**: Even if the demo root were misconfigured, an explicit blocklist exists for OS-critical directories (e.g., `C:\Windows`, `C:\Program Files`).
- **Symlink Protection**: Traversal logic explicitly ignores symbolic links pointing outside the allowed root during folder analysis.

## 4. Sanitization Method
The prototype utilizes `DEMO_LOGICAL_ERASURE`.
- For files: standard `os.unlink()`
- For directories: `shutil.rmtree()`

**Important Note:** The current method is a logical file-system deletion. No sector-level overwriting (e.g., DoD 5220.22-M) is performed in the Python backend.

## 5. Verification & Assurance Limitations
After `DEMO_LOGICAL_ERASURE`, the backend verifies the target's absence from the file system.
- **Operation Status**: `COMPLETED`
- **Verification Result**: `PASSED`
- **Assurance Level**: `LIMITED`

**Why physical erasure is not claimed:**
Because logical deletion only unlinks the metadata pointer in NTFS/FAT32 file systems, the underlying blocks are not overwritten. Consequently, the data may still be fully recoverable using forensic carving techniques. True unrecoverability requires low-level hardware write access, which is explicitly prohibited in this prototype to ensure participant safety.

## 6. Audit Events
The system captures critical state transitions in the PostgreSQL database for future cryptographic verification:
- `FILE_TARGET_ANALYZED` (via the `/analyze` endpoint)
- `FILE_SANITIZATION_CREATED` (Snapshot A, `AWAITING_CONFIRMATION`)
- `FILE_SANITIZATION_STARTED` (Snapshot B, execution commenced)
- `FILE_SANITIZATION_COMPLETED` (Execution finished successfully)
- `FILE_SANITIZATION_VERIFIED` (Target absence confirmed)
- `FILE_SANITIZATION_BLOCKED` (Safety violation)

## 7. Security Model Summary
- **Backend Enforced**: The frontend React app handles visualization only. The FastAPI backend `FileSanitizer` is the ultimate arbiter of safety.
- **Immutable Pre-Operation Verification**: Target parameters (path, size, hash) are captured and bound to the `SanitizationJob` UUID before user confirmation.
- **Fail-Safe Default**: If any path validation or file existence check throws an unexpected error, the operation defaults to `BLOCKED`.
