from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app import models, schemas
from app.core.auth import get_current_user_with_org
from audit.chain import append_event
from app.core.auth import require_role
from worker.tasks import acquire_evidence_task
from app.schemas import AcquisitionStartRequest, AcquisitionJobResponse

router = APIRouter()

@router.get("", response_model=List[schemas.AgentResponse])
def get_agents(db: Session = Depends(get_db), current_user = Depends(get_current_user_with_org)):
    # Investigator and up can view agents in their org
    agents = db.query(models.Agent).filter(
        models.Agent.organization_id == current_user.organization_id
    ).all()
    return agents

@router.post("/register", response_model=schemas.AgentResponse)
def register_agent(
    agent_in: schemas.AgentCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user_with_org)
):
    if current_user.role != "ADMIN":
        append_event(db, "SECURITY", "AGENT_ACCESS_DENIED", {"reason": "Insufficient role for registration", "org": current_user.organization_id})
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can register agents")

    new_agent = models.Agent(
        agent_name=agent_in.agent_name,
        agent_version=agent_in.agent_version,
        platform=agent_in.platform,
        capabilities=agent_in.capabilities,
        status=agent_in.status,
        organization_id=current_user.organization_id
    )
    db.add(new_agent)
    db.commit()
    db.refresh(new_agent)
    
    append_event(db, "SYSTEM", "AGENT_REGISTERED", {"agent_id": new_agent.id, "platform": new_agent.platform, "org": current_user.organization_id})
    return new_agent

@router.get("/{agent_id}", response_model=schemas.AgentResponse)
def get_agent(agent_id: str, db: Session = Depends(get_db), current_user = Depends(get_current_user_with_org)):
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id, models.Agent.organization_id == current_user.organization_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent

@router.get("/{agent_id}/devices")
def get_agent_devices(agent_id: str, db: Session = Depends(get_db), current_user = Depends(get_current_user_with_org)):
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id, models.Agent.organization_id == current_user.organization_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
        
    if current_user.role not in ["ADMIN", "INVESTIGATOR"]:
        append_event(db, "SECURITY", "DEVICE_ACCESS_DENIED", {"agent_id": agent_id, "reason": "Insufficient role for discovery", "org": current_user.organization_id})
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role to discover devices")

    append_event(db, "FORENSIC_ANALYSIS", "DEVICE_DISCOVERY_STARTED", {"agent_id": agent_id, "org": current_user.organization_id})
    
    # We load the appropriate agent class. For now, if platform == "synthetic" use SyntheticAgent, else WindowsDeviceAgent
    try:
        if agent.platform == "synthetic":
            from agents.synthetic import SyntheticAgent
            device_agent = SyntheticAgent(agent_id=agent.id)
        elif agent.platform == "Linux":
            from agents.linux import LinuxDeviceAgent
            device_agent = LinuxDeviceAgent(agent_id=agent.id)
        elif agent.platform == "macOS":
            from agents.macos import MacOSDeviceAgent
            device_agent = MacOSDeviceAgent(agent_id=agent.id)
        else:
            from agents.windows import WindowsDeviceAgent
            device_agent = WindowsDeviceAgent(agent_id=agent.id)
            
        devices = device_agent.list_devices()
        
        append_event(db, "FORENSIC_ANALYSIS", "DEVICE_DISCOVERED", {"agent_id": agent_id, "count": len(devices), "org": current_user.organization_id})
        return devices
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to communicate with agent: {str(e)}")


