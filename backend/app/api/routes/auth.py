from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import List

from app.database import get_db
from app.models import User
from app.core.auth import verify_password, create_access_token, get_current_user, get_user_memberships
from app.core.config import settings
from app.schemas import UserResponse, OrganizationMembershipResponse
from pydantic import BaseModel

router = APIRouter()

class Token(BaseModel):
    access_token: str
    token_type: str

class UserProfileResponse(UserResponse):
    memberships: List[OrganizationMembershipResponse]

@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    if not getattr(settings, "AUTH_ENABLED", False):
        raise HTTPException(status_code=400, detail="Authentication is disabled in Demo Mode")
        
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    if not verify_password(form_data.password, user.password_hash):
        from audit.chain import append_event
        append_event(db, "AUTHENTICATION", "AUTHENTICATION_FAILED", {"username": form_data.username})
        raise HTTPException(status_code=401, detail="Incorrect username or password")
        
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Inactive user")

    access_token = create_access_token(data={"sub": user.username})
    
    from audit.chain import append_event
    append_event(db, "AUTHENTICATION", "USER_AUTHENTICATED", {"user_id": user.id, "username": user.username})
    
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = get_user_memberships(current_user, db)
    return {
        "id": current_user.id,
        "username": current_user.username,
        "display_name": current_user.display_name,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at,
        "memberships": memberships
    }
