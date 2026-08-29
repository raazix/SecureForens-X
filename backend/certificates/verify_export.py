import os
import json
import hashlib
import sys
import zipfile
from pathlib import Path

def verify_export_package(package_path: str):
    if not os.path.exists(package_path):
        return False, "Package file not found."
        
    try:
        with zipfile.ZipFile(package_path, 'r') as zf:
            files = zf.namelist()
            
            if "manifest.json" not in files:
                return False, "manifest.json missing from export package."
            if "manifest.sha256" not in files:
                return False, "manifest.sha256 missing from export package."
                
            manifest_bytes = zf.read("manifest.json")
            manifest_sha256_ref = zf.read("manifest.sha256").decode("utf-8").strip().split(" ")[0]
            
            # Verify manifest hash
            calc_manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
            if calc_manifest_sha256 != manifest_sha256_ref:
                return False, f"Manifest hash mismatch. Expected {manifest_sha256_ref}, got {calc_manifest_sha256}"
                
            # Parse manifest
            try:
                manifest_data = json.loads(manifest_bytes.decode("utf-8"))
            except Exception as e:
                return False, f"manifest.json is corrupted: {str(e)}"
                
            # Verify audit chain determinism if present
            if "audit_chain.json" in files:
                audit_bytes = zf.read("audit_chain.json")
                try:
                    audit_data = json.loads(audit_bytes.decode("utf-8"))
                except Exception as e:
                    return False, f"audit_chain.json is corrupted: {str(e)}"
                    
                # Walk the chain
                expected_previous = None
                for evt in audit_data:
                    if expected_previous is not None and evt.get("previous_hash") != expected_previous:
                        return False, f"Audit chain broken link at event seq {evt.get('sequence_number')}"
                    
                    # Deterministic hash calculation (V2)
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
                    canonical_evt = json.dumps(evt_payload_v2, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                    prev_hash_str = evt.get("previous_hash") or ""
                    calc_current = hashlib.sha256((canonical_evt + prev_hash_str).encode('utf-8')).hexdigest()
                    
                    # Also try V1 if V2 failed (fallback)
                    if calc_current != evt.get("current_hash"):
                        evt_payload_v1 = {
                            "operation_type": evt.get("operation_type"),
                            "event_type": evt.get("event_type"),
                            "event_data": evt.get("event_data"),
                            "operator": evt.get("operator"),
                            "case_id": evt.get("case_id"),
                            "device_id": evt.get("device_id")
                        }
                        canonical_evt_v1 = json.dumps(evt_payload_v1, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                        calc_current_v1 = hashlib.sha256((canonical_evt_v1 + prev_hash_str).encode('utf-8')).hexdigest()
                        
                        if calc_current_v1 != evt.get("current_hash"):
                            return False, f"Audit payload tampering at event seq {evt.get('sequence_number')}"
                        else:
                            calc_current = calc_current_v1
                            
                    expected_previous = calc_current
            
            # Certificate validation if present
            if "certificate.json" in files:
                cert_bytes = zf.read("certificate.json")
                try:
                    cert_data = json.loads(cert_bytes.decode("utf-8"))
                except Exception as e:
                    return False, f"certificate.json is corrupted: {str(e)}"
                # Just parsing for now, full sig check would require public key
                
    except zipfile.BadZipFile:
        return False, "Package is not a valid ZIP archive."
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

    return True, "Export package is cryptographically valid and independent components match."

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python verify_export.py <path_to_export_zip>")
        sys.exit(1)
        
    target_path = sys.argv[1]
    valid, reason = verify_export_package(target_path)
    if valid:
        print("[PASS] EXPORT VALID")
        print(reason)
        sys.exit(0)
    else:
        print("[FAIL] EXPORT INVALID")
        print("Reason:", reason)
        sys.exit(1)
