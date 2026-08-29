from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, ForensicCase
from app.core.auth import get_current_user_with_org

from app.core.case_governance import evaluate_case_governance
from app.core.chain_of_custody import get_custody_chain, verify_custody_chain, export_custody_chain

router = APIRouter()

def _get_case_with_org_check(db: Session, case_id: str, org_id: str) -> ForensicCase:
    case = db.query(ForensicCase).filter(ForensicCase.id == case_id).first()
    if not case or case.organization_id != org_id:
        raise HTTPException(status_code=404, detail="Case not found")
    return case

@router.get("/{case_id}/governance")
def get_governance(
    case_id: str,
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Get the governance checklist and archive readiness for a case."""
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="User organization context required")
        
    _get_case_with_org_check(db, case_id, org_id)
    return evaluate_case_governance(db, case_id)

@router.get("/{case_id}/custody")
def get_custody(
    case_id: str,
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Get the chain of custody events for a case."""
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="User organization context required")
        
    _get_case_with_org_check(db, case_id, org_id)
    
    events = get_custody_chain(db, case_id)
    return {
        "case_id": case_id,
        "event_count": len(events),
        "events": [
            {
                "id": ev.id,
                "event_type": ev.event_type,
                "actor_type": ev.actor_type,
                "actor_id": ev.actor_id,
                "sequence_number": ev.sequence_number,
                "created_at": ev.created_at
            } for ev in events
        ]
    }

@router.get("/{case_id}/custody/verify")
def verify_custody(
    case_id: str,
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Verify the cryptographic integrity of the case's chain of custody."""
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="User organization context required")
        
    _get_case_with_org_check(db, case_id, org_id)
    return verify_custody_chain(db, case_id, organization_id=org_id)

@router.get("/{case_id}/custody/export")
def export_custody(
    case_id: str,
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Export the full chain of custody payload for a case."""
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="User organization context required")
        
    _get_case_with_org_check(db, case_id, org_id)
    return export_custody_chain(db, case_id)
