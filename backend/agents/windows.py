import platform
import os
import io
import stat
from typing import Dict, Any, List
from .base import DeviceAgent
from windows_agent.device_inventory import WindowsDeviceInventory
from windows_agent.safety_engine import SafetyGate, ExecutionMode


# Map low-level bus types to forensic device classes
_BUS_TO_DEVICE_TYPE = {
    "USB": "USB",
    "SATA": "HDD",
    "NVMe": "SSD",
    "SCSI": "HDD",
    "RAID": "HDD",
    "SAS": "HDD",
    "SD": "SD_CARD",
    "MMC": "SD_CARD",
    "VIRTUAL": "VIRTUAL",
    "UNKNOWN": "UNKNOWN",
}

class WindowsDeviceAgent(DeviceAgent):
    """
    Windows implementation of the DeviceAgent interface.
    Wraps existing inventory tools and enforces read-only operations natively.
    """

    def __init__(self, agent_id: str = "LOCAL-WIN-AGENT"):
        self.agent_id = agent_id
        self._inventory = WindowsDeviceInventory()
        self._open_handles = {}

    def identify(self) -> Dict[str, Any]:
        return {
            "agent_name": "Windows Device Agent",
            "agent_version": "2.0.0",
            "platform": platform.system()
        }

    def get_capabilities(self) -> Dict[str, bool]:
        is_windows = platform.system() == "Windows"
        return {
            "READ_ONLY_DEVICE_ACCESS": is_windows,
            "RAW_IMAGE_ACCESS": is_windows,
            "NTFS_ANALYSIS": is_windows,
            "SIGNATURE_CARVING": True,
            "HASH_STREAMING": True
        }

    def list_devices(self) -> List[Dict[str, Any]]:
        # This calls the existing PowerShell inventory which is strictly read-only and shell=False
        raw_devices = self._inventory.discover_devices()
        safe_devices = []

        for raw in raw_devices:
            # We filter through the SafetyGate in inventory mode just to get risk level
            safety_eval = SafetyGate.evaluate(raw, ExecutionMode.INVENTORY_MODE)
            bus_type = str(raw.get("bus_type", "UNKNOWN")).upper()
            device_type = _BUS_TO_DEVICE_TYPE.get(bus_type, "UNKNOWN")

            # Use media_type as secondary signal for HDD vs SSD
            media_type = str(raw.get("media_type", "")).upper()
            if device_type == "HDD" and "SSD" in media_type:
                device_type = "SSD"
            elif device_type == "HDD" and "HDD" in media_type:
                device_type = "HDD"

            # Safe serial: mask middle characters
            serial = raw.get("serial_number") or ""
            serial_safe = (serial[:4] + "***" + serial[-4:]) if len(serial) > 8 else "***"
            if not serial:
                serial_safe = "Unknown"

            filesystems = raw.get("filesystems", [])
            primary_fs = filesystems[0] if filesystems else "UNKNOWN"

            disk_num = raw.get("device_number", raw.get("physical_disk_identity", "0"))
            safe_device_id = f"PhysicalDrive{disk_num}"
            capacity = raw.get("capacity", raw.get("size", 0)) or 0

            safe_devices.append({
                "device_id": safe_device_id,
                "display_name": f"{raw.get('model', 'Unknown')} ({capacity // (1024**3)} GB)",
                "device_type": device_type,
                "bus_type": bus_type,
                "model": raw.get("model", "Unknown"),
                "vendor": "Unknown",
                "serial_safe": serial_safe,
                "serial_redacted": serial_safe,
                "size": capacity,
                "capacity_bytes": capacity,
                "capacity_gb": capacity // (1024 ** 3),
                "sector_size": 512,
                "logical_sector_size": 512,
                "filesystem": primary_fs,
                "filesystems": filesystems,
                "drive_letters": raw.get("drive_letters", []),
                "removable": raw.get("removable", False),
                "platform": "Windows",
                "agent_version": "2.0.0",
                "read_only": True,
                "capabilities": self.get_capabilities(),
                "status": "ONLINE" if not raw.get("is_offline") else "OFFLINE",
                "safety_risk": safety_eval.get("risk_level", "UNKNOWN"),
                "safety_reason": safety_eval.get("reason", ""),
                "blocking_rules": safety_eval.get("blocking_rules", []),
                "is_system_disk": raw.get("has_system_volume", False),
                "is_boot_disk": raw.get("has_efi_partition", False)
            })

        return safe_devices

    def get_device_metadata(self, device_id: str) -> Dict[str, Any]:
        # Normalize possible Windows device namespace like "\\.\PhysicalDrive0" -> "PhysicalDrive0"
        normalized = device_id[4:] if isinstance(device_id, str) and device_id.startswith("\\\\.\\") else device_id
        for d in self.list_devices():
            if d["device_id"] == device_id or d["device_id"] == normalized:
                return d
        raise ValueError(f"Device {device_id} not found or inaccessible")

    def open_read_only(self, device_id: str) -> Any:
        # Block generic C: access
        if "c:" in device_id.lower():
            raise ValueError("Raw access to system volume is explicitly forbidden.")

        # Normalize inputs like "\\.\PhysicalDrive0" -> "PhysicalDrive0"
        normalized_id = device_id[4:] if isinstance(device_id, str) and device_id.startswith("\\\\.\\") else device_id
        if "/" in normalized_id or ".." in normalized_id:
            raise ValueError("Unsafe device identifier")

        # 1. Query metadata and run safety gate if available
        try:
            metadata = self.get_device_metadata(normalized_id)
            from agents.acquisition_safety_gate import check_acquisition_safety, AcquisitionSafetyViolation
            try:
                check_acquisition_safety(metadata)
            except AcquisitionSafetyViolation as sve:
                # Safety gate blocks acquisition; surface as PermissionError so callers
                # that expect elevation/blocked access (PermissionError) can handle it.
                raise PermissionError(f"Acquisition blocked by safety gate: {sve}")
        except ValueError as e:
            if "not found" in str(e).lower():
                if not normalized_id.startswith("PhysicalDrive"):
                    raise ValueError(f"Device {device_id} not found or inaccessible")
            else:
                raise

        # 2. Format physical device path
        if not device_id.startswith("\\\\."):
            target_path = f"\\\\.\\{device_id}"
        else:
            target_path = device_id

        # Open in strict binary read-only mode
        try:
            fd = open(target_path, "rb")
            self._open_handles[device_id] = fd
            return fd
        except PermissionError:
            raise PermissionError("Administrator privileges required for physical device access.")
        except FileNotFoundError:
            raise ValueError(f"Device {device_id} could not be opened.")

    def close(self) -> None:
        for fd in self._open_handles.values():
            try:
                fd.close()
            except Exception:
                pass
        self._open_handles.clear()
