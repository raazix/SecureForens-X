import platform
import subprocess
import plistlib
import io
from typing import Dict, Any, List
from .base import DeviceAgent

class MacOSDeviceAgent(DeviceAgent):
    """
    macOS implementation of the DeviceAgent interface.
    Strictly read-only discovery using diskutil.
    """

    def __init__(self, agent_id: str = "LOCAL-MACOS-AGENT"):
        self.agent_id = agent_id
        self._open_handles = {}

    def identify(self) -> Dict[str, Any]:
        return {
            "agent_name": "macOS Device Agent",
            "agent_version": "2.0.0",
            "platform": platform.system()
        }

    def get_capabilities(self) -> Dict[str, bool]:
        is_macos = platform.system() == "Darwin"
        return {
            "READ_ONLY_DEVICE_ACCESS": is_macos,
            "RAW_IMAGE_ACCESS": is_macos,
            "NTFS_ANALYSIS": False,
            "SIGNATURE_CARVING": True,
            "HASH_STREAMING": True
        }

    def list_devices(self) -> List[Dict[str, Any]]:
        safe_devices = []
        if platform.system() != "Darwin":
            return safe_devices
            
        try:
            # Strictly shell=False, use plist output for safe parsing
            result = subprocess.run(
                ["diskutil", "list", "-plist"],
                capture_output=True, check=True, shell=False
            )
            data = plistlib.loads(result.stdout)
            
            for disk in data.get("AllDisksAndPartitions", []):
                device_identifier = disk.get("DeviceIdentifier")
                if not device_identifier:
                    continue
                    
                safe_devices.append({
                    "device_id": f"/dev/{device_identifier}",
                    "display_name": f"macOS Disk ({disk.get('Size', 0) // (1024**3)} GB)",
                    "device_type": "disk",
                    "bus_type": "Unknown",
                    "size": disk.get("Size", 0),
                    "sector_size": 512,
                    "logical_sector_size": 512,
                    "serial_redacted": "Unknown",
                    "model": "Unknown",
                    "vendor": "Apple",
                    "platform": "macOS",
                    "agent_version": "2.0.0",
                    "read_only": True,
                    "capabilities": self.get_capabilities(),
                    "status": "ONLINE",
                    "safety_risk": "SAFE",
                    "is_system_disk": False
                })
        except Exception:
            pass
            
        return safe_devices

    def get_device_metadata(self, device_id: str) -> Dict[str, Any]:
        for d in self.list_devices():
            if d["device_id"] == device_id:
                return d
        raise ValueError(f"Device {device_id} not found or inaccessible")

    def open_read_only(self, device_id: str) -> Any:
        if not device_id.startswith("/dev/"):
            raise ValueError("Invalid device path.")

        try:
            fd = open(device_id, "rb")
            self._open_handles[device_id] = fd
            return fd
        except PermissionError:
            raise PermissionError("Root privileges required for raw device access.")
        except FileNotFoundError:
            raise ValueError(f"Device {device_id} could not be opened.")

    def close(self) -> None:
        for fd in self._open_handles.values():
            try:
                fd.close()
            except Exception:
                pass
        self._open_handles.clear()
