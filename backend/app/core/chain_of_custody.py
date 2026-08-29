import json
import hashlib
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import ChainOfCustodyEvent, AuditLog

def canonical_event_payload(payload: Dict[str, Any]) -> bytes:
    """
    Serializes a custody event payload into a strict deterministic byte string.
    """
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=True
    ).encode('utf-8')

def calculate_event_hash(canonical_payload: bytes, previous_hash: str) -> str:
    """
    Calculates the SHA-256 hash chaining the previous hash and current canonical payload.
    """
    hasher = hashlib.sha256()
    hasher.update(previous_hash.encode('utf-8'))
    hasher.update(canonical_payload)
    return hasher.hexdigest()

def get_genesis_custody_hash(case_id: str) -> str:
    # A stable starting hash for a case's custody chain
    return hashlib.sha256(f"CUSTODY_GENESIS_{case_id}".encode('utf-8')).hexdigest()

def _get_last_custody_hash(db: Session, case_id: str) -> str:
    last_event = db.query(ChainOfCustodyEvent).filter(
        ChainOfCustodyEvent.case_id == case_id
    ).order_by(ChainOfCustodyEvent.sequence_number.desc()).first()
    
    if last_event:
        return last_event.event_hash
    return get_genesis_custody_hash(case_id)

def append_custody_event(
    db: Session,
    organization_id: str,
    case_id: str,
    event_type: str,
    actor_type: str,
    sequence_number: int,
    actor_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    evidence_id: Optional[str] = None,
    evidence_image_id: Optional[str] = None,
    metadata_json: Optional[Dict[str, Any]] = None
) -> ChainOfCustodyEvent:
    """
    Appends a new Chain of Custody event, linked to a specific AuditLog sequence_number.
    """
    
    previous_hash = _get_last_custody_hash(db, case_id)
    
    payload = {
        "case_id": case_id,
        "evidence_id": evidence_id,
        "evidence_image_id": evidence_image_id,
        "event_type": event_type,
        "actor_type": actor_type,
        "actor_id": actor_id,
        "agent_id": agent_id,
        "sequence_number": sequence_number,
        "metadata": metadata_json or {}
    }
    
    canonical_payload = canonical_event_payload(payload)
    event_hash = calculate_event_hash(canonical_payload, previous_hash)
    
    event = ChainOfCustodyEvent(
        organization_id=organization_id,
        case_id=case_id,
        evidence_id=evidence_id,
        evidence_image_id=evidence_image_id,
        event_type=event_type,
        actor_type=actor_type,
        actor_id=actor_id,
        agent_id=agent_id,
        sequence_number=sequence_number,
        previous_event_hash=previous_hash,
        event_hash=event_hash,
        metadata_json=metadata_json or {}
    )
    
    db.add(event)
    db.flush()
    
    return event

def get_custody_chain(db: Session, case_id: str) -> List[ChainOfCustodyEvent]:
    return db.query(ChainOfCustodyEvent).filter(
        ChainOfCustodyEvent.case_id == case_id
    ).order_by(ChainOfCustodyEvent.sequence_number.asc()).all()

def verify_custody_chain(db: Session, case_id: str, organization_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Validates a case's chain of custody against internal logic and the global AuditLog.
    """
    events = get_custody_chain(db, case_id)
    
    if not events:
        return {
            "status": "VALID",
            "events_checked": 0,
            "chain_hash": get_genesis_custody_hash(case_id),
            "reason": "Empty chain"
        }
        
    expected_previous = get_genesis_custody_hash(case_id)
    last_seq = -1
    
    for i, ev in enumerate(events):
        if organization_id and ev.organization_id != organization_id:
            return {
                "status": "ORGANIZATION_MISMATCH",
                "events_checked": i,
                "reason": f"Event {ev.id} belongs to a different organization"
            }
            
        if ev.previous_event_hash != expected_previous:
            return {
                "status": "BROKEN_PREVIOUS_HASH",
                "events_checked": i,
                "reason": f"Previous hash mismatch at sequence {ev.sequence_number}"
            }
            
        if ev.sequence_number <= last_seq:
            if ev.sequence_number == last_seq:
                return {
                    "status": "DUPLICATE_SEQUENCE",
                    "events_checked": i,
                    "reason": f"Duplicate sequence number {ev.sequence_number}"
                }
            return {
                "status": "INVALID_SEQUENCE",
                "events_checked": i,
                "reason": f"Non-monotonic sequence number at {ev.sequence_number}"
            }
            
        payload = {
            "case_id": ev.case_id,
            "evidence_id": ev.evidence_id,
            "evidence_image_id": ev.evidence_image_id,
            "event_type": ev.event_type,
            "actor_type": ev.actor_type,
            "actor_id": ev.actor_id,
            "agent_id": ev.agent_id,
            "sequence_number": ev.sequence_number,
            "metadata": ev.metadata_json or {}
        }
        
        canonical = canonical_event_payload(payload)
        recalculated_hash = calculate_event_hash(canonical, expected_previous)
        
        if recalculated_hash != ev.event_hash:
            return {
                "status": "HASH_MISMATCH",
                "events_checked": i,
                "reason": f"Event hash mismatch at sequence {ev.sequence_number}"
            }
            
        # Correlate with AuditLog
        audit = db.query(AuditLog).filter(AuditLog.sequence_number == ev.sequence_number).first()
        if not audit:
            return {
                "status": "AUDIT_REFERENCE_MISMATCH",
                "events_checked": i,
                "reason": f"Missing global AuditLog entry for sequence {ev.sequence_number}"
            }
        
        expected_previous = ev.event_hash
        last_seq = ev.sequence_number
        
    return {
        "status": "VALID",
        "events_checked": len(events),
        "chain_hash": expected_previous,
        "first_sequence": events[0].sequence_number,
        "last_sequence": events[-1].sequence_number
    }

def export_custody_chain(db: Session, case_id: str) -> Dict[str, Any]:
    events = get_custody_chain(db, case_id)
    return {
        "case_id": case_id,
        "events": [
            {
                "id": ev.id,
                "organization_id": ev.organization_id,
                "evidence_id": ev.evidence_id,
                "evidence_image_id": ev.evidence_image_id,
                "event_type": ev.event_type,
                "actor_type": ev.actor_type,
                "actor_id": ev.actor_id,
                "agent_id": ev.agent_id,
                "sequence_number": ev.sequence_number,
                "previous_event_hash": ev.previous_event_hash,
                "event_hash": ev.event_hash,
                "metadata_json": ev.metadata_json,
                "created_at": ev.created_at.isoformat() if ev.created_at else None
            } for ev in events
        ]
    }
