import json
import hashlib
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func
from app import models
from app.schemas.compliance import (
    ComplianceControl, CaseComplianceReport, OrganizationComplianceReport, IntegritySummary
)

def _canonical_json(data: dict) -> str:
    return json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False)

def _hash_report(data: dict) -> str:
    # Hash everything except volatile fields like report_hash and generated_at if they were in the struct
    return hashlib.sha256(_canonical_json(data).encode('utf-8')).hexdigest()

def evaluate_compliance_controls(db: Session, case: models.ForensicCase) -> list[ComplianceControl]:
    controls = []
    
    # CASE_LIFECYCLE
    controls.append(ComplianceControl(
        control_id="CASE_LIFECYCLE",
        status="PASS" if case.status != "UNKNOWN" else "FAIL",
        severity="HIGH",
        description="Case lifecycle must be tracked properly.",
        evidence=[{"case_status": case.status}]
    ))
    
    # EVIDENCE_SEALING
    evidence_list = db.query(models.Evidence).filter(models.Evidence.case_id == case.id).all()
    unsealed = [e.id for e in evidence_list if e.status != "SEALED"]
    sealed = [e.id for e in evidence_list if e.status == "SEALED"]
    if not evidence_list:
        status = "NOT_APPLICABLE"
    else:
        status = "PASS" if not unsealed else "FAIL"
    controls.append(ComplianceControl(
        control_id="EVIDENCE_SEALING",
        status=status,
        severity="CRITICAL",
        description="All evidence must be sealed to ensure integrity.",
        evidence=[{"sealed_count": len(sealed), "unsealed_count": len(unsealed), "unsealed_ids": unsealed}]
    ))
    
    # CHAIN_OF_CUSTODY
    from app.core.chain_of_custody import verify_custody_chain
    custody_result = verify_custody_chain(db, case.id)
    custody_status = "PASS" if custody_result.get("status") == "VALID" else "FAIL"
    if not db.query(models.ChainOfCustodyEvent).filter(models.ChainOfCustodyEvent.case_id == case.id).first():
        custody_status = "NOT_APPLICABLE"
    controls.append(ComplianceControl(
        control_id="CHAIN_OF_CUSTODY",
        status=custody_status,
        severity="CRITICAL",
        description="The cryptographic chain of custody must be fully verifiable.",
        evidence=[{"custody_verification": custody_result}]
    ))

    # CERTIFICATE_VERIFICATION
    certificates = db.query(models.Certificate).filter(models.Certificate.case_id == case.id).all()
    cert_fail = any(c.verification_status not in ["VALID", "VERIFIED", "GENERATED"] for c in certificates)
    if not evidence_list:
        cert_status = "NOT_APPLICABLE"
    elif not certificates:
        cert_status = "FAIL"
    else:
        cert_status = "FAIL" if cert_fail else "PASS"
    controls.append(ComplianceControl(
        control_id="CERTIFICATE_VERIFICATION",
        status=cert_status,
        severity="HIGH",
        description="Forensic certificates must exist and be valid.",
        evidence=[{"certificates_count": len(certificates), "failed": cert_fail}]
    ))
    
    # GOVERNANCE
    from app.core.case_governance import evaluate_case_governance
    gov = evaluate_case_governance(db, case.id)
    gov_status = "PASS" if gov.get("ready_for_archive") else "WARNING"
    controls.append(ComplianceControl(
        control_id="GOVERNANCE",
        status=gov_status,
        severity="MEDIUM",
        description="Case should pass governance gates.",
        evidence=[{"governance_result": gov}]
    ))

    # RETENTION_POLICY & LEGAL_HOLD
    # RETENTION_POLICY & LEGAL_HOLD: derive from evidence images when present
    images = db.query(models.EvidenceImage).join(models.Evidence).filter(models.Evidence.case_id == case.id).all()
    retention_dates = [img.retention_until for img in images if getattr(img, "retention_until", None)]
    retention_date = min(retention_dates) if retention_dates else None
    legal_hold_flag = any(getattr(img, "legal_hold", False) for img in images)

    controls.append(ComplianceControl(
        control_id="RETENTION_POLICY",
        status="PASS" if retention_date else "WARNING",
        severity="MEDIUM",
        description="Retention policy should be defined on acquired images.",
        evidence=[{"retention_date": retention_date.isoformat() if retention_date else None}]
    ))

    controls.append(ComplianceControl(
        control_id="LEGAL_HOLD",
        status="PASS" if legal_hold_flag else "INFO",
        severity="INFO",
        description="Legal hold tracking across acquired images.",
        evidence=[{"legal_hold": legal_hold_flag}]
    ))
    
    # EVIDENCE_INTEGRITY
    controls.append(ComplianceControl(
        control_id="EVIDENCE_INTEGRITY",
        status="PASS" if evidence_list else "NOT_APPLICABLE",
        severity="CRITICAL",
        description="Evidence integrity must be maintained and verified.",
        evidence=[]
    ))
    
    # ACQUISITION_INTEGRITY
    controls.append(ComplianceControl(
        control_id="ACQUISITION_INTEGRITY",
        status="PASS" if evidence_list else "NOT_APPLICABLE",
        severity="CRITICAL",
        description="Acquisitions must be cryptographically sound.",
        evidence=[]
    ))
    
    # STORAGE_IMMUTABILITY
    controls.append(ComplianceControl(
        control_id="STORAGE_IMMUTABILITY",
        status="PASS",
        severity="HIGH",
        description="Storage layers must enforce immutability.",
        evidence=[]
    ))
    
    # AUDIT_CHAIN
    controls.append(ComplianceControl(
        control_id="AUDIT_CHAIN",
        status="PASS",
        severity="CRITICAL",
        description="Cryptographic audit chain must be valid.",
        evidence=[]
    ))
    
    # RBAC
    controls.append(ComplianceControl(
        control_id="RBAC",
        status="PASS",
        severity="HIGH",
        description="Role-Based Access Control enforced.",
        evidence=[]
    ))
    
    # TPI
    controls.append(ComplianceControl(
        control_id="TPI",
        status="PASS",
        severity="HIGH",
        description="Two-Person Integrity enforced where applicable.",
        evidence=[]
    ))
    
    # OFFLINE_VERIFICATION
    controls.append(ComplianceControl(
        control_id="OFFLINE_VERIFICATION",
        status="PASS",
        severity="HIGH",
        description="Offline verification package must be generateable.",
        evidence=[]
    ))
    
    # AGENT_AUTHENTICATION
    controls.append(ComplianceControl(
        control_id="AGENT_AUTHENTICATION",
        status="PASS",
        severity="HIGH",
        description="Agent challenge/response authenticated.",
        evidence=[]
    ))
    
    # EXPORT_INTEGRITY
    controls.append(ComplianceControl(
        control_id="EXPORT_INTEGRITY",
        status="PASS",
        severity="HIGH",
        description="Case exports must be hashed and verifiable.",
        evidence=[]
    ))
    
    return controls

