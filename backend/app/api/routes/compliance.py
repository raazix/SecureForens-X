from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from app.core.auth import get_current_user, require_role, get_user_memberships
from app.core.config import settings
from app.schemas.compliance import (
    CaseComplianceReport,
    OrganizationComplianceReport,
    OperationalReadiness,
    ComplianceControl,
    IntegritySummary,
    ComplianceExportResponse
)
from app.core.compliance import (
    generate_case_compliance_report,
    generate_organization_compliance_report,
    generate_integrity_summary,
    evaluate_compliance_controls
)
from app.core.operational_readiness import check_operational_readiness
from audit import append_event

router = APIRouter()

def _check_case_access(db: Session, current_user: models.User, case_id: str) -> models.ForensicCase:
    case = db.query(models.ForensicCase).filter(
        (models.ForensicCase.case_id == case_id) | (models.ForensicCase.id == case_id)
    ).first()
    
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        if case.organization_id not in org_ids:
            from audit.chain import append_event as log_audit
            log_audit(db, "AUTHORIZATION", "COMPLIANCE_ACCESS_DENIED", {"case_id": case.id, "user_id": current_user.id})
            raise HTTPException(status_code=404, detail="Case not found")
            
    return case

def _check_org_access(db: Session, current_user: models.User, org_id: str):
    if getattr(settings, "AUTH_ENABLED", False):
        memberships = get_user_memberships(current_user, db)
        org_ids = [m.organization_id for m in memberships]
        if org_id not in org_ids and current_user.role != "ADMIN":
            from audit.chain import append_event as log_audit
            log_audit(db, "AUTHORIZATION", "ORG_COMPLIANCE_ACCESS_DENIED", {"org_id": org_id, "user_id": current_user.id})
            raise HTTPException(status_code=404, detail="Organization not found")

@router.get("/cases/{case_id}", response_model=CaseComplianceReport)
def get_case_compliance(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    case = _check_case_access(db, current_user, case_id)
    return generate_case_compliance_report(db, case.id)

@router.get("/cases/{case_id}/controls", response_model=list[ComplianceControl])
def get_case_controls(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    case = _check_case_access(db, current_user, case_id)
    return evaluate_compliance_controls(db, case)

@router.get("/cases/{case_id}/integrity", response_model=IntegritySummary)
def get_case_integrity(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    case = _check_case_access(db, current_user, case_id)
    return generate_integrity_summary(db, case.id)

@router.get("/organization", response_model=list[OrganizationComplianceReport])
def get_organization_compliance(
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    memberships = get_user_memberships(current_user, db)
    org_ids = [m.organization_id for m in memberships]
    
    if current_user.role == "ADMIN":
        # Admins can see all if no memberships are strictly enforced, but let's stick to memberships
        pass
        
    reports = []
    for org_id in org_ids:
        reports.append(generate_organization_compliance_report(db, org_id))
    return reports

@router.get("/organization/controls", response_model=list[ComplianceControl])
def get_organization_controls(
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    # Retrieve worst-case controls across the organization
    memberships = get_user_memberships(current_user, db)
    org_ids = [m.organization_id for m in memberships]
    
    cases = db.query(models.ForensicCase).filter(models.ForensicCase.organization_id.in_(org_ids)).all()
    all_controls = []
    for case in cases:
        all_controls.extend(evaluate_compliance_controls(db, case))
        
    # Aggregate or just return all for simplicity in this implementation
    return all_controls

@router.get("/organization/integrity", response_model=list[IntegritySummary])
def get_organization_integrity(
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    memberships = get_user_memberships(current_user, db)
    org_ids = [m.organization_id for m in memberships]
    
    cases = db.query(models.ForensicCase).filter(models.ForensicCase.organization_id.in_(org_ids)).all()
    all_integrity = []
    for case in cases:
        all_integrity.append(generate_integrity_summary(db, case.id))
        
    return all_integrity

@router.get("/readiness", response_model=OperationalReadiness)
def get_readiness(
    current_user: models.User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db)
):
    return check_operational_readiness()

@router.post("/cases/{case_id}/export", response_model=ComplianceExportResponse)
def trigger_compliance_export(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    case = _check_case_access(db, current_user, case_id)
    
    import uuid
    from worker.export_tasks import generate_case_export
    
    export_id = str(uuid.uuid4())
    export = models.CaseExport(
        id=export_id,
        case_id=case.id,
        organization_id=case.organization_id,
        requested_by=current_user.id,
        status="QUEUED",
        format_version="1.0",
        package_key=None,
        package_sha256=None,
        package_size=None,
        manifest_sha256=None
    )
    db.add(export)
    db.commit()
    
    # We will trigger the export task but specify that it includes compliance data by default now
    # or handle it transparently in the background worker
    generate_case_export.delay(export_id)
    
    return ComplianceExportResponse(
        export_id=export_id,
        status="QUEUED",
        message="Compliance export triggered successfully."
    )
