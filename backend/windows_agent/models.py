from pydantic import BaseModel
from typing import Optional

class DeviceIdentitySnapshot(BaseModel):
    serial_number: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    capacity: Optional[int] = None
    bus_type: Optional[str] = None
    physical_disk_identity: Optional[str] = None
    device_number: Optional[str] = None

def compare_device_identity(snapshot_a: DeviceIdentitySnapshot, snapshot_b: DeviceIdentitySnapshot) -> str:
    # Minimum requirement for a confident match: matching serial OR matching (model + capacity + bus)
    
    if snapshot_a.serial_number and snapshot_b.serial_number:
        if snapshot_a.serial_number == snapshot_b.serial_number:
            return "STRONG_MATCH"
        else:
            return "MISMATCH"

    if snapshot_a.physical_disk_identity and snapshot_b.physical_disk_identity:
        if snapshot_a.physical_disk_identity == snapshot_b.physical_disk_identity:
             # Even with physical identity, without serial we consider it composite
             pass
        else:
             return "MISMATCH"

    # If no serial number on both, fallback to model, capacity, bus_type combination
    if snapshot_a.model and snapshot_b.model and \
       snapshot_a.capacity and snapshot_b.capacity:
       
       if snapshot_a.model == snapshot_b.model and snapshot_a.capacity == snapshot_b.capacity:
           if snapshot_a.bus_type and snapshot_b.bus_type and snapshot_a.bus_type != snapshot_b.bus_type:
               return "MISMATCH"
           return "COMPOSITE_MATCH"
       else:
           return "MISMATCH"
           
    return "INSUFFICIENT_DATA"
