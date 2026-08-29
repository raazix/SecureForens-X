import os
import shutil
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEMO_ROOT = PROJECT_ROOT / "demo" / "sanitization_targets"

def setup_module(module):
    DEMO_ROOT.mkdir(parents=True, exist_ok=True)

def test_analyze_valid_demo_file():
    test_file = DEMO_ROOT / "test_file.txt"
    test_file.write_text("Test Data")
    
    response = client.post("/api/file-sanitization/analyze", json={"target_path": str(test_file)})
    assert response.status_code == 200
    data = response.json()
    if not data["allowed"]:
        print(data)
    assert data["allowed"] == True
    assert data["target_type"] == "FILE"

def test_analyze_valid_demo_folder():
    test_folder = DEMO_ROOT / "test_dir"
    test_folder.mkdir(exist_ok=True)
    
    response = client.post("/api/file-sanitization/analyze", json={"target_path": str(test_folder)})
    assert response.status_code == 200
    data = response.json()
    assert data["allowed"] == True
    assert data["target_type"] == "FOLDER"

def test_analyze_c_drive_blocked():
    response = client.post("/api/file-sanitization/analyze", json={"target_path": "C:\\"})
    assert response.status_code == 200
    data = response.json()
    assert data["allowed"] == False

def test_analyze_windows_blocked():
    response = client.post("/api/file-sanitization/analyze", json={"target_path": "C:\\Windows"})
    assert response.status_code == 200
    assert response.json()["allowed"] == False

def test_analyze_desktop_blocked():
    desktop = os.path.expanduser("~/Desktop")
    response = client.post("/api/file-sanitization/analyze", json={"target_path": desktop})
    assert response.status_code == 200
    assert response.json()["allowed"] == False

def test_analyze_path_traversal_blocked():
    traversal_path = DEMO_ROOT / ".." / ".." / "Windows"
    response = client.post("/api/file-sanitization/analyze", json={"target_path": str(traversal_path)})
    assert response.status_code == 200
    assert response.json()["allowed"] == False

def test_nonexistent_target_blocked():
    nonexistent = DEMO_ROOT / "does_not_exist.txt"
    response = client.post("/api/file-sanitization/analyze", json={"target_path": str(nonexistent)})
    assert response.status_code == 200
    assert response.json()["allowed"] == False

def test_target_outside_demo_root():
    outside = PROJECT_ROOT / "backend" / "app" / "main.py"
    response = client.post("/api/file-sanitization/analyze", json={"target_path": str(outside)})
    assert response.status_code == 200
    assert response.json()["allowed"] == False

def test_valid_target_execution_and_verification():
    test_file = DEMO_ROOT / "execute_test.txt"
    test_file.write_text("Hello")
    
    # 1. Create Job
    resp_job = client.post("/api/file-sanitization/jobs", json={"target_path": str(test_file)})
    assert resp_job.status_code == 200
    job_id = resp_job.json()["id"]
    
    # 2. Execute Job
    resp_exec = client.post(f"/api/file-sanitization/jobs/{job_id}/execute")
    assert resp_exec.status_code == 200
    data = resp_exec.json()
    assert data["operation_status"] == "COMPLETED"
    assert data["verification_result"] == "PASSED"
    
    # Check physical deletion
    assert not test_file.exists()

def test_frontend_bypass_attempt():
    # Attempt to bypass by calling execute directly on a C: drive by mocking the DB entry
    # But wait, create job fails if target is C:
    resp = client.post("/api/file-sanitization/jobs", json={"target_path": "C:\\Windows"})
    assert resp.status_code == 400
    assert "blocked" in resp.json()["detail"].lower() or "outside" in resp.json()["detail"].lower()

def test_modified_target_between_analysis_and_execution():
    test_file = DEMO_ROOT / "modified_test.txt"
    test_file.write_text("Data")
    
    # 1. Create Job
    resp_job = client.post("/api/file-sanitization/jobs", json={"target_path": str(test_file)})
    job_id = resp_job.json()["id"]
    
    # 2. Modify state: Delete the file before execution
    test_file.unlink()
    
    # 3. Execute should fail validation
    resp_exec = client.post(f"/api/file-sanitization/jobs/{job_id}/execute")
    assert resp_exec.status_code == 400
    assert "does not exist" in resp_exec.json()["detail"].lower()
