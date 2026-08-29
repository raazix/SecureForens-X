import os
import shutil
import uuid
import hashlib
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEMO_EVIDENCE_ROOT = PROJECT_ROOT / "demo" / "evidence"

def setup_module(module):
    DEMO_EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)

def create_test_case():
    case_data = {
        "case_id": f"TEST-CASE-{uuid.uuid4().hex[:6]}",
        "name": "Phase 7 Case",
        "description": "Test Case"
    }
    resp = client.post("/api/cases", json=case_data)
    assert resp.status_code == 200
    return resp.json()["id"]

def test_evidence_registration_valid():
    case_uuid = create_test_case()
    
    test_file = DEMO_EVIDENCE_ROOT / "valid_evidence.txt"
    test_file.write_text("Hello Forensic World")
    
    # Calculate hash manually
    expected_hash = hashlib.sha256(b"Hello Forensic World").hexdigest()
    
    evidence_data = {
        "case_id": case_uuid,
        "source_path": str(test_file)
    }
    
    resp = client.post("/api/evidence", json=evidence_data)
    assert resp.status_code == 200
    data = resp.json()
    assert data["acquisition_status"] == "READY_FOR_ANALYSIS"
    assert data["sha256"] == expected_hash
    assert data["evidence_type"] == "FILE"
    assert data["size"] == len(b"Hello Forensic World")

def test_evidence_outside_demo_root():
    case_uuid = create_test_case()
    outside_file = PROJECT_ROOT / "backend" / "app" / "main.py"
    
    evidence_data = {
        "case_id": case_uuid,
        "source_path": str(outside_file)
    }
    
    resp = client.post("/api/evidence", json=evidence_data)
    assert resp.status_code == 400
    assert "outside" in resp.json()["detail"].lower()

def test_evidence_path_traversal():
    case_uuid = create_test_case()
    traversal_path = DEMO_EVIDENCE_ROOT / ".." / ".." / "Windows"
    
    evidence_data = {
        "case_id": case_uuid,
        "source_path": str(traversal_path)
    }
    
    resp = client.post("/api/evidence", json=evidence_data)
    assert resp.status_code == 400

def test_evidence_missing_file():
    case_uuid = create_test_case()
    missing_file = DEMO_EVIDENCE_ROOT / "does_not_exist.bin"
    
    evidence_data = {
        "case_id": case_uuid,
        "source_path": str(missing_file)
    }
    
    resp = client.post("/api/evidence", json=evidence_data)
    assert resp.status_code == 400

def test_integrity_verification_match():
    case_uuid = create_test_case()
    test_file = DEMO_EVIDENCE_ROOT / "integrity_match.txt"
    test_file.write_text("Integrity Match")
    
    # Register
    resp = client.post("/api/evidence", json={"case_id": case_uuid, "source_path": str(test_file)})
    ev_id = resp.json()["id"]
    
    # Verify
    resp_verify = client.post(f"/api/evidence/{ev_id}/verify")
    assert resp_verify.status_code == 200
    assert resp_verify.json()["result"] == "MATCH"

def test_integrity_verification_mismatch():
    case_uuid = create_test_case()
    test_file = DEMO_EVIDENCE_ROOT / "integrity_mismatch.txt"
    test_file.write_text("Integrity Original")
    
    # Register
    resp = client.post("/api/evidence", json={"case_id": case_uuid, "source_path": str(test_file)})
    ev_id = resp.json()["id"]
    
    # Modify original
    test_file.write_text("Integrity Tampered")
    
    # Verify
    resp_verify = client.post(f"/api/evidence/{ev_id}/verify")
    assert resp_verify.status_code == 200
    assert resp_verify.json()["result"] == "MISMATCH"
    
    # Check status changed
    resp_get = client.get(f"/api/evidence/{ev_id}")
    assert resp_get.json()["acquisition_status"] == "INTEGRITY_FAILED"

def test_scan_job_creation_valid_evidence():
    case_uuid = create_test_case()
    test_file = DEMO_EVIDENCE_ROOT / "scan_ready.txt"
    test_file.write_text("Ready for scan")
    
    resp = client.post("/api/evidence", json={"case_id": case_uuid, "source_path": str(test_file)})
    ev_id = resp.json()["id"]
    
    # Create scan job
    scan_job_data = {
        "scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}",
        "evidence_id": ev_id
    }
    
    resp_scan = client.post("/api/scan-jobs", json=scan_job_data)
    assert resp_scan.status_code == 200
    assert resp_scan.json()["status"] == "CREATED"

def test_scan_job_creation_invalid_evidence():
    case_uuid = create_test_case()
    test_file = DEMO_EVIDENCE_ROOT / "scan_not_ready.txt"
    test_file.write_text("Not ready")
    
    resp = client.post("/api/evidence", json={"case_id": case_uuid, "source_path": str(test_file)})
    ev_id = resp.json()["id"]
    
    # Tamper with it
    test_file.write_text("Tampered")
    client.post(f"/api/evidence/{ev_id}/verify") # Sets status to INTEGRITY_FAILED
    
    scan_job_data = {
        "scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}",
        "evidence_id": ev_id
    }
    
    resp_scan = client.post("/api/scan-jobs", json=scan_job_data)
    assert resp_scan.status_code == 400
    assert "not ready" in resp_scan.json()["detail"].lower()
