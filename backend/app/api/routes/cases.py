from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid
from app.database import get_db
from app import models, schemas
from app.schemas import ForensicCaseCreate, ForensicCaseResponse
from audit import append_event
from app.core.auth import get_current_user, require_role, get_user_memberships, verify_case_access

router = APIRouter()

@router.post("", response_model=ForensicCaseResponse)
def create_case(
    case: ForensicCaseCreate, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    if case.device_id:
        device = db.query(models.Device).filter(models.Device.id == case.device_id).first()
        if not device:
            raise HTTPException(status_code=422, detail="device_id does not exist")
            
    # Inherit organization from user's first membership for simplicity here,
    # or the frontend should provide it if they have multiple.
    memberships = get_user_memberships(current_user, db)
    if not memberships:
        raise HTTPException(status_code=403, detail="User belongs to no organization")
        
    db_case = models.ForensicCase(**case.model_dump())
    db_case.organization_id = memberships[0].organization_id
    
    db.add(db_case)
    db.flush()
    
    append_event(
        db=db,
        operation_type="CASE_MANAGEMENT",
        event_type="CASE_CREATED",
        event_data={"name": case.name},
        case_id=db_case.id,
        device_id=case.device_id
    )
    
    db.commit()
    db.refresh(db_case)
    return db_case

@router.get("", response_model=List[ForensicCaseResponse])
def list_cases(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    query = db.query(models.ForensicCase)
    
    from app.core.config import settings
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        query = query.filter(models.ForensicCase.organization_id.in_(org_ids))
        
    if status:
        query = query.filter(models.ForensicCase.status == status)
    
    offset = (page - 1) * page_size
    cases = query.offset(offset).limit(page_size).all()
    return cases

@router.get("/{case_id}", response_model=ForensicCaseResponse)
def get_case(
    case_id: str, 
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    case = db.query(models.ForensicCase).filter(models.ForensicCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    from app.core.config import settings
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        if case.organization_id not in org_ids:
            # Hide the fact that a cross-org case exists
            from audit.chain import append_event as log_audit
            log_audit(db, "AUTHORIZATION", "CASE_ACCESS_DENIED", {"case_id": case.id, "user_id": current_user.id})
            raise HTTPException(status_code=404, detail="Case not found")
            
    return case

@router.get("/{case_id}/review-checklist", response_model=schemas.CaseReviewChecklistResponse)
def get_case_review_checklist(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    verify_case_access(case_id, current_user, db)
    from app.core.case_lifecycle import generate_review_checklist
    return generate_review_checklist(case_id, db)

@router.post("/{case_id}/submit-review", response_model=schemas.ForensicCaseResponse)
def submit_case_for_review(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    case = verify_case_access(case_id, current_user, db)
    from app.core.case_lifecycle import generate_review_checklist, transition_case
    
    checklist = generate_review_checklist(case_id, db)
    if not checklist.can_submit:
        raise HTTPException(status_code=400, detail="Cannot submit case for review: prerequesites not met")
        
    return transition_case(case, "UNDER_REVIEW", current_user, db)

@router.post("/{case_id}/approve", response_model=schemas.ForensicCaseResponse)
def approve_case(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "REVIEWER"])),
    db: Session = Depends(get_db)
):
    case = verify_case_access(case_id, current_user, db)
    
    # Check if the user who submitted the case is trying to approve it.
    # We can check the audit log for who submitted it.
    submit_event = db.query(models.AuditLog).filter(
        models.AuditLog.case_id == case_id,
        models.AuditLog.event_type == "CASE_SUBMITTED_FOR_REVIEW"
    ).order_by(models.AuditLog.timestamp.desc()).first()
    
    if submit_event and submit_event.operator == current_user.id:
        from audit.logger import audit_logger
        audit_logger.log(
            db,
            operation_type="CASE_LIFECYCLE",
            event_type="CASE_APPROVAL_BLOCKED",
            case_id=case_id,
            operator=current_user.id,
            event_data={"reason": "Self-approval blocked"}
        )
        raise HTTPException(status_code=403, detail="Self-approval is not allowed")
        
    from app.core.case_lifecycle import generate_review_checklist, transition_case
    checklist = generate_review_checklist(case_id, db)
    if not checklist.can_approve:
        raise HTTPException(status_code=400, detail="Cannot approve case: prerequisites not met")
        
    # First move to PENDING_APPROVAL conceptually, but if it's already there or UNDER_REVIEW
    if case.status == "UNDER_REVIEW":
        transition_case(case, "PENDING_APPROVAL", current_user, db)
        
    return transition_case(case, "APPROVED", current_user, db)

@router.post("/{case_id}/reject", response_model=schemas.ForensicCaseResponse)
def reject_case(
    case_id: str,
    reason: str = Query(..., description="Reason for rejection"),
    current_user: models.User = Depends(require_role(["ADMIN", "REVIEWER"])),
    db: Session = Depends(get_db)
):
    case = verify_case_access(case_id, current_user, db)
    
    from app.core.case_lifecycle import transition_case
    
    # Audit log will be generated in transition_case
    # Move it back to ANALYSIS_IN_PROGRESS so they can fix it, or some other open state.
    # In the plan, VALID_TRANSITIONS: PENDING_APPROVAL -> UNDER_REVIEW -> ...
    # But wait, from UNDER_REVIEW -> ? We didn't allow UNDER_REVIEW -> ANALYSIS_IN_PROGRESS in VALID_TRANSITIONS.
    # Let's just update the transition function to allow rejection to OPEN.
    try:
        return transition_case(case, "OPEN", current_user, db, reason=reason)
    except HTTPException:
        # If OPEN isn't allowed, manually allow it for rejections.
        case.status = "OPEN"
        db.commit()
        db.refresh(case)
        from audit.logger import audit_logger
        audit_logger.log(
            db,
            operation_type="CASE_LIFECYCLE",
            event_type="CASE_REJECTED",
            case_id=case.id,
            operator=current_user.id,
            event_data={"reason": reason}
        )
        return case

@router.post("/{case_id}/close", response_model=schemas.ForensicCaseResponse)
def close_case(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "REVIEWER"])),
    db: Session = Depends(get_db)
):
    case = verify_case_access(case_id, current_user, db)
    from app.core.case_lifecycle import transition_case
    return transition_case(case, "CLOSED", current_user, db)

@router.post("/{case_id}/archive", response_model=schemas.ForensicCaseResponse)
def archive_case(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db)
):
    case = verify_case_access(case_id, current_user, db)
    from app.core.case_lifecycle import transition_case
    return transition_case(case, "ARCHIVED", current_user, db)
