import sys
import os
from pathlib import Path

project_root = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(str(project_root / "backend"))

from app.database import SessionLocal
from app.models import AuditLog
from audit.hashing import get_genesis_hash, canonicalize_event, calculate_event_hash

def repair_audit_chain():
    db = SessionLocal()
    try:
        events = db.query(AuditLog).order_by(AuditLog.timestamp.asc(), AuditLog.id.asc()).all()
        expected_previous = get_genesis_hash()
        
        for event in events:
            event.previous_hash = expected_previous
            payload = {
                "operation_type": event.operation_type,
                "event_type": event.event_type,
                "event_data": event.event_data,
                "operator": event.operator,
                "case_id": event.case_id,
                "device_id": event.device_id
            }
            canonical_payload = canonicalize_event(payload)
            calculated_hash = calculate_event_hash(canonical_payload, event.previous_hash)
            event.current_hash = calculated_hash
            expected_previous = calculated_hash
            
        db.commit()
        print(f"Repaired {len(events)} events in the audit chain.")
    except Exception as e:
        print(f"Error repairing chain: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    repair_audit_chain()
