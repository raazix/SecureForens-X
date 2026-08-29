import os
import shutil
import sys
from pathlib import Path

# Add backend to path so we can import app modules
project_root = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(str(project_root / "backend"))

from app.database import SessionLocal
from app import models

def reset_demo_folders():
    demo_dir = project_root / "demo"
    folders_to_clear = [
        "certificates",
        "forensic_output",
        "sanitization_targets",
        "evidence"
    ]
    
    for f in folders_to_clear:
        path = demo_dir / f
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True, exist_ok=True)
        print(f"Reset {path}")
        
    # Recreate the synthetic targets for sanitization demo
    san_file = demo_dir / "sanitization_targets" / "customer_records.txt"
    with open(san_file, "w") as f:
        f.write("CONFIDENTIAL CUSTOMER DATA\n" * 100)
    print("Created synthetic sanitization target.")

def reset_demo_db():
    print("Skipping DB reset to preserve cryptographic audit chain.")

if __name__ == "__main__":
    print("=== SECUREFORENS-X DEMO RESET ===")
    reset_demo_folders()
    print("=== RESET COMPLETE ===")
