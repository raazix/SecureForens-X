from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from pathlib import Path
import os

from app import models
from app.database import get_db
from app.schemas import RecoveredFileResponse
from forensic_engine import attempt_reconstruction
from app.core.auth import get_current_user, require_role, verify_case_access

router = APIRouter()

PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../")))

@router.post("/candidates/{candidate_id}/reconstruct", response_model=RecoveredFileResponse)
def reconstruct_candidate(
    candidate_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    candidate = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
        
    scan_job = db.query(models.ScanJob).filter(models.ScanJob.id == candidate.scan_job_id).first()
    evidence = db.query(models.Evidence).filter(models.Evidence.id == scan_job.evidence_id).first()
    verify_case_access(evidence.case_id, current_user, db)

    try:
        recovered_file = attempt_reconstruction(candidate_id, db, PROJECT_ROOT)
        return recovered_file
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Reconstruction error: {str(e)}")

@router.get("/results/{recovered_file_id}", response_model=RecoveredFileResponse)
def get_recovered_file(
    recovered_file_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    rec_file = db.query(models.RecoveredFile).filter(models.RecoveredFile.id == recovered_file_id).first()
    if not rec_file:
        raise HTTPException(status_code=404, detail="Recovered file not found")
        
    candidate = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.id == rec_file.candidate_id).first()
    if candidate:
        scan_job = db.query(models.ScanJob).filter(models.ScanJob.id == candidate.scan_job_id).first()
        evidence = db.query(models.Evidence).filter(models.Evidence.id == scan_job.evidence_id).first()
        verify_case_access(evidence.case_id, current_user, db)
        
    return rec_file
