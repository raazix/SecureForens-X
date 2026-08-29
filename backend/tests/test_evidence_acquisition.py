import pytest
from fastapi.testclient import TestClient
from pathlib import Path
import os
import shutil

from app.main import app
from app.database import Base, engine, SessionLocal
from app import models

client = TestClient(app)

PROJECT_ROOT = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
TEST_EVIDENCE_DIR = PROJECT_ROOT / "demo" / "evidence"
TEST_ACQUISITIONS_DIR = PROJECT_ROOT / "demo" / "acquisitions"

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    TEST_EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    TEST_ACQUISITIONS_DIR.mkdir(parents=True, exist_ok=True)
    yield
    # We do not drop all for module scope if we want to inspect, but we can clean up files
    # Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

import uuid

@pytest.fixture
def sample_raw_evidence(db):
    unique_case_id = f"TEST-ACQ-{uuid.uuid4().hex[:6]}"
    case = models.ForensicCase(case_id=unique_case_id, name="Acq Test")
    db.add(case)
    db.commit()
    
    file_path = TEST_EVIDENCE_DIR / "sample.raw"
    with open(file_path, "wb") as f:
        f.write(b"Hello Forensic World")
        
    import hashlib
    h = hashlib.sha256(b"Hello Forensic World").hexdigest()
    
    ev = models.Evidence(
        case_id=case.id,
        evidence_type="RAW_IMAGE",
        source_path=str(file_path),
        size=20,
        sha256=h,
        acquisition_status="REGISTERED"
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev

def test_start_acquisition_success(sample_raw_evidence, db):
    response = client.post("/api/acquisition/start", json={"evidence_id": sample_raw_evidence.id})
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "QUEUED"
    assert "operation_id" in data
    
    job_id = data["id"]
    
    # Let celery task run if it's eagerly executed (in testing it might not be if we didn't mock)
    # But we can manually call the task to test it.
    from worker.tasks import acquire_evidence_task
    acquire_evidence_task.apply(args=[job_id])
    
    # Verify DB state
    job = db.query(models.AcquisitionJob).filter(models.AcquisitionJob.id == job_id).first()
    if job.status != "COMPLETED":
        print("JOB ERROR:", getattr(job, 'error_message', 'No message'))
    assert job.status == "COMPLETED"
    assert job.source_sha256 == sample_raw_evidence.sha256
    assert job.output_sha256 == sample_raw_evidence.sha256
    
    # Verify image
    img = db.query(models.EvidenceImage).filter(models.EvidenceImage.acquisition_job_id == job_id).first()
    assert img is not None
    assert img.status == "VERIFIED"
    assert img.source_size == 20
    
    from storage import get_storage_provider
    provider = get_storage_provider()
    assert provider.exists(img.image_path)

def test_start_acquisition_not_found():
    response = client.post("/api/acquisition/start", json={"evidence_id": "invalid"})
    assert response.status_code == 404

def test_start_acquisition_already_acquired(sample_raw_evidence, db):
    # Acquire it first
    response = client.post("/api/acquisition/start", json={"evidence_id": sample_raw_evidence.id})
    assert response.status_code == 202
    job_id = response.json()["id"]
    from worker.tasks import acquire_evidence_task
    acquire_evidence_task.apply(args=[job_id])
    
    # Try again
    response2 = client.post("/api/acquisition/start", json={"evidence_id": sample_raw_evidence.id})
    assert response2.status_code == 400
    assert "Evidence already acquired" in response2.json()["detail"]

def test_acquisition_safety_block(db):
    case = models.ForensicCase(case_id=f"TEST-ACQ-{uuid.uuid4().hex[:6]}", name="Acq Test 2")
    db.add(case)
    db.commit()
    
    ev = models.Evidence(
        case_id=case.id,
        evidence_type="RAW_IMAGE",
        source_path="C:\\Windows\\System32\\config\\SAM",
        size=0,
        sha256="fake",
        acquisition_status="REGISTERED"
    )
    db.add(ev)
    db.commit()
    
    response = client.post("/api/acquisition/start", json={"evidence_id": ev.id})
    assert response.status_code == 400
    assert "Safety block" in response.json()["detail"]

def test_raw_image_source_validation_physicaldrive():
    from forensic_engine.acquisition.raw_image import RawImageSource
    with pytest.raises(ValueError, match="PhysicalDrive access is explicitly disabled"):
        source = RawImageSource("\\\\.\\PhysicalDrive0", PROJECT_ROOT)
        source._validate_path()

def test_raw_image_source_validation_unsupported_ext():
    file_path = TEST_EVIDENCE_DIR / "sample.txt"
    with open(file_path, "w") as f:
        f.write("text")
        
    from forensic_engine.acquisition.raw_image import RawImageSource
    with pytest.raises(ValueError, match="Unsupported evidence extension"):
        source = RawImageSource(str(file_path), PROJECT_ROOT)
        source._validate_path()
