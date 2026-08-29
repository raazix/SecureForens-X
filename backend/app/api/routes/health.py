from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import get_db

router = APIRouter()

@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db_status = "error"
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as e:
        db_status = "error: db disconnected"

    return {
        "status": "ok",
        "service": "SecureForens-X API",
        "phase": "3",
        "database": db_status
    }

@router.get("/api/health")
def api_health(db: Session = Depends(get_db)):
    return health_check(db)
