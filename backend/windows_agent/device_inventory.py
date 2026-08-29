import subprocess
import json
from typing import List, Dict, Any

class WindowsDeviceInventory:
    def __init__(self):
        pass

    def run_powershell(self, script_block: str, args: List[str] = None) -> Any:
        try:
            cmd_args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script_block]
            if args:
                cmd_args.extend(args)
                
            process = subprocess.Popen(
                cmd_args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            stdout, stderr = process.communicate()
            if process.returncode != 0:
                print(f"PowerShell error: {stderr}")
                return []
            if not stdout.strip():
                return []
            return json.loads(stdout)
        except Exception as e:
            print(f"Error executing PowerShell: {e}")
            return []

    def get_physical_disks(self) -> List[Dict[str, Any]]:
        # Read-only query for Physical disks
        script = "Get-PhysicalDisk | Select-Object DeviceId, FriendlyName, SerialNumber, Size, BusType, MediaType, OperationalStatus, IsSystem, IsBoot | ConvertTo-Json -Compress"
        result = self.run_powershell(script)
        if isinstance(result, dict):
            return [result]
        return result if isinstance(result, list) else []

    def get_disk_partitions_and_volumes(self, disk_number: str) -> List[Dict[str, Any]]:
        # Fetch partition info and drive letters safely using parameterized script block
        script = "& {param($d) Get-Partition -DiskNumber $d | Select-Object PartitionNumber, DriveLetter, IsSystem, IsHidden, Type | ConvertTo-Json -Compress}"
        result = self.run_powershell(script, ["-d", str(disk_number)])
        if isinstance(result, dict):
            return [result]
        return result if isinstance(result, list) else []

    def get_volume_info(self, drive_letter: str) -> Dict[str, Any]:
        if not drive_letter:
            return {}
        # Fetch volume info safely using parameterized script block
        script = "& {param($dl) Get-Volume -DriveLetter $dl | Select-Object FileSystemType, DriveType | ConvertTo-Json -Compress}"
        result = self.run_powershell(script, ["-dl", str(drive_letter)])
        if isinstance(result, list) and len(result) > 0:
            return result[0]
        elif isinstance(result, dict):
            return result
        return {}

    def discover_devices(self) -> List[Dict[str, Any]]:
        disks = self.get_physical_disks()
        devices = []

        for disk in disks:
            dev_id = str(disk.get("DeviceId", ""))
            serial = disk.get("SerialNumber", "")
            if serial:
                serial = str(serial).strip()
                
            model = disk.get("FriendlyName", "Unknown Device")
            size = disk.get("Size", 0)
            bus_type = disk.get("BusType", "Unknown")
            
            partitions = self.get_disk_partitions_and_volumes(dev_id)
            
            drive_letters = []
            filesystems = []
            is_system_partition = False
            has_efi = False
            has_recovery = False
            
            for part in partitions:
                # Detect system or critical partitions based on Type or IsSystem
                ptype = str(part.get("Type", "")).upper()
                if part.get("IsSystem"):
                    is_system_partition = True
                if "SYSTEM" in ptype or "EFI" in ptype:
                    has_efi = True
                if "RECOVERY" in ptype:
                    has_recovery = True
                    
                dl = part.get("DriveLetter")
                if dl and str(dl).strip() and str(dl).strip() != '\x00':
                    drive_letters.append(f"{dl}:")
                    vol_info = self.get_volume_info(dl)
                    fs = vol_info.get("FileSystemType")
                    if fs:
                        filesystems.append(fs)
                        
            removable = False
            if bus_type.upper() in ["USB", "SD"]:
                removable = True

            devices.append({
                "physical_disk_identity": dev_id,
                "device_number": dev_id,
                "model": model,
                "serial_number": serial if serial else None,
                "capacity": size,
                "bus_type": bus_type,
                "media_type": disk.get("MediaType"),
                "removable": removable,
                "drive_letters": drive_letters,
                "filesystems": filesystems,
                "has_system_volume": is_system_partition,
                "has_efi_partition": has_efi,
                "has_recovery_partition": has_recovery,
                "is_offline": disk.get("OperationalStatus", "") != "OK"
            })
            
        return devices
