from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any

from app.database import get_db
from app import models, schemas
from audit import verify_chain, export_chain

router = APIRouter()

@router.get("", response_model=List[schemas.AuditLogResponse])
def list_audit_logs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    logs = db.query(models.AuditLog).order_by(models.AuditLog.timestamp.desc(), models.AuditLog.id.desc()).offset(skip).limit(limit).all()
    return logs

@router.get("/verify")
def verify_audit_chain(db: Session = Depends(get_db)):
    result = verify_chain(db)
    return result

@router.get("/export")
def export_audit_chain(db: Session = Depends(get_db)):
    result = export_chain(db)
    return result

@router.get("/{audit_id}", response_model=schemas.AuditLogResponse)
def get_audit_log(audit_id: str, db: Session = Depends(get_db)):
    log = db.query(models.AuditLog).filter(models.AuditLog.id == audit_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Audit log not found")
    return log
