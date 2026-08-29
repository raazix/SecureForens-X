# Phase 25 — Cross-Platform Forensic Device Agent Architecture

This document describes the design and security model of the SecureForens-X Device Agent architecture introduced in Phase 25.

## Architecture

### `DeviceAgent` Abstraction
The core of the architecture is the `DeviceAgent` abstract interface (`backend/agents/base.py`). It defines the contract for any platform-specific agent to interact with the forensic engine. It mandates the implementation of:
- `identify()`
- `get_capabilities()`
- `list_devices()`
- `get_device_metadata()`
- `open_read_only()`
- `close()`

This abstraction explicitly removes all destructive operations from the contract.

### `WindowsDeviceAgent`
The `WindowsDeviceAgent` (`backend/agents/windows.py`) wraps the Windows-specific device enumeration tools (PowerShell inventory) and enforces read-only access. It strictly uses binary read mode (`rb`) when opening `\\.\PhysicalDriveX` paths and natively rejects requests to access logical volumes (like `C:`) for raw acquisition to prevent system destabilization.

### `SyntheticAgent`
The `SyntheticAgent` (`backend/agents/synthetic.py`) is used exclusively for testing, CI/CD, and deterministic end-to-end validation. It simulates a raw 18MB forensic image purely in memory without ever touching physical hardware.

### `AgentEvidenceSource`
The `AgentEvidenceSource` (`backend/forensic_engine/acquisition/agent_source.py`) adapts a `DeviceAgent` to the existing `EvidenceSource` contract used by the Celery worker pipeline. It ensures data is streamed sequentially in bounded chunks (64KB default) and calculates SHA-256 and MD5 hashes concurrently during the stream.

## Security

### Read-Only Guarantees
All device acquisition occurs through `open_read_only()`. Write operations are syntactically and structurally impossible through the `DeviceAgent` interface. Any attempt to write or format a drive will fail natively because handles are obtained without write permissions.

### SafetyGate
The `SafetyGate` evaluate function continues to apply during inventory discovery, blocking paths that contain system installations or active boot partitions.

### Organization Isolation & RBAC
Agents belong to a specific `organization_id`. API endpoints enforce that users can only enumerate, inspect, and acquire devices from agents within their organization. Cross-organization enumeration returns a `404 Not Found` to prevent metadata leakage (anti-enumeration behavior).
- **ADMIN**: Can register agents and initiate acquisition.
- **INVESTIGATOR**: Can initiate acquisition and inspect agents.
- **REVIEWER / AUDITOR**: Can only view read-only metadata and acquisition jobs.

### Shell Injection Resistance
The Windows agent relies on the existing `WindowsDeviceInventory`, which strictly uses `shell=False` and list-based subprocess arguments.

### Physical Disk Restrictions
Direct `open("C:", "rb")` is explicitly rejected. Physical access requires `\\.\PhysicalDrive` paths, which require elevated privileges on Windows.

## Acquisition Flow

The remote acquisition process guarantees the following conceptual safety flow:

1. **USER AUTHORIZATION**: Token verified, user role checked.
2. **ORGANIZATION CHECK**: Agent's org matches user's org.
3. **AGENT CHECK**: Agent is ONLINE.
4. **DEVICE CHECK**: Device exists on agent.
5. **READ-ONLY CHECK**: Agent supports `READ_ONLY_DEVICE_ACCESS`.
6. **ACQUISITION**: Bounded stream over `AgentEvidenceSource`.
7. **HASH VERIFICATION**: Source hashes and Output hashes calculated and compared.
8. **STORAGE VERIFICATION**: `StorageProvider.verify()` ensures immutability.
9. **AUDIT**: Cryptographic events appended to the ledger.
10. **CERTIFICATE**: A tamper-evident JSON certificate is created.

If any stage fails, the process aborts and the `AcquisitionJob` is marked as `FAILED`. An acquisition can never become `VERIFIED` without passing the entire pipeline.

## Provenance Chain

The architecture maintains strict provenance mapping across the system:
`Organization` → `Case` → `Evidence` → `Agent` → `Device` → `AcquisitionJob` → `EvidenceImage` → `ScanJob` → `ArtifactCandidate` → `RecoveredFile` → `Certificate`

## Failure Handling

- **Agent Offline**: Request is rejected at the API boundary with a 400 Bad Request.
- **Missing Device**: The agent throws a `ValueError` during the `open_read_only` phase, causing the acquisition task to fail deterministically.
- **Unauthorized Organization**: The API returns 404 (or 403 for registration) to prevent enumeration.
- **Unsupported Capability**: The API rejects acquisition with 400.
- **Stream Interruption / Hash Mismatch**: The Celery task aborts, the output hash mismatches, and the StorageProvider fails verification. The job is marked `FAILED`.

## Future Work

- **REAL HARDWARE WRITES ARE NOT IMPLEMENTED**.
- **PHYSICAL DISK DESTRUCTION IS NOT IMPLEMENTED**.
- **mTLS IS FUTURE WORK** for agent-to-server communication.
- **Linux/macOS agents** are future work.
- **S3/WORM** remains future infrastructure unless already implemented.
