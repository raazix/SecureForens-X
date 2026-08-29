# Execution Safety & Control Framework (Phase 5)

This document outlines the safety architecture and execution boundaries designed to strictly protect physical storage devices from unintended hardware sanitization or destruction.

## 1. Execution Modes

The framework operates under centralized execution modes:

- **INVENTORY_MODE**: Read-only device discovery and hardware enumeration. No state mutations occur.
- **ANALYSIS_MODE**: Read-only forensic analysis, artifact carving, and metadata extraction.
- **DEMO_MODE**: Allowed to simulate execution steps, create jobs, and advance the state machine against controlled targets without invoking destructive system calls.
- **HARDWARE_SANITIZATION_MODE**: The actual mode required to execute physical erasure. **Currently blocked at the backend level.**

## 2. The Safety Gate

All execution requests pass through a centralized `SafetyGate`. The gate deterministically blocks any operations on targets that pose a systemic risk to the host.

### Hard Blocking Rules
A physical device is immediately blocked from sanitization if it triggers any of the following conditions:
- **System Disk**: A partition mapping to the `C:` drive resides on it.
- **Boot Disk**: Contains EFI or system reserve partitions.
- **Active System Volume**: Marked as `IsSystem=True` by the OS.
- **Identity Mismatch**: Snapshot B (preflight) does not match Snapshot A (job creation).
- **Insufficient Data**: The device lacks enough identity fields (e.g., missing both Serial and Model) to guarantee continuous identification.
- **Execution Mode Mismatch**: Attempting to execute hardware sanitization while the execution mode is disabled.

## 3. Two-Snapshot Safety Model

To prevent race conditions, drive swapping, or mounting errors between job creation and execution, the system employs a two-snapshot verification process.

- **Snapshot A**: Captured at the exact moment a `SanitizationJob` is created.
- **Snapshot B**: Captured at the exact moment the `preflight` endpoint is called, immediately prior to execution.

Both snapshots capture the `DeviceIdentitySnapshot`: `serial_number`, `model`, `capacity`, and `bus_type`. 

### Identity Strength

The `compare_device_identity()` function evaluates the strength of the match:
- **STRONG_MATCH**: Both snapshots possess a valid serial number and they match exactly.
- **COMPOSITE_MATCH**: Serial numbers are absent, but the `model`, `capacity`, and `bus_type` match exactly.
- **MISMATCH**: A contradictory identifier was found (e.g., different serial numbers).
- **INSUFFICIENT_DATA**: Critical identifiers were absent on one or both snapshots.

## 4. Preflight & Execution Backend Enforcement

**CRITICAL PRINCIPLE**: The frontend React application **NEVER** makes safety decisions.

Even if a malicious user manually sends a `POST /api/sanitization-jobs/{job_id}/execute` request for the `C:` drive, the backend independently enforces safety:

1. It verifies the job exists and is in `AWAITING_CONFIRMATION` or `IDENTITY_RECHECKING` state.
2. It verifies the current execution mode allows the operation.
3. The preflight check forcefully re-runs the `SafetyGate`.
4. It forcefully captures Snapshot B and executes the identity comparison natively.

If any of these constraints fail, the operation status is shifted to `BLOCKED` or `IDENTITY_MISMATCH` and the API responds with a 422/400 error.

## 5. Demo Execution

To allow UI and workflow testing during prototyping without touching hardware, `DEMO_MODE` execution pushes the job state to `COMPLETED` immediately, skipping physical disk writes entirely.

## 6. Threat Model

By moving all risk evaluation, snapshot generation, and constraint enforcement to the backend `SafetyGate`, we eliminate risks posed by:
- Stale frontend state (UI showing a removed USB drive).
- Client-side manipulation (changing payload flags).
- Race conditions (USB unplugged and different USB plugged in before clicking 'Execute'). 
- Accidental C: drive selection.
