from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app import models, schemas
from app.core.auth import require_role, verify_case_access
from app.core.review import create_artifact_review, get_artifact_review_history

router = APIRouter()

@router.post("/{artifact_id}/review", response_model=schemas.ArtifactReviewResponse)
def review_artifact(
    artifact_id: str,
    review_data: schemas.ArtifactReviewCreate,
    current_user: models.User = Depends(require_role(["ADMIN", "REVIEWER", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    candidate = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.id == artifact_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Artifact candidate not found")
        
    case_id = candidate.scan_job.evidence.case_id if candidate.scan_job and candidate.scan_job.evidence else None
    if not case_id:
        raise HTTPException(status_code=400, detail="Artifact is not linked to a case")
        
    # verify org access
    verify_case_access(case_id, current_user, db)
    
    # Investigators can only review artifacts if the case is not yet submitted for review (e.g. ANALYSIS_IN_PROGRESS)
    case = db.query(models.ForensicCase).filter(models.ForensicCase.id == case_id).first()
    memberships = {m.organization_id: m.role for m in current_user.memberships}
    role = memberships.get(case.organization_id)
    
    if role == "INVESTIGATOR":
        if case.status in ["UNDER_REVIEW", "PENDING_APPROVAL", "APPROVED", "CLOSED", "ARCHIVED"]:
            raise HTTPException(status_code=403, detail="Investigators cannot review artifacts after case submission")
    
    return create_artifact_review(db, artifact_id, current_user.id, review_data)

@router.get("/{artifact_id}/reviews", response_model=List[schemas.ArtifactReviewResponse])
def get_artifact_reviews(
    artifact_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "REVIEWER", "INVESTIGATOR", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    candidate = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.id == artifact_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Artifact candidate not found")
        
    case_id = candidate.scan_job.evidence.case_id if candidate.scan_job and candidate.scan_job.evidence else None
    if not case_id:
        raise HTTPException(status_code=400, detail="Artifact is not linked to a case")
        
    # verify org access
    verify_case_access(case_id, current_user, db)
    
    return get_artifact_review_history(db, artifact_id)
