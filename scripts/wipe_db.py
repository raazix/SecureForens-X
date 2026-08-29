import sys
import os
from pathlib import Path

project_root = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(str(project_root / "backend"))

from app.database import SessionLocal
from app import models

def wipe_db():
    db = SessionLocal()
    try:
        db.query(models.Certificate).delete()
        db.query(models.RecoveredFile).delete()
        db.query(models.ArtifactCandidate).delete()
        db.query(models.ScanJob).delete()
        db.query(models.Evidence).delete()
        db.query(models.AuditLog).delete()
        db.query(models.ForensicCase).delete()
        db.query(models.VerificationResult).delete()
        db.query(models.SanitizationJob).delete()
        db.commit()
        print("Database wiped clean.")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    wipe_db()
