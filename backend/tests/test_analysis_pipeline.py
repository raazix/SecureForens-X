import pytest
from sqlalchemy.orm import Session
from app import models
import uuid
from datetime import datetime
from forensic_engine.scanner import execute_pipeline, _deterministic_hash
import tempfile
import os
from pathlib import Path

def test_deterministic_hash():
    # Ensure our deterministic hash gives the same result
    hash1 = _deterministic_hash("EVID-1", 1024, 0, "JPEG")
    hash2 = _deterministic_hash("EVID-1", 1024, 0, "JPEG")
    hash3 = _deterministic_hash("EVID-1", 2048, 0, "JPEG")
    
    assert hash1 == hash2
    assert hash1 != hash3

from app.database import SessionLocal

def test_execute_pipeline_no_evidence_image_fallback():
    db_session = SessionLocal()
    case = models.ForensicCase(case_id=f"CASE-{uuid.uuid4().hex[:6]}", name="Test Case")
    db_session.add(case)
    db_session.commit()
    
    with tempfile.TemporaryDirectory() as temp_dir:
        project_root = Path(temp_dir)
        evidence_dir = project_root / "demo" / "evidence"
        evidence_dir.mkdir(parents=True)
        temp_path = evidence_dir / "test.raw"
        
        with open(temp_path, "wb") as f:
            f.write(b"dummy data")
            
        import hashlib
        h = hashlib.sha256(b"dummy data").hexdigest()
        
        evidence = models.Evidence(
            case_id=case.id,
            evidence_type="FILE",
            source_path=str(temp_path),
            size=10,
            sha256=h
        )
        db_session.add(evidence)
        db_session.commit()
        
        job = models.ScanJob(
            scan_job_id=f"SCAN-{uuid.uuid4().hex[:6]}",
            evidence_id=evidence.id,
            status="CREATED"
        )
        db_session.add(job)
        db_session.commit()
        
        execute_pipeline(job, db_session, project_root)
        
        assert job.status == "COMPLETED"
        assert job.source_type == "RAW_EVIDENCE"
        assert job.source_path == str(temp_path)

def test_execute_pipeline_evidence_image_priority():
    db_session = SessionLocal()
    case = models.ForensicCase(case_id=f"CASE-{uuid.uuid4().hex[:6]}", name="Test Case")
    db_session.add(case)
    db_session.commit()
    with tempfile.TemporaryDirectory() as temp_dir:
        project_root = Path(temp_dir)
        from storage import get_storage_provider
        provider = get_storage_provider()
        
        storage_key = "organization/test/image.raw"
        provider.put(storage_key, iter([b"acquired data"]), expected_size=13)
        
        import hashlib
        h = hashlib.sha256(b"acquired data").hexdigest()

        evidence = models.Evidence(
            case_id=case.id,
            evidence_type="FILE",
            source_path="/fake/original/path.raw",
            size=10,
            sha256="fakehash"
        )
        db_session.add(evidence)
        db_session.commit()

        acq = models.AcquisitionJob(
            evidence_id=evidence.id,
            status="COMPLETED",
            source_sha256="fakehash",
            output_sha256=h
        )
        db_session.add(acq)
        db_session.commit()

        img = models.EvidenceImage(
            evidence_id=evidence.id,
            acquisition_job_id=acq.id,
            image_type="RAW",
            image_path=storage_key,
            source_size=13,
            sha256_hash=h,
            md5_hash="fake",
            status="VERIFIED"
        )
        db_session.add(img)
        db_session.commit()
        
        job = models.ScanJob(
            scan_job_id=f"SCAN-{uuid.uuid4().hex[:6]}",
            evidence_id=evidence.id,
            status="CREATED"
        )
        db_session.add(job)
        db_session.commit()
        
        execute_pipeline(job, db_session, project_root)
        
        assert job.status == "COMPLETED"
        assert job.source_type == "EVIDENCE_IMAGE"

def test_source_hash_mismatch():
    db_session = SessionLocal()
    case = models.ForensicCase(case_id=f"CASE-{uuid.uuid4().hex[:6]}", name="Test Case")
    db_session.add(case)
    db_session.commit()
    
    with tempfile.TemporaryDirectory() as temp_dir:
        project_root = Path(temp_dir)
        evidence_dir = project_root / "demo" / "evidence"
        evidence_dir.mkdir(parents=True)
        temp_path = evidence_dir / "test.raw"
        
        with open(temp_path, "wb") as f:
            f.write(b"mutated data")
            
        evidence = models.Evidence(
            case_id=case.id,
            evidence_type="FILE",
            source_path=str(temp_path),
            size=12,
            sha256="expected_old_hash"
        )
        db_session.add(evidence)
        db_session.commit()
        
        job = models.ScanJob(
            scan_job_id=f"SCAN-{uuid.uuid4().hex[:6]}",
            evidence_id=evidence.id,
            status="CREATED"
        )
        db_session.add(job)
        db_session.commit()
        
        import pytest
        with pytest.raises(ValueError, match="Source hash mismatch before scan"):
            execute_pipeline(job, db_session, project_root)
            
        assert job.status == "FAILED"
