import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import uuid
import os

from app.main import app
from app.database import Base, get_db
from app.models import User, Organization, OrganizationMembership, ForensicCase, Evidence, AcquisitionJob, ScanJob, Agent, SensitiveOperationRequest
from app.core.auth import get_password_hash

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_intelligence.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module")
def setup_db():
    from app.core.config import settings
    settings.AUTH_ENABLED = True
    try:
        if os.path.exists("./test_intelligence.db"):
            os.remove("./test_intelligence.db")
    except Exception:
        pass
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # Org A
    org_a = Organization(id=str(uuid.uuid4()), name="org_a")
    admin = User(id=str(uuid.uuid4()), username="admin", password_hash=get_password_hash("pass"), is_active=True)
    inv_a = User(id=str(uuid.uuid4()), username="inv_a", password_hash=get_password_hash("pass"), is_active=True)
    db.add_all([org_a, admin, inv_a])
    db.commit()
    
    db.add(OrganizationMembership(user_id=admin.id, organization_id=org_a.id, role="ADMIN"))
    db.add(OrganizationMembership(user_id=inv_a.id, organization_id=org_a.id, role="INVESTIGATOR"))
    
    # Org B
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
        if os.path.exists("./test_intelligence.db"):
            os.remove("./test_intelligence.db")
    except Exception:
        pass

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

@pytest.fixture(scope="module", autouse=True)
def override_db_dependency():
    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.pop(get_db, None)

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def get_token(client, username):
    response = client.post("/api/auth/login", data={"username": username, "password": "pass"})
    if response.status_code != 200:
        raise Exception(f"Auth failed: {response.text}")
    return response.json()["access_token"]

def test_intelligence_overview_auth_enabled(client, setup_db):
    token = get_token(client, "admin")
    headers = {"Authorization": f"Bearer {token}"}
    
    res = client.get("/api/intelligence/overview", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert "active_cases" in data
    assert "evidence_governance" in data
    assert "pipeline_health" in data
    assert "artifact_review" in data
    
def test_intelligence_overview_cross_org(client, setup_db):
    # org_a case exists, try to list cases with org_b user
    token = get_token(client, "inv_b")
    headers = {"Authorization": f"Bearer {token}"}
    
    res = client.get("/api/intelligence/cases", headers=headers)
    assert res.status_code == 200
    data = res.json()
    # Shouldn't see org_a's cases
    assert len(data) == 0

def test_pending_actions_generation(client, setup_db):
    token = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token}"}
    
    db = TestingSessionLocal()
    org_a = db.execute(text("SELECT id FROM organizations WHERE name='org_a'")).fetchone()[0]
    
    # Create case and unverified evidence
    c = ForensicCase(case_id=f"CASE-{uuid.uuid4().hex[:6]}", name="Test Case", organization_id=org_a, status="OPEN")
    db.add(c)
    db.commit()
    db.refresh(c)
    
    e = Evidence(case_id=c.id, status="REGISTERED", size=1024, sha256="test")
    db.add(e)
    db.commit()
    db.refresh(e)
    
    res = client.get("/api/intelligence/pending-actions", headers=headers)
    assert res.status_code == 200
    actions = res.json()
    assert len(actions) > 0
    assert any(a["action_type"] == "VERIFY_EVIDENCE" and a["resource_id"] == e.id for a in actions)

def test_case_intelligence_risk_scoring(client, setup_db):
    token = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token}"}
    
    db = TestingSessionLocal()
    org_a = db.execute(text("SELECT id FROM organizations WHERE name='org_a'")).fetchone()[0]
    
    c = ForensicCase(case_id=f"CASE-{uuid.uuid4().hex[:6]}", name="Risk Case", organization_id=org_a, status="OPEN")
    db.add(c)
    db.commit()
    db.refresh(c)
    
    e = Evidence(case_id=c.id, status="REGISTERED", acquisition_status="INTEGRITY_FAILED", size=1024)
    db.add(e)
    db.commit()
    
    res = client.get(f"/api/intelligence/cases/{c.case_id}", headers=headers)
    assert res.status_code == 200
    data = res.json()
    
    assert data["risk_level"] == "CRITICAL"
    assert data["risk_score"] == 100
    assert len(data["risk_reasons"]) > 0

def test_case_intelligence_cross_org_404(client, setup_db):
    db = TestingSessionLocal()
    org_a = db.execute(text("SELECT id FROM organizations WHERE name='org_a'")).fetchone()[0]
    c = ForensicCase(case_id=f"CASE-{uuid.uuid4().hex[:6]}", name="Risk Case", organization_id=org_a, status="OPEN")
    db.add(c)
    db.commit()
    db.refresh(c)
    
    token = get_token(client, "inv_b")
    headers = {"Authorization": f"Bearer {token}"}
    
    res = client.get(f"/api/intelligence/cases/{c.case_id}", headers=headers)
    assert res.status_code == 404

def test_audit_pagination_determinism(client, setup_db):
    token = get_token(client, "admin")
    headers = {"Authorization": f"Bearer {token}"}
    
    res1 = client.get("/api/intelligence/audit?limit=5", headers=headers)
    res2 = client.get("/api/intelligence/audit?limit=5", headers=headers)
    
    assert res1.status_code == 200
    assert res2.status_code == 200
    assert res1.json()["events"] == res2.json()["events"]
