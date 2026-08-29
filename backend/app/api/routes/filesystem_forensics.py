from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.database import get_db
from app import models
from app.core.auth import require_role, verify_case_access
from forensic_engine import identify_filesystem
from storage import get_storage_provider
from pathlib import Path
import os

router = APIRouter()

def _open_evidence_stream(evidence: models.Evidence, db: Session):
    """Open the immutable acquired image, falling back to a safe local source."""
    image = (
        db.query(models.EvidenceImage)
        .filter(models.EvidenceImage.evidence_id == evidence.id)
        .order_by(models.EvidenceImage.created_at.desc())
        .first()
    )
    if image and image.image_path:
        provider = get_storage_provider()
        try:
            return provider.get(image.image_path), image.image_path, image.source_size
        except Exception:
            pass

    if evidence.source_path:
        path = Path(evidence.source_path).resolve()
        if path.is_file():
            project_root = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))).resolve()
            try:
                path.relative_to(project_root)
            except ValueError:
                raise HTTPException(status_code=400, detail="Evidence source is outside the approved project root")
            return open(path, "rb"), str(path), path.stat().st_size

    raise HTTPException(status_code=404, detail="No readable acquired evidence image is available")

def _driver_for_evidence(evidence_id: str, current_user, db):
    evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")
    verify_case_access(evidence.case_id, current_user, db)

    stream, source, size = _open_evidence_stream(evidence, db)
    try:
        driver = identify_filesystem(stream, size)
    except Exception:
        stream.close()
        raise
    if driver is None:
        stream.close()
        raise HTTPException(status_code=400, detail="Unsupported or unrecognized filesystem. NTFS is currently supported.")
    return evidence, driver, stream, source

@router.get("/{evidence_id}/overview")
def filesystem_overview(
    evidence_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db),
):
    evidence, driver, stream, source = _driver_for_evidence(evidence_id, current_user, db)
    try:
        files = driver.enumerate_files(include_system=True)
        deleted = [f for f in files if f["status"] == "DELETED"]
        system = [f for f in files if f["system_file"]]
        return {
            "evidence_id": evidence.id,
            "source": source,
            "filesystem": driver.get_metadata(),
            "total_mft_entries": len(files),
            "deleted_files": len(deleted),
            "system_files": len(system),
            "deleted_system_files": len([f for f in system if f["status"] == "DELETED"]),
            "forensic_scope": "READ_ONLY",
        }
    finally:
        driver.close()
        stream.close()

@router.get("/{evidence_id}/deleted")
def deleted_files(
    evidence_id: str,
    include_system: bool = True,
    limit: int = Query(500, ge=1, le=5000),
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db),
):
    evidence, driver, stream, source = _driver_for_evidence(evidence_id, current_user, db)
    try:
        entries = driver.find_deleted_entries()
        if not include_system:
            entries = [f for f in entries if not f["system_file"]]
        return {"evidence_id": evidence.id, "count": len(entries), "files": entries[:limit]}
    finally:
        driver.close()
        stream.close()

@router.get("/{evidence_id}/system")
def system_files(
    evidence_id: str,
    include_deleted: bool = True,
    limit: int = Query(500, ge=1, le=5000),
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db),
):
    evidence, driver, stream, source = _driver_for_evidence(evidence_id, current_user, db)
    try:
        entries = driver.find_system_files(include_deleted=include_deleted)
        return {"evidence_id": evidence.id, "count": len(entries), "files": entries[:limit]}
    finally:
        driver.close()
        stream.close()
