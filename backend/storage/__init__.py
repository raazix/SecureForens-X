import os
from .provider import StorageProvider, ImmutableStorageConflict, StorageError, ObjectNotFoundError, StorageIntegrityError
from .local import LocalStorageProvider
from app.core.config import settings

_provider_instance = None

def get_storage_provider() -> StorageProvider:
    global _provider_instance
    if _provider_instance is not None:
        return _provider_instance
        
    provider_type = os.environ.get("STORAGE_PROVIDER", getattr(settings, "STORAGE_PROVIDER", "LOCAL")).upper()
    
    if provider_type == "S3":
        try:
            from .s3 import S3StorageProvider
            _provider_instance = S3StorageProvider()
        except ImportError as e:
            raise StorageError(f"Cannot initialize S3StorageProvider: boto3 not installed or missing dependencies: {e}")
    elif provider_type == "LOCAL":
        _provider_instance = LocalStorageProvider()
    else:
        raise StorageError(f"Unsupported STORAGE_PROVIDER type: {provider_type}")
        
    return _provider_instance
