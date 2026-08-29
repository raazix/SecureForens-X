from datetime import datetime, timezone
from typing import Optional
from app.models import EvidenceImage, RecoveredFile

class RetentionPolicy:
    """
    Abstractions for enterprise forensic retention policies.
    """

    @staticmethod
    def is_expired(retention_until: Optional[datetime]) -> bool:
        """
        Check if the current time has passed the retention_until date.
        If retention_until is None, it is not expired (kept indefinitely).
        """
        if not retention_until:
            return False
            
        # Ensure UTC comparison
        now = datetime.now(timezone.utc)
        
        # If retention_until is naive, assume UTC
        if retention_until.tzinfo is None:
            retention_until = retention_until.replace(tzinfo=timezone.utc)
            
        return now > retention_until

    @staticmethod
    def can_delete_evidence_image(image: EvidenceImage) -> bool:
        """
        Determine if an EvidenceImage can be deleted.
        Rules:
        - Forensic evidence defaults to IMMUTABLE with NO AUTOMATIC DELETION.
        - Cannot be deleted if on legal hold.
        - Cannot be deleted if not expired (if retention policy exists).
        - Generally should not be deleted unless specifically authorized by Admin (handled in API).
        """
        if image.legal_hold:
            return False
            
        if image.retention_until and not RetentionPolicy.is_expired(image.retention_until):
            return False
            
        return True

    @staticmethod
    def can_delete_recovered_file(file: RecoveredFile) -> bool:
        """
        Determine if a RecoveredFile can be deleted.
        Rules:
        - Cannot be deleted if on legal hold.
        - Cannot be deleted if not expired (if retention policy exists).
        """
        if file.legal_hold:
            return False
            
        if file.retention_until and not RetentionPolicy.is_expired(file.retention_until):
            return False
            
        return True

    @staticmethod
    def requires_approval() -> bool:
        """
        Indicates if an operation requires TPI (Two-Person Integrity) approval.
        Modifying legal hold requires approval.
        """
        return True
