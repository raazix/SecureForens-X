from fastapi.testclient import TestClient
from unittest.mock import patch
import uuid
import pytest

from app.main import app
from windows_agent.models import DeviceIdentitySnapshot
from windows_agent.safety_engine import ExecutionMode

client = TestClient(app)

# Helper to create a fake device in the DB and return its UUID
def create_fake_db_device(client, overrides=None):
    dev_id = f"TEST-DEV-{uuid.uuid4().hex[:6]}"
    dev_data = {
        "device_id": dev_id,
        "name": "Test Device",
        "manufacturer": "TestMaker",
        "model": "TestModel",
        "serial_number": "SN-12345",
        "capacity": 1000,
        "bus_type": "USB",
        "physical_disk_identity": "2"
    }
    if overrides:
        dev_data.update(overrides)
    response = client.post("/api/devices", json=dev_data)
    assert response.status_code == 200
    return response.json()["id"]

@patch('app.api.routes.sanitization_jobs.WindowsDeviceInventory')
def test_safe_removable_demo(mock_inventory):
    # Mocking inventory to return a safe removable device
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
    
    dev_uuid = create_fake_db_device(client)
    
    # Create sanitization job (Snapshot A)
    job_data = {
        "device_id": dev_uuid,
        "sanitization_job_id": f"JOB-{uuid.uuid4().hex[:6]}",
        "execution_mode": ExecutionMode.DEMO_MODE
    }
    response = client.post("/api/sanitization-jobs", json=job_data)
    if response.status_code != 200:
        print(response.json())
    assert response.status_code == 200
    assert response.json()["operation_status"] == "AWAITING_CONFIRMATION"

@patch('app.api.routes.sanitization_jobs.WindowsDeviceInventory')
def test_system_disk_blocked(mock_inventory):
    mock_instance = mock_inventory.return_value
    mock_instance.discover_devices.return_value = [{
        "physical_disk_identity": "0",
        "has_system_volume": True,
        "removable": False
    }]
    
    dev_uuid = create_fake_db_device(client, {"physical_disk_identity": "0"})
    
    job_data = {
        "device_id": dev_uuid,
        "sanitization_job_id": f"JOB-{uuid.uuid4().hex[:6]}",
        "execution_mode": ExecutionMode.DEMO_MODE
    }
    response = client.post("/api/sanitization-jobs", json=job_data)
    assert response.status_code == 200
    assert response.json()["operation_status"] == "BLOCKED"

@patch('app.api.routes.sanitization_jobs.WindowsDeviceInventory')
def test_hardware_sanitization_mode_disabled(mock_inventory):
    mock_instance = mock_inventory.return_value
    mock_instance.discover_devices.return_value = [{
        "physical_disk_identity": "2",
        "removable": True
    }]
    
    dev_uuid = create_fake_db_device(client, {"physical_disk_identity": "2"})
    
    job_data = {
        "device_id": dev_uuid,
        "sanitization_job_id": f"JOB-{uuid.uuid4().hex[:6]}",
        "execution_mode": ExecutionMode.HARDWARE_SANITIZATION_MODE
    }
    response = client.post("/api/sanitization-jobs", json=job_data)
    assert response.status_code == 200
    assert response.json()["operation_status"] == "BLOCKED"
    assert "HARDWARE_SANITIZATION_DISABLED" in response.json()["error_reason"]

@patch('app.api.routes.sanitization_jobs.WindowsDeviceInventory')
def test_preflight_identity_mismatch(mock_inventory):
    mock_instance = mock_inventory.return_value
    # Snapshot A returns serial SN-12345
    mock_instance.discover_devices.return_value = [{
        "physical_disk_identity": "2",
        "serial_number": "SN-12345",
        "model": "TestModel",
        "capacity": 1000,
        "bus_type": "USB",
        "removable": True
    }]
    
    dev_uuid = create_fake_db_device(client, {"physical_disk_identity": "2"})
    job_data = {
        "device_id": dev_uuid,
        "sanitization_job_id": f"JOB-{uuid.uuid4().hex[:6]}",
        "execution_mode": ExecutionMode.DEMO_MODE
    }
    response = client.post("/api/sanitization-jobs", json=job_data)
    job_id = response.json()["id"]
    
    # Snapshot B returns DIFFERENT serial
    mock_instance.discover_devices.return_value = [{
        "physical_disk_identity": "2",
        "serial_number": "DIFFERENT-SN",
        "model": "TestModel",
        "capacity": 1000,
        "bus_type": "USB",
        "removable": True
    }]
    
    preflight_response = client.post(f"/api/sanitization-jobs/{job_id}/preflight")
    data = preflight_response.json()
    assert data["allowed"] == False
    assert data["identity_result"] == "MISMATCH"
    assert data["status"] == "IDENTITY_MISMATCH"

@patch('app.api.routes.sanitization_jobs.WindowsDeviceInventory')
def test_preflight_and_demo_execution(mock_inventory):
    mock_instance = mock_inventory.return_value
    dev_metadata = {
        "physical_disk_identity": "2",
        "serial_number": "SN-12345",
        "model": "TestModel",
        "capacity": 1000,
        "bus_type": "USB",
        "removable": True
    }
    mock_instance.discover_devices.return_value = [dev_metadata]
    
    dev_uuid = create_fake_db_device(client, {"physical_disk_identity": "2"})
    job_data = {
        "device_id": dev_uuid,
        "sanitization_job_id": f"JOB-{uuid.uuid4().hex[:6]}",
        "execution_mode": ExecutionMode.DEMO_MODE
    }
    response = client.post("/api/sanitization-jobs", json=job_data)
    job_id = response.json()["id"]
    
    # Preflight
    preflight_response = client.post(f"/api/sanitization-jobs/{job_id}/preflight")
    data = preflight_response.json()
    assert data["allowed"] == True
    assert data["identity_result"] == "STRONG_MATCH"
    
    # Execute
    execute_response = client.post(f"/api/sanitization-jobs/{job_id}/execute")
    assert execute_response.status_code == 200
    assert execute_response.json()["status"] == "COMPLETED"
