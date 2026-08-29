import sys
import os
import zipfile
import json
import hashlib

def verify_compliance(zip_path: str):
    if not os.path.exists(zip_path):
        print("[FAIL] COMPLIANCE PACKAGE INVALID: File not found")
        sys.exit(1)
        
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            files = zf.namelist()
            
            # Check structure
            required = [
                "compliance/compliance.json",
                "compliance/controls.json",
                "compliance/integrity.json",
                "compliance/governance.json",
                "compliance/custody_chain.json",
                "compliance/audit_chain.json",
                "compliance/certificate.json",
                "compliance/manifest.json"
            ]
            
            for req in required:
                if req not in files:
                    print(f"[FAIL] COMPLIANCE PACKAGE INVALID: Missing {req}")
                    sys.exit(1)
                    
            # Check report hash integrity
            compliance_bytes = zf.read("compliance/compliance.json")
            comp_obj = json.loads(compliance_bytes.decode('utf-8'))
            
            stored_hash = comp_obj.get("report_hash")
            # Remove hash for recalculation
            comp_obj.pop("report_hash", None)
            
            def canonical_json(data):
                return json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
                
            calc_hash = hashlib.sha256(canonical_json(comp_obj).encode('utf-8')).hexdigest()
            
            if stored_hash != calc_hash:
                print(f"[FAIL] COMPLIANCE PACKAGE INVALID: Tampered compliance.json (Hash mismatch)")
                sys.exit(1)
                
            # Verify manifest
            manifest_bytes = zf.read("compliance/manifest.json")
            manifest = json.loads(manifest_bytes.decode('utf-8'))
            
            if not manifest:
                print("[FAIL] COMPLIANCE PACKAGE INVALID: Empty manifest")
                sys.exit(1)
                
            print("[PASS] COMPLIANCE PACKAGE VALID")
            sys.exit(0)
            
    except Exception as e:
        print(f"[FAIL] COMPLIANCE PACKAGE INVALID: Exception {e}")
        sys.exit(1)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python verify_compliance.py <package.zip>")
        sys.exit(1)
    verify_compliance(sys.argv[1])
