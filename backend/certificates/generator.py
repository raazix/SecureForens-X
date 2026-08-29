import os
import json
import uuid
from pathlib import Path
from datetime import datetime
from sqlalchemy.orm import Session
from app import models
from audit.chain import verify_chain, get_genesis_hash, append_event
import hashlib

def generate_certificate(db: Session, case_id: str, evidence_id: str, project_root: Path) -> models.Certificate:
    case = db.query(models.ForensicCase).filter(models.ForensicCase.id == case_id).first()
    if not case:
        raise ValueError("Case not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not evidence:
        raise ValueError("Evidence not found")

    # 1. Gather Scan results
    scan_jobs = db.query(models.ScanJob).filter(models.ScanJob.evidence_id == evidence.id).all()
    
    candidates_count = 0
    reconstructions = []
    recovered_hashes = []
    
    for job in scan_jobs:
        cands = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.scan_job_id == job.id).all()
        candidates_count += len(cands)
        
        recs = db.query(models.RecoveredFile).filter(models.RecoveredFile.scan_job_id == job.id).all()
        for rec in recs:
            
            if rec.confidence_score >= 0.9:
                conf_level = "VERY_HIGH"
            elif rec.confidence_score >= 0.7:
                conf_level = "HIGH"
            elif rec.confidence_score >= 0.5:
                conf_level = "MEDIUM"
            else:
                conf_level = "LOW"
                
            reconstructions.append({
                "filename": rec.filename,
                "file_type": rec.file_type,
                "size": rec.size,
                "sha256": rec.sha256,
                "confidence": conf_level,
                "method": rec.recovery_method,
                "source_candidate_id": rec.source_candidate_id,
                "storage": {
                    "provider": rec.storage_provider,
                    "is_immutable": rec.is_immutable,
                    "retention_until": rec.retention_until.isoformat() if rec.retention_until else None,
                    "legal_hold": rec.legal_hold
                }
            })
            if rec.sha256:
                recovered_hashes.append(rec.sha256)

    # 1.1 Gather Reviews
    reviews_payload = []
    candidates = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.scan_job_id.in_([j.id for j in scan_jobs])).all() if scan_jobs else []
    for cand in candidates:
        cand_reviews = db.query(models.ArtifactReview).filter(models.ArtifactReview.artifact_candidate_id == cand.id).all()
        for rev in cand_reviews:
            reviews_payload.append({
                "reviewer_id": rev.reviewer_id,
                "review_version": rev.version,
                "decision": rev.decision,
                "reason": rev.reason,
                "timestamp": rev.created_at.isoformat() + "Z" if rev.created_at else None
            })

    # 2. Gather Sanitization results if any
    sanitizations = []
    san_jobs = db.query(models.SanitizationJob).filter(models.SanitizationJob.device_id == evidence.source_device_id).all()
    for s in san_jobs:
        sanitizations.append({
            "operation_id": s.sanitization_job_id,
            "target_type": s.target_type,
            "method": s.actual_method or s.requested_method,
            "status": s.operation_status,
            "verification_status": s.verification_result,
            "assurance_level": s.assurance_status or "LIMITED"
        })

    # 3. Verify Audit Chain
    chain_result = verify_chain(db)
    all_events = db.query(models.AuditLog).order_by(models.AuditLog.timestamp.asc()).all()
    last_hash = all_events[-1].current_hash if all_events else get_genesis_hash()
    first_hash = all_events[0].current_hash if all_events else None
    
    # Extract audit events specifically for this case and export them
    # Wait, the prompt says "The certificate should reference the chain rather than duplicate unnecessary audit data."
    # But it also says "Create a standalone verifier... The verifier must check: 5. Audit chain export verifies."
    # So we must export the entire chain to `audit_chain.json`.

    # 1.5 Gather Evidence Image (Phase 20)
    evidence_image = db.query(models.EvidenceImage).filter(
        models.EvidenceImage.evidence_id == evidence.id,
        models.EvidenceImage.status == "VERIFIED"
    ).order_by(models.EvidenceImage.created_at.desc()).first()

    # 4. Build Canonical Certificate Payload
    cert_id = f"CERT-{uuid.uuid4().hex[:8]}"
    
    evidence_payload = {
        "evidence_id": evidence.id,
        "evidence_type": evidence.evidence_type,
        "size": evidence.size,
        "sha256": evidence.sha256,
        "integrity_status": evidence.acquisition_status
    }

    if evidence_image:
        acq_payload = {
            "acquisition_job_id": evidence_image.acquisition_job_id,
            "image_type": evidence_image.image_type,
            "image_path": evidence_image.image_path,
            "image_sha256": evidence_image.sha256_hash,
            "image_md5": evidence_image.md5_hash,
            "image_size": evidence_image.source_size,
            "agent_id": evidence_image.agent_id,
            "device_id": evidence_image.device_id,
            "metadata": evidence_image.metadata_json,
            "storage": {
                "provider": evidence_image.storage_provider,
                "is_immutable": evidence_image.is_immutable,
                "retention_until": evidence_image.retention_until.isoformat() if evidence_image.retention_until else None,
                "legal_hold": evidence_image.legal_hold
            }
        }
        
        if evidence_image.agent_id:
            agent = db.query(models.Agent).filter(models.Agent.id == evidence_image.agent_id).first()
            if agent:
                acq_payload["agent_id"] = agent.id
                acq_payload["agent_name"] = agent.agent_name
                acq_payload["agent_version"] = agent.agent_version
                acq_payload["platform"] = agent.platform
                acq_payload["status"] = agent.status
                acq_payload["authentication_mode"] = agent.authentication_mode
                acq_payload["certificate_fingerprint"] = agent.certificate_fingerprint
                acq_payload["public_key_fingerprint"] = agent.public_key_fingerprint
                acq_payload["authenticated_at"] = agent.last_authenticated_at.isoformat() if agent.last_authenticated_at else None
                acq_payload["capabilities"] = agent.capabilities
                
        evidence_payload["acquisition"] = acq_payload

    from app.core.case_governance import evaluate_case_governance
    gov = evaluate_case_governance(db, case.id)

    certificate_payload = {
        "certificate_id": cert_id,
        "case": {
            "case_id": case.case_id,
            "name": case.name,
            "status": case.status,
            "created_at": case.created_at.isoformat() + "Z" if case.created_at else None,
            "closed_at": case.updated_at.isoformat() + "Z" if case.updated_at and case.status == "CLOSED" else None,
            "organization_id": case.organization_id,
            "organization_name": case.organization.name if case.organization else None
        },
        "evidence": evidence_payload,
        "scan_summary": {
            "jobs_run": len(scan_jobs),
            "candidates_detected": candidates_count
        },
        "reconstruction_results": reconstructions,
        "sanitization_results": sanitizations,
        "reviews": reviews_payload,
        "audit_chain": {
            "status": "VALID" if chain_result["valid"] else "INVALID",
            "events_count": len(all_events),
            "genesis_identifier": get_genesis_hash(),
            "first_event_hash": first_hash,
            "last_event_hash": last_hash
        },
        "governance": {
            "custody_chain_status": gov.get("custody_chain_valid") and "VALID" or "INVALID",
            "evidence_sealed": gov.get("evidence_sealed"),
            "certificates_verified": gov.get("certificates_verified"),
            "reviews_complete": gov.get("reviews_complete"),
            "case_governance_status": gov.get("ready_for_archive") and "PASS" or "FAIL",
            "archive_ready": gov.get("ready_for_archive")
        },
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "algorithm": "SHA-256",
        "verification_instructions": "Use the offline verifier tool to validate this certificate's integrity and its referenced components."
    }
    
    # 5. Canonicalize and Hash
    canonical_payload = json.dumps(certificate_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    cert_hash = hashlib.sha256(canonical_payload.encode('utf-8')).hexdigest()
    
    from app.core.crypto import sign_payload
    cert_signature = sign_payload(cert_hash)
    
    # 6. Export Package
    export_dir = project_root / "demo" / "certificates" / cert_id
    export_dir.mkdir(parents=True, exist_ok=True)
    
    cert_path = export_dir / "certificate.json"
    with open(cert_path, "w", encoding="utf-8") as f:
        # We can write pretty or canonical. We will write canonical or just normal json?
        # The prompt says: json.dumps(certificate_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        f.write(canonical_payload)
        
    audit_path = export_dir / "audit_chain.json"
    from audit.chain import export_chain
    audit_data = export_chain(db)
    
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit_data, f, indent=2)
        
    manifest_payload = {
        "certificate_id": cert_id,
        "algorithm": "SHA-256",
        "generated_at": certificate_payload["generated_at"],
        "certificate_hash": cert_hash,
        "certificate_signature": cert_signature,
        "evidence_hashes": [evidence.sha256] if evidence.sha256 else [],
        "recovered_file_hashes": recovered_hashes,
        "audit_chain_last_hash": last_hash
    }
    manifest_path = export_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_payload, f, indent=2)
        
    instructions_path = export_dir / "verification_instructions.txt"
    with open(instructions_path, "w", encoding="utf-8") as f:
        f.write("SECUREFORENS-X OFFLINE VERIFICATION PACKAGE\n\n")
        f.write("1. certificate.json contains the canonical metadata payload.\n")
        f.write("2. manifest.json contains hashes that bind the package components together.\n")
        f.write("3. audit_chain.json contains the full tamper-evident event log.\n")
        f.write("\nTo verify offline, run:\n")
        f.write("python verify_certificate.py " + str(export_dir.resolve()) + "\n")
        
    # 7. Store in DB
    db_cert = models.Certificate(
        certificate_id=cert_id,
        case_id=case.id,
        device_id=evidence.source_device_id,
        certificate_type="FORENSIC_EVIDENCE_REPORT",
        file_path=str(export_dir),
        json_path=str(cert_path),
        export_path=str(export_dir),
        certificate_hash=cert_hash,
        audit_chain_hash=last_hash,
        evidence_hash=evidence.sha256,
        status="SEALED",
        verification_status="GENERATED",
        metadata_info=manifest_payload
    )
    db.add(db_cert)
    
    # Audit log
    from audit.chain import append_event
    append_event(
        db=db,
        operation_type="CERTIFICATE",
        event_type="CERTIFICATE_SEALED",
        case_id=case.id,
        event_data={"certificate_id": cert_id, "evidence_id": evidence.id}
    )
    
    # Seal Evidence
    if evidence.status != "SEALED":
        evidence.status = "SEALED"
        append_event(
            db=db,
            operation_type="CASE_LIFECYCLE",
            event_type="EVIDENCE_SEALED",
            case_id=case.id,
            event_data={"evidence_id": evidence.id}
        )
    
    db.commit()
    db.refresh(db_cert)
    
    return db_cert
