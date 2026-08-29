import pytest
from sqlalchemy.orm import Session
from app.models import ForensicCase, Evidence, Certificate, ArtifactCandidate, ArtifactReview
from app.core.case_governance import evaluate_case_governance
from app.models import User, Organization

import uuid
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_gov.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function")
def setup_db():
    try:
        if os.path.exists("./test_gov.db"):
            os.remove("./test_gov.db")
    except Exception:
        pass
        
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    org = Organization(id=str(uuid.uuid4()), name="org_gov")
    user = User(id=str(uuid.uuid4()), username="gov_user", is_active=True)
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
        if os.path.exists("./test_gov.db"):
            os.remove("./test_gov.db")
    except Exception:
        pass

def test_governance_no_evidence(setup_db):
    db: Session = setup_db["db"]
    case = setup_db["case"]
    
    # Evaluate directly
    gov = evaluate_case_governance(db, case.id)
    
    assert gov["evidence_sealed"] is False
    assert gov["ready_for_archive"] is False

def test_governance_unsealed_evidence(setup_db):
    db: Session = setup_db["db"]
    case = setup_db["case"]
    
    ev = Evidence(
        case_id=case.id,
        evidence_type="DISK",
        status="REGISTERED"
    )
    db.add(ev)
    db.commit()
    
    gov = evaluate_case_governance(db, case.id)
    assert gov["evidence_sealed"] is False
    assert gov["ready_for_archive"] is False

def test_governance_missing_certificate(setup_db):
    db: Session = setup_db["db"]
    case = setup_db["case"]
    
    ev = Evidence(
        case_id=case.id,
        evidence_type="DISK",
        status="SEALED"
    )
    db.add(ev)
    db.commit()
    
    gov = evaluate_case_governance(db, case.id)
    assert gov["certificates_verified"] is False
    assert gov["ready_for_archive"] is False

def test_governance_unreviewed_artifact(setup_db):
    db: Session = setup_db["db"]
    case = setup_db["case"]
    
    ev = Evidence(
        case_id=case.id,
        evidence_type="DISK",
        status="SEALED"
    )
    db.add(ev)
    
    cert = Certificate(
        case_id=case.id,
        certificate_type="CASE",
        verification_status="VERIFIED"
    )
    db.add(cert)
    
    db.commit()
    
    cand = ArtifactCandidate(
        evidence_id=ev.id,
        file_type="jpeg"
    )
    db.add(cand)
    db.commit()
    
    gov = evaluate_case_governance(db, case.id)
    assert gov["reviews_complete"] is False
    assert gov["blocking_reviews"] is True
    assert gov["ready_for_archive"] is False

def test_governance_pass_archive(setup_db):
    db: Session = setup_db["db"]
    case = setup_db["case"]
    
    ev = Evidence(
        case_id=case.id,
        evidence_type="DISK",
        status="SEALED"
    )
    db.add(ev)
    
    cert = Certificate(
        case_id=case.id,
        certificate_type="CASE",
        verification_status="VERIFIED"
    )
    db.add(cert)
    db.commit()
    
    cand = ArtifactCandidate(
        evidence_id=ev.id,
        file_type="jpeg"
    )
    db.add(cand)
    db.commit()
    
    rev = ArtifactReview(
        artifact_candidate_id=cand.id,
        decision="APPROVED"
    )
    db.add(rev)
    db.commit()
    
    gov = evaluate_case_governance(db, case.id)
    assert gov["evidence_sealed"] is True
    assert gov["certificates_verified"] is True
    assert gov["reviews_complete"] is True
    assert gov["blocking_reviews"] is False
    assert gov["custody_chain_valid"] is True # Empty chain is valid
    assert gov["ready_for_archive"] is True
