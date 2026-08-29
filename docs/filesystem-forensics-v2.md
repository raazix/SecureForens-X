# Filesystem Forensics V2

## Overview
SecureForens-X V2 will evolve from purely raw fragment carving to **filesystem-aware analysis**. This enables the recovery of complex, fragmented files and original metadata (names, timestamps, permissions) that cannot be reconstructed from raw data alone.

## Supported Filesystems (P0)
1. **NTFS** (Windows primary)
2. **FAT32 / exFAT** (Removable media)
3. **EXT4** (Linux primary)

## Metadata Sources
- **NTFS:** Master File Table (MFT), `$LogFile`, `$UsnJrnl`.
- **FAT:** File Allocation Table, Directory Entries.
- **EXT4:** Inodes, Superblocks, Journal.

## Parser Strategy
The platform will abstract filesystem parsing into an interchangeable `FilesystemDriver` interface:
```python
class FilesystemDriver:
    def detect_filesystem(self, stream) -> bool: pass
    def list_directory(self, path) -> List[FileEntry]: pass
    def read_file_allocation(self, inode_or_record) -> List[Extent]: pass
    def recover_deleted_entries(self) -> List[FileEntry]: pass
```

## Fragment Strategy
1. **Logical Reconstruction:** Use the filesystem metadata (MFT runs, FAT clusters) to extract logically contiguous files, even if physically fragmented on disk.
2. **Slack Space Carving:** Identify unallocated clusters (drive free space) and file slack space, and route ONLY these sectors to the raw signature scanner.
3. **Hybrid Verification:** Files recovered via filesystem metadata are piped through the same format-specific `ArtifactParser` (e.g., JPEG, PDF) used for raw carving to verify structural integrity (detecting corruption or partial overwrites).

## Safety Model
All filesystem parsing will be strictly **read-only**. We will rely on pure Python implementations (like `pytsk3` or a custom parser) against the acquired immutable evidence image. No OS-level mounting will occur to prevent accidental metadata modification or malware execution.
