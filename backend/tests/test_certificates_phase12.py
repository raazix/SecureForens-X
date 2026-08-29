import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, SessionLocal
from app import models
import json
import os
import shutil

client = TestClient(app)

def setup_module(module):
    # Setup test data
    db = SessionLocal()
    
    device = models.Device(device_id="DEV-CERT-TEST", physical_disk_identity="TEST_DISK")
    db.add(device)
    db.commit()
    
    case = models.ForensicCase(case_id="CASE-CERT-TEST", name="Cert Test Case", device_id=device.id)
    db.add(case)
    db.commit()
    
    evidence = models.Evidence(
        case_id=case.id, 
        source_device_id=device.id,
        evidence_type="LOGICAL_FILE",
        size=1024,
        sha256="1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",
        acquisition_status="VERIFIED"
    )
    db.add(evidence)
    db.commit()

    scan = models.ScanJob(
        scan_job_id="SCAN-CERT-TEST",
        evidence_id=evidence.id,
        status="COMPLETED"
    )
    db.add(scan)
    db.commit()
    
    rec = models.RecoveredFile(
        recovered_file_id="REC-CERT-TEST",
        scan_job_id=scan.id,
        case_id=case.id,
        filename="test.txt",
        file_type="TXT",
        size=100,
        sha256="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        recovery_method="FRAGMENT_RECONSTRUCTION",
        confidence_score=0.9,
        validation_status="RECOVERED"
    )
    db.add(rec)
    db.commit()

    db.close()

def teardown_module(module):
    db = SessionLocal()
    db.query(models.RecoveredFile).filter(models.RecoveredFile.recovered_file_id == "REC-CERT-TEST").delete()
    db.query(models.ScanJob).filter(models.ScanJob.scan_job_id == "SCAN-CERT-TEST").delete()
    db.query(models.Evidence).filter(models.Evidence.case_id == db.query(models.ForensicCase).filter(models.ForensicCase.case_id == "CASE-CERT-TEST").first().id).delete()
    db.query(models.AuditLog).filter(models.AuditLog.case_id == db.query(models.ForensicCase).filter(models.ForensicCase.case_id == "CASE-CERT-TEST").first().id).delete()
    db.query(models.Certificate).filter(models.Certificate.case_id == db.query(models.ForensicCase).filter(models.ForensicCase.case_id == "CASE-CERT-TEST").first().id).delete()
    db.query(models.ForensicCase).filter(models.ForensicCase.case_id == "CASE-CERT-TEST").delete()
    db.query(models.Device).filter(models.Device.device_id == "DEV-CERT-TEST").delete()
    db.commit()
    db.close()
    
    # cleanup test cert dir
    import glob
    for p in glob.glob("demo/certificates/CERT-*"):
        shutil.rmtree(p, ignore_errors=True)

def test_1_create_certificate():
    db = SessionLocal()
    case = db.query(models.ForensicCase).filter(models.ForensicCase.case_id == "CASE-CERT-TEST").first()
    evidence = db.query(models.Evidence).filter(models.Evidence.case_id == case.id).first()
    db.close()
    
    resp = client.post("/api/certificates", json={
        "case_id": case.id,
        "evidence_id": evidence.id
    })
    
    assert resp.status_code == 200
    data = resp.json()
    assert data["certificate_id"].startswith("CERT-")
    assert data["case_id"] == case.id
    assert data["certificate_hash"] is not None
    assert data["status"] in ["VALID", "SEALED"]

def test_2_verify_certificate_api():
    resp = client.get("/api/certificates")
    data = resp.json()
    cert_id = data[0]["certificate_id"]
    
    v_resp = client.get(f"/api/certificates/{cert_id}/verify")
    assert v_resp.status_code == 200
    v_data = v_resp.json()
    assert v_data["valid"] is True, f"Verifier failed: {v_data}"
    assert "CERTIFICATE VALID" in v_data["output"]

def test_3_certificate_files_exist():
    resp = client.get("/api/certificates")
    data = resp.json()
    export_path = data[0]["export_path"]
    
    assert os.path.exists(os.path.join(export_path, "certificate.json"))
    assert os.path.exists(os.path.join(export_path, "manifest.json"))
    assert os.path.exists(os.path.join(export_path, "audit_chain.json"))

def test_4_tamper_certificate_json_fails_verification():
    resp = client.get("/api/certificates")
    data = resp.json()
    export_path = data[0]["export_path"]
    cert_id = data[0]["certificate_id"]
    
    cert_file = os.path.join(export_path, "certificate.json")
    with open(cert_file, "r") as f:
        cert_data = json.load(f)
        
    original = cert_data["scan_summary"]["jobs_run"]
    cert_data["scan_summary"]["jobs_run"] = 999
    
    with open(cert_file, "w") as f:
        json.dump(cert_data, f)
        
    v_resp = client.get(f"/api/certificates/{cert_id}/verify")
    v_data = v_resp.json()
    assert v_data["valid"] is False
    assert "Certificate hash mismatch" in v_data["output"]
    
    # Restore
    cert_data["scan_summary"]["jobs_run"] = original
    with open(cert_file, "w") as f:
        json.dumps(cert_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        f.write(json.dumps(cert_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False))

def test_5_tamper_manifest_fails_verification():
    resp = client.get("/api/certificates")
    data = resp.json()
    export_path = data[0]["export_path"]
    cert_id = data[0]["certificate_id"]
    
    manifest_file = os.path.join(export_path, "manifest.json")
    with open(manifest_file, "r") as f:
        m_data = json.load(f)
        
    m_data["evidence_hashes"] = []
    
    with open(manifest_file, "w") as f:
        json.dump(m_data, f)
        
    v_resp = client.get(f"/api/certificates/{cert_id}/verify")
    v_data = v_resp.json()
    assert v_data["valid"] is False
    assert "Evidence hash missing from manifest" in v_data["output"]
