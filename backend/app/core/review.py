from sqlalchemy.orm import Session
from fastapi import HTTPException
from typing import List, Optional

from app import models
from app.schemas import ArtifactReviewCreate
from audit.chain import append_event

def create_artifact_review(
    db: Session,
    candidate_id: str,
    reviewer_id: str,
    review_data: ArtifactReviewCreate
) -> models.ArtifactReview:
    candidate = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Artifact candidate not found")
        
    # Get latest version
    latest_review = db.query(models.ArtifactReview)\
        .filter(models.ArtifactReview.artifact_candidate_id == candidate_id)\
        .order_by(models.ArtifactReview.version.desc())\
        .first()
        
    next_version = (latest_review.version + 1) if latest_review else 1
    
    new_review = models.ArtifactReview(
        artifact_candidate_id=candidate_id,
        reviewer_id=reviewer_id,
        decision=review_data.decision,
        reason=review_data.reason,
        version=next_version
    )
    db.add(new_review)
    db.commit()
    db.refresh(new_review)
    
    # Audit event
    event_type = "ARTIFACT_REVIEWED"
    if review_data.decision == "RELEVANT":
        event_type = "ARTIFACT_MARKED_RELEVANT"
    if review_data.decision == "NOT_RELEVANT":
        event_type = "ARTIFACT_MARKED_NOT_RELEVANT"
        
    append_event(
        db=db,
        operation_type="ARTIFACT_REVIEW",
        event_type=event_type,
        case_id=candidate.scan_job.evidence.case_id if candidate.scan_job and candidate.scan_job.evidence else None,
        operator=reviewer_id,
        event_data={
            "candidate_id": candidate_id,
            "decision": review_data.decision,
            "version": next_version,
            "reason": review_data.reason
        }
    )
    
    return new_review

def get_artifact_review_history(db: Session, candidate_id: str) -> List[models.ArtifactReview]:
    return db.query(models.ArtifactReview)\
        .filter(models.ArtifactReview.artifact_candidate_id == candidate_id)\
        .order_by(models.ArtifactReview.version.asc())\
        .all()
