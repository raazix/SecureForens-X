import sys
import os
import threading
import concurrent.futures

# Add backend directory to sys.path to resolve imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../backend')))

from app.database import SessionLocal
from audit.chain import append_event, verify_chain, export_chain
from certificates.verify_certificate import verify_offline_package
import json
import tempfile
from pathlib import Path

def worker(worker_id):
    db = SessionLocal()
    try:
        append_event(
            db, 
            operation_type="TEST_CONCURRENCY",
            event_type="WORKER_PING",
            event_data={"worker_id": worker_id},
            operator="TESTER",
            case_id=None
        )
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"Worker {worker_id} failed: {e}")
    finally:
        db.close()

def main():
    print("Starting Concurrency Test (50 workers)...")
    
    # 1. Fire 50 concurrent inserts
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        futures = [executor.submit(worker, i) for i in range(50)]
        concurrent.futures.wait(futures)
        
    print("All 50 workers finished.")
    
    # 2. Verify Online Chain
    db = SessionLocal()
    result = verify_chain(db)
    if result["valid"]:
        print(f"[PASS] DB Chain Verification: Valid. Checked {result['events_checked']} events.")
    else:
        print(f"[FAIL] DB Chain Verification: {result['reason']} at {result['first_invalid_event']}")
        sys.exit(1)
        
    # 3. Verify uniqueness and sequence ordering
    events = export_chain(db)["events"]
    sequences = [e["sequence_number"] for e in events]
    
    if len(sequences) != len(set(sequences)):
        print("[FAIL] Duplicate sequence numbers detected!")
        sys.exit(1)
        
    print("[PASS] 100% Unique Sequence Numbers.")
    
    if sorted(sequences) != sequences:
        print("[FAIL] Sequence numbers are not strictly increasing.")
        sys.exit(1)
        
    print("[PASS] Sequence ordering is strictly increasing.")
    
    db.close()
    
if __name__ == "__main__":
    main()
