from typing import List, Dict, Any, Optional, BinaryIO

class FilesystemDriver:
    """
    Abstract interface for filesystem parsing drivers.
    """
    def __init__(self, file_obj: BinaryIO, image_size: int):
        self.file_obj = file_obj
        self.image_size = image_size
        
    def identify(self) -> bool:
        """Returns True if the filesystem is identified as this driver's type."""
        raise NotImplementedError
        
    def get_metadata(self) -> Dict[str, Any]:
        """Returns basic filesystem metadata (cluster size, total size, volume name, etc)."""
        raise NotImplementedError
        
    def enumerate_files(self) -> List[Dict[str, Any]]:
        """Returns a list of all active and deleted files."""
        raise NotImplementedError
        
    def find_deleted_entries(self) -> List[Dict[str, Any]]:
        """Returns specifically deleted file entries."""
        raise NotImplementedError
        
    def get_file_extents(self, file_reference: Any) -> List[Dict[str, Any]]:
        """Returns the data runs/extents for a specific file reference."""
        raise NotImplementedError
        
    def read_file(self, file_reference: Any) -> bytes:
        """Reads the content of a file given its reference."""
        raise NotImplementedError
        
    def close(self):
        """Releases resources."""
        pass