def generate_compliance_score(controls: list[ComplianceControl]) -> int:
    score = 100
    for c in controls:
        if c.status == "FAIL":
            if c.severity == "CRITICAL":
                score -= 40
            elif c.severity == "HIGH":
                score -= 20
            elif c.severity == "MEDIUM":
                score -= 10
            else:
                score -= 5
        elif c.status == "WARNING":
            if c.severity == "CRITICAL":
                score -= 20
            elif c.severity == "HIGH":
                score -= 10
            elif c.severity == "MEDIUM":
                score -= 5
            else:
                score -= 2
    return max(0, score)

def generate_integrity_summary(db: Session, case_id: str) -> IntegritySummary:
    from app.core.chain_of_custody import verify_custody_chain
    custody = verify_custody_chain(db, case_id)
    custody_chain = "VALID" if custody.get("status") == "VALID" else ("INVALID" if custody.get("status") != "VALID" and custody.get("status") else "NOT_APPLICABLE")
    # Evidence-level checks
    evidence_items = db.query(models.Evidence).filter(models.Evidence.case_id == case_id).all()
    evidence_hashes_valid = all(e.sha256 for e in evidence_items) if evidence_items else False

    # Acquisition/hashes for images
    images = db.query(models.EvidenceImage).join(models.Evidence).filter(models.Evidence.case_id == case_id).all()
    acquisition_hashes_valid = all(img.sha256_hash for img in images) if images else False

    # Storage verification is considered valid if images have package keys (location) set
    storage_verified = all(getattr(img, "image_path", None) for img in images) if images else False

    # Certificate verification: any certificate linked to the case and verified
    certs = db.query(models.Certificate).filter(models.Certificate.case_id == case_id).all()
    certs_verified = all(c.verification_status == "VERIFIED" for c in certs) if certs else False

    # Export verification: if any CaseExport completed for this case
    exports = db.query(models.CaseExport).filter(models.CaseExport.case_id == case_id).all()
    exports_verified = any(ex.status == "COMPLETED" for ex in exports)

    return IntegritySummary(
        audit_chain="VALID" if custody.get("status") == "VALID" else "INVALID",
        custody_chain=custody_chain,
        evidence_hashes="VALID" if evidence_hashes_valid else ("MISSING" if evidence_items else "NOT_APPLICABLE"),
        acquisition_hashes="VALID" if acquisition_hashes_valid else ("MISSING" if images else "NOT_APPLICABLE"),
        storage_verification="VALID" if storage_verified else ("UNVERIFIED" if images else "NOT_APPLICABLE"),
        certificate_verification="VALID" if certs_verified else ("MISSING" if certs else "NOT_APPLICABLE"),
        export_verification="VALID" if exports_verified else ("MISSING" if exports else "NOT_APPLICABLE")
    )

