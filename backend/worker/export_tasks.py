import os
import json
import uuid
import tempfile
import zipfile
import hashlib
from datetime import datetime
from pathlib import Path
from celery import shared_task
from sqlalchemy.orm import Session
from sqlalchemy import asc

from .celery_app import celery_app
from app.database import SessionLocal
from app import models
from app.core.case_export import CaseExportService
from audit import append_event
from storage import get_storage_provider

PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

@celery_app.task(bind=True, max_retries=int(os.getenv("CELERY_MAX_RETRIES", "3")), acks_late=True, soft_time_limit=3600, time_limit=3700)
def generate_case_export(self, export_id: str):
    db: Session = SessionLocal()
    temp_dir_obj = None
    try:
        export_job = db.query(models.CaseExport).filter(models.CaseExport.id == export_id).first()
        if not export_job:
            raise ValueError(f"CaseExport {export_id} not found")

        if export_job.status in ["COMPLETED", "FAILED"]:
            return f"Job already finished in state {export_job.status}"

        # Ensure idempotency by marking BUILDING
        export_job.status = "BUILDING"
        db.commit()

        append_event(db, "SECURITY", "CASE_EXPORT_BUILD_STARTED", {"export_id": export_id, "case_id": export_job.case_id}, case_id=export_job.case_id)

        # 1. Build Manifest
        manifest_json_str = CaseExportService.build_manifest(db, export_job)
        manifest_bytes = manifest_json_str.encode("utf-8")
        manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
        
        export_job.manifest_sha256 = manifest_sha256
        db.commit()
        
        append_event(db, "SECURITY", "CASE_EXPORT_MANIFEST_CREATED", {"export_id": export_id, "manifest_sha256": manifest_sha256, "case_id": export_job.case_id}, case_id=export_job.case_id)

        # 2. Extract specific metadata sections for discrete files
        manifest_obj = json.loads(manifest_json_str)
        certificate_info = manifest_obj.get("certificates", [])
        audit_chain_info = manifest_obj.get("audit_summary", [])
        
        # 3. Build Zip Package in Temp File
        temp_dir_obj = tempfile.TemporaryDirectory()
        temp_dir = Path(temp_dir_obj.name)
        zip_path = temp_dir / f"case-export-{export_job.id}.zip"

        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            # Manifest
            zf.writestr("manifest.json", manifest_bytes)
            zf.writestr("manifest.sha256", f"{manifest_sha256} *manifest.json\n".encode("utf-8"))
            
            # Additional standard discrete files
            zf.writestr("certificate.json", json.dumps(certificate_info, indent=2).encode("utf-8"))
            zf.writestr("audit_chain.json", json.dumps(audit_chain_info, indent=2).encode("utf-8"))
            
            from app.core.chain_of_custody import export_custody_chain
            from app.core.case_governance import evaluate_case_governance
            from app.core.compliance import generate_case_compliance_report
            
            custody_chain_obj = export_custody_chain(db, export_job.case_id)
            custody_chain_bytes = json.dumps(custody_chain_obj, indent=2).encode("utf-8")
            zf.writestr("custody_chain.json", custody_chain_bytes)
            zf.writestr("compliance/custody_chain.json", custody_chain_bytes)
            
            custody_chain_sha256 = hashlib.sha256(custody_chain_bytes).hexdigest()
            zf.writestr("custody_chain.sha256", f"{custody_chain_sha256} *custody_chain.json\n".encode("utf-8"))
            
            governance_obj = evaluate_case_governance(db, export_job.case_id)
            governance_bytes = json.dumps(governance_obj, indent=2).encode("utf-8")
            zf.writestr("governance.json", governance_bytes)
            zf.writestr("compliance/governance.json", governance_bytes)
            
            # Additional compliance directory population
            comp_report = generate_case_compliance_report(db, export_job.case_id)
            zf.writestr("compliance/compliance.json", json.dumps(comp_report.model_dump(), indent=2).encode("utf-8"))
            zf.writestr("compliance/controls.json", json.dumps([c.model_dump() for c in comp_report.controls], indent=2).encode("utf-8"))
            zf.writestr("compliance/integrity.json", json.dumps(comp_report.integrity_summary.model_dump(), indent=2).encode("utf-8"))
            zf.writestr("compliance/certificate.json", json.dumps(certificate_info, indent=2).encode("utf-8"))
            zf.writestr("compliance/audit_chain.json", json.dumps(audit_chain_info, indent=2).encode("utf-8"))
            zf.writestr("compliance/manifest.json", manifest_bytes)
            
            # README
            readme_text = f"SECUREFORENS-X CASE EXPORT\n\nCase ID: {export_job.case_id}\nGenerated: {export_job.created_at}\n\nThis package contains offline verifiable forensic metadata and audit records.\n"
            zf.writestr("README.txt", readme_text.encode("utf-8"))
            
            # We enforce metadata-only default; no evidence images appended here.
        
        package_size = os.path.getsize(zip_path)
        
        # 4. Hash Zip
        hasher = hashlib.sha256()
        with open(zip_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        package_sha256 = hasher.hexdigest()
        
        export_job.package_size = package_size
        export_job.package_sha256 = package_sha256
        
        append_event(db, "SECURITY", "CASE_EXPORT_VERIFICATION_STARTED", {"export_id": export_id, "package_sha256": package_sha256, "case_id": export_job.case_id}, case_id=export_job.case_id)

        # 5. Upload to StorageProvider
        export_job.status = "VERIFYING"
        db.commit()

        provider = get_storage_provider()
        storage_key = f"organization/{export_job.organization_id}/case/{export_job.case_id}/exports/{export_id}/case-export-v1.zip"
        
        with open(zip_path, 'rb') as f:
            provider.put(storage_key, f, expected_size=package_size)
            
        verify_meta = provider.verify(
            storage_key=storage_key,
            expected_size=package_size,
            expected_sha256=package_sha256
        )
        if not verify_meta.get("verified"):
            raise ValueError("Storage Provider explicit verification returned not verified")

        export_job.package_key = storage_key
        export_job.status = "COMPLETED"
        export_job.completed_at = datetime.utcnow()
        db.commit()

        append_event(db, "SECURITY", "CASE_EXPORT_COMPLETED", {"export_id": export_id, "package_sha256": package_sha256, "case_id": export_job.case_id}, case_id=export_job.case_id)
        return "Success"
        
    except Exception as exc:
        export_job = db.query(models.CaseExport).filter(models.CaseExport.id == export_id).first()
        if export_job:
            if isinstance(exc, ValueError) or isinstance(exc, FileNotFoundError):
                export_job.status = "FAILED"
                db.commit()
                append_event(db, "SECURITY", "CASE_EXPORT_FAILED", {"export_id": export_id, "reason": str(exc), "case_id": export_job.case_id}, case_id=export_job.case_id)
                return f"Deterministic failure: {str(exc)}"
                
            export_job.status = "FAILED" # Simplification for export tasks - fail fast instead of retry for now to avoid storage collisions, or let retry happen?
            # We'll fail fast for exports since they are large user-driven operations that usually fail deterministically if at all
            db.commit()
            append_event(db, "SECURITY", "CASE_EXPORT_FAILED", {"export_id": export_id, "reason": "Unexpected Exception", "case_id": export_job.case_id}, case_id=export_job.case_id)
            
        return f"Failed: {str(exc)}"
        
    finally:
        if temp_dir_obj:
            temp_dir_obj.cleanup()
        db.close()