@router.post("/{agent_id}/devices/{device_id}/acquire", response_model=AcquisitionJobResponse, status_code=202)
def acquire_device(
    agent_id: str,
    device_id: str,
    req: AcquisitionStartRequest,
    current_user = Depends(require_role(["ADMIN", "INVESTIGATOR"])),
    db: Session = Depends(get_db)
):
    # Ensure evidence exists
    evidence = db.query(models.Evidence).filter(models.Evidence.id == req.evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    from app.core.auth import verify_case_access
    verify_case_access(evidence.case_id, current_user, db)

    agent = db.query(models.Agent).filter(models.Agent.id == agent_id, models.Agent.organization_id == current_user.organization_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Simple role check already enforced by require_role

    # Instantiate device agent and verify device exists
    try:
        if agent.platform == "synthetic":
            from agents.synthetic import SyntheticAgent
            device_agent = SyntheticAgent(agent_id=agent.id)
        elif agent.platform == "Linux":
            from agents.linux import LinuxDeviceAgent
            device_agent = LinuxDeviceAgent(agent_id=agent.id)
        elif agent.platform == "macOS":
            from agents.macos import MacOSDeviceAgent
            device_agent = MacOSDeviceAgent(agent_id=agent.id)
        else:
            from agents.windows import WindowsDeviceAgent
            device_agent = WindowsDeviceAgent(agent_id=agent.id)

        devices = device_agent.list_devices()
        found = any(d.get("device_id") == device_id for d in devices)
        if not found:
            raise HTTPException(status_code=404, detail="Device not found on agent")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to query agent devices: {e}")

    # Idempotency checks (reuse logic from acquisition.start_acquisition)
    existing_img = db.query(models.EvidenceImage).filter(models.EvidenceImage.evidence_id == evidence.id).first()
    if existing_img:
        raise HTTPException(status_code=400, detail="Evidence already acquired")

    existing_job = db.query(models.AcquisitionJob).filter(
        models.AcquisitionJob.evidence_id == evidence.id,
        models.AcquisitionJob.status.in_(["QUEUED", "RUNNING"])
    ).first()
    if existing_job:
        return existing_job

    operation_id = f"OP-ACQ-{uuid.uuid4().hex[:8]}"
    job = models.AcquisitionJob(
        evidence_id=evidence.id,
        status="QUEUED",
        operation_id=operation_id,
        agent_id=agent_id,
        device_id=device_id
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    acquire_evidence_task.delay(job.id)
    append_event(db, "EVIDENCE_ACQUISITION", "ACQUISITION_JOB_CREATED", {"operation_id": job.operation_id}, case_id=evidence.case_id, device_id=device_id)
    return job

# Phase 26: Machine-to-Machine Authentication Endpoints

@router.post("/{agent_id}/challenge", response_model=schemas.AgentChallengeResponse)
def get_challenge(agent_id: str, db: Session = Depends(get_db)):
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    if agent.credential_status != "ACTIVE":
        append_event(db, "SECURITY", "AGENT_AUTHENTICATION_FAILED", {"agent_id": agent_id, "reason": "Not ACTIVE"})
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Agent credential status is not ACTIVE")
        
    from agents.security import generate_nonce
    nonce = generate_nonce(agent_id)
    return {"nonce": nonce, "expires_in_seconds": 60}

@router.post("/{agent_id}/authenticate", response_model=schemas.AgentAuthenticateResponse)
def authenticate_agent(agent_id: str, req: schemas.AgentAuthenticateRequest, db: Session = Depends(get_db)):
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    if agent.credential_status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Agent credential status is not ACTIVE")
        
    from agents.security import verify_challenge
    is_valid = verify_challenge(agent, req.nonce, req.signature, req.public_key_pem)
    if not is_valid:
        append_event(db, "SECURITY", "AGENT_AUTHENTICATION_FAILED", {"agent_id": agent_id, "org": agent.organization_id})
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication failed")
        
    from sqlalchemy.sql import func
    agent.last_authenticated_at = func.now()
    agent.status = "ONLINE"
    db.commit()
    
    from app.core.auth import create_agent_token
    token = create_agent_token(agent.id, agent.organization_id)
    append_event(db, "SECURITY", "AGENT_AUTHENTICATED", {"agent_id": agent.id, "org": agent.organization_id})
    return {"agent_token": token, "status": "SUCCESS"}

from app.core.auth import get_authenticated_agent

@router.post("/{agent_id}/heartbeat")
def agent_heartbeat(agent_id: str, db: Session = Depends(get_db), current_agent: models.Agent = Depends(get_authenticated_agent)):
    if current_agent.id != agent_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Agent identity mismatch")
        
    from sqlalchemy.sql import func
    current_agent.last_seen = func.now()
    current_agent.status = "ONLINE"
    db.commit()
    append_event(db, "SYSTEM", "AGENT_HEARTBEAT", {"agent_id": agent_id, "org": current_agent.organization_id})
    return {"status": "ALIVE"}

@router.get("/{agent_id}/capabilities", response_model=schemas.AgentCapabilitiesResponse)
def get_capabilities(agent_id: str, db: Session = Depends(get_db), current_agent: models.Agent = Depends(get_authenticated_agent)):
    if current_agent.id != agent_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Agent identity mismatch")
    return {"capabilities": current_agent.capabilities or {}}

# Phase 27: mTLS and Lifecycle Endpoints

from app.schemas import AgentEnrollRequest

@router.post("/{agent_id}/enroll")
def enroll_agent(agent_id: str, req: AgentEnrollRequest, db: Session = Depends(get_db), current_user = Depends(get_current_user_with_org)):
    if current_user.role != "ADMIN":
        append_event(db, "SECURITY", "AGENT_ACCESS_DENIED", {"reason": "Insufficient role for enrollment", "org": current_user.organization_id})
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can enroll agents")
        
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id, models.Agent.organization_id == current_user.organization_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
        
    from dateutil.parser import parse
    agent.certificate_fingerprint = req.certificate_fingerprint
    agent.certificate_serial = req.certificate_serial
    agent.certificate_subject = req.certificate_subject
    agent.certificate_issued_at = parse(req.issued_at)
    agent.certificate_expires_at = parse(req.expires_at)
    agent.certificate_status = "ACTIVE"
    agent.authentication_mode = "MTLS"
    db.commit()
    
    append_event(db, "SECURITY", "AGENT_CERTIFICATE_ISSUED", {"agent_id": agent_id, "org": current_user.organization_id})
    return {"status": "SUCCESS"}

@router.post("/{agent_id}/revoke")
def revoke_agent_cert(agent_id: str, reason: str, db: Session = Depends(get_db), current_user = Depends(get_current_user_with_org)):
    if current_user.role != "ADMIN":
        append_event(db, "SECURITY", "AGENT_ACCESS_DENIED", {"reason": "Insufficient role for revocation", "org": current_user.organization_id})
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can revoke agents")
        
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id, models.Agent.organization_id == current_user.organization_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
        
    from sqlalchemy.sql import func
    agent.certificate_status = "REVOKED"
    agent.credential_status = "REVOKED"
    agent.revocation_reason = reason
    agent.revoked_at = func.now()
    db.commit()
    
    append_event(db, "SECURITY", "AGENT_CERTIFICATE_REVOKED", {"agent_id": agent_id, "reason": reason, "org": current_user.organization_id})
    return {"status": "SUCCESS"}

@router.post("/{agent_id}/rotate-certificate")
def rotate_agent_cert(agent_id: str, req: AgentEnrollRequest, db: Session = Depends(get_db), current_user = Depends(get_current_user_with_org)):
    if current_user.role != "ADMIN":
        append_event(db, "SECURITY", "AGENT_ACCESS_DENIED", {"reason": "Insufficient role for rotation", "org": current_user.organization_id})
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can rotate agents")
        
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id, models.Agent.organization_id == current_user.organization_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
        
    from dateutil.parser import parse
    agent.certificate_fingerprint = req.certificate_fingerprint
    agent.certificate_serial = req.certificate_serial
    agent.certificate_subject = req.certificate_subject
    agent.certificate_issued_at = parse(req.issued_at)
    agent.certificate_expires_at = parse(req.expires_at)
    agent.certificate_status = "ACTIVE"
    agent.credential_status = "ACTIVE"
    agent.revocation_reason = None
    agent.revoked_at = None
    db.commit()
    
    append_event(db, "SECURITY", "AGENT_CERTIFICATE_ROTATED", {"agent_id": agent_id, "org": current_user.organization_id})
    return {"status": "SUCCESS"}

