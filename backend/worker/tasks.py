from celery import shared_task
from sqlalchemy.orm import Session
from datetime import datetime
import os
from pathlib import Path
import uuid

from .celery_app import celery_app
from app.database import SessionLocal
from app import models
from audit import append_event
from forensic_engine.validators import is_safe_evidence_path
from forensic_engine.hashing import calculate_sha256, calculate_directory_sha256
from forensic_engine.artifact_detector import detect_artifacts
from storage import get_storage_provider
from forensic_engine.acquisition.agent_source import AcquisitionInterruptedError

PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

@celery_app.task(bind=True, max_retries=int(os.getenv("CELERY_MAX_RETRIES", "3")), acks_late=True, soft_time_limit=3600, time_limit=3700)
def execute_scan(self, scan_job_id: str):
    db: Session = SessionLocal()
    try:
        # 1. Load ScanJob & Verify
        job = db.query(models.ScanJob).filter(models.ScanJob.id == scan_job_id).first()
        if not job:
            raise ValueError(f"ScanJob {scan_job_id} not found")

        # 2. Idempotency Check: Prevent duplicate execution
        if job.status in ["RUNNING", "COMPLETED"]:
            return f"Job already in state {job.status}"
            
        if job.status == "FAILED" and job.retry_count >= self.max_retries:
             return "Max retries exceeded"

        job.celery_task_id = self.request.id
        db.commit()

        # Run the hardened pipeline
        from forensic_engine.scanner import execute_pipeline
        execute_pipeline(job, db, PROJECT_ROOT)
        
        return "Success"

    except Exception as exc:
        if isinstance(exc, ValueError):
            # Deterministic failure (integrity block, missing evidence, etc.)
            return f"Deterministic failure: {str(exc)}"
        
        # Increment retry count for transient errors
        job = db.query(models.ScanJob).filter(models.ScanJob.id == scan_job_id).first()
        if job:
            job.retry_count += 1
            db.commit()
            
        try:
            raise self.retry(exc=exc, countdown=5)
        except self.MaxRetriesExceededError:
            if job:
                job.status = "FAILED"
                job.error_information = "Max retries exceeded due to transient errors."
                db.commit()
            return "Max retries exceeded"

    finally:
        db.close()


