from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
import uuid

from app.database import get_db
from app import models
from app.schemas import AcquisitionJobResponse, EvidenceImageResponse, AcquisitionStartRequest
from worker.tasks import acquire_evidence_task
from forensic_engine.validators import is_safe_evidence_path
import os
from pathlib import Path
from app.core.auth import require_role

router = APIRouter()
PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))

@router.post("/start", response_model=AcquisitionJobResponse, status_code=202)
def start_acquisition(
    req: AcquisitionStartRequest, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    evidence_id = req.evidence_id
    evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)

    agent = None
    if req.agent_id:
        agent = db.query(models.Agent).filter(
            models.Agent.id == req.agent_id,
            models.Agent.organization_id == current_user.organization_id
        ).first()
        if not agent:
            raise HTTPException(status_code=403, detail="Agent not found or access denied")
        if agent.status not in ["ONLINE"]:
            raise HTTPException(status_code=400, detail=f"Agent is not ONLINE. Status: {agent.status}")
        
        # Capability check
        if not agent.capabilities or not agent.capabilities.get("READ_ONLY_DEVICE_ACCESS"):
            raise HTTPException(status_code=400, detail="Agent does not support read-only device access")

        if not req.device_id:
            raise HTTPException(status_code=400, detail="device_id must be provided when agent_id is used")

    else:
        # Safety check on local source path
        is_safe, err = is_safe_evidence_path(evidence.source_path, PROJECT_ROOT)
        if not is_safe:
            raise HTTPException(status_code=400, detail=f"Safety block: {err}")

    # Idempotency check: don't start if already acquired
    existing_img = db.query(models.EvidenceImage).filter(models.EvidenceImage.evidence_id == evidence.id).first()
    if existing_img:
        raise HTTPException(status_code=400, detail="Evidence already acquired")

    existing_job = db.query(models.AcquisitionJob).filter(
        models.AcquisitionJob.evidence_id == evidence.id,
        models.AcquisitionJob.status.in_(["QUEUED", "RUNNING"])
    ).first()
    
    if existing_job:
        return existing_job

    operation_id = f"OP-ACQ-{uuid.uuid4().hex[:8]}"

    job = models.AcquisitionJob(
        evidence_id=evidence.id,
        status="QUEUED",
        operation_id=operation_id,
        agent_id=req.agent_id,
        device_id=req.device_id
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Dispatch to celery
    acquire_evidence_task.delay(job.id)

    return job

@router.get("/{job_id}", response_model=AcquisitionJobResponse)
def get_acquisition_job(
    job_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    job = db.query(models.AcquisitionJob).filter(models.AcquisitionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)
    
    return job

@router.get("/{job_id}/manifest")
def get_acquisition_manifest(
    job_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    job = db.query(models.AcquisitionJob).filter(models.AcquisitionJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)
        
    image = db.query(models.EvidenceImage).filter(models.EvidenceImage.acquisition_job_id == job.id).first()
    if not image:
        raise HTTPException(status_code=404, detail="Manifest not available (Acquisition incomplete or failed)")
        
    return {
        "schema_version": "1.0",
        "image_type": image.image_type,
        "source_size": image.source_size,
        "sha256": image.sha256_hash,
        "md5": image.md5_hash,
        "chunk_size": image.metadata_json.get("chunk_size", 65536) if image.metadata_json else 65536,
        "tool_version": image.metadata_json.get("tool_version", "SecureForens-X 2.0") if image.metadata_json else "SecureForens-X 2.0"
    }

@router.get("/images/all", response_model=List[EvidenceImageResponse])
def list_evidence_images(
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    query = db.query(models.EvidenceImage)
    from app.core.config import settings
    if getattr(settings, "AUTH_ENABLED", False):
        from app.core.auth import get_user_memberships
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        query = query.join(models.Evidence).join(models.ForensicCase).filter(models.ForensicCase.organization_id.in_(org_ids))
        
    images = query.all()
    return images
