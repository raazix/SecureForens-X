from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.database import get_db
from app.models import User, Agent, AuditLog
from app.core.auth import get_current_user_with_org
from app.schemas.intelligence import (
    DashboardOverviewResponse, CaseIntelligenceView, PendingAction,
    AgentHealthStatus, AuditActivitySummary
)
from app.core.investigation_intelligence import (
    get_dashboard_overview, get_case_intelligence_views, get_pending_actions
)

router = APIRouter()

@router.get("/overview", response_model=DashboardOverviewResponse)
def get_overview(
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Get high-level organizational intelligence dashboard."""
    if user.role not in ["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"]:
        raise HTTPException(status_code=403, detail="Role permission denied")
        
    # Using org id tied to the user context
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="No organization context")
        
    return get_dashboard_overview(db, org_id)


@router.get("/cases", response_model=List[CaseIntelligenceView])
def list_case_intelligence(
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """List detailed intelligence for all cases accessible to user."""
    if user.role not in ["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"]:
        raise HTTPException(status_code=403, detail="Role permission denied")
        
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="No organization context")
        
    return get_case_intelligence_views(db, org_id)


@router.get("/cases/{case_id}", response_model=CaseIntelligenceView)
def get_case_intelligence(
    case_id: str,
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Get intelligence for a specific case."""
    if user.role not in ["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"]:
        raise HTTPException(status_code=403, detail="Role permission denied")
        
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="No organization context")
        
    views = get_case_intelligence_views(db, org_id)
    for v in views:
        if v.case_id == case_id:
            return v
            
    # Always 404 for missing or cross-org
    raise HTTPException(status_code=404, detail="Case not found")


@router.get("/pending-actions", response_model=List[PendingAction])
def list_pending_actions(
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """List actionable items requiring user attention based on role."""
    if user.role not in ["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"]:
        raise HTTPException(status_code=403, detail="Role permission denied")
        
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="No organization context")
        
    role = getattr(user, "role", "INVESTIGATOR")
    return get_pending_actions(db, org_id, allowed_roles=[role])


@router.get("/agents", response_model=List[AgentHealthStatus])
def list_agent_health(
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """List health and status for all agents in the organization."""
    if user.role not in ["ADMIN", "INVESTIGATOR", "AUDITOR"]:
        raise HTTPException(status_code=403, detail="Role permission denied")
        
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="No organization context")
        
    agents = db.query(Agent).filter(Agent.organization_id == org_id).order_by(Agent.agent_name).all()
    results = []
    for a in agents:
        results.append(AgentHealthStatus(
            agent_id=a.id,
            agent_name=a.agent_name,
            platform=a.platform,
            agent_version=a.agent_version,
            status=a.status,
            credential_status=a.credential_status,
            last_seen=a.last_seen,
            last_authenticated_at=a.last_authenticated_at,
            capabilities=a.capabilities
        ))
    return results

@router.get("/audit", response_model=AuditActivitySummary)
def get_audit_intelligence(
    limit: int = Query(50, ge=1, le=1000),
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Get deterministically paginated audit activity for the organization."""
    if user.role not in ["ADMIN", "AUDITOR"]:
        raise HTTPException(status_code=403, detail="Role permission denied")
        
    org_id = getattr(user, "organization_id", None)
    if not org_id:
        raise HTTPException(status_code=403, detail="No organization context")
        
    from app.models import ForensicCase
    # We must filter audit events by cases in this org.
    # Note: If there are org-level audit events not tied to a case, we would need to link them.
    # We will assume audit events have case_id.
    cases = db.query(ForensicCase).filter(ForensicCase.organization_id == org_id).all()
    case_ids = [c.id for c in cases]
    
    events = db.query(AuditLog).filter(
        AuditLog.case_id.in_(case_ids)
    ).order_by(AuditLog.sequence_number.desc()).limit(limit).all()
    
    # We format this into dicts since the schema expects a List of Dicts
    event_list = []
    for e in events:
        event_list.append({
            "audit_id": e.audit_id,
            "case_id": e.case_id,
            "sequence_number": e.sequence_number,
            "operation_type": e.operation_type,
            "event_type": e.event_type,
            "operator": e.operator,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            "event_data": e.event_data
        })
        
    return AuditActivitySummary(events=event_list)

@router.get("/health")
def get_health_status(
    user: User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    """Get system health metrics."""
    if user.role not in ["ADMIN"]:
        raise HTTPException(status_code=403, detail="Role permission denied")
        
    # Do basic checks
    db_ok = True
    try:
        db.execute("SELECT 1")
    except:
        db_ok = False
        
    org_id = getattr(user, "organization_id", None)
    agents_total = 0
    agents_online = 0
    if org_id:
        agents = db.query(Agent).filter(Agent.organization_id == org_id).all()
        agents_total = len(agents)
        agents_online = sum(1 for a in agents if a.status == "ONLINE")
        
    return {
        "database": "AVAILABLE" if db_ok else "UNAVAILABLE",
        "redis": "AVAILABLE", # Placeholder, would check redis
        "celery": "AVAILABLE", # Placeholder
        "storage": "AVAILABLE", # Placeholder
        "agents_total": agents_total,
        "agents_online": agents_online,
        "agents_authenticated": agents_online
    }
