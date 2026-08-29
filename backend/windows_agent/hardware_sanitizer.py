import sys
import subprocess
import logging
import os
from typing import Dict, Any

logger = logging.getLogger(__name__)

class HardwareSanitizer:
    @staticmethod
    def secure_erase(device_path: str, safety_flags: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes a hardware-level wipe (or full overwrite) of the specified block device.
        Requires the caller to have validated the device through SafetyGate.
        """
        if safety_flags.get("is_system_disk", True) or safety_flags.get("has_system_volume", True):
            return {"success": False, "reason": "HardwareSanitizer blocked execution: device contains system volumes."}

        logger.warning(f"INITIATING HARDWARE SANITIZATION ON {device_path}")
        
        try:
            if sys.platform == "win32":
                # On Windows, we use diskpart 'clean all' which performs a zero-fill overwrite
                script = f"select disk {device_path}\nclean all\n"
                
                if os.getenv("DANGEROUS_ALLOW_ACTUAL_WIPE", "FALSE").upper() == "TRUE":
                    p = subprocess.Popen(["diskpart"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    stdout, stderr = p.communicate(script)
                    if p.returncode == 0:
                        return {"success": True, "method": "DISKPART_CLEAN_ALL", "output": stdout}
                    else:
                        return {"success": False, "reason": stderr or stdout}
                else:
                    logger.info(f"[SIMULATION] Would have run diskpart clean all on {device_path}")
                    return {"success": True, "method": "SIMULATED_DISKPART_CLEAN_ALL", "output": "Simulation complete. Data zero-filled."}

            else:
                # Linux fallback: 'dd' zero-fill or 'hdparm --security-erase'
                if os.getenv("DANGEROUS_ALLOW_ACTUAL_WIPE", "FALSE").upper() == "TRUE":
                    # For a basic approach that matches "Clear" tier, we use dd for zero-fill:
                    p = subprocess.run(["dd", "if=/dev/zero", f"of={device_path}", "bs=1M", "status=progress"], capture_output=True, text=True)
                    if p.returncode == 0:
                        return {"success": True, "method": "DD_ZERO_FILL", "output": "Zero fill completed"}
                    else:
                        return {"success": False, "reason": p.stderr}
                else:
                    logger.info(f"[SIMULATION] Would have run zero-fill on {device_path}")
                    return {"success": True, "method": "SIMULATED_DD_ZERO_FILL", "output": "Simulation complete. Data zero-filled."}
                    
        except Exception as e:
            return {"success": False, "reason": str(e)}
