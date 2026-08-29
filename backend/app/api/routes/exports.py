from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks, Response, status
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid

from app.database import get_db
from app import models, schemas
from app.core.auth import require_role, verify_case_access, get_current_user_with_org
from audit import append_event
from worker.export_tasks import generate_case_export
from storage import get_storage_provider

router = APIRouter()

@router.post("/cases/{case_id}/exports", status_code=status.HTTP_202_ACCEPTED, response_model=schemas.export.CaseExportResponse)
def create_export(
    case_id: str,
    payload: schemas.export.CaseExportCreate,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    case = verify_case_access(case_id, current_user, db)
    
    export_id = str(uuid.uuid4())
    
    new_export = models.CaseExport(
        id=export_id,
        case_id=case_id,
        organization_id=case.organization_id,
        requested_by=current_user.id,
        status="QUEUED"
    )
    
    db.add(new_export)
    
    append_event(
        db=db,
        operation_type="SECURITY",
        event_type="CASE_EXPORT_REQUESTED",
        event_data={"export_id": export_id, "case_id": case_id},
        operator=current_user.id,
        case_id=case_id
    )
    
    db.commit()
    db.refresh(new_export)
    
    # Dispatch celery task
    generate_case_export.delay(export_id)
    
    return new_export


@router.get("/cases/{case_id}/exports", response_model=List[schemas.export.CaseExportResponse])
def list_case_exports(
    case_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    verify_case_access(case_id, current_user, db)
    
    exports = db.query(models.CaseExport).filter(models.CaseExport.case_id == case_id).order_by(models.CaseExport.created_at.desc()).all()
    return exports


@router.get("/exports/{export_id}", response_model=schemas.export.CaseExportResponse)
def get_export_status(
    export_id: str,
    current_user: models.User = Depends(get_current_user_with_org),
    db: Session = Depends(get_db)
):
    export_job = db.query(models.CaseExport).filter(models.CaseExport.id == export_id).first()
    if not export_job:
        raise HTTPException(status_code=404, detail="Export not found")
        
    verify_case_access(export_job.case_id, current_user, db)
    return export_job


@router.get("/exports/{export_id}/download")
def download_export(
    export_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    export_job = db.query(models.CaseExport).filter(models.CaseExport.id == export_id).first()
    if not export_job:
        raise HTTPException(status_code=404, detail="Export not found")
        
    verify_case_access(export_job.case_id, current_user, db)
    
    if export_job.status != "COMPLETED":
        raise HTTPException(status_code=400, detail="Export is not completed yet")
        
    if not export_job.package_key:
        raise HTTPException(status_code=500, detail="Export package key is missing")

    provider = get_storage_provider()
    
    # We shouldn't stream large files via FastAPI in production normally, but we will return the streaming response
    try:
        iterator = provider.get(export_job.package_key)
        
        append_event(
            db=db,
            operation_type="SECURITY",
            event_type="CASE_EXPORT_DOWNLOAD",
            event_data={"export_id": export_id, "package_key": export_job.package_key},
            operator=current_user.id,
            case_id=export_job.case_id
        )
        db.commit()
        
        from fastapi.responses import StreamingResponse
        return StreamingResponse(
            iterator, 
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename=case-export-{export_job.case_id}.zip"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Storage retrieval failed: {str(e)}")


@router.get("/exports/{export_id}/verify", response_model=schemas.export.CaseExportVerifyResponse)
def verify_export(
    export_id: str,
    current_user: models.User = Depends(require_role(["ADMIN", "INVESTIGATOR", "REVIEWER", "AUDITOR"])),
    db: Session = Depends(get_db)
):
    export_job = db.query(models.CaseExport).filter(models.CaseExport.id == export_id).first()
    if not export_job:
        raise HTTPException(status_code=404, detail="Export not found")
        
    verify_case_access(export_job.case_id, current_user, db)
    
    if export_job.status != "COMPLETED":
        raise HTTPException(status_code=400, detail="Export is not completed yet")
        
    if not export_job.package_key:
        raise HTTPException(status_code=500, detail="Export package key is missing")

    provider = get_storage_provider()
    
    try:
        verify_meta = provider.verify(
            storage_key=export_job.package_key,
            expected_size=export_job.package_size,
            expected_sha256=export_job.package_sha256
        )
        if verify_meta.get("verified"):
            return schemas.export.CaseExportVerifyResponse(
                export_id=export_id,
                status="COMPLETED",
                is_valid=True,
                details="Export package matches expected hashes on storage provider."
            )
        else:
            append_event(
                db=db,
                operation_type="SECURITY",
                event_type="CASE_EXPORT_VERIFICATION_FAILED",
                event_data={"export_id": export_id, "reason": "Hash mismatch"},
                operator=current_user.id,
                case_id=export_job.case_id
            )
            db.commit()
            return schemas.export.CaseExportVerifyResponse(
                export_id=export_id,
                status="FAILED",
                is_valid=False,
                details="Export package hash mismatch."
            )
            
    except Exception as e:
        return schemas.export.CaseExportVerifyResponse(
            export_id=export_id,
            status="ERROR",
            is_valid=False,
            details=f"Verification process encountered error: {str(e)}"
        )
