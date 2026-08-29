import os
import sys
import argparse
from pathlib import Path
from sqlalchemy.orm import Session

# Add the backend directory to sys.path so we can import app modules
backend_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(backend_dir))

from app.database import SessionLocal
from app import models
from storage import get_storage_provider
from audit.chain import append_event

def verify_all_storage(db: Session, batch_size: int = 100):
    provider = get_storage_provider()
    
    print(f"Starting integrity verification for all EvidenceImages via {type(provider).__name__}")
    
    offset = 0
    total_verified = 0
    total_failed = 0
    total_missing = 0
    
    while True:
        images = db.query(models.EvidenceImage).offset(offset).limit(batch_size).all()
        if not images:
            break
            
        for image in images:
            # We only verify if the provider matches or if the current provider can access it?
            # Actually, `get_storage_provider()` returns the currently active provider. 
            # In a mixed environment, we'd instantiate both, but this script assumes 
            # we are verifying against the provider registered in the DB.
            if image.storage_provider == "LOCAL":
                from storage.local import LocalStorageProvider
                p = LocalStorageProvider()
            elif image.storage_provider == "S3":
                from storage.s3 import S3StorageProvider
                p = S3StorageProvider()
            else:
                print(f"Unknown provider {image.storage_provider} for {image.id}. Skipping.")
                continue

            print(f"Verifying {image.id} (Key: {image.image_path}) via {image.storage_provider}...")
            
            try:
                if not p.exists(image.image_path):
                    print(f"[MISSING] Object not found for {image.id}")
                    total_missing += 1
                    append_event(db, "STORAGE_POLICY", "STORAGE_INTEGRITY_FAILED", {"image_id": image.id, "error": "Object missing from storage"}, case_id=image.evidence.case_id if image.evidence else None)
                    continue
                    
                meta = p.verify(
                    storage_key=image.image_path,
                    expected_size=image.source_size,
                    expected_sha256=image.sha256_hash,
                    expected_md5=image.md5_hash
                )
                
                if meta.get("verified"):
                    print(f"[OK] {image.id} verified successfully.")
                    total_verified += 1
                    # Only log verification periodically or if required by strict policy, 
                    # otherwise the audit log gets too noisy on full sweeps.
                else:
                    print(f"[FAILED] {image.id} failed verification (meta flag).")
                    total_failed += 1
                    append_event(db, "STORAGE_POLICY", "STORAGE_INTEGRITY_FAILED", {"image_id": image.id, "error": "Verification flag false"}, case_id=image.evidence.case_id if image.evidence else None)
                    
            except Exception as e:
                print(f"[ERROR] Verification threw exception for {image.id}: {e}")
                total_failed += 1
                append_event(db, "STORAGE_POLICY", "STORAGE_INTEGRITY_FAILED", {"image_id": image.id, "error": str(e)}, case_id=image.evidence.case_id if image.evidence else None)
                
        offset += batch_size
        db.commit() # Commit any audit events generated in the batch
        
    print("\n--- Verification Summary ---")
    print(f"Verified OK: {total_verified}")
    print(f"Failed     : {total_failed}")
    print(f"Missing    : {total_missing}")
    print("----------------------------")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify integrity of all storage objects")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        verify_all_storage(db)
    finally:
        db.close()
