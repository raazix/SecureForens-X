
from tests.setup_stub import client, setup_db, override_db_dependency
import pytest
from app import models
import json
import os

def test_certificate_sealing_and_reviews(client, setup_db):
    from tests.setup_stub import get_token, TestingSessionLocal as SessionLocal
    
    token_inv = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token_inv}"}
    
    # 1. Create Case
    res = client.post("/api/cases", json={"case_id": "CASE-CERT1", "name": "Cert Test"}, headers=headers)
    assert res.status_code == 200
    case_id = res.json()["id"]
    
    # 2. Add Evidence
    db = SessionLocal()
    ev = models.Evidence(case_id=case_id, evidence_type="FILE", size=100, sha256="deadbeef", status="VERIFIED")
    db.add(ev)
    db.commit()
    
    # 3. Add Scan and Candidate
    scan = models.ScanJob(evidence_id=ev.id, status="COMPLETED")
    db.add(scan)
    db.commit()
    
    cand = models.ArtifactCandidate(scan_job_id=scan.id, evidence_id=ev.id, file_type="TXT", deduplication_key="k2")
    db.add(cand)
    db.commit()
    
    # 4. Review
    res = client.post(f"/api/artifacts/{cand.id}/review", json={"decision": "RELEVANT", "reason": "Important"}, headers=headers)
    assert res.status_code == 200
    
    # 5. Generate Cert
    res = client.post(f"/api/certificates", json={"case_id": case_id, "evidence_id": ev.id}, headers=headers)
    assert res.status_code == 200
    cert = res.json()
    assert cert["status"] == "SEALED"
    
    # Check if evidence was sealed
    db.refresh(ev)
    assert ev.status == "SEALED"
    
    # Verify JSON content
    cert_path = cert["json_path"]
    assert os.path.exists(cert_path)
    with open(cert_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert len(data["reviews"]) == 1
        assert data["reviews"][0]["decision"] == "RELEVANT"
