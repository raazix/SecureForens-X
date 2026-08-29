# Windows Device Inventory & Safety Engine

This document outlines the design and operation of the Phase 4 Windows Device Inventory and Safety Engine.

## 1. How Windows Device Discovery Works
The `WindowsDeviceInventory` module leverages safe, native, and read-only PowerShell commands to query system hardware without requiring third-party low-level disk access libraries. 
It uses `Get-PhysicalDisk`, `Get-Partition`, and `Get-Volume` via a `subprocess.Popen` call to ensure isolation and safety.

## 2. What Information is Collected
- **Physical Identifiers**: `DeviceId`, `SerialNumber`
- **Device Details**: `Model` (`FriendlyName`), `Manufacturer`, `Capacity` (`Size`)
- **Connection Details**: `BusType`, `MediaType`
- **Volume Details**: `DriveLetter`, `FileSystemType`

## 3. How System Disks are Detected
A disk is flagged as `is_system_disk` or `CRITICAL` if:
- A partition mapping to the `C:` drive resides on it.
- A partition is marked as `IsSystem=True` by Windows.
- It contains `EFI` or `RECOVERY` partition types.
- The underlying `OperationalStatus` marks it as system-essential.

## 4. How Risk is Calculated
Risk classification is fully deterministic (no arbitrary scoring algorithms):
- **CRITICAL**: The disk contains a Windows system volume, boot sector, EFI, or Recovery partition. Sanitization is strictly blocked.
- **MEDIUM**: An internal fixed disk that isn't the primary OS disk, but still requires care.
- **LOW**: An external removable device (e.g., USB flash drive) containing no system-critical partitions.
- **UNKNOWN**: The device lacks sufficient identifying metadata (missing both Serial and Model).

## 5. How Device Identity is Represented
Device identity is captured at a point in time using the `DeviceIdentitySnapshot` struct. It contains serial number, model, capacity, and bus type.

## 6. How Snapshot A/B Comparison Works
The `compare_device_identity` function evaluates two snapshots to return `MATCH`, `MISMATCH`, or `INSUFFICIENT_DATA`:
- If both have `serial_number`, they must match exactly.
- If serials are absent, it falls back to a strict combination of `model` + `capacity` + `bus_type`.
- If critical data is missing entirely, it returns `INSUFFICIENT_DATA` to prevent false positives.

## 7. What Information May be Unavailable
Windows may not expose serial numbers for all USB adapters or SD cards. In these cases, serial number is `null` and fallback identity matching is used. Filesystems are only available if the volume is mounted and recognized by Windows.

## 8. Why Drive Letters are Not Sufficient
Drive letters (e.g., `D:`) are entirely logical and dynamic. A USB drive can be `D:` today and `E:` tomorrow. Furthermore, physical sanitization targets physical disks, not logical volumes. Relying on drive letters for hardware sanitization is dangerous.

## 9. Safety Limitations
- **Read-Only API**: The PowerShell scripts executed by this engine are strictly non-destructive inspection commands.
- **No Physical Handles**: The Python code never opens a raw `\\.\PhysicalDriveX` file handle with write permissions.
- **Sanitization Blocked**: The `CRITICAL` risk designation natively blocks the frontend and backend from allowing hardware wipe commands.