@celery_app.task(bind=True, max_retries=int(os.getenv("CELERY_MAX_RETRIES", "3")), acks_late=True)
def acquire_evidence_task(self, acquisition_job_id: str):
    db: Session = SessionLocal()
    try:
        from forensic_engine.acquisition.raw_image import RawImageSource

        job = db.query(models.AcquisitionJob).filter(models.AcquisitionJob.id == acquisition_job_id).first()
        if not job:
            raise ValueError(f"AcquisitionJob {acquisition_job_id} not found")

        if job.status in ["RUNNING", "COMPLETED"]:
            return f"Job already in state {job.status}"

        evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
        if not evidence:
            raise ValueError(f"Evidence {job.evidence_id} not found")

        case = db.query(models.ForensicCase).filter(models.ForensicCase.id == evidence.case_id).first()
        if not case:
            raise ValueError(f"Case {evidence.case_id} not found")

        # 1. VALIDATING
        job.status = "RUNNING"
        job.current_stage = "VALIDATING"
        job.celery_task_id = self.request.id
        db.commit()

        # Destination path calculation (Storage Key)
        image_id = str(uuid.uuid4())
        storage_key = f"organization/{case.organization_id}/case/{evidence.case_id}/evidence/{evidence.id}/image/{image_id}.raw"
        
        provider = get_storage_provider()

        # 2. HASHING_SOURCE
        job.current_stage = "HASHING_SOURCE"
        job.started_at = datetime.utcnow()
        db.commit()

        # This will raise exceptions if unsafe
        if job.agent_id:
            agent_model = db.query(models.Agent).filter(models.Agent.id == job.agent_id).first()
            if not agent_model:
                raise ValueError("Agent not found")
                
            # Phase 26 Gates
            if agent_model.status != "ONLINE":
                append_event(db, "SECURITY", "REMOTE_ACQUISITION_REJECTED", {"agent_id": job.agent_id, "reason": "Agent offline", "operation_id": job.operation_id})
                raise ValueError("Agent is not online")
                
            if agent_model.credential_status != "ACTIVE":
                append_event(db, "SECURITY", "REMOTE_ACQUISITION_REJECTED", {"agent_id": job.agent_id, "reason": "Agent not ACTIVE", "operation_id": job.operation_id})
                raise ValueError("Agent credential status is not ACTIVE")
                
            if case and agent_model.organization_id != case.organization_id:
                append_event(db, "SECURITY", "REMOTE_ACQUISITION_REJECTED", {"agent_id": job.agent_id, "reason": "Organization mismatch", "operation_id": job.operation_id})
                raise ValueError("Agent organization mismatch")
                
            if not agent_model.capabilities or not agent_model.capabilities.get("RAW_IMAGE_ACCESS"):
                append_event(db, "SECURITY", "AGENT_CAPABILITY_DENIED", {"agent_id": job.agent_id, "capability": "RAW_IMAGE_ACCESS", "operation_id": job.operation_id})
                raise ValueError("Agent lacks RAW_IMAGE_ACCESS capability")
                
            append_event(db, "SECURITY", "REMOTE_ACQUISITION_AUTHORIZED", {"agent_id": job.agent_id, "operation_id": job.operation_id})
                
            from forensic_engine.acquisition.agent_source import AgentEvidenceSource
            if agent_model.platform == "synthetic":
                from agents.synthetic import SyntheticAgent
                device_agent = SyntheticAgent(agent_id=agent_model.id)
            elif agent_model.platform == "Linux":
                from agents.linux import LinuxDeviceAgent
                device_agent = LinuxDeviceAgent(agent_id=agent_model.id)
            elif agent_model.platform == "macOS":
                from agents.macos import MacOSDeviceAgent
                device_agent = MacOSDeviceAgent(agent_id=agent_model.id)
            else:
                from agents.windows import WindowsDeviceAgent
                device_agent = WindowsDeviceAgent(agent_id=agent_model.id)
                
            raw_source = AgentEvidenceSource(device_agent, job.device_id)
        else:
            raw_source = RawImageSource(evidence.source_path, PROJECT_ROOT)
        
        try:
            source_size = raw_source.size()
            job.total_bytes = source_size
            db.commit()
            
            source_sha256, source_md5 = raw_source.calculate_hashes()
            job.source_sha256 = source_sha256
            job.source_md5 = source_md5
            db.commit()
            
            if evidence.sha256 and source_sha256 != evidence.sha256:
                raise ValueError("Source hash mismatch before acquisition (Mutation Detected)")

            # RESUME LOGIC
            if job.transfer_id and job.transfer_status in ["PAUSED", "INTERRUPTED"]:
                transfer_id = job.transfer_id
                parts = provider.get_parts(storage_key, transfer_id)
                job.chunks_completed = len(parts)
                job.bytes_transferred = sum(p.get("size", 0) for p in parts)
                job.resumed_from_offset = job.bytes_transferred
                append_event(db, "EVIDENCE_ACQUISITION", "ACQUISITION_RESUMED", {"operation_id": job.operation_id, "offset": job.resumed_from_offset}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                db.commit()
            else:
                try:
                    transfer_id = provider.initiate_multipart(storage_key)
                except NotImplementedError:
                    # Fallback if provider doesn't support it? Not expected since we just added it.
                    raise ValueError("Storage Provider does not support multipart uploads")
                    
                job.transfer_id = transfer_id
                job.transfer_status = "IN_PROGRESS"
                job.bytes_transferred = 0
                job.chunks_completed = 0
                job.resumed_from_offset = 0
                if not job.chunk_size:
                    job.chunk_size = 8 * 1024 * 1024 # 8 MiB default
                db.commit()

            # 3. ACQUIRING
            job.current_stage = "ACQUIRING"
            if job.bytes_transferred == 0:
                append_event(db, "EVIDENCE_ACQUISITION", "ACQUISITION_STARTED", {"source_path": evidence.source_path, "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                append_event(db, "EVIDENCE_ACQUISITION", "SOURCE_HASH_CREATED", {"sha256": source_sha256, "md5": source_md5, "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            db.commit()

            job.current_stage = "VERIFYING"
            db.commit()
            
            try:
                # Streaming chunk-by-chunk using Multipart Uploads
                chunk_size = job.chunk_size or 8388608
                parts = provider.get_parts(storage_key, transfer_id)
                part_number = len(parts) + 1
                
                # We start reading from resumed_from_offset
                for chunk in raw_source.stream(chunk_size=chunk_size, offset=job.resumed_from_offset):
                    part_meta = provider.upload_part(storage_key, transfer_id, part_number, chunk)
                    parts.append(part_meta)
                    
                    job.bytes_transferred += len(chunk)
                    job.processed_bytes = job.bytes_transferred
                    job.chunks_completed += 1
                    if source_size > 0:
                        job.progress = int((job.bytes_transferred / source_size) * 100)
                    
                    db.commit() # Safely commit after each verified chunk
                    part_number += 1
                    
                # Complete the multipart upload
                put_result = provider.complete_multipart(
                    storage_key=storage_key,
                    transfer_id=transfer_id,
                    parts=parts,
                    expected_size=source_size,
                    expected_sha256=source_sha256
                )
                job.transfer_status = "COMPLETED"
                
            except Exception as e:
                job.transfer_status = "INTERRUPTED"
                db.commit()
                raise ValueError(f"Storage provider error during chunked upload: {str(e)}")

            # After complete_multipart, S3 gives us the full size. But we don't have a rolling sha256. 
            # We must do explicit verification anyway in the next step.
            job.output_sha256 = source_sha256 # Assume success until VERIFYING_STORAGE
            job.output_md5 = source_md5
            job.processed_bytes = source_size
            if source_size > 0:
                job.progress = 100
            db.commit()
            
            append_event(db, "EVIDENCE_ACQUISITION", "IMAGE_CREATED", {"storage_key": storage_key, "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            append_event(db, "EVIDENCE_ACQUISITION", "IMAGE_HASH_CREATED", {"sha256": job.output_sha256, "md5": job.output_md5, "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)

            # EXPLICIT VERIFICATION using provider (Phase 24 requirement)
            job.current_stage = "VERIFYING_STORAGE"
            db.commit()
            try:
                verify_meta = provider.verify(
                    storage_key=storage_key,
                    expected_size=source_size,
                    expected_sha256=job.output_sha256,
                    expected_md5=job.output_md5
                )
                if not verify_meta.get("verified"):
                    raise ValueError("Storage Provider explicit verification returned not verified")
            except Exception as e:
                # If verification fails, fail the AcquisitionJob
                append_event(db, "STORAGE_POLICY", "STORAGE_INTEGRITY_FAILED", {"storage_key": storage_key, "error": str(e)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                raise ValueError(f"Storage Provider explicit verification failed: {e}")

            append_event(db, "STORAGE_POLICY", "STORAGE_OBJECT_VERIFIED", {"storage_key": storage_key}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            append_event(db, "EVIDENCE_ACQUISITION", "IMAGE_VERIFIED", {"sha256": job.output_sha256, "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)

            # Re-check mutation
            final_source_sha256, _ = raw_source.calculate_hashes()
            if final_source_sha256 != source_sha256:
                raise ValueError("Source hash mutated during acquisition")

            # Create EvidenceImage
            evidence_image = models.EvidenceImage(
                id=image_id,
                evidence_id=evidence.id,
                acquisition_job_id=job.id,
                image_type="RAW",
                image_path=storage_key, # Repurposed as storage_key
                agent_id=job.agent_id,
                device_id=job.device_id,
                source_size=source_size,
                sha256_hash=job.output_sha256,
                md5_hash=job.output_md5,
                status="VERIFIED",
                storage_provider="LOCAL",
                is_immutable=True,
                metadata_json={
                    "tool_version": "SecureForens-X 2.0",
                    "chunk_size": 65536
                }
            )
            db.add(evidence_image)

            # 5. COMPLETED
            job.status = "COMPLETED"
            job.current_stage = "COMPLETED"
            job.completed_at = datetime.utcnow()
            
            append_event(db, "EVIDENCE_ACQUISITION", "ACQUISITION_COMPLETED", {"operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            db.commit()
            
            return "Success"
            
        finally:
            raw_source.close()

    except Exception as exc:
        # Non-retriable interruption from the acquisition source (physical disconnects)
        if isinstance(exc, AcquisitionInterruptedError):
            job = db.query(models.AcquisitionJob).filter(models.AcquisitionJob.id == acquisition_job_id).first()
            if job:
                job.status = "FAILED"
                job.transfer_status = "INTERRUPTED"
                job.error_message = str(exc)
                if job.evidence_id:
                    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
                    if evidence:
                        append_event(db, "EVIDENCE_ACQUISITION", "ACQUISITION_INTERRUPTED", {"reason": str(exc), "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                db.commit()
            return f"Acquisition interrupted (non-retriable): {str(exc)}"

        if isinstance(exc, ValueError) or isinstance(exc, FileNotFoundError):
            job = db.query(models.AcquisitionJob).filter(models.AcquisitionJob.id == acquisition_job_id).first()
            if job:
                job.status = "FAILED"
                job.error_message = str(exc)
                if job.evidence_id:
                    evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
                    if evidence:
                        append_event(db, "EVIDENCE_ACQUISITION", "ACQUISITION_FAILED", {"reason": str(exc), "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                db.commit()
            return f"Deterministic failure: {str(exc)}"
        
        job = db.query(models.AcquisitionJob).filter(models.AcquisitionJob.id == acquisition_job_id).first()
        if job:
            job.retry_count += 1
            db.commit()
            
        try:
            raise self.retry(exc=exc, countdown=5)
        except self.MaxRetriesExceededError:
            job.status = "FAILED"
            job.error_message = "Max retries exceeded due to transient errors."
            if job.evidence_id:
                evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
                if evidence:
                    append_event(db, "EVIDENCE_ACQUISITION", "ACQUISITION_FAILED", {"reason": "Max retries exceeded", "operation_id": job.operation_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            db.commit()
            return "Max retries exceeded"

    finally:
        db.close()

