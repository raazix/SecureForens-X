import os
import uuid
import hashlib
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEMO_EVIDENCE_ROOT = PROJECT_ROOT / "demo" / "evidence"
DEMO_OUTPUT_ROOT = PROJECT_ROOT / "demo" / "forensic_output"

# Signatures for test files
JPEG_SIG = b'\xFF\xD8\xFF'
JPEG_END = b'\xFF\xD9'
PNG_SIG = b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A'
PNG_END = b'IEND'
PDF_SIG = b'%PDF-'
PDF_END = b'%%EOF'

def setup_module(module):
    DEMO_EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    DEMO_OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

def create_test_case():
    case_data = {
        "case_id": f"TEST-CASE-{uuid.uuid4().hex[:6]}",
        "name": "Phase 9 Case",
        "description": "Test Case"
    }
    resp = client.post("/api/cases", json=case_data)
    if resp.status_code != 200:
        print(f"FAILED TO CREATE CASE: {resp.status_code} {resp.text}")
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

def run_scan_and_get_candidate(evidence_id):
    scan_job_data = {"scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}", "evidence_id": evidence_id}
    scan_resp = client.post("/api/scan-jobs", json=scan_job_data)
    scan_id = scan_resp.json()["id"]
    
    client.post(f"/api/scan-jobs/{scan_id}/execute")
    
    cand_resp = client.get(f"/api/scan-jobs/{scan_id}/candidates")
    return cand_resp.json()[0]["id"]

def test_jpeg_reconstruction_complete():
    case_uuid = create_test_case()
    content = b"RANDOM" * 100 + JPEG_SIG + b"FAKE_JPEG_DATA" + JPEG_END + b"MORE_RANDOM"
    ev_id, _ = create_evidence(case_uuid, "test_recon_jpeg.bin", content)
    
    cand_id = run_scan_and_get_candidate(ev_id)
    
    recon_resp = client.post(f"/api/recovery/candidates/{cand_id}/reconstruct")
    assert recon_resp.status_code == 200
    
    data = recon_resp.json()
    assert data["reconstruction_status"] == "COMPLETE"
    assert data["confidence_score"] >= 0.9
    assert data["confidence_explanation"] is not None
    assert len(data["source_fragments"]["nodes"]) == 1
    
    # Check output file exists in storage provider
    from storage import get_storage_provider
    provider = get_storage_provider()
    storage_key = data["storage_path"]
    assert provider.exists(storage_key)
    
    file_data = provider.get(storage_key).read()
    assert file_data.startswith(JPEG_SIG)
    assert file_data.endswith(JPEG_END)

def test_jpeg_reconstruction_partial():
    case_uuid = create_test_case()
    content = b"RANDOM" * 100 + JPEG_SIG + b"FAKE_JPEG_DATA_NO_END"
    ev_id, _ = create_evidence(case_uuid, "test_recon_jpeg_partial.bin", content)
    
    cand_id = run_scan_and_get_candidate(ev_id)
    
    recon_resp = client.post(f"/api/recovery/candidates/{cand_id}/reconstruct")
    assert recon_resp.status_code == 200
    
    data = recon_resp.json()
    assert data["reconstruction_status"] == "PARTIAL"
    assert "missing" in data["confidence_explanation"].lower()

def test_png_reconstruction_failed():
    case_uuid = create_test_case()
    # Missing IEND marker should cause failure for PNG based on requirements
    content = b"RANDOM" * 100 + PNG_SIG + b"FAKE_PNG_DATA_NO_END"
    ev_id, _ = create_evidence(case_uuid, "test_recon_png_fail.bin", content)
    
    cand_id = run_scan_and_get_candidate(ev_id)
    
    recon_resp = client.post(f"/api/recovery/candidates/{cand_id}/reconstruct")
    assert recon_resp.status_code == 400
    assert "failed" in recon_resp.json()["detail"].lower()

def test_pdf_reconstruction_complete():
    case_uuid = create_test_case()
    content = b"RANDOM" * 100 + PDF_SIG + b"FAKE_PDF_DATA" + PDF_END + b"MORE_RANDOM"
    ev_id, _ = create_evidence(case_uuid, "test_recon_pdf.bin", content)
    
    cand_id = run_scan_and_get_candidate(ev_id)
    
    recon_resp = client.post(f"/api/recovery/candidates/{cand_id}/reconstruct")
    assert recon_resp.status_code == 200
    
    data = recon_resp.json()
    assert data["reconstruction_status"] == "COMPLETE"
    assert data["confidence_score"] >= 0.9

def test_source_evidence_integrity_enforced():
    case_uuid = create_test_case()
    content = b"RANDOM" * 100 + JPEG_SIG + b"FAKE_JPEG_DATA" + JPEG_END
    ev_id, test_file = create_evidence(case_uuid, "test_recon_integrity.bin", content)
    
    cand_id = run_scan_and_get_candidate(ev_id)
    
    # Tamper with evidence
    with open(test_file, "wb") as f:
        f.write(b"TAMPERED")
        
    recon_resp = client.post(f"/api/recovery/candidates/{cand_id}/reconstruct")
    assert recon_resp.status_code == 400
    assert "integrity" in recon_resp.json()["detail"].lower()
