import pytest
from app import models
from app.core.case_export import CaseExportService
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import uuid
import os

from app.main import app
from app.database import Base, get_db
from app.models import User, Organization, OrganizationMembership, ForensicCase
from app.core.auth import get_password_hash

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_exports.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module")
def setup_db():
    from app.core.config import settings
    settings.AUTH_ENABLED = True
    try:
        if os.path.exists("./test_exports.db"):
            os.remove("./test_exports.db")
    except Exception:
        pass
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
        if os.path.exists("./test_exports.db"):
            os.remove("./test_exports.db")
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


def test_export_metadata_only(client, setup_db):
    token_inv = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token_inv}"}

    # Create Case
    res = client.post("/api/cases", json={"case_id": "CASE-EXP1", "name": "Export Test"}, headers=headers)
    assert res.status_code == 200
    case_id = res.json()["id"]

    # Generate Export
    res = client.post(f"/api/cases/{case_id}/exports", json={"include_evidence_content": False}, headers=headers)
    assert res.status_code == 202
    export_id = res.json()["id"]
    
    # Check List
    res = client.get(f"/api/cases/{case_id}/exports", headers=headers)
    assert res.status_code == 200
    assert len(res.json()) > 0
    assert res.json()[0]["id"] == export_id

def test_cross_org_export(client, setup_db):
    token_inv_a = get_token(client, "inv_a")
    token_inv_b = get_token(client, "inv_b")
    
    res = client.post("/api/cases", json={"case_id": "CASE-EXP2", "name": "Org A Test"}, headers={"Authorization": f"Bearer {token_inv_a}"})
    case_id = res.json()["id"]

    # Try to export from Org B
    res = client.post(f"/api/cases/{case_id}/exports", json={"include_evidence_content": False}, headers={"Authorization": f"Bearer {token_inv_b}"})
    assert res.status_code == 404

def test_download_permissions(client, setup_db):
    token_inv = get_token(client, "inv_a")
    headers = {"Authorization": f"Bearer {token_inv}"}

    # Create Case
    res = client.post("/api/cases", json={"case_id": "CASE-EXP3", "name": "Export DL Test"}, headers=headers)
    case_id = res.json()["id"]

    # Generate Export
    res = client.post(f"/api/cases/{case_id}/exports", json={"include_evidence_content": False}, headers=headers)
    assert res.status_code == 202
    export_id = res.json()["id"]

    # Try unauthenticated download
    res = client.get(f"/api/exports/{export_id}/download")
    assert res.status_code == 401

    # Try cross org download
    token_inv_b = get_token(client, "inv_b")
    res = client.get(f"/api/exports/{export_id}/download", headers={"Authorization": f"Bearer {token_inv_b}"})
    assert res.status_code == 404
