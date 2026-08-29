from sqlalchemy.orm import Session
from sqlalchemy import text, func
from typing import Dict, Any, List, Optional
import uuid
import json
from datetime import datetime

from app.models import AuditLog
from .hashing import get_genesis_hash, canonicalize_event, calculate_event_hash

def _get_last_event_hash(db: Session) -> str:
    # Use sequence_number for deterministic chronological ordering
    last_event = db.query(AuditLog).order_by(AuditLog.sequence_number.desc()).first()
    if last_event:
        return last_event.current_hash
    return get_genesis_hash()

def append_event(
    db: Session,
    operation_type: str,
    event_type: str,
    event_data: Dict[str, Any],
    operator: str = "SYSTEM",
    case_id: Optional[str] = None,
    device_id: Optional[str] = None
) -> AuditLog:
    """
    Appends a new event to the cryptographic audit chain safely.
    Requires an active database transaction.
    """
    
    is_postgres = db.bind.dialect.name == "postgresql"
    
    if is_postgres:
        db.execute(text("LOCK TABLE audit_logs IN EXCLUSIVE MODE"))
        seq = db.execute(text("SELECT nextval('audit_logs_sequence_number_seq')")).scalar()
    else:
        # SQLite fallback for testing
        max_seq = db.query(func.max(AuditLog.sequence_number)).scalar() or 0
        seq = max_seq + 1
    
    previous_hash = _get_last_event_hash(db)
    
    # Build payload to canonicalize (V2 algorithm)
    payload = {
        "algorithm_version": "V2",
        "sequence_number": seq,
        "operation_type": operation_type,
        "event_type": event_type,
        "event_data": event_data,
        "operator": operator,
        "case_id": case_id,
        "device_id": device_id
    }
    
    canonical_payload = canonicalize_event(payload)
    current_hash = calculate_event_hash(canonical_payload, previous_hash)
    
    audit_id = f"AUDIT-{uuid.uuid4().hex[:8]}"
    
    # Create the log using the exact sequence number we fetched
    new_log = AuditLog(
        sequence_number=seq,
        audit_id=audit_id,
        case_id=case_id,
        device_id=device_id,
        operation_type=operation_type,
        event_type=event_type,
        event_data=event_data,
        operator=operator,
        timestamp=datetime.utcnow(),
        previous_hash=previous_hash,
        current_hash=current_hash
    )
    
    db.add(new_log)
    db.flush() # Ensure it gets written to DB so the lock protects it
    
    return new_log

def verify_chain(db: Session) -> Dict[str, Any]:
    """
    Verifies the entire audit chain from Genesis to the latest event.
    """
    events = db.query(AuditLog).order_by(AuditLog.sequence_number.asc()).all()
    
    expected_previous = get_genesis_hash()
    
    for i, event in enumerate(events):
        if event.previous_hash != expected_previous:
            return {
                "valid": False,
                "events_checked": i,
                "first_invalid_event": event.audit_id,
                "reason": f"Previous hash mismatch (broken link) at sequence {event.sequence_number}"
            }
            
        # Determine Algorithm Version based on whether sequence_number exists in DB
        # If it was backfilled but not in the original hash, the hash was V1 (without seq).
        # We know if it was V2 if the event_data or something indicates it, but actually, 
        # legacy rows (V1) were created BEFORE sequence_number was in the canonical payload.
        # So we can just try to hash with V1, and if it fails, try V2. But it's cleaner to 
        # just check if this event was created before we started using V2.
        # Wait, a better way: If we try to hash it as V1 and it matches, it's V1. 
        # If we hash it as V2 and it matches, it's V2.
        
        # Build V1 payload
        payload_v1 = {
            "operation_type": event.operation_type,
            "event_type": event.event_type,
            "event_data": event.event_data,
            "operator": event.operator,
            "case_id": event.case_id,
            "device_id": event.device_id
        }
        canonical_v1 = canonicalize_event(payload_v1)
        calc_v1 = calculate_event_hash(canonical_v1, event.previous_hash)
        
        # Build V2 payload
        payload_v2 = {
            "algorithm_version": "V2",
            "sequence_number": event.sequence_number,
            "operation_type": event.operation_type,
            "event_type": event.event_type,
            "event_data": event.event_data,
            "operator": event.operator,
            "case_id": event.case_id,
            "device_id": event.device_id
        }
        canonical_v2 = canonicalize_event(payload_v2)
        calc_v2 = calculate_event_hash(canonical_v2, event.previous_hash)
        
        if event.current_hash == calc_v1:
            pass # Valid V1
        elif event.current_hash == calc_v2:
            pass # Valid V2
        else:
            return {
                "valid": False,
                "events_checked": i,
                "first_invalid_event": event.audit_id,
                "reason": f"Current hash mismatch (payload tampering) at sequence {event.sequence_number}"
            }
            
        expected_previous = event.current_hash
        
    return {
        "valid": True,
        "events_checked": len(events),
        "first_invalid_event": None,
        "reason": "Chain valid"
    }

def export_chain(db: Session) -> Dict[str, Any]:
    events = db.query(AuditLog).order_by(AuditLog.sequence_number.asc()).all()
    
    export_data = []
    for e in events:
        export_data.append({
            "sequence_number": e.sequence_number,
            "audit_id": e.audit_id,
            "operation_type": e.operation_type,
            "event_type": e.event_type,
            "event_data": e.event_data,
            "operator": e.operator,
            "case_id": e.case_id,
            "device_id": e.device_id,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            "previous_hash": e.previous_hash,
            "current_hash": e.current_hash
        })
    last_hash = events[-1].current_hash if events else get_genesis_hash()
    from app.core.crypto import sign_payload
    chain_signature = sign_payload(last_hash)
        
    return {
        "metadata": {
            "algorithm": "SHA-256",
            "audit_version": "V2",
            "genesis_hash": get_genesis_hash(),
            "export_timestamp": datetime.utcnow().isoformat(),
            "total_events": len(export_data),
            "chain_signature": chain_signature
        },
        "events": export_data
    }
