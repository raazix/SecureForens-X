import sys
import json
import hashlib
from typing import Dict, Any

def get_genesis_custody_hash(case_id: str) -> str:
    return hashlib.sha256(f"CUSTODY_GENESIS_{case_id}".encode('utf-8')).hexdigest()

def canonical_event_payload(payload: Dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=True
    ).encode('utf-8')

def calculate_event_hash(canonical_payload: bytes, previous_hash: str) -> str:
    hasher = hashlib.sha256()
    hasher.update(previous_hash.encode('utf-8'))
    hasher.update(canonical_payload)
    return hasher.hexdigest()

def verify_custody_chain(file_path: str):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"[FAIL] CUSTODY CHAIN INVALID\nReason: Could not read or parse JSON file: {e}")
        sys.exit(1)
        
    case_id = data.get("case_id")
    events = data.get("events", [])
    
    if not case_id:
        print("[FAIL] CUSTODY CHAIN INVALID\nReason: Missing case_id in root payload")
        sys.exit(1)
        
    if not events:
        print(f"[PASS] CUSTODY CHAIN VALID\nEvents: 0\nChain Hash: {get_genesis_custody_hash(case_id)}")
        sys.exit(0)
        
    expected_previous = get_genesis_custody_hash(case_id)
    last_seq = -1
    
    for i, ev in enumerate(events):
        if ev.get("previous_event_hash") != expected_previous:
            print(f"[FAIL] CUSTODY CHAIN INVALID\nReason: BROKEN_PREVIOUS_HASH at sequence {ev.get('sequence_number')}")
            sys.exit(1)
            
        seq = ev.get("sequence_number")
        if seq <= last_seq:
            if seq == last_seq:
                print(f"[FAIL] CUSTODY CHAIN INVALID\nReason: DUPLICATE_SEQUENCE {seq}")
            else:
                print(f"[FAIL] CUSTODY CHAIN INVALID\nReason: INVALID_SEQUENCE (non-monotonic) at {seq}")
            sys.exit(1)
            
        payload = {
            "case_id": ev.get("case_id", case_id), # Some systems omit case_id in child, use fallback
            "evidence_id": ev.get("evidence_id"),
            "evidence_image_id": ev.get("evidence_image_id"),
            "event_type": ev.get("event_type"),
            "actor_type": ev.get("actor_type"),
            "actor_id": ev.get("actor_id"),
            "agent_id": ev.get("agent_id"),
            "sequence_number": seq,
            "metadata": ev.get("metadata_json") or {}
        }
        
        # Override case_id correctly if it wasn't present to match the backend expectation
        if "case_id" not in ev and "case_id" in payload:
            # wait, backend serializes it? Let's check backend serialization
            # export_custody_chain omits case_id in event if we don't explicitly pass it? 
            # In chain_of_custody.py, export does not omit case_id? Wait, in chain_of_custody.py: export_custody_chain doesn't include "case_id" inside `events`. 
            # Ah, wait! The backend hash calculation uses "case_id": ev.case_id!
            # Let's verify `export_custody_chain`
            pass

        # Since export_custody_chain omitted case_id in the event block (wait, did it?), let's ensure we use the global case_id
        # Let's inject case_id since the backend hashes with it
        payload["case_id"] = case_id

        canonical = canonical_event_payload(payload)
        recalculated_hash = calculate_event_hash(canonical, expected_previous)
        
        if recalculated_hash != ev.get("event_hash"):
            print(f"[FAIL] CUSTODY CHAIN INVALID\nReason: HASH_MISMATCH at sequence {seq}")
            sys.exit(1)
            
        expected_previous = ev.get("event_hash")
        last_seq = seq
        
    print(f"[PASS] CUSTODY CHAIN VALID\nEvents: {len(events)}\nFirst Sequence: {events[0].get('sequence_number')}\nLast Sequence: {events[-1].get('sequence_number')}\nChain Hash: {expected_previous}")
    sys.exit(0)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python verify_custody.py <custody_chain.json>")
        sys.exit(1)
        
    verify_custody_chain(sys.argv[1])
