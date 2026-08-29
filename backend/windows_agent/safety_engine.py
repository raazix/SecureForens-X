from typing import Dict, Any
from enum import Enum
from .models import DeviceIdentitySnapshot, compare_device_identity

class ExecutionMode:
    DEMO_MODE = "DEMO_MODE"
    ANALYSIS_MODE = "ANALYSIS_MODE"
    INVENTORY_MODE = "INVENTORY_MODE"
    HARDWARE_SANITIZATION_MODE = "HARDWARE_SANITIZATION_MODE"

class SafetyEngine:
    def __init__(self):
        pass

    def evaluate_device_risk(self, device_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Deterministically evaluates the safety risk of a storage device.
        """
        reasons = []
        is_critical = False
        is_unknown = False
        
        # Check system criticality
        if "C:" in device_data.get("drive_letters", []):
            is_critical = True
            reasons.append("Contains the Windows C: drive (Active System Disk)")
            
        if device_data.get("has_system_volume"):
            is_critical = True
            reasons.append("Contains a Windows system volume")
            
        if device_data.get("has_efi_partition") or device_data.get("has_recovery_partition"):
            is_critical = True
            reasons.append("Contains EFI or Recovery boot partitions")

        # Check identification quality
        if not device_data.get("serial_number") and not device_data.get("model"):
            is_unknown = True
            reasons.append("Insufficient device identity information")

        risk_level = "LOW"
        if is_critical:
            risk_level = "CRITICAL"
        elif is_unknown:
            risk_level = "UNKNOWN"
        elif not device_data.get("removable"):
            risk_level = "MEDIUM"
            reasons.append("Internal non-removable fixed disk")
        else:
            reasons.append("External removable device with no detected system volume")
            
        if not reasons:
            reasons.append("Standard device evaluation complete")

        # Expose safety flags explicitly
        safety_flags = {
            "is_system_disk": is_critical,
            "is_boot_disk": device_data.get("has_efi_partition", False) or device_data.get("has_system_volume", False),
            "has_system_volume": device_data.get("has_system_volume", False),
            "has_efi_partition": device_data.get("has_efi_partition", False),
            "has_recovery_partition": device_data.get("has_recovery_partition", False),
            "is_removable": device_data.get("removable", False),
            "is_offline": device_data.get("is_offline", False),
            "is_safe_for_demo": risk_level == "LOW"
        }
            
        return {
            "risk_level": risk_level,
            "reason": " | ".join(reasons),
            "safety_flags": safety_flags
        }

class SafetyGate:
    @staticmethod
    def evaluate(device_metadata: Dict[str, Any], operation_mode: str, identity_match_result: str = None) -> Dict[str, Any]:
        engine = SafetyEngine()
        eval_result = engine.evaluate_device_risk(device_metadata)
        risk_level = eval_result["risk_level"]
        flags = eval_result["safety_flags"]
        
        blocking_rules = []
        
        if flags.get("is_system_disk"):
            blocking_rules.append("SYSTEM_DISK")
        if flags.get("is_boot_disk"):
            blocking_rules.append("BOOT_DISK")
        if flags.get("has_system_volume"):
            blocking_rules.append("ACTIVE_SYSTEM_VOLUME")
        if flags.get("has_efi_partition"):
            blocking_rules.append("EFI_PARTITION")
            
        if identity_match_result in ["MISMATCH", "INSUFFICIENT_DATA"]:
            blocking_rules.append("IDENTITY_MISMATCH_OR_INSUFFICIENT")

        if operation_mode == ExecutionMode.HARDWARE_SANITIZATION_MODE:
            from app.core.config import settings
            if not getattr(settings, "HARDWARE_SANITIZATION_ENABLED", False):
                blocking_rules.append("HARDWARE_SANITIZATION_DISABLED")
            
        if operation_mode == ExecutionMode.DEMO_MODE:
            # If demo mode, we need a safe target (e.g. removable or low risk)
            if risk_level == "CRITICAL":
                blocking_rules.append("DEMO_MODE_REQUIRES_NON_CRITICAL_TARGET")

        allowed = len(blocking_rules) == 0
        
        return {
            "allowed": allowed,
            "risk_level": risk_level,
            "reason": " | ".join(blocking_rules) if blocking_rules else "SAFE",
            "blocking_rules": blocking_rules
        }
