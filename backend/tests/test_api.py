from fastapi.testclient import TestClient
import uuid
from app.main import app
from app.database import Base, engine

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_device_crud():
    # Create
    dev_id = f"TEST-API-DEV-{uuid.uuid4().hex[:6]}"
    dev_data = {
        "device_id": dev_id,
        "name": "API Test Device",
        "manufacturer": "Samsung",
        "model": "970 EVO"
    }
    response = client.post("/api/devices", json=dev_data)
    assert response.status_code == 200
    device = response.json()
    assert device["device_id"] == dev_id
    dev_uuid = device["id"]

    # Read List
    response = client.get("/api/devices")
    assert response.status_code == 200
    assert len(response.json()) > 0

    # Read specific
    response = client.get(f"/api/devices/{dev_uuid}")
    assert response.status_code == 200
    assert response.json()["manufacturer"] == "Samsung"

    return dev_uuid

from unittest.mock import patch

@patch('app.api.routes.sanitization_jobs.WindowsDeviceInventory')
@patch('app.api.routes.evidence.is_safe_evidence_path')
def test_case_evidence_scan_chain(mock_is_safe, mock_inventory):
    mock_is_safe.return_value = (True, "")
    mock_instance = mock_inventory.return_value
    mock_instance.discover_devices.return_value = [{
        "physical_disk_identity": "2",
        "serial_number": "SN-12345",
        "model": "TestModel",
        "manufacturer": "TestMaker",
        "capacity": 1000,
        "bus_type": "USB",
        "removable": True,
        "has_system_volume": False,
        "is_offline": False
    }]
    
    # Create device with physical_disk_identity
    dev_id = f"TEST-API-DEV-{uuid.uuid4().hex[:6]}"
    dev_data = {
        "device_id": dev_id,
        "name": "API Test Device",
        "manufacturer": "Samsung",
        "model": "970 EVO",
        "physical_disk_identity": "2"
    }
    response = client.post("/api/devices", json=dev_data)
    assert response.status_code == 200
    dev_uuid = response.json()["id"]

    # Case
    case_data = {
        "case_id": f"TEST-CASE-{uuid.uuid4().hex[:6]}",
        "name": "Operation API Test",
        "device_id": dev_uuid
    }
    response = client.post("/api/cases", json=case_data)
    assert response.status_code == 200
    case_uuid = response.json()["id"]

    # Evidence
    evidence_data = {
        "case_id": case_uuid,
        "source_device_id": dev_uuid,
        "evidence_type": "physical_disk",
        "source_path": "demo/evidence/synthetic_forensic_sample.bin"
    }
    response = client.post("/api/evidence", json=evidence_data)
    if response.status_code != 200:
        print("EVIDENCE ERROR:", response.json())
    assert response.status_code == 200
    evidence_uuid = response.json()["id"]

    # Scan Job
    scan_job_data = {
        "evidence_id": evidence_uuid,
        "scan_job_id": f"TEST-SCAN-{uuid.uuid4().hex[:6]}",
        "status": "CREATED"
    }
    response = client.post("/api/scan-jobs", json=scan_job_data)
    assert response.status_code == 200
    assert response.json()["status"] == "CREATED"

    # Sanitization Job
    sanitization_job_data = {
        "device_id": dev_uuid,
        "sanitization_job_id": f"TEST-SAN-{uuid.uuid4().hex[:6]}",
        "execution_mode": "logical"
    }
    response = client.post("/api/sanitization-jobs", json=sanitization_job_data)
    assert response.status_code == 200
    assert response.json()["operation_status"] == "AWAITING_CONFIRMATION"

def test_errors_and_edge_cases():
    # Non-existent resource
    fake_uuid = str(uuid.uuid4())
    response = client.get(f"/api/devices/{fake_uuid}")
    assert response.status_code == 404

    # Invalid foreign-key reference (Unprocessable Entity by Pydantic if validation fails, or 422 manual)
    evidence_data = {
        "case_id": fake_uuid, # doesn't exist
        "evidence_type": "logical_file"
    }
    response = client.post("/api/evidence", json=evidence_data)
    assert response.status_code == 422
    assert "does not exist" in response.json()["detail"]

    # Pagination test
    response = client.get("/api/devices?page=1&page_size=1")
    assert response.status_code == 200
    assert len(response.json()) <= 1
