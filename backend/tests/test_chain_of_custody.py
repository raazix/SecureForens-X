import pytest
from sqlalchemy.orm import Session
from app.models import ForensicCase, Organization, User, AuditLog, ChainOfCustodyEvent
from app.core.chain_of_custody import (
    append_custody_event, verify_custody_chain, get_genesis_custody_hash
)

import uuid
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_custody.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function")
def setup_db():
    try:
        if os.path.exists("./test_custody.db"):
            os.remove("./test_custody.db")
    except Exception:
        pass
        
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    org = Organization(id=str(uuid.uuid4()), name="org_custody")
    user = User(id=str(uuid.uuid4()), username="custody_user", is_active=True)
    db.add_all([org, user])
    db.commit()
    
    case = ForensicCase(case_id=f"CASE-{uuid.uuid4().hex[:6]}", name="Test Case", organization_id=org.id)
    db.add(case)
    db.commit()
    db.refresh(case)
    db.refresh(org)
    db.refresh(user)
    
    yield {"db": db, "org": org, "case": case, "user": user}
    
    db.close()
    engine.dispose()
    try:
        if os.path.exists("./test_custody.db"):
            os.remove("./test_custody.db")
    except Exception:
        pass

def test_custody_chain_creation_and_verify(setup_db):
    db: Session = setup_db["db"]
    org_id = setup_db["org"].id
    case = setup_db["case"]
    
    # Create mock AuditLog
    audit = AuditLog(
        sequence_number=1001,
        audit_id="AUDIT-1001",
        operation_type="TEST",
        event_type="TEST_EVENT",
        event_data={},
        operator="SYSTEM",
        previous_hash="000",
        current_hash="111"
    )
    db.add(audit)
    db.commit()
    
    # Append custody event
    ev1 = append_custody_event(
        db=db,
        organization_id=org_id,
        case_id=case.id,
        event_type="CASE_CREATED",
        actor_type="USER",
        actor_id=setup_db["user"].id,
        sequence_number=1001,
        metadata_json={"test": "data"}
    )
    
    # Verify
    result = verify_custody_chain(db, case.id)
    assert result["status"] == "VALID"
    assert result["events_checked"] == 1
    
    # Tamper with previous_hash
    ev1.previous_event_hash = "badhash"
    db.commit()
    
    result2 = verify_custody_chain(db, case.id)
    assert result2["status"] == "BROKEN_PREVIOUS_HASH"
    
    # Revert
    ev1.previous_event_hash = get_genesis_custody_hash(case.id)
    db.commit()
    
    # Tamper with metadata
    ev1.metadata_json = {"tampered": True}
    db.commit()
    
    result3 = verify_custody_chain(db, case.id)
    assert result3["status"] == "HASH_MISMATCH"

def test_missing_audit_sequence(setup_db):
    db: Session = setup_db["db"]
    org_id = setup_db["org"].id
    case = setup_db["case"]
    
    # Append custody event without a real AuditLog
    ev1 = append_custody_event(
        db=db,
        organization_id=org_id,
        case_id=case.id,
        event_type="TEST_NO_AUDIT",
        actor_type="USER",
        actor_id=setup_db["user"].id,
        sequence_number=99999, # Doesn't exist
        metadata_json={}
    )
    
    result = verify_custody_chain(db, case.id)
    assert result["status"] == "AUDIT_REFERENCE_MISMATCH"

def test_duplicate_sequence(setup_db):
    db: Session = setup_db["db"]
    org_id = setup_db["org"].id
    case = setup_db["case"]
    
    audit = AuditLog(
        sequence_number=2001,
        audit_id="AUDIT-2001",
        operation_type="TEST",
        event_type="TEST_EVENT",
        event_data={},
        operator="SYSTEM",
        previous_hash="000",
        current_hash="111"
    )
    db.add(audit)
    db.commit()
    
    append_custody_event(db, org_id, case.id, "TEST1", "USER", 2001, setup_db["user"].id)
    
    # Second event with same sequence but valid audit
    append_custody_event(db, org_id, case.id, "TEST2", "USER", 2001, setup_db["user"].id)
    
    result = verify_custody_chain(db, case.id)
    assert result["status"] == "DUPLICATE_SEQUENCE"

def test_cross_org_isolation(setup_db):
    db: Session = setup_db["db"]
    
    # Ask verify_custody_chain with a different org ID
    result = verify_custody_chain(db, setup_db["case"].id, organization_id="fake-org-id")
    # Actually empty chain will return VALID with 0 events
    # We need to add an event first
    
    audit = AuditLog(
        sequence_number=3001,
        audit_id="AUDIT-3001",
        operation_type="TEST",
        event_type="TEST_EVENT",
        event_data={},
        operator="SYSTEM",
        previous_hash="000",
        current_hash="111"
    )
    db.add(audit)
    db.commit()
    
    append_custody_event(db, setup_db["org"].id, setup_db["case"].id, "TEST1", "USER", 3001, setup_db["user"].id)
    
    result2 = verify_custody_chain(db, setup_db["case"].id, organization_id="fake-org-id")
    assert result2["status"] == "ORGANIZATION_MISMATCH"
