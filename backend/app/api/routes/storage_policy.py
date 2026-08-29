from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime
from pydantic import BaseModel
from app.database import get_db
from app import models
from app.core.auth import require_role, get_current_user
from audit.chain import append_event

router = APIRouter()

class RetentionUpdate(BaseModel):
    retention_until: Optional[datetime]

class LegalHoldRequest(BaseModel):
    resource_type: str # 'evidence_image' or 'recovered_file'
    resource_id: str
    legal_hold: bool
    reason: str

@router.patch("/evidence-image/{id}/retention")
def update_evidence_image_retention(
    id: str,
    payload: RetentionUpdate,
    current_user: models.User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db)
):
    image = db.query(models.EvidenceImage).filter(models.EvidenceImage.id == id).first()
    if not image:
        raise HTTPException(status_code=404, detail="EvidenceImage not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == image.evidence_id).first()
    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)
    
    if payload.retention_until and payload.retention_until.replace(tzinfo=None) < datetime.utcnow():
        raise HTTPException(status_code=400, detail="retention_until must be in the future")

    previous_value = image.retention_until
    image.retention_until = payload.retention_until
    
    append_event(
        db=db,
        operation_type="STORAGE_POLICY",
        event_type="RETENTION_POLICY_CHANGED",
        event_data={
            "resource_type": "EvidenceImage",
            "resource_id": id,
            "previous_retention": str(previous_value) if previous_value else None,
            "new_retention": str(payload.retention_until) if payload.retention_until else None,
            "user_id": current_user.id
        },
        case_id=evidence.case_id
    )
    
    db.commit()
    return {"status": "success", "retention_until": image.retention_until}

@router.patch("/recovered-file/{id}/retention")
def update_recovered_file_retention(
    id: str,
    payload: RetentionUpdate,
    current_user: models.User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db)
):
    recovered_file = db.query(models.RecoveredFile).filter(models.RecoveredFile.id == id).first()
    if not recovered_file:
        raise HTTPException(status_code=404, detail="RecoveredFile not found")
        
    from app.core.auth import verify_case_access
    verify_case_access(recovered_file.case_id, current_user, db)
    
    if payload.retention_until and payload.retention_until.replace(tzinfo=None) < datetime.utcnow():
        raise HTTPException(status_code=400, detail="retention_until must be in the future")

    previous_value = recovered_file.retention_until
    recovered_file.retention_until = payload.retention_until
    
    append_event(
        db=db,
        operation_type="STORAGE_POLICY",
        event_type="RETENTION_POLICY_CHANGED",
        event_data={
            "resource_type": "RecoveredFile",
            "resource_id": id,
            "previous_retention": str(previous_value) if previous_value else None,
            "new_retention": str(payload.retention_until) if payload.retention_until else None,
            "user_id": current_user.id
        },
        case_id=recovered_file.case_id
    )
    
    
    return {"status": "success", "retention_until": recovered_file.retention_until}

@router.delete("/evidence-image/{id}")
def delete_evidence_image(
    id: str,
    current_user: models.User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db)
):
    image = db.query(models.EvidenceImage).filter(models.EvidenceImage.id == id).first()
    if not image:
        raise HTTPException(status_code=404, detail="EvidenceImage not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == image.evidence_id).first()
    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)
    
    from app.core.retention import RetentionPolicy
    if not RetentionPolicy.can_delete_evidence_image(image):
        append_event(db, "STORAGE_POLICY", "STORAGE_RETENTION_BLOCKED", {"resource_id": id}, case_id=evidence.case_id)
        db.commit()
        raise HTTPException(status_code=403, detail="EvidenceImage cannot be deleted due to retention/legal hold policy or immutability")
        
    from storage.local import LocalStorageProvider
    provider = LocalStorageProvider()
    
    # Actually delete the storage object
    provider.delete(image.storage_key)
    
    # Mark in DB
    db.delete(image)
    
    append_event(db, "STORAGE_POLICY", "STORAGE_OBJECT_DELETED", {"resource_id": id, "storage_key": image.storage_key}, case_id=evidence.case_id)
    db.commit()
    return {"status": "success"}

@router.delete("/recovered-file/{id}")
def delete_recovered_file(
    id: str,
    current_user: models.User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db)
):
    recovered_file = db.query(models.RecoveredFile).filter(models.RecoveredFile.id == id).first()
    if not recovered_file:
        raise HTTPException(status_code=404, detail="RecoveredFile not found")
        
    from app.core.auth import verify_case_access
    verify_case_access(recovered_file.case_id, current_user, db)
    
    from app.core.retention import RetentionPolicy
    if not RetentionPolicy.can_delete_recovered_file(recovered_file):
        append_event(db, "STORAGE_POLICY", "STORAGE_RETENTION_BLOCKED", {"resource_id": id}, case_id=recovered_file.case_id)
        db.commit()
        raise HTTPException(status_code=403, detail="RecoveredFile cannot be deleted due to retention/legal hold policy")
        
    from storage.local import LocalStorageProvider
    provider = LocalStorageProvider()
    
    # Actually delete the storage object
    provider.delete(recovered_file.storage_path) # currently storage_path is used as key
    
    # Mark in DB
    db.delete(recovered_file)
    
    append_event(db, "STORAGE_POLICY", "STORAGE_OBJECT_DELETED", {"resource_id": id, "storage_key": recovered_file.storage_path}, case_id=recovered_file.case_id)
    db.commit()
    return {"status": "success"}
