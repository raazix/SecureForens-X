import json
import hashlib
import sys
import argparse

def get_genesis_hash():
    return hashlib.sha256(b"SECUREFORENS-X_GENESIS_EVENT_V1").hexdigest()

def canonicalize_event(event_data):
    return json.dumps(
        event_data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    )

def calculate_event_hash(canonical_payload, previous_hash):
    combined = canonical_payload.encode("utf-8") + previous_hash.encode("utf-8")
    return hashlib.sha256(combined).hexdigest()

def verify_audit_export(file_path):
    print(f"Loading audit export from {file_path}...")
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error reading file: {e}")
        return False
        
    events = data.get("events", [])
    if not events:
        print("No events found in export.")
        return True
        
    expected_previous = get_genesis_hash()
    
    print(f"Verifying {len(events)} events...")
    
    for i, event in enumerate(events):
        if event.get("previous_hash") != expected_previous:
            print(f"🚨 CHAIN INVALID at Event {i + 1} ({event.get('audit_id')})")
            print(f"   Reason: Previous hash mismatch.")
            print(f"   Expected: {expected_previous}")
            print(f"   Found:    {event.get('previous_hash')}")
            return False
            
        payload = {
            "operation_type": event.get("operation_type"),
            "event_type": event.get("event_type"),
            "event_data": event.get("event_data"),
            "operator": event.get("operator"),
            "case_id": event.get("case_id"),
            "device_id": event.get("device_id")
        }
        
        canonical_payload = canonicalize_event(payload)
        calculated_hash = calculate_event_hash(canonical_payload, event.get("previous_hash"))
        
        if event.get("current_hash") != calculated_hash:
            print(f"🚨 CHAIN INVALID at Event {i + 1} ({event.get('audit_id')})")
            print(f"   Reason: Current hash mismatch (tampering detected in payload).")
            print(f"   Expected (Calculated): {calculated_hash}")
            print(f"   Found (Stored):        {event.get('current_hash')}")
            return False
            
        expected_previous = event.get("current_hash")
        
    print(f"✓ CHAIN VALID")
    print(f"  {len(events)} events verified successfully.")
    print(f"  Latest Hash: {expected_previous}")
    return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Offline Audit Chain Verifier")
    parser.add_argument("export_file", help="Path to the JSON audit export file")
    args = parser.parse_args()
    
    success = verify_audit_export(args.export_file)
    if not success:
        sys.exit(1)
    sys.exit(0)
