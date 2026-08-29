import sys
import os
import json
from pathlib import Path

def print_help():
    print("Usage: python demo_tamper.py <path_to_certificate_dir> <tamper_type>")
    print("Tamper types:")
    print("  cert       - Tamper with certificate.json (change metadata)")
    print("  audit      - Tamper with audit_chain.json (change a hash)")
    print("  manifest   - Tamper with manifest.json (change a hash)")

def tamper_cert(cert_dir):
    path = os.path.join(cert_dir, "certificate.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    print(f"Original Investigator: {data.get('investigator', 'N/A')}")
    data["investigator"] = "MALICIOUS HACKER"
    print("Tampering with investigator field...")
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    print("Done. Run verify_certificate.py to see it fail.")

def tamper_audit(cert_dir):
    path = os.path.join(cert_dir, "audit_chain.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    print(f"Tampering with event data of first event...")
    if data["events"]:
        data["events"][0]["event_data"]["TAMPERED"] = "YES"
        
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    print("Done. Run verify_certificate.py to see it fail (payload tampering).")

def tamper_manifest(cert_dir):
    path = os.path.join(cert_dir, "manifest.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    print(f"Tampering with manifest...")
    data["certificate_hash"] = "0000000000000000000000000000000000000000000000000000000000000000"
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    print("Done. Run verify_certificate.py to see it fail (manifest mismatch).")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print_help()
        sys.exit(1)
        
    target_dir = sys.argv[1]
    tamper_type = sys.argv[2]
    
    if not os.path.exists(target_dir):
        print(f"Directory not found: {target_dir}")
        sys.exit(1)
        
    if tamper_type == "cert":
        tamper_cert(target_dir)
    elif tamper_type == "audit":
        tamper_audit(target_dir)
    elif tamper_type == "manifest":
        tamper_manifest(target_dir)
    else:
        print(f"Unknown tamper type: {tamper_type}")
        print_help()
        sys.exit(1)
