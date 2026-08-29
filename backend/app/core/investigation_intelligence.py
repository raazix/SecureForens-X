from sqlalchemy.orm import Session
from sqlalchemy import func, desc, or_
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from app.models import (
    ForensicCase, Evidence, AcquisitionJob, ScanJob, Agent, 
    SensitiveOperationRequest, EvidenceImage, ArtifactCandidate,
    ArtifactReview, AuditLog
)
from app.schemas.intelligence import (
    DashboardOverviewResponse, EvidenceGovernanceSummary, PipelineHealthSummary,
    ArtifactReviewIntelligence, CaseIntelligenceView, PendingAction,
    AgentHealthStatus, AuditActivitySummary
)
from app.core.risk import evaluate_case_risk
import uuid

def get_pending_actions(db: Session, org_id: str, allowed_roles: List[str] = None) -> List[PendingAction]:
    actions = []
    
    # 1. Unverified Evidence
    unverified = db.query(Evidence).join(ForensicCase).filter(
        ForensicCase.organization_id == org_id,
        Evidence.status == "REGISTERED",
        Evidence.acquisition_status.is_(None)
    ).all()
    for ev in unverified:
        actions.append(PendingAction(
            action_id=f"act-verify-{ev.id}",
            case_id=ev.case_id,
            resource_id=ev.id,
            action_type="VERIFY_EVIDENCE",
            priority="MEDIUM",
            reason="Evidence requires initial verification",
            required_role="INVESTIGATOR",
            created_at=ev.created_at
        ))
        
    # 2. Failed Scans
    failed_scans = db.query(ScanJob).join(Evidence).join(ForensicCase).filter(
        ForensicCase.organization_id == org_id,
        ScanJob.status == "FAILED"
    ).all()
    for s in failed_scans:
        actions.append(PendingAction(
            action_id=f"act-scan-{s.id}",
            case_id=s.evidence.case_id if s.evidence else None,
            resource_id=s.id,
            action_type="REVIEW_FAILED_SCAN",
            priority="HIGH",
            reason="Scan job failed and requires investigation",
            required_role="INVESTIGATOR",
            created_at=s.started_at or datetime.now(timezone.utc)
        ))
        
    # 3. Pending Approvals
    pending_ops = db.query(SensitiveOperationRequest).filter(
        SensitiveOperationRequest.organization_id == org_id,
        SensitiveOperationRequest.status == "PENDING"
    ).all()
    for op in pending_ops:
        actions.append(PendingAction(
            action_id=f"act-op-{op.id}",
            case_id=None,
            resource_id=op.id,
            action_type="APPROVE_SENSITIVE_OPERATION",
            priority="HIGH",
            reason="Sensitive operation pending approval",
            required_role="ADMIN",
            created_at=op.requested_at
        ))
        
    # 4. Pending Case Reviews
    pending_cases = db.query(ForensicCase).filter(
        ForensicCase.organization_id == org_id,
        ForensicCase.status.in_(["UNDER_REVIEW", "PENDING_APPROVAL"])
    ).all()
    for c in pending_cases:
        actions.append(PendingAction(
            action_id=f"act-case-{c.id}",
            case_id=c.id,
            resource_id=c.id,
            action_type="COMPLETE_CASE_REVIEW",
            priority="HIGH",
            reason="Case is awaiting TPI review and approval",
            required_role="REVIEWER",
            created_at=c.updated_at
        ))
        
    # Filter by role if provided
    if allowed_roles:
        actions = [a for a in actions if a.required_role in allowed_roles or "ADMIN" in allowed_roles]
        
    # Sort deterministically
    actions.sort(key=lambda x: (x.priority, x.created_at or datetime.now(timezone.utc), x.action_id))
    return actions

