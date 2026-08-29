import pytest
from app import models
import os
import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base
from app.models import Organization, User, OrganizationMembership
from app.core.auth import get_password_hash

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_review.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module")
def setup_db():
    from app.core.config import settings
    settings.AUTH_ENABLED = True
    try:
        if os.path.exists("./test_review.db"):
            os.remove("./test_review.db")
    except Exception:
        pass
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    org_a = Organization(id=str(uuid.uuid4()), name="org_a")
    admin = User(id=str(uuid.uuid4()), username="admin", password_hash=get_password_hash("pass"), is_active=True)
    inv_a = User(id=str(uuid.uuid4()), username="inv_a", password_hash=get_password_hash("pass"), is_active=True)
    db.add_all([org_a, admin, inv_a])
    db.commit()
    
    db.add(OrganizationMembership(user_id=admin.id, organization_id=org_a.id, role="ADMIN"))
    db.add(OrganizationMembership(user_id=inv_a.id, organization_id=org_a.id, role="INVESTIGATOR"))
    
    org_b = Organization(id=str(uuid.uuid4()), name="org_b")
    inv_b = User(id=str(uuid.uuid4()), username="inv_b", password_hash=get_password_hash("pass"), is_active=True)
    db.add_all([org_b, inv_b])
    db.commit()
    db.add(OrganizationMembership(user_id=inv_b.id, organization_id=org_b.id, role="INVESTIGATOR"))
    db.commit()
    
    yield
    settings.AUTH_ENABLED = False
    db.close()
    engine.dispose()
    try:
        if os.path.exists("./test_review.db"):
            os.remove("./test_review.db")
    except Exception:
        pass

@pytest.fixture(scope="module")
def client(setup_db):
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    from app.database import get_db
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def get_token(client, username):
    res = client.post("/api/auth/login", data={"username": username, "password": "pass"})
    return res.json()["access_token"]

def test_artifact_review_creation(client, setup_db):
    
    # Needs a case, evidence, scan job, candidate
    token_inv = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token_inv}"}
    
    # Create Case
    res = client.post("/api/cases", json={"case_id": "CASE-REV1", "name": "Review Test"}, headers=headers)
    assert res.status_code == 200
    case_id = res.json()["id"]
    
    # Create Evidence directly in DB for speed
    db = TestingSessionLocal()
    ev = models.Evidence(case_id=case_id, evidence_type="FILE", size=100, sha256="abc")
    db.add(ev)
    db.commit()
    
    scan = models.ScanJob(evidence_id=ev.id, status="COMPLETED")
    db.add(scan)
    db.commit()
    
    cand = models.ArtifactCandidate(scan_job_id=scan.id, evidence_id=ev.id, file_type="TXT", deduplication_key="k1")
    db.add(cand)
    db.commit()
    
    # Review
    res = client.post(f"/api/artifacts/{cand.id}/review", json={"decision": "RELEVANT", "reason": "Looks good"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["version"] == 1
    
    # Review again to test version bump
    res = client.post(f"/api/artifacts/{cand.id}/review", json={"decision": "NOT_RELEVANT"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["version"] == 2
    
    # Cross org test
    token_inv_b = get_token(client, "inv_b")
    res_cross = client.post(f"/api/artifacts/{cand.id}/review", json={"decision": "RELEVANT"}, headers={"Authorization": f"Bearer {token_inv_b}"})
    assert res_cross.status_code == 404
