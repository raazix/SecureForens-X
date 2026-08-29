from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app import models
from app.schemas import EvidenceCreate, EvidenceResponse
from audit import append_event
from app.core.auth import get_current_user, require_role, get_user_memberships

router = APIRouter()

import os
from pathlib import Path
from datetime import datetime
from forensic_engine import is_safe_evidence_path, calculate_sha256, calculate_directory_sha256

# Instantiate PROJECT_ROOT
PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))

@router.post("", response_model=EvidenceResponse)
def create_evidence(
    evidence: EvidenceCreate, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    case = db.query(models.ForensicCase).filter(models.ForensicCase.id == evidence.case_id).first()
    if not case:
        raise HTTPException(status_code=422, detail="case_id does not exist")
        
    from app.core.config import settings
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        if case.organization_id not in org_ids:
            from audit.chain import append_event as log_audit
            log_audit(db, "AUTHORIZATION", "EVIDENCE_ACCESS_DENIED", {"case_id": case.id, "user_id": current_user.id})
            raise HTTPException(status_code=404, detail="Case not found")

    if evidence.source_device_id:
        device = db.query(models.Device).filter(models.Device.id == evidence.source_device_id).first()
        if not device:
            raise HTTPException(status_code=422, detail="source_device_id does not exist")

    # Check if it's an agent device path (e.g. SYNTH-DEV-01 or PhysicalDrive)
    is_device_path = evidence.source_path.startswith("SYNTH-DEV-") or "\\\\.\\" in evidence.source_path or evidence.source_path.startswith("/dev/")
    
    if is_device_path:
        evidence_data = evidence.model_dump()
        evidence_data["evidence_type"] = "DEVICE"
        evidence_data["size"] = 0 # Will be populated upon acquisition
        evidence_data["sha256"] = "" # Will be populated upon acquisition
        evidence_data["acquisition_timestamp"] = datetime.utcnow()
        evidence_data["acquisition_status"] = "PENDING"
        evidence_data["read_only_flag"] = True
    else:
        # Forensic Evidence Registration Logic for Local Files
        is_safe, error_msg = is_safe_evidence_path(evidence.source_path, PROJECT_ROOT)
        if not is_safe:
            raise HTTPException(status_code=400, detail=error_msg)
            
        target_path = Path(evidence.source_path).resolve()
        is_file = target_path.is_file()
        
        evidence_data = evidence.model_dump()
        evidence_data["evidence_type"] = "FILE" if is_file else "DIRECTORY"
        
        # Calculate Size
        if is_file:
            evidence_data["size"] = target_path.stat().st_size
            evidence_data["sha256"] = calculate_sha256(str(target_path))
        else:
            evidence_data["size"] = sum(f.stat().st_size for f in target_path.glob('**/*') if f.is_file())
            evidence_data["sha256"] = calculate_directory_sha256(str(target_path))
            
        evidence_data["acquisition_timestamp"] = datetime.utcnow()
        evidence_data["acquisition_status"] = "READY_FOR_ANALYSIS"
        evidence_data["read_only_flag"] = True

    db_evidence = models.Evidence(**evidence_data)
    db.add(db_evidence)
    db.flush()
    
    append_event(
        db=db,
        operation_type="EVIDENCE_MANAGEMENT",
        event_type="EVIDENCE_REGISTERED",
        event_data={"source_path": evidence_data["source_path"], "size": evidence_data["size"], "sha256": evidence_data["sha256"]},
        case_id=evidence.case_id,
        device_id=evidence.source_device_id
    )
    
    db.commit()
    db.refresh(db_evidence)
    return db_evidence

@router.get("", response_model=List[EvidenceResponse])
def list_evidence(
    case_id: Optional[str] = None,
    device_id: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    query = db.query(models.Evidence)
    
    from app.core.config import settings
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        query = query.join(models.ForensicCase).filter(models.ForensicCase.organization_id.in_(org_ids))
        
    if case_id:
        query = query.filter(models.Evidence.case_id == case_id)
    if device_id:
        query = query.filter(models.Evidence.source_device_id == device_id)
    
    offset = (page - 1) * page_size
    evidence_items = query.offset(offset).limit(page_size).all()
    return evidence_items

@router.get("/{evidence_id}", response_model=EvidenceResponse)
def get_evidence(
    evidence_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")
        
    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)
    return evidence

@router.post("/{evidence_id}/verify")
def verify_evidence(
    evidence_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER"])),
    db: Session = Depends(get_db)
):
    evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")
        
    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)
        
    is_safe, error_msg = is_safe_evidence_path(evidence.source_path, PROJECT_ROOT)
    if not is_safe:
        evidence.acquisition_status = "INTEGRITY_FAILED"
        append_event(db, "EVIDENCE_MANAGEMENT", "EVIDENCE_INTEGRITY_FAILED", {"reason": error_msg}, case_id=evidence.case_id)
        db.commit()
        return {
            "evidence_id": evidence.id,
            "expected_sha256": evidence.sha256,
            "observed_sha256": None,
            "result": "MISMATCH",
            "reason": error_msg
        }
        
    target_path = Path(evidence.source_path).resolve()
    
    if target_path.is_file():
        observed_sha256 = calculate_sha256(str(target_path))
    else:
        observed_sha256 = calculate_directory_sha256(str(target_path))
        
    if observed_sha256 == evidence.sha256:
        evidence.acquisition_status = "READY_FOR_ANALYSIS"
        append_event(db, "EVIDENCE_MANAGEMENT", "EVIDENCE_VERIFIED", {"observed_sha256": observed_sha256}, case_id=evidence.case_id)
        db.commit()
        return {
            "evidence_id": evidence.id,
            "expected_sha256": evidence.sha256,
            "observed_sha256": observed_sha256,
            "result": "MATCH"
        }
    else:
        evidence.acquisition_status = "INTEGRITY_FAILED"
        append_event(db, "EVIDENCE_MANAGEMENT", "EVIDENCE_INTEGRITY_FAILED", {"expected": evidence.sha256, "observed": observed_sha256}, case_id=evidence.case_id)
        db.commit()
        return {
            "evidence_id": evidence.id,
            "expected_sha256": evidence.sha256,
            "observed_sha256": observed_sha256,
            "result": "MISMATCH"
        }