def get_case_intelligence_views(db: Session, org_id: str) -> List[CaseIntelligenceView]:
    cases = db.query(ForensicCase).filter(ForensicCase.organization_id == org_id).all()
    views = []
    
    # Load relationships needed for risk evaluation (could be optimized with eager loading in production)
    all_evidence = db.query(Evidence).filter(Evidence.case_id.in_([c.id for c in cases])).all()
    ev_by_case = {}
    for ev in all_evidence:
        ev_by_case.setdefault(ev.case_id, []).append(ev)
        
    all_acq = db.query(AcquisitionJob).join(Evidence).filter(Evidence.case_id.in_([c.id for c in cases])).all()
    acq_by_case = {}
    for acq in all_acq:
        acq_by_case.setdefault(acq.evidence.case_id, []).append(acq)
        
    all_scans = db.query(ScanJob).join(Evidence).filter(Evidence.case_id.in_([c.id for c in cases])).all()
    scan_by_case = {}
    for scan in all_scans:
        scan_by_case.setdefault(scan.evidence.case_id, []).append(scan)
        
    agents = db.query(Agent).filter(Agent.organization_id == org_id).all()
    ops = db.query(SensitiveOperationRequest).filter(SensitiveOperationRequest.organization_id == org_id, SensitiveOperationRequest.status == "PENDING").all()
    
    pending_actions = get_pending_actions(db, org_id)
    
    for case in cases:
        c_evidence = ev_by_case.get(case.id, [])
        c_acq = acq_by_case.get(case.id, [])
        c_scans = scan_by_case.get(case.id, [])
        c_ops = [op for op in ops if op.resource_id == case.id]
        
        risk = evaluate_case_risk(case, c_evidence, c_acq, c_scans, agents, c_ops)
        
        c_actions = [a for a in pending_actions if a.case_id == case.id]
        
        views.append(CaseIntelligenceView(
            case_id=case.case_id,
            name=case.name,
            status=case.status,
            risk_level=risk["risk_level"],
            risk_score=risk["score"],
            risk_reasons=risk["reasons"],
            evidence_status="SEALED" if all(e.status == "SEALED" for e in c_evidence) and c_evidence else "ACTIVE",
            acquisition_status="FAILED" if any(a.status == "FAILED" for a in c_acq) else "COMPLETED" if all(a.status == "COMPLETED" for a in c_acq) and c_acq else "PENDING",
            scan_status="FAILED" if any(s.status == "FAILED" for s in c_scans) else "COMPLETED" if all(s.status == "COMPLETED" for s in c_scans) and c_scans else "PENDING",
            review_status="PENDING", # Simplified for deterministic return
            certificate_status="SEALED" if case.status == "SEALED" else "PENDING",
            pending_actions=c_actions,
            last_activity=case.updated_at
        ))
        
    # Sort deterministically
    views.sort(key=lambda x: (x.risk_score, x.case_id), reverse=True)
    return views

