from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app import models
from app.schemas import ScanJobCreate, ScanJobResponse
from audit import append_event
from app.core.auth import get_current_user, require_role, get_user_memberships, verify_case_access

router = APIRouter()

@router.post("", response_model=ScanJobResponse)
def create_scan_job(
    job: ScanJobCreate, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=422, detail="evidence_id does not exist")
        
    verify_case_access(evidence.case_id, current_user, db)
        
    if evidence.acquisition_status != "READY_FOR_ANALYSIS":
        raise HTTPException(status_code=400, detail="Evidence is not ready for analysis")

    import uuid
    db_job = models.ScanJob(**job.model_dump())
    db_job.operation_id = getattr(db_job, "operation_id", None) or f"OP-{uuid.uuid4().hex[:8]}"
    db.add(db_job)
    db.flush()
    
    append_event(
        db=db,
        operation_type="FORENSIC_ANALYSIS",
        event_type="SCAN_CREATED",
        event_data={"scan_job_id": job.scan_job_id},
        case_id=evidence.case_id,
        device_id=evidence.source_device_id
    )
    
    db.commit()
    db.refresh(db_job)
    return db_job

@router.get("", response_model=List[ScanJobResponse])
def list_scan_jobs(
    evidence_id: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    query = db.query(models.ScanJob)
    
    from app.core.config import settings
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        query = query.join(models.Evidence).join(models.ForensicCase).filter(models.ForensicCase.organization_id.in_(org_ids))
        
    if evidence_id:
        query = query.filter(models.ScanJob.evidence_id == evidence_id)
    if status:
        query = query.filter(models.ScanJob.status == status)
    
    offset = (page - 1) * page_size
    jobs = query.offset(offset).limit(page_size).all()
    return jobs

@router.get("/{scan_job_id}", response_model=ScanJobResponse)
def get_scan_job(
    scan_job_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    job = db.query(models.ScanJob).filter(models.ScanJob.id == scan_job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Scan job not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
    verify_case_access(evidence.case_id, current_user, db)
    return job


from pathlib import Path
import os

PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))

from worker.tasks import execute_scan

@router.post("/{scan_job_id}/execute", response_model=ScanJobResponse)
def execute_scan_job(
    scan_job_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    job = db.query(models.ScanJob).filter(models.ScanJob.id == scan_job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Scan job not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
    verify_case_access(evidence.case_id, current_user, db)
        
    if job.status not in ["CREATED", "FAILED"]:
        raise HTTPException(status_code=400, detail=f"Cannot start job in state {job.status}")

    try:
        # Mark as queued
        job.status = "QUEUED"
        job.current_stage = "QUEUED"
        db.commit()
        
        # Dispatch to celery
        from app.main import emit_log
        emit_log(f"Queuing scan job {scan_job_id} for analysis...")
        emit_log(f"Target Evidence ID: {job.evidence_id}")
        
        task = execute_scan.delay(scan_job_id)
        job.celery_task_id = task.id
        db.commit()
        db.refresh(job)
        return job
    except Exception as e:
        job.status = "FAILED"
        job.error_information = f"Failed to enqueue job: {str(e)}"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Internal queuing error: {str(e)}")


from app.schemas import ArtifactCandidateResponse
@router.get("/{scan_job_id}/candidates", response_model=List[ArtifactCandidateResponse])
def get_scan_candidates(
    scan_job_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    job = db.query(models.ScanJob).filter(models.ScanJob.id == scan_job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Scan job not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
    verify_case_access(evidence.case_id, current_user, db)
    
    candidates = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.scan_job_id == scan_job_id).all()
    return candidates
