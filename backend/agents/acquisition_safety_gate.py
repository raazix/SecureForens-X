r"""
acquisition_safety_gate.py

Explicit safety gate that must be passed before ANY device open for acquisition.
This is a hard-block, not a warning. If it raises, the acquisition MUST NOT proceed.

Rules (deterministic, no side effects):
1. Never acquire the system disk (C:\ or has_system_volume)
2. Never acquire a boot disk (has_efi_partition)
3. Never acquire an offline device
4. Never acquire a CRITICAL-risk device
5. Acquisition target must have a non-zero capacity
6. Drive letters must not include C:
"""

from typing import Dict, Any


class AcquisitionSafetyViolation(ValueError):
    """Raised when a device fails the acquisition safety gate. Never retriable."""
    pass


def check_acquisition_safety(device_metadata: Dict[str, Any]) -> None:
    """
    Validates that a device is safe for read-only acquisition.
    Raises AcquisitionSafetyViolation if any rule is violated.
    This function has NO side effects — pure validation only.
    """
    violations = []

    if device_metadata.get("is_system_disk"):
        violations.append("SYSTEM_DISK: Device contains the active Windows system volume")

    if device_metadata.get("is_boot_disk"):
        violations.append("BOOT_DISK: Device contains EFI or boot partitions")

    if device_metadata.get("status") == "OFFLINE":
        violations.append("DEVICE_OFFLINE: Device is in OFFLINE state")

    if device_metadata.get("safety_risk") == "CRITICAL":
        violations.append(f"CRITICAL_RISK: {device_metadata.get('safety_reason', 'Device flagged as critical')}")

    capacity = device_metadata.get("capacity_bytes", 0) or device_metadata.get("capacity", 0) or device_metadata.get("size", 0) or 0
    if capacity <= 0:
        violations.append("ZERO_CAPACITY: Device reports 0 bytes capacity")

    for letter in device_metadata.get("drive_letters", []):
        if str(letter).upper().startswith("C"):
            violations.append("SYSTEM_DRIVE_LETTER: Device contains the C: system drive")

    if violations:
        raise AcquisitionSafetyViolation(
            "Acquisition safety gate BLOCKED: " + " | ".join(violations)
        )