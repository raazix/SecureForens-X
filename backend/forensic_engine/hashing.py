import hashlib
from pathlib import Path

def calculate_sha256(path_str: str) -> str:
    """
    Calculates the SHA-256 hash of a file efficiently using streaming.
    Only read access is used.
    """
    target = Path(path_str).resolve()
    if not target.exists() or not target.is_file():
        return None
        
    sha256 = hashlib.sha256()
    with open(target, 'rb') as f:
        # Read in 64KB chunks to avoid huge memory spikes
        for chunk in iter(lambda: f.read(65536), b""):
            sha256.update(chunk)
            
    return sha256.hexdigest()

def calculate_directory_sha256(path_str: str) -> str:
    """
    Deterministically calculate a hash for a directory's contents.
    (Simplified for Phase 7 prototype)
    """
    target = Path(path_str).resolve()
    if not target.exists() or not target.is_dir():
        return None
        
    import os
    sha256 = hashlib.sha256()
    
    # Sort files to ensure deterministic hashing
    all_files = []
    for root, _, files in os.walk(target):
        for name in files:
            p = Path(root) / name
            if not p.is_symlink():
                all_files.append(str(p.relative_to(target)))
                
    all_files.sort()
    for rel_path in all_files:
        full_path = target / rel_path
        sha256.update(rel_path.encode('utf-8'))
        with open(full_path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b""):
                sha256.update(chunk)
                
    return sha256.hexdigest()
