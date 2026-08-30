import io
import json
import uuid
from typing import Dict, Any, List
from .base import DeviceAgent

_SYNTHETIC_DEVICES = [
    {
        "device_id": "SYNTH-USB-01",
        "display_name": "SyntheticUSB Forensic Drive (32 GB)",
        "device_type": "USB",
        "bus_type": "USB",
        "model": "SyntheticUSB v1",
        "vendor": "SecureForens-X Testing",
        "serial_safe": "SYN-***-USB1",
        "serial_redacted": "SYN-***-USB1",
        "size": 32 * 1024 ** 3,
        "capacity_bytes": 32 * 1024 ** 3,
        "capacity_gb": 32,
        "sector_size": 512,
        "logical_sector_size": 512,
        "filesystem": "FAT32",
        "filesystems": ["FAT32"],
        "drive_letters": ["E:"],
        "removable": True,
        "read_only": True,
        "is_system_disk": False,
        "is_boot_disk": False,
        "platform": "synthetic",
        "agent_version": "1.0.0",
        "status": "ONLINE",
        "safety_risk": "LOW",
    },
    {
        "device_id": "SYNTH-HDD-01",
        "display_name": "SyntheticHDD Evidence Drive (500 GB)",
        "device_type": "HDD",
        "bus_type": "SATA",
        "model": "SyntheticHDD v1",
        "vendor": "SecureForens-X Testing",
        "serial_safe": "SYN-***-HDD1",
        "serial_redacted": "SYN-***-HDD1",
        "size": 500 * 1024 ** 3,
        "capacity_bytes": 500 * 1024 ** 3,
        "capacity_gb": 500,
        "sector_size": 512,
        "logical_sector_size": 512,
        "filesystem": "NTFS",
        "filesystems": ["NTFS"],
        "drive_letters": ["F:"],
        "removable": False,
        "read_only": True,
        "is_system_disk": False,
        "is_boot_disk": False,
        "platform": "synthetic",
        "agent_version": "1.0.0",
        "status": "ONLINE",
        "safety_risk": "MEDIUM",
    },
    {
        "device_id": "SYNTH-SSD-01",
        "display_name": "SyntheticSSD Forensic Drive (256 GB)",
        "device_type": "SSD",
        "bus_type": "NVMe",
        "model": "SyntheticSSD NVMe v1",
        "vendor": "SecureForens-X Testing",
        "serial_safe": "SYN-***-SSD1",
        "serial_redacted": "SYN-***-SSD1",
        "size": 256 * 1024 ** 3,
        "capacity_bytes": 256 * 1024 ** 3,
        "capacity_gb": 256,
        "sector_size": 512,
        "logical_sector_size": 512,
        "filesystem": "NTFS",
        "filesystems": ["NTFS"],
        "drive_letters": [],
        "removable": False,
        "read_only": True,
        "is_system_disk": False,
        "is_boot_disk": False,
        "platform": "synthetic",
        "agent_version": "1.0.0",
        "status": "ONLINE",
        "safety_risk": "MEDIUM",
    },
    {
        "device_id": "SYNTH-SD-01",
        "display_name": "SyntheticSD Card (16 GB)",
        "device_type": "SD_CARD",
        "bus_type": "SD",
        "model": "SyntheticSDCard v1",
        "vendor": "SecureForens-X Testing",
        "serial_safe": "SYN-***-SD01",
        "serial_redacted": "SYN-***-SD01",
        "size": 16 * 1024 ** 3,
        "capacity_bytes": 16 * 1024 ** 3,
        "capacity_gb": 16,
        "sector_size": 512,
        "logical_sector_size": 512,
        "filesystem": "FAT32",
        "filesystems": ["FAT32"],
        "drive_letters": ["G:"],
        "removable": True,
        "read_only": True,
        "is_system_disk": False,
        "is_boot_disk": False,
        "platform": "synthetic",
        "agent_version": "1.0.0",
        "status": "ONLINE",
        "safety_risk": "LOW",
    },
]

