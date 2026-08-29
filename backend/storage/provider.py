from abc import ABC, abstractmethod
from typing import Iterator, BinaryIO, Dict, Any, Optional

class StorageError(Exception):
    """Base exception for storage provider errors."""
    pass

class ImmutableStorageConflict(StorageError):
    """Raised when an operation attempts to overwrite an existing immutable object with different content."""
    pass

class ObjectNotFoundError(StorageError):
    """Raised when a requested storage object is not found."""
    pass

class StorageIntegrityError(StorageError):
    """Raised when a storage object fails verification."""
    pass

class StorageProvider(ABC):
    """
    Abstract base class for all forensic evidence storage providers.
    Enforces a streaming-first, immutable storage pattern isolated from filesystem paths.
    """

    @abstractmethod
    def put(
        self,
        storage_key: str,
        data_iterator: Iterator[bytes],
        expected_size: Optional[int] = None,
        expected_sha256: Optional[str] = None,
        expected_md5: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Stores data from the iterator under the specified logical key.
        Must enforce immutability: if the key exists, it must either raise ImmutableStorageConflict
        if the contents differ, or return success if they match idempotently.
        Must perform atomic writes.
        
        Returns metadata: {"size": int, "sha256": str, "md5": str, ...}
        """
        pass

    @abstractmethod
    def get(self, storage_key: str) -> BinaryIO:
        """
        Returns a file-like object for reading the stored object.
        Used for operations requiring seek() capabilities, like NTFS parsing.
        The returned object must be securely scoped and read-only.
        """
        pass

    @abstractmethod
    def stream(self, storage_key: str, offset: int = 0, length: Optional[int] = None) -> Iterator[bytes]:
        """
        Returns an iterator of bytes for the stored object, supporting range requests.
        """
        pass

    @abstractmethod
    def exists(self, storage_key: str) -> bool:
        """
        Returns True if the object exists.
        """
        pass

    @abstractmethod
    def delete(self, storage_key: str) -> bool:
        """
        Deletes the object if permitted. Should be restricted by policy higher up the stack.
        """
        pass

    @abstractmethod
    def size(self, storage_key: str) -> int:
        """
        Returns the size of the object in bytes.
        """
        pass

    @abstractmethod
    def metadata(self, storage_key: str) -> Dict[str, Any]:
        """
        Returns metadata about the stored object (size, hashes, creation time, etc.).
        """
        pass

    @abstractmethod
    def verify(self, storage_key: str, expected_size: Optional[int] = None, expected_sha256: Optional[str] = None, expected_md5: Optional[str] = None) -> Dict[str, Any]:
        """
        Verifies the object against expected size and hashes by streaming its contents.
        Raises StorageIntegrityError if there's a mismatch.
        Returns deterministic metadata.
        """
        pass

    # Phase 27: Resumable Chunked Acquisition
    def initiate_multipart(self, storage_key: str) -> str:
        """Initiates a multipart upload and returns a transfer_id."""
        raise NotImplementedError("Multipart not implemented for this provider")
        
    def upload_part(self, storage_key: str, transfer_id: str, part_number: int, data: bytes) -> Dict[str, Any]:
        """Uploads a chunk/part and returns metadata (e.g. ETag, sha256). part_number is 1-indexed."""
        raise NotImplementedError("Multipart not implemented for this provider")
        
    def complete_multipart(self, storage_key: str, transfer_id: str, parts: list, expected_size: Optional[int] = None, expected_sha256: Optional[str] = None) -> Dict[str, Any]:
        """Completes the multipart upload, stitching parts together into the final object."""
        raise NotImplementedError("Multipart not implemented for this provider")
        
    def get_parts(self, storage_key: str, transfer_id: str) -> list:
        """Returns a list of already uploaded parts for resumption."""
        raise NotImplementedError("Multipart not implemented for this provider")
        
    def abort_multipart(self, storage_key: str, transfer_id: str) -> bool:
        """Aborts a multipart upload and cleans up."""
        raise NotImplementedError("Multipart not implemented for this provider")
