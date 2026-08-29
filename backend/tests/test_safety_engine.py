from windows_agent.safety_engine import SafetyEngine
from windows_agent.models import DeviceIdentitySnapshot, compare_device_identity

def test_system_disk_detection():
    engine = SafetyEngine()
    device_data = {
        "drive_letters": ["C:"],
        "has_system_volume": True,
        "has_efi_partition": True,
        "removable": False
    }
    result = engine.evaluate_device_risk(device_data)
    assert result["risk_level"] == "CRITICAL"
    assert result["safety_flags"]["is_system_disk"] == True
    assert result["safety_flags"]["is_boot_disk"] == True

def test_removable_device_detection():
    engine = SafetyEngine()
    device_data = {
        "drive_letters": ["D:"],
        "has_system_volume": False,
        "has_efi_partition": False,
        "removable": True,
        "serial_number": "123456",
        "model": "Test USB"
    }
    result = engine.evaluate_device_risk(device_data)
    assert result["risk_level"] == "LOW"
    assert result["safety_flags"]["is_safe_for_demo"] == True

def test_unknown_device():
    engine = SafetyEngine()
    device_data = {
        "drive_letters": [],
        "has_system_volume": False,
        "has_efi_partition": False,
        "removable": False,
        "serial_number": None,
        "model": None
    }
    result = engine.evaluate_device_risk(device_data)
    assert result["risk_level"] == "UNKNOWN"

def test_snapshot_matching():
    snapshot_a = DeviceIdentitySnapshot(
        serial_number="ABC123",
        model="Test USB",
        capacity=64000000000,
        bus_type="USB"
    )
    snapshot_b = DeviceIdentitySnapshot(
        serial_number="ABC123",
        model="Test USB",
        capacity=64000000000,
        bus_type="USB"
    )
    assert compare_device_identity(snapshot_a, snapshot_b) == "STRONG_MATCH"

def test_snapshot_mismatching_serial():
    snapshot_a = DeviceIdentitySnapshot(
        serial_number="ABC123"
    )
    snapshot_b = DeviceIdentitySnapshot(
        serial_number="XYZ999"
    )
    assert compare_device_identity(snapshot_a, snapshot_b) == "MISMATCH"

def test_snapshot_insufficient_data():
    snapshot_a = DeviceIdentitySnapshot(
        serial_number=None,
        model="Unknown"
    )
    snapshot_b = DeviceIdentitySnapshot(
        serial_number=None,
        model="Unknown"
    )
    assert compare_device_identity(snapshot_a, snapshot_b) == "INSUFFICIENT_DATA"

def test_snapshot_fallback_match():
    # If no serial, but model, capacity, and bus match perfectly
    snapshot_a = DeviceIdentitySnapshot(
        serial_number=None,
        model="Generic Flash Disk",
        capacity=32000000000,
        bus_type="USB"
    )
    snapshot_b = DeviceIdentitySnapshot(
        serial_number=None,
        model="Generic Flash Disk",
        capacity=32000000000,
        bus_type="USB"
    )
    assert compare_device_identity(snapshot_a, snapshot_b) == "COMPOSITE_MATCH"

def test_snapshot_fallback_mismatch():
    snapshot_a = DeviceIdentitySnapshot(
        serial_number=None,
        model="Generic Flash Disk",
        capacity=32000000000,
        bus_type="USB"
    )
    snapshot_b = DeviceIdentitySnapshot(
        serial_number=None,
        model="Generic Flash Disk",
        capacity=64000000000,
        bus_type="USB"
    )
    assert compare_device_identity(snapshot_a, snapshot_b) == "MISMATCH"
