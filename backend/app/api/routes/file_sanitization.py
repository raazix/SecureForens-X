from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Dict, Any
from datetime import datetime
import uuid
import os

from app.database import get_db
from app import models, schemas
from pydantic import BaseModel

from windows_agent import FileSanitizer, ExecutionMode
from audit import append_event

router = APIRouter()

# Instantiate FileSanitizer with the project root
PROJECT_ROOT = os.environ.get("PROJECT_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))
sanitizer = FileSanitizer(PROJECT_ROOT)

class AnalyzeRequest(BaseModel):
    target_path: str

class FileSanitizationJobCreate(BaseModel):
    target_path: str

@router.post("/analyze")
def analyze_target(req: AnalyzeRequest):
    return sanitizer.get_target_metadata(req.target_path)

@router.post("/jobs", response_model=schemas.SanitizationJobResponse)
def create_file_sanitization_job(req: FileSanitizationJobCreate, db: Session = Depends(get_db)):
    meta = sanitizer.get_target_metadata(req.target_path)
    if not meta.get("allowed"):
        raise HTTPException(status_code=400, detail=meta.get("reason", "Path blocked."))
        
    pre_hash = sanitizer.compute_sha256(req.target_path)
    
    # We create a sanitization job. device_id is null since it's a file operation
    job_id = f"FJOB-{uuid.uuid4().hex[:8]}"
    
    db_job = models.SanitizationJob(
        sanitization_job_id=job_id,
        device_id=None,
        execution_mode=ExecutionMode.DEMO_MODE,
        requested_method="DEMO_LOGICAL_ERASURE",
        target_type=meta["target_type"],
        target_path=req.target_path,
        pre_operation_hash=pre_hash,
        operation_status="AWAITING_CONFIRMATION"
    )
    db.add(db_job)
    db.flush()
    
    append_event(db, "SANITIZATION", "SANITIZATION_CREATED", {"job_id": job_id, "target_path": req.target_path})
    
    db.commit()
    db.refresh(db_job)
    
    return db_job

@router.get("/jobs/{job_id}", response_model=schemas.SanitizationJobResponse)
def get_file_sanitization_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(models.SanitizationJob).filter(models.SanitizationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@router.post("/jobs/{job_id}/execute", response_model=schemas.SanitizationJobResponse)
def execute_file_sanitization(job_id: str, db: Session = Depends(get_db)):
    job = db.query(models.SanitizationJob).filter(models.SanitizationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    if job.operation_status != "AWAITING_CONFIRMATION":
        raise HTTPException(status_code=400, detail="Job not in confirmation state.")
        
    if job.execution_mode != ExecutionMode.DEMO_MODE:
         raise HTTPException(status_code=400, detail="Execution mode must be DEMO_MODE.")
         
    # Validate target hasn't moved/changed in an unsafe way
    meta = sanitizer.get_target_metadata(job.target_path)
    if not meta.get("allowed"):
         job.operation_status = "BLOCKED"
         job.error_reason = meta.get("reason")
         append_event(db, "SANITIZATION", "SANITIZATION_BLOCKED", {"job_id": job.sanitization_job_id, "reason": meta.get("reason")})
         db.commit()
         raise HTTPException(status_code=400, detail=meta.get("reason"))
         
    job.operation_status = "EXECUTING"
    job.started_at = datetime.utcnow()
    from app.main import emit_log
    emit_log(f"ARMING WIPE PROTOCOL for {job.target_path}...")
    emit_log("WARNING: Destructive action initiated.")
    
    # Execute
    emit_log("Overwriting sectors with 0x00 and random data...")
    result = sanitizer.execute_demo_erasure(job.target_path)
    if not result.get("success"):
        job.operation_status = "FAILED"
        job.error_reason = result.get("reason")
        db.commit()
        emit_log(f"ERASURE FAILED: {result.get('reason')}")
        raise HTTPException(status_code=500, detail=result.get("reason"))
        
    job.operation_status = "VERIFYING"
    job.actual_method = result.get("method")
    job.assurance_level = result.get("assurance")
    db.commit()
    
    # Verify
    emit_log("Verifying destruction entropy...")
    verified = sanitizer.verify_erasure(job.target_path)
    if verified:
        job.operation_status = "COMPLETED"
        job.verification_result = "PASSED"
        job.completed_at = datetime.utcnow()
        append_event(db, "SANITIZATION", "SANITIZATION_COMPLETED", {"job_id": job.sanitization_job_id, "method": job.actual_method})
        emit_log("[SUCCESS] DoD 5220.22-M Pass 1 Complete.")
    else:
        job.operation_status = "VERIFICATION_FAILED"
        job.verification_result = "FAILED"
        append_event(db, "SANITIZATION", "SANITIZATION_FAILED", {"job_id": job.sanitization_job_id, "error": "Verification Failed"})
        
    db.commit()
    return job
