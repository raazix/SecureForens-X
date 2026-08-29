import os
from pathlib import Path
from app.core.exceptions import SecureForensException

# Define allowed root boundaries
ALLOWED_ROOTS = [
    Path(os.path.abspath("demo/evidence")).resolve(),
    Path(os.path.abspath("demo/forensic_output")).resolve(),
    Path(os.path.abspath("demo/sanitization_targets")).resolve(),
    Path(os.path.abspath("demo/certificates")).resolve(),
]

def validate_safe_path(target_path: str) -> str:
    """
    Strictly validates that a path resolves safely within one of the allowed demo roots.
    Prevents path traversal (e.g., ../../../) and arbitrary system access (e.g., C:\\).
    """
    try:
        resolved_path = Path(target_path).resolve()
    except Exception as e:
        raise SecureForensException(
            error_code="UNSAFE_PATH",
            message=f"Path resolution failed: {str(e)}",
            status_code=400
        )
        
    is_safe = False
    for root in ALLOWED_ROOTS:
        # Check if the resolved path is relative to the allowed root (i.e. starts with it)
        try:
            resolved_path.relative_to(root)
            is_safe = True
            break
        except ValueError:
            continue
            
    if not is_safe:
        raise SecureForensException(
            error_code="UNSAFE_PATH",
            message=f"Access denied. Path {target_path} is outside allowed security boundaries.",
            status_code=403
        )
        
    return str(resolved_path)
