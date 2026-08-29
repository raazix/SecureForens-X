import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import uuid
import os

from app.main import app
from app.database import Base, get_db
from app.models import User, Organization, OrganizationMembership, ForensicCase, Evidence, ScanJob, ArtifactCandidate, RecoveredFile
from app.core.auth import get_password_hash

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_rbac.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module")
def setup_db():
    if os.path.exists("./test_rbac.db"):
        os.remove("./test_rbac.db")
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # Org A
    org_a = Organization(id=str(uuid.uuid4()), name="Org A")
    admin_a = User(id=str(uuid.uuid4()), username="admin_a", password_hash=get_password_hash("pass"), is_active=True)
    inv_a = User(id=str(uuid.uuid4()), username="inv_a", password_hash=get_password_hash("pass"), is_active=True)
    db.add_all([org_a, admin_a, inv_a])
    db.commit()
    
    db.add(OrganizationMembership(organization_id=org_a.id, user_id=admin_a.id, role="ADMIN"))
    db.add(OrganizationMembership(organization_id=org_a.id, user_id=inv_a.id, role="INVESTIGATOR"))
    
    # Org B
    org_b = Organization(id=str(uuid.uuid4()), name="Org B")
    inv_b = User(id=str(uuid.uuid4()), username="inv_b", password_hash=get_password_hash("pass"), is_active=True)
    db.add_all([org_b, inv_b])
    db.commit()
    
    db.add(OrganizationMembership(organization_id=org_b.id, user_id=inv_b.id, role="INVESTIGATOR"))
    
    # Inactive User
    inactive = User(id=str(uuid.uuid4()), username="inactive", password_hash=get_password_hash("pass"), is_active=False)
    db.add(inactive)
    db.commit()
    
    yield db
    db.close()
    engine.dispose()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="module")
def client(setup_db):
    def override_get_db():
        try:
            yield setup_db
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    from app.core.config import settings
    
    orig_auth = settings.AUTH_ENABLED
    settings.AUTH_ENABLED = True
    
    with TestClient(app) as c:
        yield c
        
    settings.AUTH_ENABLED = orig_auth
    app.dependency_overrides.clear()

def get_token(client, username, password="pass"):
    response = client.post("/api/auth/login", data={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]

def test_login_success(client):
    response = client.post("/api/auth/login", data={"username": "inv_a", "password": "pass"})
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_invalid_credentials(client):
    response = client.post("/api/auth/login", data={"username": "inv_a", "password": "wrong"})
    assert response.status_code == 401

def test_inactive_user(client):
    response = client.post("/api/auth/login", data={"username": "inactive", "password": "pass"})
    assert response.status_code == 403

def test_missing_authorization(client):
    response = client.get("/api/cases")
    assert response.status_code == 401

def test_cross_org_case_access(client, setup_db):
    token_a = get_token(client, "inv_a")
    token_b = get_token(client, "inv_b")
    
    headers_a = {"Authorization": f"Bearer {token_a}"}
    res = client.post("/api/cases", json={"case_id": "TEST-CASE-1", "name": "Test Case"}, headers=headers_a)
    assert res.status_code == 200
    case_id = res.json()["id"]
    
    headers_b = {"Authorization": f"Bearer {token_b}"}
    res2 = client.get(f"/api/cases/{case_id}", headers=headers_b)
    assert res2.status_code == 404
    
def test_sensitive_operation_two_person(client, setup_db):
    token_inv = get_token(client, "inv_a")
    token_admin = get_token(client, "admin_a")
    
    headers_inv = {"Authorization": f"Bearer {token_inv}"}
    headers_admin = {"Authorization": f"Bearer {token_admin}"}
    
    res = client.post("/api/sensitive-operations", json={"operation_type": "HARDWARE_SANITIZATION", "resource_id": "DEV-1"}, headers=headers_inv)
    assert res.status_code == 200
    op_id = res.json()["id"]
    
    res_self = client.post(f"/api/sensitive-operations/{op_id}/approve", headers=headers_inv)
    assert res_self.status_code == 403
    
    res_admin = client.post(f"/api/sensitive-operations/{op_id}/approve", headers=headers_admin)
    assert res_admin.status_code == 200
    assert res_admin.json()["new_state"] == "APPROVED"