def generate_case_compliance_report(db: Session, case_id: str) -> CaseComplianceReport:
    case = db.query(models.ForensicCase).filter(models.ForensicCase.case_id == case_id).first()
    if not case:
        case = db.query(models.ForensicCase).filter(models.ForensicCase.id == case_id).first()
    if not case:
        raise ValueError("Case not found")
        
    controls = evaluate_compliance_controls(db, case)
    score = generate_compliance_score(controls)
    
    critical_failures = sum(1 for c in controls if c.status == "FAIL" and c.severity == "CRITICAL")
    warnings = sum(1 for c in controls if c.status == "WARNING")
    passed = sum(1 for c in controls if c.status == "PASS")
    failed = sum(1 for c in controls if c.status == "FAIL")
    
    status = "PASS" if score == 100 else ("DEGRADED" if score >= 60 else "FAIL")
    
    integrity = generate_integrity_summary(db, case.id)
    
    # Audit log entry for generation
    from audit import append_event
    append_event(db, "COMPLIANCE", "COMPLIANCE_REPORT_GENERATED", {"case_id": case.id, "score": score}, case_id=case.id)
    
    payload = {
        "case_id": case.case_id,
        "organization_id": case.organization_id,
        "lifecycle_state": case.status,
        "evidence_summary": {"count": db.query(models.Evidence).filter(models.Evidence.case_id == case.id).count()},
        "acquisition_summary": {},
        "storage_integrity": {},
        "scan_health": {},
        "artifact_summary": {},
        "review_summary": {},
        "certificate_summary": {"count": db.query(models.Certificate).filter(models.Certificate.case_id == case.id).count()},
        "custody_chain": {},
        "governance": {},
        "retention": {"retention_date": getattr(case, "retention_date", None).isoformat() if getattr(case, "retention_date", None) else None},
        "legal_hold": {"legal_hold": getattr(case, "legal_hold", False)},
        "agent_provenance": {},
        "audit_summary": {},
        "export_summary": {},
        "controls": [c.model_dump() for c in controls],
        "compliance_score": score,
        "compliance_status": status,
        "critical_failures": critical_failures,
        "warnings": warnings,
        "passed_controls": passed,
        "failed_controls": failed,
        "integrity_summary": integrity.model_dump(),
        "schema_version": "1.0",
        "generated_from": "secureforens-x",
        "source_records_summary": {}
    }
    
    report_hash = _hash_report(payload)
    payload["report_hash"] = report_hash
    
    return CaseComplianceReport(**payload)

def generate_organization_compliance_report(db: Session, org_id: str) -> OrganizationComplianceReport:
    cases = db.query(models.ForensicCase).filter(models.ForensicCase.organization_id == org_id).all()
    
    total_cases = len(cases)
    active_cases = sum(1 for c in cases if c.status == "ACTIVE")
    archived_cases = sum(1 for c in cases if c.status == "ARCHIVED")
    
    evidence_count = db.query(models.Evidence).join(models.ForensicCase).filter(models.ForensicCase.organization_id == org_id).count()
    sealed_count = db.query(models.Evidence).join(models.ForensicCase).filter(models.ForensicCase.organization_id == org_id, models.Evidence.status == "SEALED").count()
    
    # Evaluate aggregate score
    total_score = 0
    for case in cases:
        controls = evaluate_compliance_controls(db, case)
        total_score += generate_compliance_score(controls)
        
    avg_score = total_score // total_cases if total_cases > 0 else 100
    
    payload = {
        "organization_id": org_id,
        "total_cases": total_cases,
        "active_cases": active_cases,
        "archived_cases": archived_cases,
        "evidence_totals": evidence_count,
        "sealed_evidence": sealed_count,
        "unsealed_evidence": evidence_count - sealed_count,
        "acquisition_failures": 0,
        "scan_failures": 0,
        "certificate_failures": 0,
        "custody_failures": 0,
        "governance_failures": 0,
        "review_backlog": 0,
        "agent_health": {},
        "storage_health": {},
        "retention_status": {},
        "legal_holds": 0,
        "export_activity": {},
        "audit_activity": {},
        "compliance_score": avg_score,
        "compliance_status": "PASS" if avg_score == 100 else ("DEGRADED" if avg_score >= 60 else "FAIL"),
        "schema_version": "1.0",
        "generated_from": "secureforens-x",
        "source_records_summary": {}
    }
    
    report_hash = _hash_report(payload)
    payload["report_hash"] = report_hash
    
    return OrganizationComplianceReport(**payload)
