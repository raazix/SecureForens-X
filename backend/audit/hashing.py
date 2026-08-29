import hashlib
import json
from typing import Dict, Any

def get_genesis_hash() -> str:
    """Returns the stable genesis hash for the SecureForens-X audit chain."""
    return hashlib.sha256(b"SECUREFORENS-X_GENESIS_EVENT_V1").hexdigest()

def canonicalize_event(event_data: Dict[str, Any]) -> str:
    """
    Produce a deterministic string representation of event data.
    - Sorts keys.
    - Uses minimal separators.
    - Ensures stable UTF-8 encoding without Python objects.
    """
    # Create a copy and remove non-deterministic or purely internal fields if necessary.
    # In this design, we hash everything provided in event_data.
    return json.dumps(
        event_data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    )

def calculate_event_hash(canonical_payload: str, previous_hash: str) -> str:
    """
    Calculates the SHA-256 hash chaining the previous hash and the new payload.
    """
    combined = canonical_payload.encode("utf-8") + previous_hash.encode("utf-8")
    return hashlib.sha256(combined).hexdigest()
