from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from pathlib import Path
import os
import sys
import subprocess
from app.database import get_db
from app import models
from app.schemas import CertificateResponse
from pydantic import BaseModel
from certificates.generator import generate_certificate
from audit import append_event
from app.core.auth import get_current_user, require_role, get_user_memberships, verify_case_access

router = APIRouter()
PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))

class CertificateCreate(BaseModel):
    case_id: str
    evidence_id: str

@router.post("", response_model=CertificateResponse)
def create_certificate(
    req: CertificateCreate, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    verify_case_access(req.case_id, current_user, db)
    try:
        append_event(db, "CERTIFICATION", "CERTIFICATE_GENERATION_STARTED", {"case_id": req.case_id, "evidence_id": req.evidence_id}, case_id=req.case_id)
        cert = generate_certificate(db, req.case_id, req.evidence_id, PROJECT_ROOT)
        append_event(db, "CERTIFICATION", "CERTIFICATE_GENERATED", {"certificate_id": cert.certificate_id, "hash": cert.certificate_hash}, case_id=req.case_id, device_id=cert.device_id)
        return cert
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Certificate generation failed: {str(e)}")

@router.get("", response_model=List[CertificateResponse])
def list_certificates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    query = db.query(models.Certificate)
    
    from app.core.config import settings
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        query = query.join(models.ForensicCase).filter(models.ForensicCase.organization_id.in_(org_ids))
        
    offset = (page - 1) * page_size
    certificates = query.order_by(models.Certificate.created_at.desc()).offset(offset).limit(page_size).all()
    return certificates

@router.get("/{certificate_id}", response_model=CertificateResponse)
def get_certificate(
    certificate_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    cert = db.query(models.Certificate).filter(models.Certificate.certificate_id == certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
        
    verify_case_access(cert.case_id, current_user, db)
    return cert

@router.get("/{certificate_id}/verify")
def verify_cert_api(
    certificate_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    cert = db.query(models.Certificate).filter(models.Certificate.certificate_id == certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
        
    verify_case_access(cert.case_id, current_user, db)
    
    verifier_path = PROJECT_ROOT / "backend" / "certificates" / "verify_certificate.py"
    cmd = [
        sys.executable,
        str(verifier_path),
        cert.export_path
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            append_event(db, "CERTIFICATION", "CERTIFICATE_VERIFICATION_PASSED", {"certificate_id": cert.certificate_id}, case_id=cert.case_id, device_id=cert.device_id)
            return {"valid": True, "output": result.stdout.strip()}
        else:
            append_event(db, "CERTIFICATION", "CERTIFICATE_VERIFICATION_FAILED", {"certificate_id": cert.certificate_id, "error": result.stdout.strip()}, case_id=cert.case_id, device_id=cert.device_id)
            return {"valid": False, "output": result.stdout.strip() + "\n" + result.stderr.strip()}
    except Exception as e:
        return {"valid": False, "output": str(e)}
