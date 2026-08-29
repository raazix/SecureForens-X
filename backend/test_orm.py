from app.database import SessionLocal
from app.models import Device

def run_test():
    db = SessionLocal()
    try:
        print("Creating test device...")
        test_device = Device(
            device_id="TEST-DEV-001",
            name="Test Drive",
            manufacturer="Western Digital",
            model="WD Blue",
            serial_number="WD-WCC6Y4Z",
            capacity=1000204886016
        )
        db.add(test_device)
        db.commit()
        db.refresh(test_device)
        print(f"Created device with internal ID: {test_device.id}")

        print("Reading test device...")
        fetched_device = db.query(Device).filter(Device.device_id == "TEST-DEV-001").first()
        if fetched_device:
            print(f"Read device: {fetched_device.manufacturer} {fetched_device.model} ({fetched_device.capacity} bytes)")

        print("Deleting test device...")
        db.delete(fetched_device)
        db.commit()
        
        deleted_device = db.query(Device).filter(Device.device_id == "TEST-DEV-001").first()
        if deleted_device is None:
            print("Successfully deleted test device.")
            print("ORM test passed.")
        else:
            print("Failed to delete test device.")
    finally:
        db.close()

if __name__ == "__main__":
    run_test()
