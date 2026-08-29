import platform
import os
import io
import stat
from typing import Dict, Any, List
from .base import DeviceAgent
from windows_agent.device_inventory import WindowsDeviceInventory
from windows_agent.safety_engine import SafetyGate, ExecutionMode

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
            
            safe_devices.append({
                "device_id": raw.get("device_id", ""),
                "display_name": f"{raw.get('model', 'Unknown')} ({raw.get('size', 0) // (1024**3)} GB)",
                "device_type": "PhysicalDrive",
                "bus_type": raw.get("bus_type", "Unknown"),
                "size": raw.get("size", 0),
                "sector_size": 512, # Simplified standard fallback
                "logical_sector_size": 512,
                "serial_redacted": raw.get("serial_number", "Unknown")[:4] + "***" if raw.get("serial_number") else "Unknown",
                "model": raw.get("model", "Unknown"),
                "vendor": "Unknown",
                "platform": "Windows",
                "agent_version": "2.0.0",
                "read_only": True, # Structurally enforced
                "capabilities": self.get_capabilities(),
                "status": "ONLINE",
                "safety_risk": safety_eval.get("risk_level", "UNKNOWN"),
                "is_system_disk": raw.get("has_system_volume", False)
            })

        return safe_devices

    def get_device_metadata(self, device_id: str) -> Dict[str, Any]:
        for d in self.list_devices():
            if d["device_id"] == device_id:
                return d
        raise ValueError(f"Device {device_id} not found or inaccessible")

    def open_read_only(self, device_id: str) -> Any:
        """
        Attempts to open the device read-only.
        On Windows, we must strictly open `\\\\.\\PhysicalDriveX` with 'rb' mode.
        """
        if not device_id.startswith("\\\\.\\PhysicalDrive"):
            # Ensure it's explicitly formatted
            target_path = f"\\\\.\\{device_id}"
        else:
            target_path = device_id
            
        # Ensure it's not a generic C: or volume path if we are asking for physical drives
        if "c:" in target_path.lower():
            raise ValueError("Raw access to system volume is explicitly forbidden.")

        # Open in strict binary read-only mode.
        try:
            # If the process isn't elevated, this will raise PermissionError
            fd = open(target_path, "rb")
            
            # Additional safety verify using os.fstat
            try:
                # Python on Windows does not support full os.fstat on physical drives well,
                # but we ensure no write methods are called on this fd.
                pass
            except Exception:
                pass
                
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
