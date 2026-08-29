import io
import json
import uuid
from typing import Dict, Any, List
from .base import DeviceAgent

class SyntheticAgent(DeviceAgent):
    """
    A synthetic device agent used for testing and deterministic E2E pipelines.
    Never interacts with physical hardware.
    """

    def __init__(self, agent_id: str = "SYNTHETIC-AGENT-01"):
        self.agent_id = agent_id
        # We simulate a 10MB deterministic raw image
        self._synthetic_data = b"MOCK_FORENSIC_DATA" * 1024 * 1024 # Approx 18MB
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
        return [{
            "device_id": "SYNTH-DEV-01",
            "display_name": "Synthetic Evidence Volume",
            "device_type": "Virtual",
            "bus_type": "Memory",
            "size": self._synthetic_size,
            "sector_size": 512,
            "logical_sector_size": 512,
            "serial_redacted": "SYNTH-001",
            "model": "MockStorage V1",
            "vendor": "SecureForens-X Testing",
            "platform": "synthetic",
            "agent_version": "1.0.0",
            "read_only": True,
            "capabilities": self.get_capabilities(),
            "status": "ONLINE"
        }]

    def get_device_metadata(self, device_id: str) -> Dict[str, Any]:
        devices = self.list_devices()
        for d in devices:
            if d["device_id"] == device_id:
                return d
        raise ValueError("Device not found on synthetic agent")

    def open_read_only(self, device_id: str) -> Any:
        if device_id != "SYNTH-DEV-01":
            raise ValueError("Device not found")
        # Return a deterministic memory stream
        stream_id = str(uuid.uuid4())
        stream = io.BytesIO(self._synthetic_data)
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
