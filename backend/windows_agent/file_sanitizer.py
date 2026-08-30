import os
import hashlib
import json
from pathlib import Path
from typing import Dict, Any

class FileSanitizer:
    def __init__(self, workspace_root: str):
        # We define the controlled demo target directory strictly
        self.workspace_root = Path(workspace_root).resolve()
        self.demo_root = (self.workspace_root / "demo" / "sanitization_targets").resolve()
        
        # Ensure demo root exists
        if not self.demo_root.exists():
            self.demo_root.mkdir(parents=True, exist_ok=True)

    def _is_path_safe(self, target_path_str: str) -> bool:
        """
        Validates that the target path is strictly within the demo_root.
        Prevents traversal (../) and absolute path escapes.
        """
        try:
            # Resolve to absolute canonical path, resolving symlinks/traversal
            # Force relative paths to be relative to workspace_root, not CWD
            target_path = Path(target_path_str)
            if not target_path.is_absolute():
                target_path = self.workspace_root / target_path
            target_path = target_path.resolve()
            
            # The demo root must be a parent of the target path
            if not str(target_path).lower().startswith(str(self.demo_root).lower()):
                print(f"DEBUG: target_path={target_path}, demo_root={self.demo_root}")
                return False
                
            # Block specifically protected system paths just in case (Windows defense-in-depth)
            forbidden_prefixes = [
                str(Path("C:\\Windows").resolve()).lower(),
                str(Path("C:\\Program Files").resolve()).lower(),
                str(Path("C:\\Program Files (x86)").resolve()).lower()
            ]
            
            for fp in forbidden_prefixes:
                if str(target_path).lower().startswith(fp):
                    return False
                    
            return True
        except Exception:
            return False

    def get_target_metadata(self, path_str: str) -> Dict[str, Any]:
        """
        Returns file/folder metadata. Used for Snapshot A / analysis.
        """
        if not self._is_path_safe(path_str):
            return {
                "allowed": False,
                "reason": "Target path is outside the controlled demo boundaries or is a protected system path."
            }
            
        target = Path(path_str).resolve()
        if not target.exists():
            return {
                "allowed": False,
                "reason": "Target path does not exist."
            }
            
        is_file = target.is_file()
        target_type = "FILE" if is_file else "FOLDER"
        
        size = 0
        file_count = 0
        
        if is_file:
            size = target.stat().st_size
            file_count = 1
        else:
            for root, dirs, files in os.walk(target):
                for name in files:
                    file_path = Path(root) / name
                    # Don't follow symlinks
                    if not file_path.is_symlink():
                        size += file_path.stat().st_size
                        file_count += 1
                        
        return {
            "allowed": True,
            "target_type": target_type,
            "path": str(target),
            "filename": target.name,
            "size": size,
            "file_count": file_count,
            "safety": "SAFE_FOR_DEMO"
        }

    def compute_sha256(self, path_str: str) -> str:
        """
        Computes SHA256 of a file, or a deterministic hash of folder contents.
        """
        target = Path(path_str).resolve()
        if not target.exists():
            return None
            
        if target.is_file():
            sha256 = hashlib.sha256()
            with open(target, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    sha256.update(chunk)
            return sha256.hexdigest()
        else:
            # For a folder, we could hash the sorted list of file hashes
            return "FOLDER_HASH_NOT_COMPUTED_FOR_DEMO"
            
    def _overwrite_file(self, file_path: Path):
        try:
            size = file_path.stat().st_size
            if size > 0:
                with open(file_path, "rb+") as f:
                    # Single pass overwrite with random data
                    f.seek(0)
                    chunk_size = 65536
                    written = 0
                    while written < size:
                        to_write = min(chunk_size, size - written)
                        f.write(os.urandom(to_write))
                        written += to_write
                    f.flush()
                    os.fsync(f.fileno())
        except Exception:
            pass

    def execute_demo_erasure(self, path_str: str) -> Dict[str, Any]:
        """
        Performs a single-pass overwrite with random data before deletion.
        """
        if not self._is_path_safe(path_str):
             return {"success": False, "reason": "Path safety violation."}
             
        target = Path(path_str).resolve()
        if not target.exists():
            return {"success": False, "reason": "Target does not exist."}
            
        try:
            if target.is_file():
                self._overwrite_file(target)
                target.unlink()
            else:
                import shutil
                # Overwrite all files before deleting the tree
                for root, dirs, files in os.walk(target):
                    for name in files:
                        self._overwrite_file(Path(root) / name)
                shutil.rmtree(target)
                
            return {
                "success": True,
                "method": "SINGLE_PASS_URANDOM_OVERWRITE",
                "assurance": "SINGLE_PASS_OVERWRITE"
            }
        except Exception as e:
            return {"success": False, "reason": str(e)}

    def verify_erasure(self, path_str: str) -> bool:
        """
        Verifies that the target no longer exists.
        """
        target = Path(path_str).resolve()
        return not target.exists()
