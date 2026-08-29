import urllib.request
import urllib.parse
import json
import sys
import time

BASE_URL = "http://localhost:8000/api"

def post(url, payload):
    req = urllib.request.Request(f"{BASE_URL}{url}", data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        print(f"Error {e.code}: {e.read().decode()}")
        sys.exit(1)

def get(url):
    req = urllib.request.Request(f"{BASE_URL}{url}")
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        print(f"Error {e.code}: {e.read().decode()}")
        sys.exit(1)

def run_e2e():
    print("1. Seed Demo DB")
    import reset_demo, seed_demo
    reset_demo.reset_demo_db()
    reset_demo.reset_demo_folders()
    evidence_path = seed_demo.create_synthetic_evidence()
    seed_demo.seed_database()
    
    print("2. Fetch Case")
    cases = get("/cases?page_size=100")
    case = next(c for c in cases if c['case_id'] == 'SIH-DEMO-001')
    
    print("3. Register Evidence")
    ev = post("/evidence", {"case_id": case['id'], "source_path": evidence_path})
    
    print("4. Verify Evidence")
    v_ev = post(f"/evidence/{ev['id']}/verify", {})
    assert v_ev["result"] == "MATCH", f"Expected MATCH, got {v_ev.get('result')}"
    
    print("5. Acquire Evidence Image")
    acq = post(f"/acquisition/start?evidence_id={ev['id']}", {})
    assert acq["status"] in ["QUEUED", "RUNNING", "COMPLETED"], f"Unexpected initial acq status: {acq['status']}"
    
    while acq["status"] not in ["COMPLETED", "FAILED"]:
        time.sleep(1)
        acq = get(f"/acquisition/{acq['id']}")
    
    assert acq["status"] == "COMPLETED", f"Acquisition failed: {acq.get('error_message')}"
    
    print("6. Create Scan Job")
    import uuid
    sj = post("/scan-jobs", {"evidence_id": ev['id'], "scan_job_id": f"SCAN-{uuid.uuid4().hex[:6]}"})
    
    print("6. Run Scan Job")
    sj_run = post(f"/scan-jobs/{sj['id']}/execute", {})
    assert sj_run["status"] in ["QUEUED", "RUNNING", "COMPLETED"], f"Unexpected initial status: {sj_run['status']}"
    
    # Poll for completion
    while sj_run["status"] not in ["COMPLETED", "FAILED"]:
        time.sleep(1)
        sj_run = get(f"/scan-jobs/{sj['id']}")
    
    assert sj_run["status"] == "COMPLETED", f"Scan failed: {sj_run.get('error_information')}"
    
    print("7. Fetch Artifact Candidates")
    cands = get(f"/scan-jobs/{sj['id']}/candidates")
    assert len(cands) > 0, "No candidates found"
    
    print("8. Attempt Reconstruction")
    cand = cands[0] # Pick the first one
    print("Picked candidate:", cand)
    rec = post(f"/recovery/candidates/{cand['id']}/reconstruct", {})
    assert rec["reconstruction_status"] in ["RECOVERED", "COMPLETE"], f"Expected RECOVERED/COMPLETE, got {rec.get('reconstruction_status')}"
    
    print("9. Generate Certificate")
    cert = post("/certificates", {"case_id": case['id'], "evidence_id": ev['id']})
    
    print("10. Verify Certificate Offline")
    v_cert = get(f"/certificates/{cert['certificate_id']}/verify")
    assert v_cert["valid"] == True, f"Certificate verification failed: {v_cert.get('output')}"
    
    print("[PASS] FULL E2E WORKFLOW SUCCESSFUL")

if __name__ == "__main__":
    run_e2e()
