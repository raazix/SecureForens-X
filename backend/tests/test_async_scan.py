import pytest
import sys
import os
from pathlib import Path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from unittest.mock import patch
from app.models import ScanJob, Evidence, ForensicCase, Device
from app.main import app
from fastapi.testclient import TestClient
from app.database import SessionLocal
import uuid

client = TestClient(app)

@pytest.fixture
def mock_execute_scan():
    with patch('app.api.routes.scan_jobs.execute_scan.delay') as mock:
        mock.return_value.id = "test-celery-id"
        yield mock

def test_async_scan_job_creation(mock_execute_scan):
    db_session = SessionLocal()
    
    # Create Device first
    device_id = "TEST-DEV-" + str(uuid.uuid4())[:8]
    test_dev = Device(
        id=device_id,
        device_id=device_id,
        name="Test Device"
    )
    db_session.add(test_dev)
    
    # Create Case first
    case_id = "TEST-CASE-" + str(uuid.uuid4())[:8]
    test_case = ForensicCase(
        id=case_id,
        case_id=case_id,
        name="Test Case"
    )
    db_session.add(test_case)
    
    # Create evidence
    evidence_id = str(uuid.uuid4())
    evidence = Evidence(
        id=evidence_id,
        case_id=case_id,
        source_device_id=device_id,
        source_path="/tmp/test.bin",
        sha256="dummyhash",
        acquisition_status="READY_FOR_ANALYSIS"
    )
    db_session.add(evidence)
    db_session.commit()

    # Create job
    job_id = f"SCAN-TEST-{uuid.uuid4().hex[:8]}"
    resp = client.post("/api/scan-jobs", json={
        "evidence_id": evidence_id,
        "scan_job_id": job_id
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "CREATED"
    assert data["operation_id"] is not None
    db_id = data["id"]

    # Execute job
    resp = client.post(f"/api/scan-jobs/{db_id}/execute")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "QUEUED"
    assert data["celery_task_id"] == "test-celery-id"
    mock_execute_scan.assert_called_once_with(db_id)

    # Prevent duplicate execution
    resp = client.post(f"/api/scan-jobs/{db_id}/execute")
    # Will fail since it's already QUEUED/RUNNING, wait our logic checked for CREATED/FAILED
    assert resp.status_code == 400
    assert "Cannot start job in state QUEUED" in resp.json()["detail"]