def get_dashboard_overview(db: Session, org_id: str) -> DashboardOverviewResponse:
    # Cases
    cases = db.query(ForensicCase).filter(ForensicCase.organization_id == org_id).all()
    active_cases = sum(1 for c in cases if c.status not in ["CLOSED", "ARCHIVED"])
    cases_by_status = {}
    for c in cases:
        status_key = c.status or "UNKNOWN"
        cases_by_status[status_key] = cases_by_status.get(status_key, 0) + 1
        
    # Evidence Governance
    evidence = db.query(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id).all()
    images = db.query(EvidenceImage).join(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id).all()
    
    total_reg = len(evidence)
    total_sealed = sum(1 for e in evidence if e.status == "SEALED")
    total_verified = sum(1 for e in evidence if e.acquisition_status == "READY_FOR_ANALYSIS")
    
    images_verified = sum(1 for img in images if img.status == "VERIFIED")
    images_failed = sum(1 for img in images if img.status == "FAILED")
    immutable = sum(1 for img in images if getattr(img, "is_immutable", False))
    
    ev_gov = EvidenceGovernanceSummary(
        total_registered=total_reg,
        total_acquired=sum(1 for e in evidence if e.acquisition_status),
        total_verified=total_verified,
        total_sealed=total_sealed,
        images_verified=images_verified,
        images_failed=images_failed,
        legal_holds=0, # Hardcoded for now unless model supports it
        retention_warnings=0,
        immutable_objects=immutable,
        integrity_failures=sum(1 for e in evidence if e.acquisition_status == "INTEGRITY_FAILED")
    )
    
    # Pipeline Health
    acquisitions = db.query(AcquisitionJob).join(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id).all()
    scans = db.query(ScanJob).join(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id).all()
    
    pipe_health = PipelineHealthSummary(
        acquisitions_total=len(acquisitions),
        acquisitions_running=sum(1 for a in acquisitions if a.status in ["QUEUED", "RUNNING", "ACQUIRING", "HASHING_SOURCE", "HASHING_OUTPUT", "VERIFYING"]),
        acquisitions_completed=sum(1 for a in acquisitions if a.status == "COMPLETED"),
        acquisitions_failed=sum(1 for a in acquisitions if a.status == "FAILED"),
        scans_total=len(scans),
        scans_running=sum(1 for s in scans if s.status not in ["COMPLETED", "FAILED"]),
        scans_completed=sum(1 for s in scans if s.status == "COMPLETED"),
        scans_failed=sum(1 for s in scans if s.status == "FAILED")
    )
    
    # Artifact Reviews
    # Avoid N+1 and massive loading.
    # We will use simple query counts.
    # Note: ArtifactCandidate might not have org_id directly, we join up.
    total_cands = db.query(func.count(ArtifactCandidate.id)).join(ScanJob).join(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id).scalar() or 0
    total_reviews = db.query(func.count(ArtifactReview.id)).join(ArtifactCandidate).join(ScanJob).join(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id).scalar() or 0
    relevant = db.query(func.count(ArtifactReview.id)).join(ArtifactCandidate).join(ScanJob).join(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id, ArtifactReview.decision == "RELEVANT").scalar() or 0
    not_relevant = db.query(func.count(ArtifactReview.id)).join(ArtifactCandidate).join(ScanJob).join(Evidence).join(ForensicCase).filter(ForensicCase.organization_id == org_id, ArtifactReview.decision == "NOT_RELEVANT").scalar() or 0
    
    art_rev = ArtifactReviewIntelligence(
        total_candidates=total_cands,
        reviewed=total_reviews,
        pending=total_cands - total_reviews,
        relevant=relevant,
        not_relevant=not_relevant,
        needs_reconstruction=0,
        verified=0,
        rejected=0
    )
    
    # Agents
    agents = db.query(Agent).filter(Agent.organization_id == org_id).all()
    
    # Sensitive Ops
    pending_ops = db.query(func.count(SensitiveOperationRequest.id)).filter(SensitiveOperationRequest.organization_id == org_id, SensitiveOperationRequest.status == "PENDING").scalar() or 0
    
    # Recent Activity (AuditLog)
    # Get last 10 deterministic audit events. Note: We use sequence_number DESC
    audit_events = db.query(AuditLog).filter(AuditLog.case_id.in_([c.id for c in cases])).order_by(desc(AuditLog.sequence_number)).limit(10).all()
    recent = []
    for a in audit_events:
        recent.append({
            "audit_id": a.audit_id,
            "event_type": a.event_type,
            "timestamp": a.timestamp,
            "operator": a.operator
        })
        
    return DashboardOverviewResponse(
        organization_id=org_id,
        generated_at=datetime.now(timezone.utc),
        active_cases=active_cases,
        cases_by_status=cases_by_status,
        evidence_governance=ev_gov,
        pipeline_health=pipe_health,
        artifact_review=art_rev,
        agents_total=len(agents),
        agents_online=sum(1 for a in agents if a.status == "ONLINE"),
        agents_offline=sum(1 for a in agents if a.status == "OFFLINE"),
        agents_error=sum(1 for a in agents if a.status in ["ERROR", "REVOKED"]),
        pending_sensitive_operations=pending_ops,
        recent_activity=recent
    )
