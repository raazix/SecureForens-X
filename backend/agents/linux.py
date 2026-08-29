import platform
import subprocess
import json
import io
from typing import Dict, Any, List
from .base import DeviceAgent

class LinuxDeviceAgent(DeviceAgent):
    """
    Linux implementation of the DeviceAgent interface.
    Strictly read-only discovery using lsblk.
    """

    def __init__(self, agent_id: str = "LOCAL-LINUX-AGENT"):
        self.agent_id = agent_id
        self._open_handles = {}

    def identify(self) -> Dict[str, Any]:
        return {
            "agent_name": "Linux Device Agent",
            "agent_version": "2.0.0",
            "platform": platform.system()
        }

    def get_capabilities(self) -> Dict[str, bool]:
        is_linux = platform.system() == "Linux"
        return {
            "READ_ONLY_DEVICE_ACCESS": is_linux,
            "RAW_IMAGE_ACCESS": is_linux,
            "NTFS_ANALYSIS": False,  # Specialized to Windows mostly for now
            "SIGNATURE_CARVING": True,
            "HASH_STREAMING": True
        }

    def list_devices(self) -> List[Dict[str, Any]]:
        safe_devices = []
        if platform.system() != "Linux":
            return safe_devices
            
        try:
            # Strictly shell=False
            result = subprocess.run(
                ["lsblk", "-J", "-b", "-o", "NAME,MODEL,SERIAL,SIZE,TYPE,RO"],
                capture_output=True, text=True, check=True, shell=False
            )
            data = json.loads(result.stdout)
            
            for bd in data.get("blockdevices", []):
                if bd.get("type") == "disk":
                    safe_devices.append({
                        "device_id": f"/dev/{bd.get('name')}",
                        "display_name": f"{bd.get('model', 'Unknown Disk')} ({int(bd.get('size', 0)) // (1024**3)} GB)",
                        "device_type": bd.get("type"),
                        "bus_type": "Unknown",
                        "size": bd.get("size", 0),
                        "sector_size": 512,
                        "logical_sector_size": 512,
                        "serial_redacted": str(bd.get("serial", "Unknown"))[:4] + "***" if bd.get("serial") else "Unknown",
                        "model": bd.get("model", "Unknown"),
                        "vendor": "Unknown",
                        "platform": "Linux",
                        "agent_version": "2.0.0",
                        "read_only": True,
                        "capabilities": self.get_capabilities(),
                        "status": "ONLINE",
                        "safety_risk": "SAFE" if bd.get("ro") else "UNKNOWN",
                        "is_system_disk": False # Needs deeper inspection safely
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
