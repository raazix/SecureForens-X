from typing import List, Dict, Any
from app.models import ForensicCase, Evidence, AcquisitionJob, ScanJob, Agent, SensitiveOperationRequest

def evaluate_case_risk(
    case: ForensicCase, 
    evidence_items: List[Evidence], 
    acquisitions: List[AcquisitionJob], 
    scans: List[ScanJob],
    agents: List[Agent],
    pending_operations: List[SensitiveOperationRequest]
) -> Dict[str, Any]:
    """
    Deterministic rule-based risk evaluation for a case.
    NO ML, NO AI, purely deterministic based on authoritative DB states.
    """
    score = 0
    reasons = []
    
    # Check for Critical Risks
    has_integrity_failure = False
    for ev in evidence_items:
        if ev.acquisition_status == "INTEGRITY_FAILED":
            has_integrity_failure = True
            reasons.append(f"Evidence {ev.id} integrity failure")
            
    if has_integrity_failure:
        return {"risk_level": "CRITICAL", "score": 100, "reasons": reasons}
        
    # Check High Risks
    has_failed_acquisition = any(acq.status == "FAILED" for acq in acquisitions)
    has_failed_scan = any(s.status == "FAILED" for s in scans)
    has_revoked_agent = any(a.status in ["REVOKED", "ERROR", "OFFLINE"] for a in agents if any(acq.agent_id == a.id for acq in acquisitions))
    has_pending_operation = len(pending_operations) > 0
    
    if has_failed_acquisition:
        score += 80
        reasons.append("Failed acquisition job detected")
    if has_failed_scan:
        score += 80
        reasons.append("Failed scan job detected")
    if has_revoked_agent:
        score += 85
        reasons.append("Revoked or offline agent involved in active work")
    if has_pending_operation:
        score += 70
        reasons.append(f"{len(pending_operations)} sensitive operations require approval")
        
    if score >= 70:
        return {"risk_level": "HIGH", "score": min(score, 99), "reasons": reasons}
        
    # Check Medium Risks
    has_unverified_evidence = any(ev.status == "REGISTERED" and not ev.acquisition_status for ev in evidence_items)
    # Mocking retention warning based on a basic check, real would use actual timestamps
    retention_approaching = False # Would calculate if nearing deadline
    
    # We don't have artifacts loaded directly here, so we'd check case status
    pending_review = case.status in ["UNDER_REVIEW", "PENDING_APPROVAL"]
    
    if pending_review:
        score += 50
        reasons.append("Case has pending artifact reviews or TPI approvals")
    if has_unverified_evidence:
        score += 40
        reasons.append("Unverified evidence present")
        
    if score >= 40:
        return {"risk_level": "MEDIUM", "score": score, "reasons": reasons}
        
    # Check Low Risks
    if case.status in ["CLOSED"]:
        score += 10
        reasons.append("Completed work awaiting archive")
        return {"risk_level": "LOW", "score": score, "reasons": reasons}
        
    # Normal Risk
    return {"risk_level": "NORMAL", "score": 0, "reasons": ["No outstanding operational risk"]}
