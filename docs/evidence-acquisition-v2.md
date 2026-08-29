# Evidence Acquisition Architecture V2

## Overview
V2 transitions from synthetic demo evidence to proper forensic acquisition workflows. The system will support cryptographically verified, read-only acquisition from block devices into standard forensic image formats.

## Supported Formats
1. **RAW/DD:** Bit-for-bit uncompressed sector copies.
2. **E01 (EnCase Image Format):** Industry standard, supports compression, embedded hashes, and metadata.
3. **AFF4 (Advanced Forensic Format):** Modern, highly scalable, open-source format optimized for fast network streaming.

## Acquisition Architecture

### 1. The Local Agent (Target Device)
- Deployed to the target machine via read-only USB or PXE boot.
- Queries physical disks. Evaluates hardware safety blocks (e.g., system disk protection).
- Opens the physical device handle (`\\.\PhysicalDriveX` or `/dev/sdX`) in strictly **READ-ONLY** mode.

### 2. Streaming Acquisition
- The Agent reads the device in chunks.
- Computes inline SHA-256 and MD5 hashes concurrently.
- Streams the compressed chunks (AFF4/E01) over a secure TLS tunnel to the Backend Evidence Store.

### 3. Backend Ingestion & Immutable Storage
- Receives the stream, verifies the chunk hashes in real-time.
- Stores the final forensic image in an immutable Object Store (S3 with Object Lock or WORM NAS).
- Records the absolute Acquisition Hash and metadata in the PostgreSQL Case Database.
- Fires an Audit Event: `EVIDENCE_ACQUIRED`.

## Hardware Sanitization & Destruction
- Will remain an explicitly decoupled, two-person authorized workflow. 
- Acquisition is fundamentally read-only and non-destructive.
- The `windows_agent` will not be granted write permissions during standard acquisition workflows.
