from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app import models
from app.schemas import RecoveredFileResponse

router = APIRouter()

@router.get("", response_model=List[RecoveredFileResponse])
def list_recovered_files(
    scan_job_id: Optional[str] = None,
    case_id: Optional[str] = None,
    file_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    query = db.query(models.RecoveredFile)
    if scan_job_id:
        query = query.filter(models.RecoveredFile.scan_job_id == scan_job_id)
    if case_id:
        query = query.filter(models.RecoveredFile.case_id == case_id)
    if file_type:
        query = query.filter(models.RecoveredFile.file_type == file_type)
    
    offset = (page - 1) * page_size
    files = query.offset(offset).limit(page_size).all()
    return files

@router.get("/{recovered_file_id}", response_model=RecoveredFileResponse)
def get_recovered_file(recovered_file_id: str, db: Session = Depends(get_db)):
    file = db.query(models.RecoveredFile).filter(models.RecoveredFile.id == recovered_file_id).first()
    if not file:
        raise HTTPException(status_code=404, detail="Recovered file not found")
    return file
