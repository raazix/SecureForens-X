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
    
    yield db
    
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

