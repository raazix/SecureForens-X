from sqlalchemy.orm import Session
from sqlalchemy import asc
from typing import Dict, Any, List
import json
from app.models import (
    ForensicCase, Organization, Evidence, EvidenceImage,
    AcquisitionJob, ScanJob, ArtifactCandidate, ArtifactReview,
    RecoveredFile, AuditLog, Certificate, CaseExport
)

class CaseExportService:
    @staticmethod
    def _to_iso(dt) -> str:
        if dt:
            return dt.isoformat()
        return None

    @staticmethod
    def collect_case_metadata(db: Session, case_id: str) -> Dict[str, Any]:
        case = db.query(ForensicCase).filter(ForensicCase.id == case_id).first()
        if not case:
            return {}
        return {
            "id": case.id,
            "case_id": case.case_id,
            "name": case.name,
            "description": case.description,
            "investigator": case.investigator,
            "status": case.status,
            "created_at": CaseExportService._to_iso(case.created_at),
            "updated_at": CaseExportService._to_iso(case.updated_at),
        }

    @staticmethod
    def collect_organization_metadata(db: Session, org_id: str) -> Dict[str, Any]:
        org = db.query(Organization).filter(Organization.id == org_id).first()
        if not org:
            return {}
        return {
            "id": org.id,
            "name": org.name,
            "status": org.status,
            "created_at": CaseExportService._to_iso(org.created_at)
        }

    @staticmethod
    def collect_evidence_metadata(db: Session, case_id: str) -> List[Dict[str, Any]]:
        evidence_items = db.query(Evidence).filter(Evidence.case_id == case_id).order_by(asc(Evidence.id)).all()
        result = []
        for ev in evidence_items:
            result.append({
                "id": ev.id,
                "source_device_id": ev.source_device_id,
                "evidence_type": ev.evidence_type,
                "source_path": ev.source_path,
                "size": ev.size,
                "sha256": ev.sha256,
                "acquisition_timestamp": CaseExportService._to_iso(ev.acquisition_timestamp),
                "acquisition_status": ev.acquisition_status,
                "status": ev.status,
                "read_only_flag": ev.read_only_flag,
                "created_at": CaseExportService._to_iso(ev.created_at)
            })
        return result

    @staticmethod
    def collect_acquisition_metadata(db: Session, case_id: str) -> List[Dict[str, Any]]:
        evidence_ids = [ev.id for ev in db.query(Evidence.id).filter(Evidence.case_id == case_id).all()]
        if not evidence_ids:
            return []
        
        acq_jobs = db.query(AcquisitionJob).filter(AcquisitionJob.evidence_id.in_(evidence_ids)).order_by(asc(AcquisitionJob.id)).all()
        return [{
            "id": job.id,
            "evidence_id": job.evidence_id,
            "status": job.status,
            "operation_id": job.operation_id,
            "source_sha256": job.source_sha256,
            "source_md5": job.source_md5,
            "output_sha256": job.output_sha256,
            "output_md5": job.output_md5,
            "started_at": CaseExportService._to_iso(job.started_at),
            "completed_at": CaseExportService._to_iso(job.completed_at)
        } for job in acq_jobs]

    @staticmethod
    def collect_scan_metadata(db: Session, case_id: str) -> List[Dict[str, Any]]:
        evidence_ids = [ev.id for ev in db.query(Evidence.id).filter(Evidence.case_id == case_id).all()]
        if not evidence_ids:
            return []
            
        scans = db.query(ScanJob).filter(ScanJob.evidence_id.in_(evidence_ids)).order_by(asc(ScanJob.id)).all()
        return [{
            "id": scan.id,
            "scan_job_id": scan.scan_job_id,
            "evidence_id": scan.evidence_id,
            "status": scan.status,
            "source_type": scan.source_type,
            "source_hash": scan.source_hash,
            "started_at": CaseExportService._to_iso(scan.started_at),
            "completed_at": CaseExportService._to_iso(scan.completed_at),
            "result_summary": scan.result_summary
        } for scan in scans]

    @staticmethod
    def collect_artifact_metadata(db: Session, case_id: str) -> List[Dict[str, Any]]:
        evidence_ids = [ev.id for ev in db.query(Evidence.id).filter(Evidence.case_id == case_id).all()]
        if not evidence_ids:
            return []
            
        cands = db.query(ArtifactCandidate).filter(ArtifactCandidate.evidence_id.in_(evidence_ids)).order_by(asc(ArtifactCandidate.deduplication_key)).all()
        return [{
            "id": c.id,
            "candidate_id": c.candidate_id,
            "scan_job_id": c.scan_job_id,
            "evidence_id": c.evidence_id,
            "deduplication_key": c.deduplication_key,
            "file_type": c.file_type,
            "signature": c.signature,
            "source_offset": c.source_offset,
            "estimated_length": c.estimated_length,
            "confidence_score": c.confidence_score,
            "confidence_level": c.confidence_level,
            "validation_status": c.validation_status,
            "structural_validation": c.structural_validation
        } for c in cands]

    @staticmethod
    def collect_review_history(db: Session, case_id: str) -> List[Dict[str, Any]]:
        evidence_ids = [ev.id for ev in db.query(Evidence.id).filter(Evidence.case_id == case_id).all()]
        if not evidence_ids:
            return []
            
        cand_ids = [c.id for c in db.query(ArtifactCandidate.id).filter(ArtifactCandidate.evidence_id.in_(evidence_ids)).all()]
        if not cand_ids:
            return []
            
        reviews = db.query(ArtifactReview).filter(ArtifactReview.artifact_candidate_id.in_(cand_ids)).order_by(asc(ArtifactReview.artifact_candidate_id), asc(ArtifactReview.version)).all()
        return [{
            "id": r.id,
            "artifact_candidate_id": r.artifact_candidate_id,
            "reviewer_id": r.reviewer_id,
            "decision": r.decision,
            "version": r.version,
            "created_at": CaseExportService._to_iso(r.created_at)
        } for r in reviews]

    @staticmethod
    def collect_reconstruction_metadata(db: Session, case_id: str) -> List[Dict[str, Any]]:
        files = db.query(RecoveredFile).filter(RecoveredFile.case_id == case_id).order_by(asc(RecoveredFile.id)).all()
        return [{
            "id": f.id,
            "recovered_file_id": f.recovered_file_id,
            "scan_job_id": f.scan_job_id,
            "filename": f.filename,
            "file_type": f.file_type,
            "size": f.size,
            "sha256": f.sha256,
            "is_immutable": f.is_immutable,
            "validation_status": f.validation_status,
            "reconstruction_status": f.reconstruction_status
        } for f in files]
        
    @staticmethod
    def collect_audit_chain(db: Session, case_id: str) -> List[Dict[str, Any]]:
        # For an entire case export, we want events tied to the case
        events = db.query(AuditLog).filter(AuditLog.case_id == case_id).order_by(asc(AuditLog.sequence_number)).all()
        return [{
            "id": e.id,
            "sequence_number": e.sequence_number,
            "audit_id": e.audit_id,
            "operation_type": e.operation_type,
            "event_type": e.event_type,
            "event_data": e.event_data,
            "operator": e.operator,
            "timestamp": CaseExportService._to_iso(e.timestamp),
            "previous_hash": e.previous_hash,
            "current_hash": e.current_hash
        } for e in events]
        
    @staticmethod
    def collect_certificate_metadata(db: Session, case_id: str) -> List[Dict[str, Any]]:
        certs = db.query(Certificate).filter(Certificate.case_id == case_id).order_by(asc(Certificate.id)).all()
        return [{
            "id": c.id,
            "certificate_id": c.certificate_id,
            "certificate_number": c.certificate_number,
            "certificate_type": c.certificate_type,
            "certificate_hash": c.certificate_hash,
            "audit_root_hash": c.audit_root_hash,
            "audit_chain_hash": c.audit_chain_hash,
            "evidence_hash": c.evidence_hash,
            "status": c.status,
            "verification_status": c.verification_status,
            "generated_at": CaseExportService._to_iso(c.generated_at)
        } for c in certs]
        
    @staticmethod
    def build_manifest(db: Session, export: CaseExport) -> str:
        case_meta = CaseExportService.collect_case_metadata(db, export.case_id)
        org_meta = CaseExportService.collect_organization_metadata(db, export.organization_id)
        ev_meta = CaseExportService.collect_evidence_metadata(db, export.case_id)
        acq_meta = CaseExportService.collect_acquisition_metadata(db, export.case_id)
        scan_meta = CaseExportService.collect_scan_metadata(db, export.case_id)
        art_meta = CaseExportService.collect_artifact_metadata(db, export.case_id)
        rev_meta = CaseExportService.collect_review_history(db, export.case_id)
        rec_meta = CaseExportService.collect_reconstruction_metadata(db, export.case_id)
        audit_meta = CaseExportService.collect_audit_chain(db, export.case_id)
        cert_meta = CaseExportService.collect_certificate_metadata(db, export.case_id)
        
        # Add the export event itself if we want, but wait, the worker creates it.
        # It's better to just include what is currently in DB.
        
        manifest_obj = {
            "format_version": export.format_version,
            "export_id": export.id,
            "case_id": export.case_id,
            "organization": org_meta,
            "generated_at": CaseExportService._to_iso(export.created_at),
            "case": case_meta,
            "evidence": ev_meta,
            "acquisitions": acq_meta,
            "scans": scan_meta,
            "candidates": art_meta,
            "reviews": rev_meta,
            "reconstructions": rec_meta,
            "certificates": cert_meta,
            "audit_summary": audit_meta
        }
        
        # Canonical serialization
        return json.dumps(manifest_obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
