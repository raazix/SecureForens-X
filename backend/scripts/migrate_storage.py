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
from storage.local import LocalStorageProvider
from storage.s3 import S3StorageProvider
from audit.chain import append_event

def migrate_evidence_images(db: Session, limit: int = 10, delete_local: bool = False):
    local_provider = LocalStorageProvider()
    
    try:
        s3_provider = S3StorageProvider()
    except Exception as e:
        print(f"Failed to initialize S3 provider: {e}")
        return

    print(f"Starting migration to S3. Limit: {limit}, Delete local: {delete_local}")
    
    images = db.query(models.EvidenceImage).filter(
        models.EvidenceImage.storage_provider == "LOCAL"
    ).limit(limit).all()

    for image in images:
        print(f"Migrating EvidenceImage {image.id} (Key: {image.image_path})")
        
        # 1. Verify locally
        try:
            local_meta = local_provider.verify(
                image.image_path,
                expected_size=image.source_size,
                expected_sha256=image.sha256_hash,
                expected_md5=image.md5_hash
            )
            if not local_meta.get("verified"):
                print(f"Local verification failed for {image.id}. Skipping.")
                continue
        except Exception as e:
            print(f"Error verifying local object {image.id}: {e}")
            continue

        # 2. Upload to S3 (Multipart for robustness, or just put if small)
        print(f"Local verified. Uploading to S3...")
        try:
            # We use put directly with stream from local
            def stream_local():
                for chunk in local_provider.stream(image.image_path):
                    yield chunk

            put_meta = s3_provider.put(
                storage_key=image.image_path,
                data_iterator=stream_local(),
                expected_size=image.source_size,
                expected_sha256=image.sha256_hash,
                expected_md5=image.md5_hash
            )
            print(f"Upload completed. Status: {put_meta.get('status')}")
            
            # 3. Verify on S3 explicitly
            s3_meta = s3_provider.verify(
                image.image_path,
                expected_size=image.source_size,
                expected_sha256=image.sha256_hash,
                expected_md5=image.md5_hash
            )
            if not s3_meta.get("verified"):
                raise ValueError("S3 explicit verification failed")
                
        except Exception as e:
            print(f"Failed to migrate {image.id} to S3: {e}")
            # Ensure we clean up if it's partially uploaded? S3 put is atomic or handles it.
            continue

        # 4. Update Database
        image.storage_provider = "S3"
        db.commit()
        
        append_event(
            db, 
            "STORAGE_POLICY", 
            "EVIDENCE_MIGRATED_TO_S3", 
            {"image_id": image.id, "storage_key": image.image_path}, 
            case_id=image.evidence.case_id if image.evidence else None
        )
        print(f"Database updated for {image.id}")

        # 5. Delete local if requested
        if delete_local:
            try:
                local_provider.delete(image.image_path)
                print(f"Deleted local copy for {image.id}")
            except Exception as e:
                print(f"Failed to delete local copy for {image.id}: {e}")

    print("Migration pass completed.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate local storage to S3")
    parser.add_argument("--limit", type=int, default=10, help="Max number of items to migrate")
    parser.add_argument("--delete-local", action="store_true", help="Delete local files after successful migration")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        migrate_evidence_images(db, limit=args.limit, delete_local=args.delete_local)
    finally:
        db.close()
