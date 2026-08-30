from pathlib import Path
from typing import Tuple

def is_safe_evidence_path(path_str: str, project_root: Path) -> Tuple[bool, str]:
    """
    Validates that a given evidence path strictly belongs to the controlled
    demo/evidence directory. Prevents traversal and symlink escapes.
    Returns (is_safe, error_message)
    """
    try:
        evidence_root = (project_root / "demo" / "evidence").resolve()
        acquisitions_root = (project_root / "demo" / "acquisitions").resolve()
        target = Path(path_str)
        if not target.is_absolute():
            target = project_root / target
        target = target.resolve()
        
        # Verify it's within the allowed root
        is_in_evidence = str(target).lower().startswith(str(evidence_root).lower())
        is_in_acquisitions = str(target).lower().startswith(str(acquisitions_root).lower())
        
        if not (is_in_evidence or is_in_acquisitions):
            return False, "Path is outside the controlled demo/evidence or demo/acquisitions root."
            
        # Optional: block any known dangerous system paths explicitly
        forbidden_prefixes = [
            str(Path("C:\\Windows").resolve()).lower(),
            str(Path("C:\\Program Files").resolve()).lower()
        ]
        
        for fp in forbidden_prefixes:
            if str(target).lower().startswith(fp):
                return False, "Path matches a forbidden system directory."
                
        if not target.exists():
            return False, "Evidence target does not exist."
            
        return True, ""
        
    except Exception as e:
        return False, f"Path validation error: {str(e)}"
