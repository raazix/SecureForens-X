from fastapi import FastAPI, Depends, Request
from fastapi import FastAPI, Depends, Request, APIRouter
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uuid

from app.database import Base, engine, get_db
from app.models import Device, ForensicCase, Evidence, ScanJob, RecoveredFile, SanitizationJob, VerificationResult, AuditLog, Certificate

import queue
import asyncio
from fastapi import WebSocket, WebSocketDisconnect

log_queue = queue.Queue()

def emit_log(message: str):
    log_queue.put(message)

class LogBroadcaster:
    def __init__(self):
        self.active_connections = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def _broadcast(self, message: str):
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception:
                self.disconnect(connection)

log_broadcaster = LogBroadcaster()

async def log_worker():
    while True:
        try:
            while not log_queue.empty():
                msg = log_queue.get_nowait()
                await log_broadcaster._broadcast(msg)
            await asyncio.sleep(0.1)
        except Exception:
            await asyncio.sleep(1)
from app.api.routes import (
    auth,
    cases,
    devices,
    evidence,
    acquisition,
    scan_jobs,
    recovered_files,
    certificates,
    sensitive_operations,
    sanitization_jobs,
    health,
    verification,
    audit,
    storage_policy,
    recovery,
    file_sanitization,
    agents,
    review,
    intelligence,
    exports,
    governance,
    compliance,
    filesystem_forensics
)
from app.core.config import settings
from app.core.logger import logger
from app.core.exceptions import register_exception_handlers

app = FastAPI(title=settings.PROJECT_NAME)
api_router = APIRouter()

# Register central exception handlers
register_exception_handlers(app)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(log_worker())

@app.websocket("/api/ws/logs")
async def websocket_logs(websocket: WebSocket):
    await log_broadcaster.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        log_broadcaster.disconnect(websocket)

# Setup CORS with explicit origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware: Request Correlation & Security Headers
@app.middleware("http")
async def request_middleware(request: Request, call_next):
    # Request Correlation
    operation_id = request.headers.get("X-Request-ID", f"REQ-{uuid.uuid4().hex[:8]}")
    request.state.operation_id = operation_id
    
    # Process Request
    response = await call_next(request)
    
    # Security Headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Request-ID"] = operation_id
    
    return response

# Include routers
from app.api.routes import auth, sensitive_operations

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(devices.router, prefix="/api/devices", tags=["devices"])
app.include_router(cases.router, prefix="/api/cases", tags=["cases"])
app.include_router(evidence.router, prefix="/api/evidence", tags=["evidence"])
app.include_router(acquisition.router, prefix="/api/acquisition", tags=["acquisition"])
app.include_router(scan_jobs.router, prefix="/api/scan-jobs", tags=["scan_jobs"])
app.include_router(file_sanitization.router, prefix="/api/file-sanitization", tags=["file_sanitization"])
from app.api.routes import sanitization_jobs
app.include_router(sanitization_jobs.router, prefix="/api/sanitization-jobs", tags=["sanitization_jobs"])
app.include_router(certificates.router, prefix="/api/certificates", tags=["certificates"])
app.include_router(verification.router, prefix="/api/verification", tags=["verification"])
app.include_router(audit.router, prefix="/api/audit", tags=["audit"])
app.include_router(storage_policy.router, prefix="/api/storage", tags=["storage"])
app.include_router(recovery.router, prefix="/api/recovery", tags=["recovery"])
app.include_router(sensitive_operations.router, prefix="/api/sensitive-operations", tags=["sensitive_operations"])
app.include_router(agents.router, prefix="/api/agents", tags=["agents"])
app.include_router(review.router, prefix="/api/artifacts", tags=["review"])
app.include_router(intelligence.router, prefix="/api/intelligence", tags=["intelligence"])
app.include_router(exports.router, prefix="/api", tags=["exports"])
app.include_router(governance.router, prefix="/api/cases", tags=["governance"])
app.include_router(compliance.router, prefix="/api/compliance", tags=["compliance"])
app.include_router(filesystem_forensics.router, prefix="/api/filesystem-forensics", tags=["filesystem_forensics"])
@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    health_status = {
        "status": "healthy",
        "backend": "UP",
        "database": "UNKNOWN",
        "forensic_engine": "READY",
        "windows_agent": "READY",
        "sanitization": "DEMO_ONLY" if settings.DEMO_MODE else "PRODUCTION",
        "hardware_sanitization": "ENABLED" if settings.HARDWARE_SANITIZATION_ENABLED else "DISABLED"
    }
    
    try:
        db.execute(text("SELECT 1"))
        health_status["database"] = "UP"
        
        # Add agent metrics
        from app.models import Agent
        agents_total = db.query(Agent).count()
        agents_online = db.query(Agent).filter(Agent.status == "ONLINE").count()
        agents_active_auth = db.query(Agent).filter(Agent.credential_status == "ACTIVE").count()
        
        health_status["agents_total"] = agents_total
        health_status["agents_online"] = agents_online
        health_status["agents_active_auth"] = agents_active_auth
        health_status["agent_authentication"] = "ENABLED" if getattr(settings, "AUTH_ENABLED", False) else "DISABLED (DEMO_MODE)"
        
    except Exception as e:
        logger.error(f"Health check failed to connect to database: {str(e)}")
        health_status["status"] = "degraded"
        health_status["database"] = "DOWN"
        
    try:
        from storage import get_storage_provider
        from storage.worm import WORMPolicy
        provider = get_storage_provider()
        test_key = f"health_check/scratch_{uuid.uuid4().hex}.tmp"
        
        # Test put
        def dummy_stream():
            yield b"health_check_data"
            
        provider.put(test_key, dummy_stream())
        
        # Test exists
        if not provider.exists(test_key):
            raise Exception("Exists check failed")
            
        # Test delete
        provider.delete(test_key)
        
        provider_type = "S3" if provider.__class__.__name__ == "S3StorageProvider" else "LOCAL"
        worm_assurance = WORMPolicy.get_assurance_level(provider_type, getattr(settings, "S3_OBJECT_LOCK_ENABLED", False))
        
        health_status["storage"] = "UP"
        health_status["storage_provider"] = provider_type
        health_status["worm_compliance"] = True if worm_assurance != "LOCAL_APPLICATION_IMMUTABLE" else False
        health_status["worm_assurance_level"] = worm_assurance
    except Exception as e:
        logger.error(f"Health check failed storage validation: {str(e)}")
        health_status["status"] = "degraded"
        health_status["storage"] = "DOWN"
        
    return health_status
