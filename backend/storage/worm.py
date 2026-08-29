from enum import Enum
from typing import Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel

class StorageAssuranceLevel(str, Enum):
    LOCAL_APPLICATION_IMMUTABLE = "LOCAL_APPLICATION_IMMUTABLE"
    S3_OBJECT_LOCK = "S3_OBJECT_LOCK"
    S3_STANDARD = "S3_STANDARD"

class ObjectRetention(BaseModel):
    """Represents retention criteria applied to a storage object."""
    retention_until: Optional[datetime] = None
    legal_hold: bool = False
    immutable: bool = True
    storage_assurance: StorageAssuranceLevel

class WORMPolicy:
    """Provides utilities for checking Write-Once-Read-Many (WORM) constraints."""
    
    @staticmethod
    def is_deletion_permitted(retention: ObjectRetention, current_time: Optional[datetime] = None) -> bool:
        """
        Determines if an object is eligible for deletion according to WORM rules.
        """
        if current_time is None:
            current_time = datetime.utcnow()
            
        if retention.legal_hold:
            return False
            
        if retention.retention_until and retention.retention_until > current_time:
            return False
            
        return True

    @staticmethod
    def get_assurance_level(provider_type: str, object_lock_enabled: bool = False) -> StorageAssuranceLevel:
        """
        Derives the StorageAssuranceLevel based on provider type and configuration.
        """
        provider_type = provider_type.upper()
        if provider_type == "LOCAL":
            return StorageAssuranceLevel.LOCAL_APPLICATION_IMMUTABLE
        elif provider_type == "S3":
            if object_lock_enabled:
                return StorageAssuranceLevel.S3_OBJECT_LOCK
            return StorageAssuranceLevel.S3_STANDARD
        
        return StorageAssuranceLevel.LOCAL_APPLICATION_IMMUTABLE
