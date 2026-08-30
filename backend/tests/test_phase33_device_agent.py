import pytest
from agents.synthetic import SyntheticAgent
from agents.acquisition_safety_gate import check_acquisition_safety, AcquisitionSafetyViolation


def test_synthetic_catalog_has_all_device_types():
    agent = SyntheticAgent(agent_id="TEST-SYNTH")
    devices = agent.list_devices()
    ids = {d.get("device_id") for d in devices}

    assert "SYNTH-DEV-01" in ids
    assert "SYNTH-USB-01" in ids
    assert "SYNTH-HDD-01" in ids
    assert "SYNTH-SSD-01" in ids
    assert "SYNTH-SD-01" in ids

    # Check declared device types
    types = {d.get("device_id"): d.get("device_type") for d in devices}
    assert types.get("SYNTH-USB-01") == "USB"
    assert types.get("SYNTH-HDD-01") == "HDD"
    assert types.get("SYNTH-SSD-01") == "SSD"
    assert types.get("SYNTH-SD-01") == "SD_CARD"


def test_synthetic_open_all_devices_and_streams():
    agent = SyntheticAgent(agent_id="TEST-SYNTH")
    devices = agent.list_devices()
    for d in devices:
        dev_id = d.get("device_id")
        fd = agent.open_read_only(dev_id)
        # Read start of stream and ensure non-empty
        start = fd.read(16)
        assert isinstance(start, (bytes, bytearray))
        assert len(start) > 0
    agent.close()


def test_acquisition_safety_gate_blocks_unsafe_devices():
    # System disk
    with pytest.raises(AcquisitionSafetyViolation):
        check_acquisition_safety({"is_system_disk": True, "capacity_bytes": 1000})

    # Boot disk
    with pytest.raises(AcquisitionSafetyViolation):
        check_acquisition_safety({"is_boot_disk": True, "capacity_bytes": 1000})

    # Offline
    with pytest.raises(AcquisitionSafetyViolation):
        check_acquisition_safety({"status": "OFFLINE", "capacity_bytes": 1000})

    # Critical risk
    with pytest.raises(AcquisitionSafetyViolation):
        check_acquisition_safety({"safety_risk": "CRITICAL", "capacity_bytes": 1000})

    # Zero capacity
    with pytest.raises(AcquisitionSafetyViolation):
        check_acquisition_safety({"capacity_bytes": 0})

    # Drive letter C:
    with pytest.raises(AcquisitionSafetyViolation):
        check_acquisition_safety({"drive_letters": ["C:"] , "capacity_bytes": 1000})


def test_acquisition_safety_gate_allows_safe_device():
    # A benign device should not raise
    check_acquisition_safety({
        "is_system_disk": False,
        "is_boot_disk": False,
        "status": "ONLINE",
        "safety_risk": "LOW",
        "capacity_bytes": 1024 * 1024,
        "drive_letters": ["E:"]
    })
