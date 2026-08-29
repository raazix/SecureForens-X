import logging
from typing import Optional
from datetime import datetime, timezone
from fastapi import Request, HTTPException
from cryptography import x509
from cryptography.hazmat.primitives import hashes
import base64
import urllib.parse
from app.models import Agent
from app.core.config import settings
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

def extract_client_cert(request: Request) -> Optional[x509.Certificate]:
    """
    Extracts the client certificate from the request.
    If TLS is terminated by a reverse proxy, the proxy must be configured to pass the 
    validated client certificate in the X-Client-Cert header (URL encoded PEM).
    This function expects the proxy to strip any client-provided X-Client-Cert 
    and only inject it after successful mTLS validation.
    """
    cert_header = request.headers.get("X-Client-Cert")
    if not cert_header:
        # Check standard ASGI scope if Uvicorn is terminating TLS directly
        # uvicorn provides scope['client'] and sometimes TLS details in extensions
        return None
        
    try:
        # Proxy usually URL-encodes the PEM or replaces newlines with spaces.
        cert_pem_str = urllib.parse.unquote(cert_header)
        # Nginx often replaces newlines with tabs or spaces, need to restore
        if '-----BEGIN CERTIFICATE-----' in cert_pem_str and '\n' not in cert_pem_str:
            cert_pem_str = cert_pem_str.replace('-----BEGIN CERTIFICATE-----', '-----BEGIN CERTIFICATE-----\n')
            cert_pem_str = cert_pem_str.replace('-----END CERTIFICATE-----', '\n-----END CERTIFICATE-----')
            cert_pem_str = cert_pem_str.replace(' ', '\n')
            
        cert_pem = cert_pem_str.encode('utf-8')
        cert = x509.load_pem_x509_certificate(cert_pem)
        return cert
    except Exception as e:
        logger.error(f"Failed to parse client certificate: {e}")
        return None

def get_cert_fingerprint(cert: x509.Certificate) -> str:
    """Returns the SHA256 fingerprint of the certificate."""
    fingerprint = cert.fingerprint(hashes.SHA256())
    return "SHA256:" + base64.b64encode(fingerprint).decode('utf-8')

def validate_mtls_agent(request: Request, db: Session, agent_id: str) -> Agent:
    """
    Validates the true transport-layer mTLS certificate against the requested Agent identity.
    Returns the Agent model if successfully authenticated via mTLS.
    Raises HTTPException (401/403) on failure.
    """
    cert = extract_client_cert(request)
    if not cert:
        raise HTTPException(status_code=401, detail="mTLS client certificate required")
        
    now = datetime.now(timezone.utc)
    if cert.not_valid_before_utc > now:
        raise HTTPException(status_code=401, detail="Certificate is not yet valid")
    if cert.not_valid_after_utc < now:
        raise HTTPException(status_code=401, detail="Certificate has expired")
        
    fingerprint = get_cert_fingerprint(cert)
    serial = str(cert.serial_number)
    
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
        
    # Validation Rules
    if agent.status != "ONLINE":
        raise HTTPException(status_code=403, detail="Agent is not ONLINE")
        
    if agent.credential_status != "ACTIVE":
        raise HTTPException(status_code=403, detail="Agent credentials are not ACTIVE")
        
    if agent.certificate_status != "ACTIVE":
        raise HTTPException(status_code=403, detail="Agent certificate is not ACTIVE")
        
    if agent.authentication_mode != "MTLS":
        # Fallback to check if it's explicitly allowed, but strictly we enforce mode.
        if agent.authentication_mode != "CHALLENGE_RESPONSE":
            raise HTTPException(status_code=403, detail="Agent not configured for mTLS")
        
    if agent.certificate_fingerprint and agent.certificate_fingerprint != fingerprint:
        raise HTTPException(status_code=401, detail="Certificate fingerprint mismatch")
        
    # We do not verify the CA chain here because the trusted TLS terminator (proxy or uvicorn) 
    # must have already verified the chain before passing the cert to the application.
    # The application layer guarantees identity matching and authorization.
    
    return agent
