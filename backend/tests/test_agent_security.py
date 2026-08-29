import pytest
import time
import base64
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine
from app.models import Agent, User, Organization, ForensicCase, Evidence, AcquisitionJob
from app.core.config import settings
from agents.synthetic import SyntheticAgent
from agents.security import generate_nonce, verify_challenge
from app.main import app
from app.database import Base, get_db

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_agent.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module")
def db_session():
    import os
    if os.path.exists("./test_agent.db"):
        os.remove("./test_agent.db")
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    org_a = Organization(id="org-1", name="Org A")
    admin_a = User(id="user-1", username="admin_a", password_hash="hash", is_active=True)
    db.add_all([org_a, admin_a])
    db.commit()
    
    from app.models import OrganizationMembership
    db.add(OrganizationMembership(organization_id=org_a.id, user_id=admin_a.id, role="ADMIN"))
    db.commit()
    
    yield db
    db.close()
    engine.dispose()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="module")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    
    orig_auth = settings.AUTH_ENABLED
    settings.AUTH_ENABLED = False  # To easily get token or we can leave it false for first parts
    
    with TestClient(app) as c:
        yield c
        
    settings.AUTH_ENABLED = orig_auth
    app.dependency_overrides.clear()

@pytest.fixture(scope="module")
def admin_token_headers(client, db_session):
    # If auth is disabled, user routes might bypass or we mock it. 
    # But get_current_user in auth.py checks token.
    orig_auth = settings.AUTH_ENABLED
    settings.AUTH_ENABLED = True
    
    # Actually wait, login requires a real password hash. Let's fix the user password.
    from app.core.auth import get_password_hash
    admin = db_session.query(User).filter(User.username == "admin_a").first()
    admin.password_hash = get_password_hash("pass")
    db_session.commit()
    
    response = client.post("/api/auth/login", data={"username": "admin_a", "password": "pass"})
    token = response.json()["access_token"]
    
    yield {"Authorization": f"Bearer {token}"}
    
    settings.AUTH_ENABLED = orig_auth

def test_agent_crypto_challenge_response(db_session: Session):
    # 1. Setup Agent
    agent = Agent(
        agent_name="Crypto Test Agent",
        platform="synthetic",
        status="OFFLINE",
        credential_status="ACTIVE",
        organization_id="org-1"
    )
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)
    
    synthetic = SyntheticAgent(agent_id=agent.id)
    priv, pub_pem = synthetic.get_keypair()
    
    agent.public_key_fingerprint = "SHA256:" + "dummy" # We will update properly or just rely on challenge flow
    
    # 2. Generate Nonce
    nonce = generate_nonce(agent.id)
    assert nonce is not None
    
    # 3. Sign Nonce
    signature = synthetic.sign_nonce(nonce)
    
    # 4. Verify Challenge (Success)
    # We clear the fingerprint requirement for the test or set it properly
    agent.public_key_fingerprint = None
    db_session.commit()
    
    is_valid = verify_challenge(agent, nonce, signature, pub_pem)
    assert is_valid is True
    
    # 5. Verify replay attack (Failure)
    is_valid_again = verify_challenge(agent, nonce, signature, pub_pem)
    assert is_valid_again is False

def test_agent_challenge_expiration(db_session: Session):
    agent = Agent(agent_name="Expiring Agent", platform="synthetic", credential_status="ACTIVE", organization_id="org-1")
    db_session.add(agent)
    db_session.commit()
    
    import agents.security as sec
    # Temporarily shorten TTL
    original_ttl = sec.NONCE_TTL
    sec.NONCE_TTL = -1
    
    nonce = sec.generate_nonce(agent.id)
    
    synthetic = SyntheticAgent(agent_id=agent.id)
    priv, pub_pem = synthetic.get_keypair()
    signature = synthetic.sign_nonce(nonce)
    
    is_valid = sec.verify_challenge(agent, nonce, signature, pub_pem)
    assert is_valid is False
    
    sec.NONCE_TTL = original_ttl

def test_agent_api_endpoints(client: TestClient, db_session: Session, admin_token_headers):
    # Register agent
    resp = client.post(
        "/api/agents/register",
        headers=admin_token_headers,
        json={
            "agent_name": "API Test Agent",
            "agent_version": "2.0",
            "platform": "synthetic",
            "capabilities": {"RAW_IMAGE_ACCESS": True}
        }
    )
    assert resp.status_code == 200
    agent_id = resp.json()["id"]
    
    agent = db_session.query(Agent).filter(Agent.id == agent_id).first()
    agent.credential_status = "ACTIVE"
    db_session.commit()
    
    synthetic = SyntheticAgent(agent_id=agent_id)
    priv, pub_pem = synthetic.get_keypair()
    
    # Challenge
    resp = client.post(f"/api/agents/{agent_id}/challenge")
    assert resp.status_code == 200
    nonce = resp.json()["nonce"]
    
    signature = synthetic.sign_nonce(nonce)
    
    # Authenticate
    resp = client.post(
        f"/api/agents/{agent_id}/authenticate",
        json={
            "nonce": nonce,
            "signature": signature,
            "public_key_pem": pub_pem
        }
    )
    assert resp.status_code == 200
    agent_token = resp.json()["agent_token"]
    
    # Heartbeat
    resp = client.post(
        f"/api/agents/{agent_id}/heartbeat",
        headers={"Authorization": f"Bearer {agent_token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "ALIVE"
    
    # Capabilities
    resp = client.get(
        f"/api/agents/{agent_id}/capabilities",
        headers={"Authorization": f"Bearer {agent_token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["capabilities"]["RAW_IMAGE_ACCESS"] is True

def test_agent_token_boundary(client: TestClient, db_session: Session, admin_token_headers):
    # Test that an agent token cannot access user routes like /api/cases
    agent = Agent(agent_name="Boundary Agent", platform="synthetic", credential_status="ACTIVE", organization_id="org-1")
    db_session.add(agent)
    db_session.commit()
    
    from app.core.auth import create_agent_token
    agent_token = create_agent_token(agent.id, agent.organization_id)
    
    resp = client.get("/api/cases", headers={"Authorization": f"Bearer {agent_token}"})
    # The user routes expect 'sub' to be a user UUID or 'role' claim. An agent token should fail.
    assert resp.status_code in [401, 403, 404] # Either unauth or not found (since no user)
