from abc import ABC, abstractmethod
from typing import Iterator, Tuple

class EvidenceSource(ABC):
    @abstractmethod
    def open_read_only(self) -> None:
        pass

    @abstractmethod
    def size(self) -> int:
        pass

    @abstractmethod
    def read(self, offset: int, length: int) -> bytes:
        pass

    @abstractmethod
    def stream(self, chunk_size: int = 65536) -> Iterator[bytes]:
        pass

    @abstractmethod
    def calculate_hashes(self) -> Tuple[str, str]:
        """Returns (SHA256, MD5)"""
        pass

    @abstractmethod
    def close(self) -> None:
        pass
