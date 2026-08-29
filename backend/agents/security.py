import os
import uuid
import time
import base64
import hashlib
from typing import Dict, Any, Optional
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa, ec
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.exceptions import InvalidSignature

from app.models import Agent

# In-memory nonce store for development/local challenge-response.
# In a multi-worker production environment, this would be moved to Redis.
_NONCE_STORE: Dict[str, Dict[str, Any]] = {}
NONCE_TTL = 60  # seconds

def generate_nonce(agent_id: str) -> str:
    """Generates a cryptographically secure nonce for the given agent."""
    nonce = base64.b64encode(os.urandom(32)).decode('utf-8')
    expires_at = time.time() + NONCE_TTL
    _NONCE_STORE[nonce] = {
        "agent_id": agent_id,
        "expires_at": expires_at,
        "used": False
    }
    # Cleanup expired nonces (lazy)
    cleanup_nonces()
    return nonce

def cleanup_nonces():
    now = time.time()
    expired = [k for k, v in _NONCE_STORE.items() if v["expires_at"] < now]
    for k in expired:
        del _NONCE_STORE[k]

def verify_challenge(agent: Agent, nonce: str, signature_b64: str, public_key_pem: str) -> bool:
    """
    Verifies that the signature matches the nonce using the provided public key,
    and that the nonce is valid, unexpired, and unused.
    """
    cleanup_nonces()
    
    if nonce not in _NONCE_STORE:
        return False
        
    nonce_data = _NONCE_STORE[nonce]
    if nonce_data["agent_id"] != agent.id:
        return False
    if nonce_data["used"]:
        return False
    if nonce_data["expires_at"] < time.time():
        return False
        
    try:
        signature = base64.b64decode(signature_b64)
        public_key = load_pem_public_key(public_key_pem.encode('utf-8'))
        
        # Verify public key fingerprint against agent's registered fingerprint
        calculated_fingerprint = generate_public_key_fingerprint(public_key_pem)
        if agent.public_key_fingerprint and agent.public_key_fingerprint != calculated_fingerprint:
            return False
            
        if isinstance(public_key, rsa.RSAPublicKey):
            public_key.verify(
                signature,
                nonce.encode('utf-8'),
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
        elif isinstance(public_key, ec.EllipticCurvePublicKey):
            public_key.verify(
                signature,
                nonce.encode('utf-8'),
                ec.ECDSA(hashes.SHA256())
            )
        else:
            return False
            
        # Mark as used to prevent replay
        _NONCE_STORE[nonce]["used"] = True
        return True
        
    except (ValueError, InvalidSignature, Exception):
        return False

def generate_public_key_fingerprint(public_key_pem: str) -> str:
    """Generates a SHA-256 fingerprint for a public key."""
    # Normalize by stripping whitespaces to ensure consistent hashing
    normalized_pem = "".join(public_key_pem.strip().split())
    digest = hashlib.sha256(normalized_pem.encode('utf-8')).hexdigest()
    return f"SHA256:{digest}"

def has_capability(agent: Agent, capability: str) -> bool:
    if not agent.capabilities:
        return False
    return bool(agent.capabilities.get(capability, False))
