from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_db
from app import models
from app.schemas import DeviceCreate, DeviceResponse

router = APIRouter()

@router.post("", response_model=DeviceResponse)
def create_device(device: DeviceCreate, db: Session = Depends(get_db)):
    db_device = models.Device(**device.model_dump())
    db.add(db_device)
    db.commit()
    db.refresh(db_device)
    return db_device

@router.get("", response_model=List[DeviceResponse])
def list_devices(
    serial_number: Optional[str] = None,
    device_type: Optional[str] = None,
    risk_level: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    query = db.query(models.Device)
    if serial_number:
        query = query.filter(models.Device.serial_number == serial_number)
    if device_type:
        query = query.filter(models.Device.device_type == device_type)
    if risk_level:
        query = query.filter(models.Device.risk_level == risk_level)
    
    offset = (page - 1) * page_size
    devices = query.offset(offset).limit(page_size).all()
    return devices

@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(device_id: str, db: Session = Depends(get_db)):
    device = db.query(models.Device).filter(models.Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return device

import uuid
from datetime import datetime
from windows_agent import WindowsDeviceInventory, SafetyEngine, DeviceIdentitySnapshot, compare_device_identity

@router.post("/scan")
def scan_devices(db: Session = Depends(get_db)):
    inventory = WindowsDeviceInventory()
    safety_engine = SafetyEngine()
    
    discovered_devices = inventory.discover_devices()
    response_devices = []
    
    # Pre-fetch existing devices to match identity
    existing_db_devices = db.query(models.Device).all()
    
    for dev_data in discovered_devices:
        safety_eval = safety_engine.evaluate_device_risk(dev_data)
        
        # Build snapshot
        snapshot = DeviceIdentitySnapshot(
            serial_number=dev_data.get("serial_number"),
            model=dev_data.get("model"),
            manufacturer=dev_data.get("manufacturer"),
            capacity=dev_data.get("capacity"),
            bus_type=dev_data.get("bus_type"),
            physical_disk_identity=dev_data.get("physical_disk_identity"),
            device_number=dev_data.get("device_number")
        )
        
        # Identity Matching
        matched_device = None
        for db_dev in existing_db_devices:
            db_snapshot = DeviceIdentitySnapshot(
                serial_number=db_dev.serial_number,
                model=db_dev.model,
                manufacturer=db_dev.manufacturer,
                capacity=db_dev.capacity,
                bus_type=db_dev.bus_type,
                physical_disk_identity=db_dev.physical_disk_identity
            )
            result = compare_device_identity(snapshot, db_snapshot)
            if result == "MATCH":
                matched_device = db_dev
                break
                
        if matched_device:
            # Update existing
            matched_device.last_seen = datetime.utcnow()
            matched_device.risk_level = safety_eval["risk_level"]
            matched_device.physical_disk_identity = dev_data.get("physical_disk_identity")
            # Update other fields...
            matched_device.removable = dev_data.get("removable")
            db_dev = matched_device
        else:
            # Create new
            new_dev = models.Device(
                device_id=f"DEV-{uuid.uuid4().hex[:8]}",
                name=dev_data.get("model", "Unknown Device"),
                manufacturer=dev_data.get("manufacturer"),
                model=dev_data.get("model"),
                serial_number=dev_data.get("serial_number"),
                capacity=dev_data.get("capacity"),
                bus_type=dev_data.get("bus_type"),
                physical_disk_identity=dev_data.get("physical_disk_identity"),
                removable=dev_data.get("removable"),
                system_disk=safety_eval["safety_flags"].get("is_system_disk"),
                boot_disk=safety_eval["safety_flags"].get("is_boot_disk"),
                risk_level=safety_eval["risk_level"]
            )
            db.add(new_dev)
            db_dev = new_dev
            existing_db_devices.append(db_dev) # So next matches in loop can use it
            
        # Append to response
        response_devices.append({
            "device_id": db_dev.device_id,
            "model": dev_data.get("model"),
            "serial": dev_data.get("serial_number"),
            "capacity": dev_data.get("capacity"),
            "bus_type": dev_data.get("bus_type"),
            "is_system_disk": safety_eval["safety_flags"].get("is_system_disk"),
            "risk_level": safety_eval["risk_level"],
            "reason": safety_eval["reason"]
        })
        
    db.commit()
    
    return {
        "scan_id": str(uuid.uuid4()),
        "mode": "INVENTORY_MODE",
        "timestamp": datetime.utcnow().isoformat(),
        "devices": response_devices
    }
