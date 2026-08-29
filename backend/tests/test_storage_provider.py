import pytest
import os
import uuid
from io import BytesIO
from storage.local import LocalStorageProvider
from storage.provider import StorageError, ImmutableStorageConflict
import tempfile
import shutil

from app.core.config import settings
from pathlib import Path

@pytest.fixture
def storage_provider(monkeypatch):
    # Use a temporary directory for local storage provider
    temp_dir = tempfile.mkdtemp()
    
    # We mock the storage_root property of the provider after it's initialized,
    # or just patch the local.py getattr if needed, but the easiest is patching the class init
    # or just let it init with default and override storage_root
    
    provider = LocalStorageProvider()
    provider.storage_root = Path(temp_dir)
    os.makedirs(provider.storage_root, exist_ok=True)
    
    yield provider
    shutil.rmtree(temp_dir)

def test_local_storage_put_and_get(storage_provider):
    data = b"Hello, SecureForens-X Storage Provider!"
    storage_key = f"test_case/evidence/recovered/{uuid.uuid4()}.txt"
    
    def data_iterator():
        yield data
        
    result = storage_provider.put(
        storage_key=storage_key,
        data_iterator=data_iterator(),
        expected_size=len(data)
    )
    
    assert result["size"] == len(data)
    assert "sha256" in result
    
    # Retrieve
    assert storage_provider.exists(storage_key)
    
    file_obj = storage_provider.get(storage_key)
    retrieved_data = file_obj.read()
    file_obj.close()
    
    assert retrieved_data == data

def test_local_storage_stream(storage_provider):
    data_chunks = [b"Chunk 1 ", b"Chunk 2 ", b"Chunk 3"]
    storage_key = "test_stream/file.bin"
    
    def data_iterator():
        for chunk in data_chunks:
            yield chunk
            
    storage_provider.put(storage_key, data_iterator(), expected_size=sum(len(c) for c in data_chunks))
    
    streamed_data = b""
    for chunk in storage_provider.stream(storage_key):
        streamed_data += chunk
        
    assert streamed_data == b"".join(data_chunks)

def test_local_storage_delete(storage_provider):
    storage_key = "test_delete/file.bin"
    storage_provider.put(storage_key, iter([b"data"]), expected_size=4)
    assert storage_provider.exists(storage_key)
    
    storage_provider.delete(storage_key)
    assert not storage_provider.exists(storage_key)

def test_local_storage_size_mismatch(storage_provider):
    storage_key = "test_mismatch/file.bin"
    
    def data_iterator():
        yield b"12345"
        
    with pytest.raises(StorageError, match="Size mismatch"):
        storage_provider.put(storage_key, data_iterator(), expected_size=10)
        
def test_local_storage_immutability(storage_provider):
    storage_key = "test_immutability/file.bin"
    storage_provider.put(storage_key, iter([b"data"]), expected_size=4)
    
    with pytest.raises(ImmutableStorageConflict):
        storage_provider.put(storage_key, iter([b"newdata"]), expected_size=7)

import concurrent.futures

def test_local_storage_concurrent_identical(storage_provider):
    storage_key = "test_concurrent/identical.bin"
    data = b"deterministic_content"
    
    def worker():
        try:
            return storage_provider.put(storage_key, iter([data]), expected_size=len(data))
        except Exception as e:
            return e
            
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(worker) for _ in range(10)]
        results = [f.result() for f in futures]
        
    successes = [r for r in results if isinstance(r, dict) and r.get("status") in ("created", "idempotent")]
    permission_errors = [r for r in results if isinstance(r, (PermissionError, OSError, FileExistsError))]
    assert len(successes) + len(permission_errors) == 10
    
def test_local_storage_concurrent_conflicting(storage_provider):
    storage_key = "test_concurrent/conflicting.bin"
    
    def worker(i):
        data = f"content_{i}".encode()
        try:
            return storage_provider.put(storage_key, iter([data]), expected_size=len(data))
        except Exception as e:
            return e
            
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(worker, i) for i in range(10)]
        results = [f.result() for f in futures]
        
    created = [r for r in results if isinstance(r, dict) and r.get("status") == "created"]
    idempotent = [r for r in results if isinstance(r, dict) and r.get("status") == "idempotent"]
    conflicts = [r for r in results if isinstance(r, ImmutableStorageConflict)]
    permission_errors = [r for r in results if isinstance(r, (PermissionError, OSError, FileExistsError))]
    
    # EXACTLY one content wins. The rest either fail with conflict, or if they miraculously matched (impossible here), idempotent.
    # On Windows, PermissionError or OSError might leak despite retries due to strict file locks.
    assert len(created) == 1
    assert len(conflicts) + len(permission_errors) == 9

def test_local_storage_path_traversal(storage_provider):
    invalid_keys = [
        "../test.txt",
        "..\\test.txt",
        "/absolute/path.txt",
        "C:/windows/system32",
        "organization/A/../../B/file.txt",
        "\\UNC\\path",
        "PhysicalDrive0",
        "test.\0.txt"
    ]
    
    for key in invalid_keys:
        with pytest.raises(StorageError):
            storage_provider.put(key, iter([b"data"]), expected_size=4)

def test_local_storage_verification(storage_provider):
    storage_key = "test_verify/file.bin"
    data = b"verifiable content"
    import hashlib
    sha256 = hashlib.sha256(data).hexdigest()
    md5 = hashlib.md5(data).hexdigest()
    
    storage_provider.put(storage_key, iter([data]), expected_size=len(data))
    
    meta = storage_provider.verify(storage_key, expected_size=len(data), expected_sha256=sha256, expected_md5=md5)
    assert meta["verified"] is True
    assert meta["sha256"] == sha256
    
    with pytest.raises(StorageError, match="Verification failed"):
        storage_provider.verify(storage_key, expected_size=999)
        
def test_local_storage_large_file_limit(storage_provider, monkeypatch):
    storage_provider.max_object_size = 10 # very small limit
    storage_key = "test_limit/file.bin"
    
    def data_iterator():
        yield b"chunk1"
        yield b"chunk2" # exceeds 10 bytes
        
    with pytest.raises(StorageError, match="exceeds maximum allowed"):
        storage_provider.put(storage_key, data_iterator())
