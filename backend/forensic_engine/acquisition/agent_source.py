import hashlib
from typing import Iterator, Tuple, Optional
from .source import EvidenceSource
from agents.base import DeviceAgent


class AcquisitionInterruptedError(IOError):
    """Raised when an acquisition stream is interrupted or disconnects unexpectedly."""
    pass

class AgentEvidenceSource(EvidenceSource):
    """
    EvidenceSource implementation that acquires data from a DeviceAgent.
    Strictly read-only, bounding streaming capabilities.
    """

    def __init__(self, agent: DeviceAgent, device_id: str):
        self.agent = agent
        self.device_id = device_id
        self._fd = None
        self._size = None

    def open_read_only(self) -> None:
        if self._fd is None:
            self._fd = self.agent.open_read_only(self.device_id)

    def size(self) -> int:
        if self._size is None:
            metadata = self.agent.get_device_metadata(self.device_id)
            self._size = metadata.get("size", 0)
        return self._size

    def read(self, offset: int, length: int) -> bytes:
        if self._fd is None:
            self.open_read_only()
            
        total_size = self.size()
        if offset >= total_size:
            return b""
            
        read_length = min(length, total_size - offset)
        try:
            # Seek and read
            self._fd.seek(offset)
            data = self._fd.read(read_length)
        except Exception as e:
            raise AcquisitionInterruptedError(f"Read failed: {e}")

        if not data and read_length > 0:
            raise AcquisitionInterruptedError("Unexpected EOF or disconnect during read")

        return data

    def stream(self, chunk_size: int = 65536, offset: int = 0) -> Iterator[bytes]:
        if self._fd is None:
            self.open_read_only()
            
        total_size = self.size()
        self._fd.seek(offset)
        
        bytes_read = 0
        bytes_to_read = total_size - offset
        while bytes_read < bytes_to_read:
            remaining = bytes_to_read - bytes_read
            current_chunk_size = min(chunk_size, remaining)
            try:
                chunk = self._fd.read(current_chunk_size)
            except Exception as e:
                raise AcquisitionInterruptedError(f"Stream read error: {e}")

            if not chunk:
                # Premature EOF / disconnect
                raise AcquisitionInterruptedError("Unexpected EOF or disconnect during streaming")

            bytes_read += len(chunk)
            yield chunk

    def calculate_hashes(self) -> Tuple[str, str]:
        if self._fd is None:
            self.open_read_only()
            
        sha256_hash = hashlib.sha256()
        md5_hash = hashlib.md5()
        
        self._fd.seek(0)
        total_size = self.size()
        bytes_read = 0
        
        while bytes_read < total_size:
            remaining = total_size - bytes_read
            current_chunk_size = min(65536, remaining)
            try:
                chunk = self._fd.read(current_chunk_size)
            except Exception as e:
                raise AcquisitionInterruptedError(f"Hashing read error: {e}")

            if not chunk:
                raise AcquisitionInterruptedError("Unexpected EOF or disconnect during hashing")

            bytes_read += len(chunk)
            sha256_hash.update(chunk)
            md5_hash.update(chunk)
            
        return sha256_hash.hexdigest(), md5_hash.hexdigest()

    def close(self) -> None:
        # Closing the agent handles any open descriptors
        self.agent.close()
