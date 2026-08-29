from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from typing import Optional, List
import jwt
import bcrypt

from app.database import get_db
from app.models import User, OrganizationMembership, ForensicCase
from app.core.config import settings

# Use auto_error=False so we can fall back to local mode gracefully if no header is provided
security = HTTPBearer(auto_error=False)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> User:
    if not getattr(settings, "AUTH_ENABLED", False):
        demo_user = db.query(User).filter(User.username == "demo").first()
        if demo_user:
            return demo_user
        raise HTTPException(status_code=401, detail="Auth disabled but demo user not found")

    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")

    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Could not validate credentials")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Inactive user")
    return user

def get_user_memberships(user: User, db: Session):
    return db.query(OrganizationMembership).filter(OrganizationMembership.user_id == user.id).all()

def get_current_user_with_org(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Attach a default organization_id to the user object for convenience based on primary membership
    memberships = get_user_memberships(user, db)
    if not memberships:
        raise HTTPException(status_code=403, detail="User belongs to no organization")
    
    # Just take the first one for this demo architecture
    user.organization_id = memberships[0].organization_id
    user.role = memberships[0].role
    return user

def require_role(allowed_roles: List[str]):
    def role_checker(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
        if not getattr(settings, "AUTH_ENABLED", False):
            return user
            
        memberships = get_user_memberships(user, db)
        user_roles = [m.role for m in memberships]
        
        if not any(role in allowed_roles for role in user_roles):
            raise HTTPException(status_code=403, detail="Role permission denied")
        return user
    return role_checker

def verify_case_access(case_id: str, user: User, db: Session) -> ForensicCase:
    case = db.query(ForensicCase).filter(
        (ForensicCase.id == case_id) | (ForensicCase.case_id == case_id)
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
        
    if getattr(settings, "AUTH_ENABLED", False):
        membership = db.query(OrganizationMembership).filter(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.organization_id == case.organization_id
        ).first()
        
        if not membership:
            raise HTTPException(status_code=404, detail="Case not found")
            
    return case

def create_agent_token(agent_id: str, org_id: str) -> str:
    """Generate a short-lived token for an authenticated agent."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=60) # Short-lived session
    to_encode = {
        "sub": agent_id,
        "type": "agent",
        "org": org_id,
        "exp": expire
    }
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def get_authenticated_agent(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    """Validates the authenticated agent context (Phase 26 Challenge/Response or API_TOKEN fallback)."""
    if not getattr(settings, "AUTH_ENABLED", False):
        # Demo fallback: just get the first synthetic agent if auth is disabled
        from app.models import Agent
        agent = db.query(Agent).filter(Agent.agent_name == "Synthetic Test Agent").first()
        if agent:
            return agent
        raise HTTPException(status_code=401, detail="Auth disabled but demo agent not found")

    if not credentials:
        raise HTTPException(status_code=401, detail="Agent not authenticated")

    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        agent_id: str = payload.get("sub")
        token_type: str = payload.get("type")
        
        if not agent_id or token_type != "agent":
            raise HTTPException(status_code=401, detail="Invalid agent token")
            
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Agent token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid agent credentials")
    
    from app.models import Agent
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    
    if agent is None:
        raise HTTPException(status_code=401, detail="Agent not found")
        
    if agent.credential_status != "ACTIVE":
        raise HTTPException(status_code=403, detail=f"Agent credential status is {agent.credential_status}")
        
    if agent.status not in ["ONLINE", "OFFLINE"]:
        raise HTTPException(status_code=403, detail="Agent is disabled")
        
    return agent

