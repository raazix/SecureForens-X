import os
import sys
from pathlib import Path

project_root = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(str(project_root / "backend"))

from app.database import SessionLocal
from app import models
from app.core.auth import get_password_hash

def seed_admin():
    db = SessionLocal()
    try:
        org = db.query(models.Organization).filter_by(name="Demo Org").first()
        if not org:
            org = models.Organization(name="Demo Org")
            db.add(org)
            db.commit()
            db.refresh(org)
            
        admin = db.query(models.User).filter_by(username="admin").first()
        if not admin:
            admin = models.User(username="admin", password_hash=get_password_hash("password123"), display_name="Admin")
            db.add(admin)
            db.commit()
            db.refresh(admin)
            
            mem = models.OrganizationMembership(organization_id=org.id, user_id=admin.id, role="ADMIN")
            db.add(mem)
            db.commit()
            print("Admin user seeded.")
        else:
            print("Admin user already exists.")
            
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_admin()
