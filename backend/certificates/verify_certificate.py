import os
import json
import hashlib
import sys
from pathlib import Path

def verify_offline_package(package_dir: str):
    base = Path(package_dir)
    
    cert_path = base / "certificate.json"
    manifest_path = base / "manifest.json"
    audit_path = base / "audit_chain.json"
    
    # 1. Missing files check
    if not cert_path.exists():
        return False, "certificate.json missing"
    if not manifest_path.exists():
        return False, "manifest.json missing"
    if not audit_path.exists():
        return False, "audit_chain.json missing"
        
    try:
        with open(cert_path, "r", encoding="utf-8") as f:
            # Re-canonicalize to ensure exact match if it was formatted, though we wrote canonical
            cert_data = json.load(f)
            canonical_cert = json.dumps(cert_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
            
        with open(audit_path, "r", encoding="utf-8") as f:
            audit_data = json.load(f)
            
    except Exception as e:
        return False, f"Failed to parse JSON: {e}"

    # 3. Certificate hash matches
    calc_cert_hash = hashlib.sha256(canonical_cert.encode("utf-8")).hexdigest()
    if calc_cert_hash != manifest_data.get("certificate_hash"):
        return False, f"Certificate hash mismatch. Expected {manifest_data.get('certificate_hash')}, got {calc_cert_hash}"
        
    # 4. Evidence hashes correctly represented
    ev_hash = cert_data.get("evidence", {}).get("sha256")
    manifest_ev_hashes = manifest_data.get("evidence_hashes", [])
    if ev_hash and ev_hash not in manifest_ev_hashes:
        return False, "Evidence hash missing from manifest"
        
    # 5. Audit chain export verifies
    events = audit_data.get("events", [])
    if not events:
        return False, "Audit chain is empty"
        
    expected_previous = audit_data.get("metadata", {}).get("genesis_hash")
    last_hash = expected_previous
    
    for evt in events:
        if evt.get("previous_hash") != expected_previous:
            return False, f"Audit chain broken link at event {evt.get('audit_id')}"
            
        evt_payload_v1 = {
            "operation_type": evt.get("operation_type"),
            "event_type": evt.get("event_type"),
            "event_data": evt.get("event_data"),
            "operator": evt.get("operator"),
            "case_id": evt.get("case_id"),
            "device_id": evt.get("device_id")
        }
        canonical_evt_v1 = json.dumps(evt_payload_v1, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        calc_current_v1 = hashlib.sha256((canonical_evt_v1 + evt.get("previous_hash")).encode('utf-8')).hexdigest()
        
        evt_payload_v2 = {
            "algorithm_version": "V2",
            "sequence_number": evt.get("sequence_number"),
            "operation_type": evt.get("operation_type"),
            "event_type": evt.get("event_type"),
            "event_data": evt.get("event_data"),
            "operator": evt.get("operator"),
            "case_id": evt.get("case_id"),
            "device_id": evt.get("device_id")
        }
        canonical_evt_v2 = json.dumps(evt_payload_v2, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        calc_current_v2 = hashlib.sha256((canonical_evt_v2 + evt.get("previous_hash")).encode('utf-8')).hexdigest()
        
        if evt.get("current_hash") == calc_current_v1:
            calc_current = calc_current_v1
        elif evt.get("current_hash") == calc_current_v2:
            calc_current = calc_current_v2
        else:
            return False, f"Audit payload tampering at event {evt.get('audit_id')}"
            
        expected_previous = calc_current
        last_hash = calc_current
        
    # 6. Last audit hash matches certificate reference
    cert_last_hash = cert_data.get("audit_chain", {}).get("last_event_hash")
    manifest_last_hash = manifest_data.get("audit_chain_last_hash")
    
    if last_hash != cert_last_hash:
        return False, "Audit chain last hash does not match certificate"
    if last_hash != manifest_last_hash:
        return False, "Audit chain last hash does not match manifest"
        
    # 7. Recovered file hashes match certificate metadata
    cert_recs = cert_data.get("reconstruction_results", [])
    cert_rec_hashes = [r.get("sha256") for r in cert_recs if r.get("sha256")]
    manifest_rec_hashes = manifest_data.get("recovered_file_hashes", [])
    
    for h in cert_rec_hashes:
        if h not in manifest_rec_hashes:
            return False, f"Recovered file hash {h} missing from manifest"
            
    # 8. Manifest matches certificate
    if manifest_data.get("generated_at") != cert_data.get("generated_at"):
        return False, "Manifest generation timestamp mismatch"

    return True, "Certificate is cryptographically valid and independent components match."

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python verify_certificate.py <path_to_certificate_directory>")
        sys.exit(1)
        
    target_dir = sys.argv[1]
    valid, reason = verify_offline_package(target_dir)
    if valid:
        print("[PASS] CERTIFICATE VALID")
        print(reason)
        sys.exit(0)
    else:
        print("[FAIL] CERTIFICATE INVALID")
        print("Reason:", reason)
        sys.exit(1)
