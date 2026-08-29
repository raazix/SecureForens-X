from fastapi import APIRouter
from app.api.routes import health, devices, cases, evidence, scan_jobs, recovered_files, sanitization_jobs, verification, audit, certificates, file_sanitization

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(devices.router, prefix="/api/devices", tags=["devices"])
api_router.include_router(cases.router, prefix="/api/cases", tags=["cases"])
api_router.include_router(evidence.router, prefix="/api/evidence", tags=["evidence"])
api_router.include_router(scan_jobs.router, prefix="/api/scan-jobs", tags=["scan_jobs"])
api_router.include_router(recovered_files.router, prefix="/api/recovered-files", tags=["recovered_files"])
api_router.include_router(sanitization_jobs.router, prefix="/api/sanitization-jobs", tags=["sanitization_jobs"])
api_router.include_router(file_sanitization.router, prefix="/api/file-sanitization", tags=["file_sanitization"])
api_router.include_router(verification.router, prefix="/api/verification", tags=["verification"])
api_router.include_router(audit.router, prefix="/api/audit", tags=["audit"])
api_router.include_router(certificates.router, prefix="/api/certificates", tags=["certificates"])
