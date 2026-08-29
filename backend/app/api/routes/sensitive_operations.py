from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import User, SensitiveOperationRequest
from app.core.auth import get_current_user, require_role, get_user_memberships
from app.schemas import SensitiveOperationRequestCreate, SensitiveOperationRequestResponse

router = APIRouter()

@router.post("", response_model=SensitiveOperationRequestResponse)
def create_sensitive_operation(
    req: SensitiveOperationRequestCreate,
    current_user: User = Depends(require_role(["INVESTIGATOR", "ADMIN"])),
    db: Session = Depends(get_db)
):
    # Determine the organization for the request based on user memberships.
    # In a full multi-org scenario, the user would specify which org. 
    # Here we pick their first membership for simplicity since it's a demo constraint.
    memberships = get_user_memberships(current_user, db)
    if not memberships:
        raise HTTPException(status_code=403, detail="User has no organization memberships")
    
    org_id = memberships[0].organization_id

    op_req = SensitiveOperationRequest(
        organization_id=org_id,
        requested_by=current_user.id,
        operation_type=req.operation_type,
        resource_id=req.resource_id,
        reason=req.reason,
        status="PENDING"
    )
    db.add(op_req)
    db.commit()
    db.refresh(op_req)

    from audit.chain import append_event
    append_event(db, "SENSITIVE_OPERATION", "SENSITIVE_OPERATION_REQUESTED", {
        "operation_id": op_req.id,
        "type": op_req.operation_type,
        "user_id": current_user.id,
        "organization_id": org_id
    })

    return op_req

@router.get("/{id}", response_model=SensitiveOperationRequestResponse)
def get_sensitive_operation(
    id: str,
    current_user: User = Depends(require_role(["ADMIN", "REVIEWER", "INVESTIGATOR", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    op_req = db.query(SensitiveOperationRequest).filter(SensitiveOperationRequest.id == id).first()
    if not op_req:
        raise HTTPException(status_code=404, detail="Request not found")
        
    memberships = get_user_memberships(current_user, db)
    user_orgs = [m.organization_id for m in memberships]
    
    if op_req.organization_id not in user_orgs:
        raise HTTPException(status_code=404, detail="Request not found")
        
    return op_req

@router.post("/{id}/approve")
def approve_sensitive_operation(
    id: str,
    current_user: User = Depends(require_role(["ADMIN", "REVIEWER"])),
    db: Session = Depends(get_db)
):
    op_req = db.query(SensitiveOperationRequest).filter(SensitiveOperationRequest.id == id).first()
    if not op_req:
        raise HTTPException(status_code=404, detail="Request not found")
        
    memberships = get_user_memberships(current_user, db)
    user_orgs = [m.organization_id for m in memberships]
    
    if op_req.organization_id not in user_orgs:
        raise HTTPException(status_code=404, detail="Request not found")
        
    # Self-approval check
    if op_req.requested_by == current_user.id:
        from audit.chain import append_event
        append_event(db, "AUTHORIZATION", "ROLE_PERMISSION_DENIED", {
            "user_id": current_user.id, 
            "reason": "Attempted self-approval"
        })
        raise HTTPException(status_code=403, detail="Cannot self-approve requests")
        
    if op_req.status != "PENDING":
        raise HTTPException(status_code=400, detail="Request is not in PENDING state")
        
    op_req.status = "APPROVED"
    op_req.approved_by = current_user.id
    
    from datetime import datetime, timezone
    op_req.approved_at = datetime.now(timezone.utc)
    db.commit()
    
    from audit.chain import append_event
    append_event(db, "SENSITIVE_OPERATION", "SENSITIVE_OPERATION_APPROVED", {
        "operation_id": op_req.id,
        "approver_id": current_user.id
    })
    
    return {"status": "success", "operation_id": op_req.id, "new_state": "APPROVED"}

@router.post("/{id}/reject")
def reject_sensitive_operation(
    id: str,
    current_user: User = Depends(require_role(["ADMIN", "REVIEWER"])),
    db: Session = Depends(get_db)
):
    op_req = db.query(SensitiveOperationRequest).filter(SensitiveOperationRequest.id == id).first()
    if not op_req:
        raise HTTPException(status_code=404, detail="Request not found")
        
    memberships = get_user_memberships(current_user, db)
    user_orgs = [m.organization_id for m in memberships]
    
    if op_req.organization_id not in user_orgs:
        raise HTTPException(status_code=404, detail="Request not found")
        
    if op_req.status != "PENDING":
        raise HTTPException(status_code=400, detail="Request is not in PENDING state")
        
    op_req.status = "REJECTED"
    op_req.approved_by = current_user.id
    db.commit()
    
    from audit.chain import append_event
    append_event(db, "SENSITIVE_OPERATION", "SENSITIVE_OPERATION_REJECTED", {
        "operation_id": op_req.id,
        "rejector_id": current_user.id
    })
    return {"status": "success", "operation_id": op_req.id, "new_state": "REJECTED"}

@router.post("/{id}/execute")
def execute_sensitive_operation(
    id: str,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db)
):
    op_req = db.query(SensitiveOperationRequest).filter(SensitiveOperationRequest.id == id).first()
    if not op_req:
        raise HTTPException(status_code=404, detail="Request not found")
        
    memberships = get_user_memberships(current_user, db)
    user_orgs = [m.organization_id for m in memberships]
    
    if op_req.organization_id not in user_orgs:
        raise HTTPException(status_code=404, detail="Request not found")
        
    if op_req.status != "APPROVED":
        raise HTTPException(status_code=400, detail="Request must be APPROVED before execution")
        
    # Example operation types: "SET_LEGAL_HOLD", "REMOVE_LEGAL_HOLD"
    if op_req.operation_type in ["SET_LEGAL_HOLD", "REMOVE_LEGAL_HOLD"]:
        new_state = (op_req.operation_type == "SET_LEGAL_HOLD")
        
        # Determine resource type by some convention, e.g. "EVIDENCE_IMAGE:123"
        if op_req.resource_id.startswith("EVIDENCE_IMAGE:"):
            res_id = op_req.resource_id.split(":", 1)[1]
            resource = db.query(models.EvidenceImage).filter(models.EvidenceImage.id == res_id).first()
            if resource:
                resource.legal_hold = new_state
        elif op_req.resource_id.startswith("RECOVERED_FILE:"):
            res_id = op_req.resource_id.split(":", 1)[1]
            resource = db.query(models.RecoveredFile).filter(models.RecoveredFile.id == res_id).first()
            if resource:
                resource.legal_hold = new_state
        else:
            raise HTTPException(status_code=400, detail="Unknown resource format in resource_id")
            
        if not resource:
            raise HTTPException(status_code=404, detail="Target resource not found")

    else:
        raise HTTPException(status_code=400, detail=f"Unsupported operation type: {op_req.operation_type}")

    op_req.status = "EXECUTED"
    db.commit()
    
    from audit.chain import append_event
    append_event(db, "SENSITIVE_OPERATION", "SENSITIVE_OPERATION_EXECUTED", {
        "operation_id": op_req.id,
        "executor_id": current_user.id
    })
    
    return {"status": "success", "operation_id": op_req.id, "new_state": "EXECUTED"}
