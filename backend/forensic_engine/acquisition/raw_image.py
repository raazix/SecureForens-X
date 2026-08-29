import os
import hashlib
from pathlib import Path
from typing import Iterator, Tuple

from .source import EvidenceSource

class RawImageSource(EvidenceSource):
    def __init__(self, path: str, project_root: Path):
        self.original_path_str = path
        self.project_root = project_root
        self.resolved_path = None
        self._fd = None

    def _validate_path(self):
        target_str_raw = self.original_path_str.lower()
        if "physicaldrive" in target_str_raw or target_str_raw.startswith("\\\\.\\"):
            raise ValueError("PhysicalDrive access is explicitly disabled.")
            
        if target_str_raw.startswith("/dev/"):
            raise ValueError("Raw device access is explicitly disabled.")
            
        target = Path(self.original_path_str).resolve()
        
        # 1. Reject directories and symlink escapes (resolve handles symlinks, but we must check bounds)
        evidence_root = (self.project_root / "demo" / "evidence").resolve()
        if not str(target).lower().startswith(str(evidence_root).lower()):
            raise ValueError(f"Path is outside the controlled demo/evidence root: {target}")

        # 3. Reject system paths explicitly
        forbidden_prefixes = [
            str(Path("C:\\Windows").resolve()).lower(),
            str(Path("C:\\Program Files").resolve()).lower(),
        ]
        
        target_str = str(target).lower()
        for fp in forbidden_prefixes:
            if target_str.startswith(fp):
                raise ValueError("Path matches a forbidden system directory.")
                
        # 4. Check existence and file type
        if not target.exists():
            raise FileNotFoundError("Evidence target does not exist.")
            
        if not target.is_file():
            raise ValueError("Evidence target is not a regular file.")
            
        # 5. Check extension
        allowed_exts = {'.raw', '.img', '.dd', '.bin'}
        if target.suffix.lower() not in allowed_exts:
            raise ValueError(f"Unsupported evidence extension: {target.suffix}")

        self.resolved_path = target

    def open_read_only(self) -> None:
        if not self.resolved_path:
            self._validate_path()
            
        if self._fd is not None:
            return
            
        # Strictly open in 'rb' mode. No write operations.
        self._fd = open(self.resolved_path, 'rb')

    def size(self) -> int:
        if not self.resolved_path:
            self._validate_path()
        return self.resolved_path.stat().st_size

    def read(self, offset: int, length: int) -> bytes:
        if self._fd is None:
            self.open_read_only()
            
        self._fd.seek(offset)
        return self._fd.read(length)

    def stream(self, chunk_size: int = 65536, offset: int = 0) -> Iterator[bytes]:
        if self._fd is None:
            self.open_read_only()
            
        self._fd.seek(offset)
        while True:
            chunk = self._fd.read(chunk_size)
            if not chunk:
                break
            yield chunk

    def calculate_hashes(self) -> Tuple[str, str]:
        if self._fd is None:
            self.open_read_only()
            
        sha256_hash = hashlib.sha256()
        md5_hash = hashlib.md5()
        
        self._fd.seek(0)
        while True:
            chunk = self._fd.read(65536)
            if not chunk:
                break
            sha256_hash.update(chunk)
            md5_hash.update(chunk)
            
        return sha256_hash.hexdigest(), md5_hash.hexdigest()

    def close(self) -> None:
        if self._fd is not None:
            self._fd.close()
            self._fd = None
