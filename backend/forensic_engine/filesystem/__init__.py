from .driver import FilesystemDriver
from .ntfs import NTFSDriver

def identify_filesystem(file_path: str) -> FilesystemDriver:
    """
    Attempts to identify the filesystem and return the appropriate driver.
    Returns None if unsupported or unknown.
    """
    try:
        with open(file_path, 'rb') as f:
            boot_sector = f.read(512)
            
        if len(boot_sector) >= 512:
            # Check NTFS
            if boot_sector[3:11] == b'NTFS    ':
                return NTFSDriver(file_path)
                
    except Exception:
        pass
        
    return None
