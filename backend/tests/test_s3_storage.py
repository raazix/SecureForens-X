import pytest
import os
from unittest.mock import patch, MagicMock
from storage.s3 import S3StorageProvider
from storage.worm import WORMPolicy, StorageAssuranceLevel

def test_s3_storage_provider_init():
    with patch.dict(os.environ, {"S3_BUCKET": "test-bucket", "S3_ENDPOINT_URL": "http://localhost:9000"}):
        provider = S3StorageProvider()
        assert provider.bucket == "test-bucket"

def test_worm_policy():
    assurance = WORMPolicy.get_assurance_level("S3", object_lock_enabled=True)
    assert assurance == StorageAssuranceLevel.S3_OBJECT_LOCK
    
    assurance = WORMPolicy.get_assurance_level("LOCAL", object_lock_enabled=False)
    assert assurance == StorageAssuranceLevel.LOCAL_APPLICATION_IMMUTABLE

def test_s3_key_normalization():
    with patch.dict(os.environ, {"S3_BUCKET": "test-bucket"}):
        provider = S3StorageProvider()
        
        # Valid key
        key = provider._normalize_key("organization/org1/case/case1/test")
        assert key == "organization/org1/case/case1/test"
        
        # Invalid keys
        from storage.provider import StorageError
        with pytest.raises(StorageError):
            provider._normalize_key("test") # missing organization namespace
            
        with pytest.raises(StorageError):
            provider._normalize_key("../organization/org1/test")
            
        with pytest.raises(StorageError):
            provider._normalize_key("organization/org1/\0test")
