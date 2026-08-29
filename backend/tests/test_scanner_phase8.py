import os
import uuid
import hashlib
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEMO_EVIDENCE_ROOT = PROJECT_ROOT / "demo" / "evidence"

# Signatures for test files
JPEG_SIG = b'\xFF\xD8\xFF'
PNG_SIG = b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A'
PDF_SIG = b'%PDF-'
ZIP_SIG = b'\x50\x4B\x03\x04'

def setup_module(module):
    DEMO_EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)

def create_test_case():
    case_data = {
        "case_id": f"TEST-CASE-{uuid.uuid4().hex[:6]}",
        "name": "Phase 8 Case",
        "description": "Test Case"
    }
    resp = client.post("/api/cases", json=case_data)
    return resp.json()["id"]

def create_evidence(case_uuid, filename, content):
    test_file = DEMO_EVIDENCE_ROOT / filename
    with open(test_file, "wb") as f:
        f.write(content)
        
    evidence_data = {
        "case_id": case_uuid,
        "source_path": str(test_file)
    }
    resp = client.post("/api/evidence", json=evidence_data)
    return resp.json()["id"], test_file

def test_jpeg_detection():
    case_uuid = create_test_case()
    content = b"RANDOM" * 100 + JPEG_SIG + b"FAKE_JPEG_DATA" + b'\xFF\xD9'
    ev_id, _ = create_evidence(case_uuid, "test_jpeg.bin", content)
    
    # Create Scan
    scan_job_data = {"scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}", "evidence_id": ev_id}
    scan_resp = client.post("/api/scan-jobs", json=scan_job_data)
    scan_id = scan_resp.json()["id"]
    
    # Execute Scan
    exec_resp = client.post(f"/api/scan-jobs/{scan_id}/execute")
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "COMPLETED"
    
    # Check candidates
    cand_resp = client.get(f"/api/scan-jobs/{scan_id}/candidates")
    assert cand_resp.status_code == 200
    cands = cand_resp.json()
    assert len(cands) == 1
    assert cands[0]["file_type"] == "JPEG"
    assert cands[0]["source_offset"] == 600

def test_mixed_artifacts():
    case_uuid = create_test_case()
    # JPEG at 100, PNG at 500
    content = bytearray(1000)
    content[100:103] = JPEG_SIG
    content[500:508] = PNG_SIG
    
    ev_id, _ = create_evidence(case_uuid, "test_mixed.bin", content)
    
    # Create Scan
    scan_job_data = {"scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}", "evidence_id": ev_id}
    scan_resp = client.post("/api/scan-jobs", json=scan_job_data)
    scan_id = scan_resp.json()["id"]
    
    # Execute Scan
    exec_resp = client.post(f"/api/scan-jobs/{scan_id}/execute")
    assert exec_resp.status_code == 200
    
    # Check candidates
    cand_resp = client.get(f"/api/scan-jobs/{scan_id}/candidates")
    cands = cand_resp.json()
    assert len(cands) == 2
    types = [c["file_type"] for c in cands]
    assert "JPEG" in types
    assert "PNG" in types

def test_zip_docx_xlsx_detection():
    case_uuid = create_test_case()
    # ZIP with [Content_Types].xml and word/
    content = bytearray(2000)
    content[200:204] = ZIP_SIG
    content[500:519] = b"[Content_Types].xml"
    content[600:605] = b"word/"
    
    ev_id, _ = create_evidence(case_uuid, "test_docx.bin", content)
    
    # Create Scan
    scan_job_data = {"scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}", "evidence_id": ev_id}
    scan_resp = client.post("/api/scan-jobs", json=scan_job_data)
    scan_id = scan_resp.json()["id"]
    
    # Execute Scan
    exec_resp = client.post(f"/api/scan-jobs/{scan_id}/execute")
    assert exec_resp.status_code == 200
    
    # Check candidates
    cand_resp = client.get(f"/api/scan-jobs/{scan_id}/candidates")
    cands = cand_resp.json()
    assert len(cands) == 1
    assert cands[0]["file_type"] == "DOCX"

def test_modified_evidence_fails_scan():
    case_uuid = create_test_case()
    content = b"ORIGINAL" * 100
    ev_id, test_file = create_evidence(case_uuid, "test_tampered.bin", content)
    
    # Create Scan
    scan_job_data = {"scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}", "evidence_id": ev_id}
    scan_resp = client.post("/api/scan-jobs", json=scan_job_data)
    scan_id = scan_resp.json()["id"]
    
    # Tamper file
    with open(test_file, "wb") as f:
        f.write(b"TAMPERED" * 100)
        
    # Execute Scan
    exec_resp = client.post(f"/api/scan-jobs/{scan_id}/execute")
    assert exec_resp.status_code == 200 # Queued successfully
    
    # Check status
    status_resp = client.get(f"/api/scan-jobs/{scan_id}")
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "FAILED"
    assert "Source hash mismatch before scan" in status_resp.json()["error_information"]
