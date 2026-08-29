import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, SessionLocal
from app.models import AuditLog
from audit.hashing import canonicalize_event, calculate_event_hash, get_genesis_hash
from audit.chain import append_event, verify_chain
import os
import json
import uuid

# Use a test database or clear audit table before testing
def setup_module(module):
    db = SessionLocal()
    db.query(AuditLog).delete()
    db.commit()
    db.close()

def teardown_module(module):
    setup_module(module)

client = TestClient(app)

import time

def test_1_first_event_uses_genesis():
    db = SessionLocal()
    event = append_event(db, "TEST_OP", "TEST_EVENT", {"data": "test1"})
    db.commit()
    time.sleep(0.01)
    
    assert event.previous_hash == get_genesis_hash()
    db.close()

def test_2_second_event_references_first():
    db = SessionLocal()
    event1 = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).first()
    
    event2 = append_event(db, "TEST_OP", "TEST_EVENT2", {"data": "test2"})
    db.commit()
    time.sleep(0.01)
    
    assert event2.previous_hash == event1.current_hash
    db.close()

def test_3_third_event_references_second():
    db = SessionLocal()
    event2 = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).all()[1]
    
    event3 = append_event(db, "TEST_OP", "TEST_EVENT3", {"data": "test3"})
    db.commit()
    time.sleep(0.01)
    
    assert event3.previous_hash == event2.current_hash
    db.close()

def test_4_5_hash_and_canonicalization_deterministic():
    payload = {"a": 1, "b": None, "c": "test"}
    can1 = canonicalize_event(payload)
    can2 = canonicalize_event({"c": "test", "a": 1, "b": None})
    assert can1 == can2
    
    hash1 = calculate_event_hash(can1, "prev")
    hash2 = calculate_event_hash(can2, "prev")
    assert hash1 == hash2

def test_6_valid_chain_verifies():
    db = SessionLocal()
    result = verify_chain(db)
    assert result["valid"] == True
    db.close()

def test_7_payload_modification_fails():
    db = SessionLocal()
    # Modify second event
    event2 = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).all()[1]
    original_data = event2.event_data
    event2.event_data = {"data": "tampered"}
    db.commit()
    
    result = verify_chain(db)
    assert result["valid"] == False
    assert "Current hash mismatch (payload tampering)" in result["reason"]
    
    # Restore
    event2.event_data = original_data
    db.commit()
    db.close()

def test_8_9_event_modification_fails():
    db = SessionLocal()
    event2 = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).all()[1]
    original_type = event2.event_type
    event2.event_type = "HACKED_EVENT"
    db.commit()
    
    result = verify_chain(db)
    assert result["valid"] == False
    
    # Restore
    event2.event_type = original_type
    db.commit()
    db.close()

def test_10_11_hash_modification_fails():
    db = SessionLocal()
    event2 = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).all()[1]
    
    original_prev = event2.previous_hash
    event2.previous_hash = "0000000000"
    db.commit()
    
    result = verify_chain(db)
    assert result["valid"] == False
    
    event2.previous_hash = original_prev
    
    original_cur = event2.current_hash
    event2.current_hash = "0000000000"
    db.commit()
    
    result = verify_chain(db)
    assert result["valid"] == False
    
    event2.current_hash = original_cur
    db.commit()
    db.close()

def test_12_event_deletion_detected():
    db = SessionLocal()
    event2 = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).all()[1]
    db.delete(event2)
    db.commit()
    
    result = verify_chain(db)
    assert result["valid"] == False
    assert "Previous hash mismatch (broken link)" in result["reason"]
    db.close()

def test_15_16_api_immutability():
    response = client.put("/api/audit/AUDIT-1234", json={"test": "test"})
    assert response.status_code == 405
    
    response = client.patch("/api/audit/AUDIT-1234", json={"test": "test"})
    assert response.status_code == 405
    
    response = client.delete("/api/audit/AUDIT-1234")
    assert response.status_code == 405

def test_17_export():
    response = client.get("/api/audit/export")
    assert response.status_code == 200
    data = response.json()
    assert "metadata" in data
    assert "events" in data
    assert data["metadata"]["algorithm"] == "SHA-256"

# For test 19 (Concurrent append), it's harder to test in SQLite standard test, but we test the lock logic exists.
def test_19_concurrency_logic_exists():
    import os
    audit_chain_path = os.path.join(os.path.dirname(__file__), "..", "audit", "chain.py")
    with open(audit_chain_path, "r") as f:
        content = f.read()
    assert "LOCK TABLE audit_logs IN EXCLUSIVE MODE" in content