class SyntheticAgent(DeviceAgent):
    """
    A synthetic device agent used for testing and deterministic E2E pipelines.
    Never interacts with physical hardware.
    """

    def __init__(self, agent_id: str = "SYNTHETIC-AGENT-01"):
        self.agent_id = agent_id
        self._device_data = {
            "SYNTH-USB-01": b"MOCK_USB_DATA____" * 65536,
            "SYNTH-HDD-01": b"MOCK_HDD_DATA____" * 65536,
            "SYNTH-SSD-01": b"MOCK_SSD_DATA____" * 65536,
            "SYNTH-SD-01":  b"MOCK_SD__DATA____" * 65536,
            "SYNTH-DEV-01": b"MOCK_FORENSIC_DATA" * 1024 * 1024 # Approx 18MB
        }
        self._synthetic_data = self._device_data["SYNTH-DEV-01"]
        self._synthetic_size = len(self._synthetic_data)
        self._streams = {}

    def identify(self) -> Dict[str, Any]:
        return {
            "agent_name": "Synthetic Test Agent",
            "agent_version": "1.0.0",
            "platform": "synthetic"
        }

    def get_capabilities(self) -> Dict[str, bool]:
        return {
            "READ_ONLY_DEVICE_ACCESS": True,
            "RAW_IMAGE_ACCESS": True,
            "NTFS_ANALYSIS": False,
            "SIGNATURE_CARVING": False,
            "HASH_STREAMING": True
        }

    def list_devices(self) -> List[Dict[str, Any]]:
        caps = self.get_capabilities()
        devices = []
        devices.append({
            "device_id": "SYNTH-DEV-01",
            "display_name": "Synthetic Evidence Volume",
            "device_type": "VIRTUAL",
            "bus_type": "Memory",
            "size": self._synthetic_size,
            "capacity_bytes": self._synthetic_size,
            "capacity_gb": self._synthetic_size // (1024 ** 3),
            "sector_size": 512,
            "logical_sector_size": 512,
            "serial_safe": "SYN-***-001",
            "serial_redacted": "SYN-001",
            "model": "MockStorage V1",
            "vendor": "SecureForens-X Testing",
            "filesystem": "RAW",
            "filesystems": ["RAW"],
            "drive_letters": [],
            "removable": True,
            "read_only": True,
            "is_system_disk": False,
            "is_boot_disk": False,
            "platform": "synthetic",
            "agent_version": "1.0.0",
            "capabilities": caps,
            "status": "ONLINE",
            "safety_risk": "LOW"
        })
        for item in _SYNTHETIC_DEVICES:
            d = dict(item)
            d["capabilities"] = caps
            devices.append(d)
        return devices

    def get_device_metadata(self, device_id: str) -> Dict[str, Any]:
        devices = self.list_devices()
        for d in devices:
            if d["device_id"] == device_id:
                return d
        raise ValueError("Device not found on synthetic agent")

    def open_read_only(self, device_id: str) -> Any:
        if device_id not in self._device_data:
            raise ValueError(f"Device {device_id} not found on synthetic agent")
        stream_id = str(uuid.uuid4())
        stream = io.BytesIO(self._device_data[device_id])
        self._streams[stream_id] = stream
        return stream

    def close(self) -> None:
        for s in self._streams.values():
            s.close()
        self._streams.clear()

    # Phase 26: Authentication Simulation
    def get_keypair(self):
        """Generates or returns a deterministic keypair for testing authentication."""
        if not hasattr(self, '_private_key'):
            from cryptography.hazmat.primitives.asymmetric import rsa
            from cryptography.hazmat.primitives import serialization
            
            # For purely deterministic tests, we'd use a fixed seed, but RSA generation isn't natively deterministic in Python.
            # We just generate one per instance and cache it.
            self._private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            self._public_key = self._private_key.public_key()
            self._public_key_pem = self._public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            ).decode('utf-8')
            
        return self._private_key, self._public_key_pem
        
    def sign_nonce(self, nonce: str) -> str:
        import base64
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        
        priv, _ = self.get_keypair()
        signature = priv.sign(
            nonce.encode('utf-8'),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        return base64.b64encode(signature).decode('utf-8')
