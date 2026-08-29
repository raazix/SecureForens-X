from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import uuid

from app.database import get_db
from app import models
from app.schemas import SanitizationJobCreate, SanitizationJobResponse
from windows_agent import WindowsDeviceInventory, SafetyGate, ExecutionMode, DeviceIdentitySnapshot, compare_device_identity
from windows_agent.hardware_sanitizer import HardwareSanitizer

router = APIRouter()

@router.post("", response_model=SanitizationJobResponse)
def create_sanitization_job(job: SanitizationJobCreate, db: Session = Depends(get_db)):
    device = db.query(models.Device).filter(models.Device.id == job.device_id).first()
    if not device:
        raise HTTPException(status_code=422, detail="device_id does not exist")

    # Capture Snapshot A (rediscover device)
    inventory = WindowsDeviceInventory()
    discovered_devices = inventory.discover_devices()
    
    target_dev_data = None
    for dev_data in discovered_devices:
        if dev_data.get("physical_disk_identity") == device.physical_disk_identity:
            target_dev_data = dev_data
            break
            
    if not target_dev_data:
        raise HTTPException(status_code=422, detail="Device is disconnected or cannot be verified.")

    snapshot_a = DeviceIdentitySnapshot(
        serial_number=target_dev_data.get("serial_number"),
        model=target_dev_data.get("model"),
        manufacturer=target_dev_data.get("manufacturer"),
        capacity=target_dev_data.get("capacity"),
        bus_type=target_dev_data.get("bus_type"),
        physical_disk_identity=target_dev_data.get("physical_disk_identity"),
        device_number=target_dev_data.get("device_number")
    )
    
    execution_mode = job.execution_mode or ExecutionMode.DEMO_MODE
    
    safety_eval = SafetyGate.evaluate(target_dev_data, execution_mode)

    db_job = models.SanitizationJob(**job.model_dump(exclude_unset=True))
    db_job.execution_mode = execution_mode
    db_job.snapshot_a = snapshot_a.model_dump()
    
    if safety_eval["allowed"]:
        db_job.operation_status = "AWAITING_CONFIRMATION"
    else:
        db_job.operation_status = "BLOCKED"
        db_job.error_reason = safety_eval["reason"]

    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    return db_job

