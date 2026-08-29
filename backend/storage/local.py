import os
import shutil
import hashlib
from typing import Iterator, BinaryIO, Dict, Any, Optional
from pathlib import Path
from app.core.config import settings

from .provider import StorageProvider, StorageError, ImmutableStorageConflict, ObjectNotFoundError, StorageIntegrityError

class LocalStorageProvider(StorageProvider):
    def __init__(self):
        # Configuration allows for different root, fallback to demo/storage
        self.storage_root = Path(getattr(settings, "STORAGE_ROOT", "demo/storage")).resolve()
        self.max_object_size = getattr(settings, "MAX_STORAGE_OBJECT_SIZE", 50 * 1024 * 1024 * 1024) # 50 GB default
        self.max_chunk_size = getattr(settings, "MAX_STREAM_CHUNK_SIZE", 65536)
        os.makedirs(self.storage_root, exist_ok=True)

    def _normalize_key(self, storage_key: str) -> str:
        """Normalizes and validates the storage key."""
        if not storage_key:
            raise StorageError("Empty storage key")
            
        if storage_key.startswith('/') or storage_key.startswith('\\') or ':' in storage_key:
            raise StorageError(f"Invalid storage key format: {storage_key}")
        
        # Replace backslashes and strip leading/trailing separators
        key = storage_key.replace('\\', '/').strip('/')
        
        # Prevent traversal and absolute path references within the key
        if '..' in key:
            raise StorageError(f"Invalid storage key: {storage_key}")
            
        if '\0' in key:
            raise StorageError("NUL byte in storage key")
            
        # Additional traversal checks
        parts = key.split('/')
        if any(p in ('', '.') for p in parts):
            raise StorageError("Invalid path components in storage key")
        
        # Windows-specific blocks just in case
        lower_key = key.lower()
        if lower_key.startswith('physicaldrive') or lower_key.startswith('dev/'):
            raise StorageError("Device paths not allowed")
            
        if any(p.upper() in ('CON', 'PRN', 'AUX', 'NUL', 'COM1', 'LPT1') for p in parts):
            raise StorageError("Reserved device name in storage key")
            
        return key

    def _get_absolute_path(self, storage_key: str) -> Path:
        """Resolves the key to an absolute path inside the storage root securely."""
        normalized_key = self._normalize_key(storage_key)
        
        target_path = Path(os.path.normpath(self.storage_root / normalized_key))
        
        # Ensure the resolved target path is strictly within the storage_root
        try:
            target_path.relative_to(self.storage_root)
        except ValueError:
            raise StorageError(f"Path traversal attempt: {storage_key}")
            
        return target_path

    def put(
        self,
        storage_key: str,
        data_iterator: Iterator[bytes],
        expected_size: Optional[int] = None,
        expected_sha256: Optional[str] = None,
        expected_md5: Optional[str] = None
    ) -> Dict[str, Any]:
        
        target_path = self._get_absolute_path(storage_key)
        
        # 1. Immutability check
        if target_path.exists():
            # If it already exists, calculate its hash to check idempotency
            existing_sha256 = hashlib.sha256()
            existing_size = 0
            with open(target_path, 'rb') as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    existing_sha256.update(chunk)
                    existing_size += len(chunk)
            
            existing_hash_val = existing_sha256.hexdigest()
            
            # If incoming data expected hash doesn't match the existing, raise conflict
            if expected_sha256 and expected_sha256.lower() != existing_hash_val:
                raise ImmutableStorageConflict("Storage key exists with differing content (hash mismatch)")
            if expected_size is not None and expected_size != existing_size:
                raise ImmutableStorageConflict("Storage key exists with differing content (size mismatch)")
            
            return {
                "size": existing_size,
                "sha256": existing_hash_val,
                "status": "idempotent"
            }
            
        # 2. Atomic Write
        if expected_size is not None and expected_size > self.max_object_size:
            raise StorageError(f"Expected size exceeds maximum allowed object size ({self.max_object_size} bytes).")

        os.makedirs(target_path.parent, exist_ok=True)
        import uuid
        # Shorten temp suffix to prevent Windows MAX_PATH (260) exceptions
        temp_path = target_path.with_suffix(f".tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}")
        
        sha256_hash = hashlib.sha256()
        md5_hash = hashlib.md5()
        actual_size = 0
        
        try:
            with open(temp_path, 'wb') as temp_file:
                for chunk in data_iterator:
                    if actual_size + len(chunk) > self.max_object_size:
                        raise StorageError(f"Stream size exceeds maximum allowed object size ({self.max_object_size} bytes).")
                    temp_file.write(chunk)
                    sha256_hash.update(chunk)
                    md5_hash.update(chunk)
                    actual_size += len(chunk)
                
                temp_file.flush()
                os.fsync(temp_file.fileno())
                
            actual_sha256 = sha256_hash.hexdigest()
            actual_md5 = md5_hash.hexdigest()
            
            # Validate size and hashes
            if expected_size is not None and actual_size != expected_size:
                raise StorageError(f"Size mismatch: expected {expected_size}, got {actual_size}")
            if expected_sha256 and actual_sha256 != expected_sha256.lower():
                raise StorageError(f"SHA-256 mismatch: expected {expected_sha256}, got {actual_sha256}")
            if expected_md5 and actual_md5 != expected_md5.lower():
                raise StorageError(f"MD5 mismatch: expected {expected_md5}, got {actual_md5}")
                
            # Atomic rename (POSIX and Windows)
            try:
                import platform
                if platform.system() == 'Windows':
                    os.rename(temp_path, target_path) # Raises FileExistsError if exists on Windows
                else:
                    # POSIX
                    os.link(temp_path, target_path)
                    os.unlink(temp_path)
            except (FileExistsError, PermissionError) as e:
                # On Windows, PermissionError can occur if another thread is currently reading the file,
                # or if the file was just created and we hit an anti-virus lock.
                import time
                for _ in range(5):
                    if target_path.exists():
                        break
                    time.sleep(0.01)
                    
                if target_path.exists():
                    # Another thread created the object, verify it
                    existing_sha256 = hashlib.sha256()
                    existing_size = 0
                    with open(target_path, 'rb') as f:
                        while True:
                            chunk = f.read(65536)
                            if not chunk:
                                break
                            existing_sha256.update(chunk)
                            existing_size += len(chunk)
                    
                    if existing_size != actual_size or existing_sha256.hexdigest() != actual_sha256:
                        raise ImmutableStorageConflict("Storage key exists with differing content (concurrent collision)")
                    
                    return {
                        "size": actual_size,
                        "sha256": actual_sha256,
                        "md5": actual_md5,
                        "status": "idempotent"
                    }
                else:
                    raise StorageError(f"Failed to atomically rename temporary file: {e}")
            
            # Optionally set file as read-only (Windows/Unix)
            # os.chmod(target_path, 0o444)
            
            return {
                "size": actual_size,
                "sha256": actual_sha256,
                "md5": actual_md5,
                "status": "created"
            }
        finally:
            # Cleanup temp file if something failed
            if temp_path.exists():
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

    def get(self, storage_key: str) -> BinaryIO:
        target_path = self._get_absolute_path(storage_key)
        if not target_path.exists():
            raise ObjectNotFoundError(f"Storage object not found: {storage_key}")
        
        return open(target_path, 'rb')

    def stream(self, storage_key: str, offset: int = 0, length: Optional[int] = None) -> Iterator[bytes]:
        target_path = self._get_absolute_path(storage_key)
        if not target_path.exists():
            raise ObjectNotFoundError(f"Storage object not found: {storage_key}")
            
        if offset < 0:
            raise StorageError("Offset cannot be negative")
        if length is not None and length < 0:
            raise StorageError("Length cannot be negative")
            
        with open(target_path, 'rb') as f:
            if offset > 0:
                f.seek(offset)
            
            bytes_remaining = length
            chunk_size = 65536
            
            while True:
                to_read = chunk_size
                if bytes_remaining is not None:
                    if bytes_remaining <= 0:
                        break
                    to_read = min(chunk_size, bytes_remaining)
                    
                chunk = f.read(to_read)
                if not chunk:
                    break
                    
                if bytes_remaining is not None:
                    bytes_remaining -= len(chunk)
                    
                yield chunk

    def exists(self, storage_key: str) -> bool:
        target_path = self._get_absolute_path(storage_key)
        return target_path.exists()

    def delete(self, storage_key: str) -> bool:
        target_path = self._get_absolute_path(storage_key)
        if target_path.exists():
            os.remove(target_path)
            return True
        return False

    def size(self, storage_key: str) -> int:
        target_path = self._get_absolute_path(storage_key)
        if not target_path.exists():
            raise ObjectNotFoundError(f"Storage object not found: {storage_key}")
        return target_path.stat().st_size

    def metadata(self, storage_key: str) -> Dict[str, Any]:
        target_path = self._get_absolute_path(storage_key)
        exists = target_path.exists()
        
        meta = {
            "storage_key": storage_key,
            "storage_provider": "LOCAL",
            "object_exists": exists,
            "immutable": exists, # We enforce immutability on all existing objects in LocalStorageProvider
        }
        
        if exists:
            stat_result = target_path.stat()
            meta["size"] = stat_result.st_size
            meta["created_at"] = stat_result.st_ctime
            meta["modified_at"] = stat_result.st_mtime
            
        return meta

    def verify(self, storage_key: str, expected_size: Optional[int] = None, expected_sha256: Optional[str] = None, expected_md5: Optional[str] = None) -> Dict[str, Any]:
        target_path = self._get_absolute_path(storage_key)
        if not target_path.exists():
            raise ObjectNotFoundError(f"Storage object not found for verification: {storage_key}")
            
        actual_size = 0
        sha256_hash = hashlib.sha256()
        md5_hash = hashlib.md5()
        
        with open(target_path, 'rb') as f:
            while True:
                chunk = f.read(self.max_chunk_size)
                if not chunk:
                    break
                actual_size += len(chunk)
                sha256_hash.update(chunk)
                md5_hash.update(chunk)
                
        actual_sha256 = sha256_hash.hexdigest()
        actual_md5 = md5_hash.hexdigest()
        
        if expected_size is not None and expected_size != actual_size:
            raise StorageIntegrityError(f"Verification failed: Size mismatch. Expected {expected_size}, got {actual_size}")
            
        if expected_sha256 and expected_sha256.lower() != actual_sha256:
            raise StorageIntegrityError(f"Verification failed: SHA-256 mismatch. Expected {expected_sha256}, got {actual_sha256}")
            
        if expected_md5 and expected_md5.lower() != actual_md5:
            raise StorageIntegrityError(f"Verification failed: MD5 mismatch. Expected {expected_md5}, got {actual_md5}")
            
        return {
            "storage_key": storage_key,
            "size": actual_size,
            "sha256": actual_sha256,
            "md5": actual_md5,
            "verified": True
        }

    # Phase 27: Resumable Chunked Acquisition
    def _get_multipart_dir(self, storage_key: str, transfer_id: str) -> Path:
        target_path = self._get_absolute_path(storage_key)
        return target_path.with_name(f"{target_path.name}.multipart.{transfer_id}")

    def initiate_multipart(self, storage_key: str) -> str:
        import uuid
        transfer_id = uuid.uuid4().hex
        mp_dir = self._get_multipart_dir(storage_key, transfer_id)
        os.makedirs(mp_dir, exist_ok=True)
        return transfer_id

    def upload_part(self, storage_key: str, transfer_id: str, part_number: int, data: bytes) -> Dict[str, Any]:
        mp_dir = self._get_multipart_dir(storage_key, transfer_id)
        if not mp_dir.exists():
            raise StorageError(f"Multipart upload {transfer_id} not found")
            
        part_path = mp_dir / f"part_{part_number:05d}"
        
        sha256_hash = hashlib.sha256(data).hexdigest()
        with open(part_path, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            
        return {
            "ETag": sha256_hash,
            "PartNumber": part_number,
            "sha256": sha256_hash,
            "size": len(data)
        }

    def complete_multipart(self, storage_key: str, transfer_id: str, parts: list, expected_size: Optional[int] = None, expected_sha256: Optional[str] = None) -> Dict[str, Any]:
        mp_dir = self._get_multipart_dir(storage_key, transfer_id)
        if not mp_dir.exists():
            raise StorageError(f"Multipart upload {transfer_id} not found")
            
        target_path = self._get_absolute_path(storage_key)
        # Shorten temp suffix to prevent Windows MAX_PATH (260) exceptions
        temp_path = target_path.with_suffix(f".tmp.{os.getpid()}.{transfer_id[:6]}")
        
        # Sort parts by PartNumber
        parts.sort(key=lambda x: x['PartNumber'])
        
        actual_size = 0
        sha256_hash = hashlib.sha256()
        md5_hash = hashlib.md5()
        
        try:
            with open(temp_path, 'wb') as out_f:
                for part in parts:
                    part_path = mp_dir / f"part_{part['PartNumber']:05d}"
                    if not part_path.exists():
                        raise StorageError(f"Missing part {part['PartNumber']}")
                        
                    with open(part_path, 'rb') as in_f:
                        while True:
                            chunk = in_f.read(65536)
                            if not chunk:
                                break
                            out_f.write(chunk)
                            sha256_hash.update(chunk)
                            md5_hash.update(chunk)
                            actual_size += len(chunk)
                            
            actual_sha256 = sha256_hash.hexdigest()
            actual_md5 = md5_hash.hexdigest()
            
            if expected_size is not None and expected_size != actual_size:
                raise StorageIntegrityError(f"Size mismatch: expected {expected_size}, got {actual_size}")
                
            if expected_sha256 and expected_sha256.lower() != actual_sha256:
                raise StorageIntegrityError(f"SHA-256 mismatch: expected {expected_sha256}, got {actual_sha256}")
                
            # Atomic rename
            import platform
            if platform.system() == 'Windows':
                os.rename(temp_path, target_path)
            else:
                os.link(temp_path, target_path)
                os.unlink(temp_path)
                
            # Cleanup multipart dir
            shutil.rmtree(mp_dir)
            
            return {
                "size": actual_size,
                "sha256": actual_sha256,
                "md5": actual_md5,
                "status": "created"
            }
            
        except Exception as e:
            if temp_path.exists():
                os.remove(temp_path)
            raise StorageError(f"Failed to complete multipart: {e}")

    def get_parts(self, storage_key: str, transfer_id: str) -> list:
        mp_dir = self._get_multipart_dir(storage_key, transfer_id)
        parts = []
        if mp_dir.exists():
            for p in mp_dir.glob("part_*"):
                part_num = int(p.name.split('_')[1])
                size = p.stat().st_size
                # We don't recalculate hash here for speed, just return size and part number
                parts.append({
                    "PartNumber": part_num,
                    "size": size,
                    "ETag": "" # Real ETag would require hashing, which is slow for list_parts
                })
        return parts

    def abort_multipart(self, storage_key: str, transfer_id: str) -> bool:
        mp_dir = self._get_multipart_dir(storage_key, transfer_id)
        if mp_dir.exists():
            shutil.rmtree(mp_dir)
            return True
        return False
