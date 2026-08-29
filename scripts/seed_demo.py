import os
import sys
import struct
from pathlib import Path

# Add backend to path so we can import app modules
project_root = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(str(project_root / "backend"))

from app.database import SessionLocal
from app import models
from audit.chain import append_event

def create_synthetic_evidence():
    evidence_dir = project_root / "demo" / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    
    sample_path = evidence_dir / "synthetic_forensic_sample.bin"
    
    # We create a 1MB file containing signatures for JPEG, PNG, PDF, and ZIP
    # to guarantee the scanner finds them deterministically.
    with open(sample_path, "wb") as f:
        # Fill with zeros first
        f.write(b'\x00' * (1024 * 1024))
        
    with open(sample_path, "r+b") as f:
        # 1. JPEG Signature at offset 1024
        f.seek(1024)
        f.write(b'\xFF\xD8\xFF\xE0\x00\x10\x4A\x46\x49\x46\x00\x01')
        f.write(os.urandom(100)) # fake jpeg body
        f.write(b'\xFF\xD9') # EOF marker
        
        # 2. PNG Signature at offset 4096
        f.seek(4096)
        f.write(b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A')
        f.write(os.urandom(200))
        f.write(b'\x49\x45\x4E\x44\xAE\x42\x60\x82') # IEND chunk
        
        # 3. PDF Signature at offset 8192
        f.seek(8192)
        f.write(b'%PDF-1.4\n')
        f.write(b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n')
        f.write(b'%%EOF\n')
        
        # 4. ZIP/DOCX/XLSX Signature at offset 16384
        f.seek(16384)
        f.write(b'\x50\x4B\x03\x04')
        f.write(os.urandom(300))
        f.write(b'\x50\x4B\x05\x06') # End of central directory
        
    print(f"Created deterministic synthetic evidence at {sample_path}")
    return str(sample_path)

def seed_database():
    db = SessionLocal()
    try:
        # Create Case
        case = db.query(models.ForensicCase).filter(models.ForensicCase.case_id == "SIH-DEMO-001").first()
        if not case:
            case = models.ForensicCase(
                case_id="SIH-DEMO-001",
                name="Internal Compliance Investigation",
                description="Synthetic case for SIH demo demonstrating evidence integrity and recovery.",
                investigator="SIH Demo Runner",
                status="OPEN"
            )
            db.add(case)
            db.commit()
            db.refresh(case)
            append_event(db, "CASE_MANAGEMENT", "CASE_CREATED", {"case_id": case.case_id, "name": case.name}, case_id=case.id)
            print("Seeded Case SIH-DEMO-001")
        else:
            print("Case SIH-DEMO-001 already exists.")
            
    except Exception as e:
        print(f"Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    print("=== SECUREFORENS-X DEMO SEED ===")
    create_synthetic_evidence()
    seed_database()
    print("=== SEED COMPLETE ===")
