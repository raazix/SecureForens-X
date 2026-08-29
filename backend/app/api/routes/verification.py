from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app import models
from app.schemas import VerificationResultResponse

router = APIRouter()

@router.get("", response_model=List[VerificationResultResponse])
def list_verification_results(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    offset = (page - 1) * page_size
    results = db.query(models.VerificationResult).offset(offset).limit(page_size).all()
    return results

@router.get("/{verification_id}", response_model=VerificationResultResponse)
def get_verification_result(verification_id: str, db: Session = Depends(get_db)):
    result = db.query(models.VerificationResult).filter(models.VerificationResult.id == verification_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="Verification result not found")
    return result
