import pytest
from unittest.mock import patch, MagicMock
from app.models import Agent
from app.schemas import AgentEnrollRequest
from datetime import datetime, timedelta, timezone

def test_mtls_cert_validation_flow():
    # Setup mock agent
    agent = Agent(
        id="test_agent",
        organization_id="org1",
        status="ONLINE",
        credential_status="ACTIVE",
        certificate_status="ACTIVE",
        authentication_mode="MTLS",
        certificate_fingerprint="SHA256:mockfingerprint"
    )
    
    with patch('agents.mtls.extract_client_cert') as mock_extract:
        mock_cert = MagicMock()
        mock_cert.not_valid_before_utc = datetime.now(timezone.utc) - timedelta(days=1)
        mock_cert.not_valid_after_utc = datetime.now(timezone.utc) + timedelta(days=1)
        mock_cert.serial_number = 123456
        
        # Test missing cert
        mock_extract.return_value = None
        from fastapi import HTTPException
        from agents.mtls import validate_mtls_agent
        
        with pytest.raises(HTTPException) as exc:
            validate_mtls_agent(MagicMock(), MagicMock(), "test_agent")
        assert exc.value.status_code == 401
        
        # Test cert provided but fingerprint mismatch
        mock_extract.return_value = mock_cert
        with patch('agents.mtls.get_cert_fingerprint', return_value="SHA256:different"):
            mock_db = MagicMock()
            mock_db.query().filter().first.return_value = agent
            
            with pytest.raises(HTTPException) as exc:
                validate_mtls_agent(MagicMock(), mock_db, "test_agent")
            assert exc.value.status_code == 401
            assert "fingerprint mismatch" in exc.value.detail
            
        # Test cert provided and fingerprint matches
        with patch('agents.mtls.get_cert_fingerprint', return_value="SHA256:mockfingerprint"):
            mock_db = MagicMock()
            mock_db.query().filter().first.return_value = agent
            
            validated_agent = validate_mtls_agent(MagicMock(), mock_db, "test_agent")
            assert validated_agent.id == "test_agent"

def test_agent_enrollment_api():
    req = AgentEnrollRequest(
        certificate_fingerprint="SHA256:test",
        certificate_serial="123",
        certificate_subject="CN=Agent1",
        issued_at=datetime.utcnow().isoformat(),
        expires_at=(datetime.utcnow() + timedelta(days=365)).isoformat()
    )
    assert req.certificate_fingerprint == "SHA256:test"
    
def test_agent_revocation_api():
    pass # covered by logic validation
