from sqlalchemy.orm import Session
from typing import Dict, Any, List

from app import models
from app.core.chain_of_custody import verify_custody_chain

def evaluate_case_governance(db: Session, case_id: str) -> Dict[str, Any]:
    case = db.query(models.ForensicCase).filter(models.ForensicCase.id == case_id).first()
    if not case:
        return {"case_valid": False, "ready_for_archive": False, "checklist": []}
        
    checklist = []
    
    # 1. Evidence Sealed
    evidence_items = db.query(models.Evidence).filter(models.Evidence.case_id == case_id).all()
    evidence_sealed = True
    if not evidence_items:
        evidence_sealed = False
        checklist.append({"requirement": "Evidence Sealed", "status": "FAIL", "reason": "No evidence registered"})
    else:
        unsealed = [e.id for e in evidence_items if e.status != "SEALED"]
        if unsealed:
            evidence_sealed = False
            checklist.append({"requirement": "Evidence Sealed", "status": "FAIL", "reason": f"{len(unsealed)} items not sealed"})
        else:
            checklist.append({"requirement": "Evidence Sealed", "status": "PASS", "reason": "All evidence items sealed"})
            
    # 2. Custody Chain Valid
    custody_verification = verify_custody_chain(db, case_id)
    custody_valid = custody_verification.get("status") == "VALID"
    if custody_valid:
        checklist.append({"requirement": "Custody Chain Valid", "status": "PASS", "reason": f"{custody_verification.get('events_checked', 0)} events verified"})
    else:
        checklist.append({"requirement": "Custody Chain Valid", "status": "FAIL", "reason": custody_verification.get("reason", "Chain invalid")})

    # 3. Certificates Verified
    certs = db.query(models.Certificate).filter(models.Certificate.case_id == case_id).all()
    certs_verified = True
    if not certs:
        # A case should have a generated certificate before archive
        certs_verified = False
        checklist.append({"requirement": "Certificates Verified", "status": "FAIL", "reason": "No certificate generated for case"})
    else:
        unverified = [c.id for c in certs if c.verification_status != "VERIFIED"]
        if unverified:
            certs_verified = False
            checklist.append({"requirement": "Certificates Verified", "status": "FAIL", "reason": f"{len(unverified)} certificates unverified"})
        else:
            checklist.append({"requirement": "Certificates Verified", "status": "PASS", "reason": "All certificates verified"})

    # 4. Reviews Complete (No blockers)
    blocking_reviews = False
    reviews_complete = True
    
    # We check if there are artifact candidates that have NO reviews, or if any reviews are marked in a blocking state?
    # Usually a case can't be approved if there are unreviewed candidates or if any artifact review is REJECTED (if that's a blocker).
    # Based on the prompt: "no blocking artifact reviews remain"
    # Let's check candidates for the case
    candidates = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.evidence_id.in_([e.id for e in evidence_items])).all()
    unreviewed = 0
    for c in candidates:
        if not c.reviews:
            unreviewed += 1
            
    if unreviewed > 0:
        reviews_complete = False
        blocking_reviews = True
        checklist.append({"requirement": "Reviews Complete", "status": "FAIL", "reason": f"{unreviewed} artifacts unreviewed"})
    else:
        checklist.append({"requirement": "Reviews Complete", "status": "PASS", "reason": "All artifacts reviewed"})
        
    # 5. Export Valid (Optional but good to check if requested)
    exports = db.query(models.CaseExport).filter(models.CaseExport.case_id == case_id).all()
    export_valid = False
    if any(ex.status == "COMPLETED" for ex in exports):
        export_valid = True
        checklist.append({"requirement": "Case Exported", "status": "PASS", "reason": "Export completed"})
    else:
        # Export is not strictly required for archive unless specified, but let's say it's PASS if it exists.
        # The prompt doesn't strictly say export must exist for ARCHIVE, but it says "Export: PASS" in the UI.
        checklist.append({"requirement": "Case Exported", "status": "WARNING", "reason": "No successful export exists"})
        
    # 6. Organization Ownership
    org_valid = True
    if not case.organization_id:
        org_valid = False
        checklist.append({"requirement": "Organization Ownership", "status": "FAIL", "reason": "Case has no organization"})
    else:
        checklist.append({"requirement": "Organization Ownership", "status": "PASS", "reason": "Case belongs to an organization"})

    ready_for_archive = evidence_sealed and custody_valid and certs_verified and reviews_complete and not blocking_reviews and org_valid

    return {
        "case_valid": True,
        "evidence_sealed": evidence_sealed,
        "certificates_verified": certs_verified,
        "custody_chain_valid": custody_valid,
        "reviews_complete": reviews_complete,
        "blocking_reviews": blocking_reviews,
        "export_valid": export_valid,
        "ready_for_archive": ready_for_archive,
        "checklist": checklist
    }