@router.get("", response_model=List[SanitizationJobResponse])
def list_sanitization_jobs(
    device_id: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    query = db.query(models.SanitizationJob)
    if device_id:
        query = query.filter(models.SanitizationJob.device_id == device_id)
    if status:
        query = query.filter(models.SanitizationJob.operation_status == status)
    
    offset = (page - 1) * page_size
    jobs = query.offset(offset).limit(page_size).all()
    return jobs

@router.get("/{job_id}", response_model=SanitizationJobResponse)
def get_sanitization_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(models.SanitizationJob).filter(models.SanitizationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Sanitization job not found")
    return job

@router.post("/{job_id}/preflight")
def preflight_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(models.SanitizationJob).filter(models.SanitizationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Sanitization job not found")
        
    device = db.query(models.Device).filter(models.Device.id == job.device_id).first()

    # Rediscover for Snapshot B
    inventory = WindowsDeviceInventory()
    discovered_devices = inventory.discover_devices()
    
    target_dev_data = None
    for dev_data in discovered_devices:
        if dev_data.get("physical_disk_identity") == device.physical_disk_identity:
            target_dev_data = dev_data
            break
            
    if not target_dev_data:
        job.operation_status = "DEVICE_DISCONNECTED"
        job.error_reason = "Device not found during preflight."
        db.commit()
        return {
            "allowed": False,
            "status": "DEVICE_DISCONNECTED",
            "reason": job.error_reason
        }

    snapshot_b = DeviceIdentitySnapshot(
        serial_number=target_dev_data.get("serial_number"),
        model=target_dev_data.get("model"),
        manufacturer=target_dev_data.get("manufacturer"),
        capacity=target_dev_data.get("capacity"),
        bus_type=target_dev_data.get("bus_type"),
        physical_disk_identity=target_dev_data.get("physical_disk_identity"),
        device_number=target_dev_data.get("device_number")
    )
    
    snapshot_a = DeviceIdentitySnapshot(**job.snapshot_a) if job.snapshot_a else None
    
    if snapshot_a:
        identity_result = compare_device_identity(snapshot_a, snapshot_b)
    else:
        identity_result = "INSUFFICIENT_DATA"

    job.snapshot_b = snapshot_b.model_dump()
    job.identity_match_result = True if identity_result in ["STRONG_MATCH", "COMPOSITE_MATCH"] else False
    
    safety_eval = SafetyGate.evaluate(target_dev_data, job.execution_mode, identity_match_result=identity_result)
    
    if safety_eval["allowed"]:
        job.operation_status = "IDENTITY_RECHECKING"
        db.commit()
        return {
            "snapshot_a": snapshot_a.model_dump() if snapshot_a else None,
            "snapshot_b": snapshot_b.model_dump(),
            "identity_result": identity_result,
            "safety_result": "SAFE",
            "allowed": True
        }
    else:
        job.operation_status = "IDENTITY_MISMATCH" if identity_result in ["MISMATCH", "INSUFFICIENT_DATA"] else "BLOCKED"
        job.error_reason = safety_eval["reason"]
        db.commit()
        return {
            "snapshot_a": snapshot_a.model_dump() if snapshot_a else None,
            "snapshot_b": snapshot_b.model_dump(),
            "identity_result": identity_result,
            "safety_result": safety_eval["reason"],
            "allowed": False,
            "status": job.operation_status
        }

@router.post("/{job_id}/execute")
def execute_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(models.SanitizationJob).filter(models.SanitizationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Sanitization job not found")
        
    if job.operation_status not in ["IDENTITY_RECHECKING", "AWAITING_CONFIRMATION"]:
        raise HTTPException(status_code=400, detail="Job is not in a valid state for execution.")
        
    if job.execution_mode == ExecutionMode.DEMO_MODE:
        # In demo mode, we simulate the completion immediately without hardware interaction
        job.operation_status = "COMPLETED"
        job.assurance_status = "SIMULATED_DEMO_COMPLETED"
        job.completed_at = datetime.utcnow()
        db.commit()
        
        return {
            "status": "COMPLETED",
            "message": "DEMO EXECUTION COMPLETED (Simulated)"
        }
    elif job.execution_mode == ExecutionMode.HARDWARE_SANITIZATION_MODE:
        from app.core.config import settings
        if getattr(settings, "HARDWARE_SANITIZATION_ENABLED", False) is False:
            raise HTTPException(status_code=400, detail="Hardware sanitization is disabled by configuration.")
            
        device = db.query(models.Device).filter(models.Device.id == job.device_id).first()
        
        inventory = WindowsDeviceInventory()
        discovered_devices = inventory.discover_devices()
        target_dev_data = None
        for dev_data in discovered_devices:
            if dev_data.get("physical_disk_identity") == device.physical_disk_identity:
                target_dev_data = dev_data
                break
                
        if not target_dev_data:
            raise HTTPException(status_code=400, detail="Device not found during execution.")
            
        safety_eval = SafetyGate.evaluate(target_dev_data, job.execution_mode)
        if not safety_eval["allowed"]:
            raise HTTPException(status_code=400, detail=f"Safety checks failed: {safety_eval['reason']}")
            
        device_path = target_dev_data.get("device_number")
        if device_path is None:
            raise HTTPException(status_code=400, detail="Unable to determine device number for hardware wipe.")
            
        result = HardwareSanitizer.secure_erase(str(device_path), safety_eval.get("safety_flags", {}))
        
        if result["success"]:
            job.operation_status = "COMPLETED"
            job.actual_method = result["method"]
            job.assurance_status = "PURGE"
            job.completed_at = datetime.utcnow()
            db.commit()
            return {
                "status": "COMPLETED",
                "message": result["output"]
            }
        else:
            job.operation_status = "FAILED"
            job.error_reason = result.get("reason", "Unknown error")
            db.commit()
            raise HTTPException(status_code=500, detail=f"Hardware sanitization failed: {job.error_reason}")
    else:
        raise HTTPException(status_code=400, detail="Unsupported execution mode.")
