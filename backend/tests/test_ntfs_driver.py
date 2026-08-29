import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tempfile
import struct
import pytest
from pathlib import Path

from forensic_engine.filesystem.ntfs import NTFSDriver, NTFSError

@pytest.fixture
def synthetic_ntfs_image():
    # Create a minimal synthetic NTFS image (not a real FS, just structurally valid for parsing)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".bin") as f:
        # Boot sector (512 bytes)
        # OEM ID at offset 3 "NTFS    "
        # bps at 11: 512
        # spc at 13: 8
        # mft_cluster at 48: 2
        # mft_mirror_cluster at 56: 10
        # clusters_per_mft_record at 64: -10 (which means 1024 bytes)
        boot = bytearray(512)
        boot[3:11] = b'NTFS    '
        struct.pack_into('<H', boot, 11, 512)
        struct.pack_into('<B', boot, 13, 8)
        struct.pack_into('<Q', boot, 48, 2)
        struct.pack_into('<Q', boot, 56, 10)
        struct.pack_into('<b', boot, 64, -10)
        f.write(boot)
        
        # padding to cluster 2
        f.write(b'\x00' * ((512 * 8 * 2) - 512))
        
        # MFT cluster (cluster 2 -> offset 8192)
        # Record 0 (just dummy for now)
        f.write(b'\x00' * 1024)
        
        # Record 1
        f.write(b'\x00' * 1024)
        
        # Record 2
        f.write(b'\x00' * 1024)
        
        # Record 3 - Active File with Resident DATA
        rec3 = bytearray(1024)
        rec3[0:4] = b'FILE'
        struct.pack_into('<H', rec3, 20, 56) # attr_ofs
        struct.pack_into('<H', rec3, 22, 1) # flags (in use)
        struct.pack_into('<I', rec3, 24, 256) # used_size
        
        # Attribute: FILE_NAME (0x30)
        struct.pack_into('<I', rec3, 56, 0x30)
        struct.pack_into('<I', rec3, 60, 112) # attr length
        rec3[64] = 0 # resident
        struct.pack_into('<I', rec3, 72, 82) # resident size
        struct.pack_into('<H', rec3, 76, 24) # resident offset (from start of attr)
        # 56 + 24 = 80 (FILE_NAME data)
        rec3[144] = 8 # Name length (8 chars)
        name_bytes = "test.txt".encode('utf-16le')
        rec3[146:146+16] = name_bytes
        
        # Attribute: DATA (0x80) resident
        struct.pack_into('<I', rec3, 168, 0x80)
        struct.pack_into('<I', rec3, 172, 48) # attr length
        rec3[176] = 0 # resident
        struct.pack_into('<I', rec3, 184, 14) # resident size
        struct.pack_into('<H', rec3, 188, 24) # resident ofs
        # 168 + 24 = 192 (DATA)
        rec3[192:192+14] = b'Hello resident'
        
        # Terminate attrs
        struct.pack_into('<I', rec3, 216, 0xFFFFFFFF)
        f.write(rec3)
        
        # Record 4 - Deleted File with Non-Resident DATA runlist
        rec4 = bytearray(1024)
        rec4[0:4] = b'FILE'
        struct.pack_into('<H', rec4, 20, 56) # attr_ofs
        struct.pack_into('<H', rec4, 22, 0) # flags (deleted)
        struct.pack_into('<I', rec4, 24, 256) # used_size
        
        # Attribute: FILE_NAME
        struct.pack_into('<I', rec4, 56, 0x30)
        struct.pack_into('<I', rec4, 60, 112)
        rec4[64] = 0 # resident
        struct.pack_into('<I', rec4, 72, 88)
        struct.pack_into('<H', rec4, 76, 24)
        rec4[144] = 11 # Name length
        rec4[146:146+22] = "deleted.jpg".encode('utf-16le')
        
        # Attribute: DATA non-resident
        struct.pack_into('<I', rec4, 168, 0x80)
        struct.pack_into('<I', rec4, 172, 64)
        rec4[176] = 1 # non-resident
        struct.pack_into('<H', rec4, 200, 64) # runlist offset (from start of attr) -> 168+64=232
        
        # Runlist: length 1 cluster, offset 10 clusters (positive)
        rec4[232] = 0x11
        rec4[233] = 1 # length
        rec4[234] = 10 # offset
        rec4[235] = 0 # end marker
        
        struct.pack_into('<I', rec4, 236, 0xFFFFFFFF)
        f.write(rec4)
        
        # Pad up to cluster 15
        f.write(b'\x00' * ((512 * 8 * 15) - f.tell()))
        f_path = f.name
        
    yield f_path
    os.remove(f_path)


def test_ntfs_identification(synthetic_ntfs_image):
    with open(synthetic_ntfs_image, 'rb') as f:
        size = os.path.getsize(synthetic_ntfs_image)
        driver = NTFSDriver(f, size)
        assert driver.identify() is True
        meta = driver.get_metadata()
        assert meta["filesystem"] == "NTFS"
        assert meta["cluster_size"] == 4096
        assert meta["mft_record_size"] == 1024

def test_invalid_filesystem():
    with tempfile.NamedTemporaryFile(delete=False, suffix=".bin") as f:
        f.write(b'NOT NTFS   ' + b'\x00'*1000)
        path = f.name
    try:
        with open(path, 'rb') as f:
            size = os.path.getsize(path)
            driver = NTFSDriver(f, size)
            assert driver.identify() is False
    finally:
        os.remove(path)

def test_mft_parsing(synthetic_ntfs_image):
    with open(synthetic_ntfs_image, 'rb') as f:
        size = os.path.getsize(synthetic_ntfs_image)
        driver = NTFSDriver(f, size)
        files = driver.enumerate_files()
        
        # We wrote records 3 and 4 with file names
        assert len(files) == 2
        
        active_file = next((file for file in files if file["record_number"] == 3), None)
        assert active_file is not None
        assert active_file["file_name"] == "test.txt"
        assert active_file["status"] == "ACTIVE"
        assert active_file["size"] == 14
        
        deleted_file = next((file for file in files if file["record_number"] == 4), None)
        assert deleted_file is not None
        assert deleted_file["file_name"] == "deleted.jpg"
        assert deleted_file["status"] == "DELETED"
    
def test_data_runlist_parsing(synthetic_ntfs_image):
    with open(synthetic_ntfs_image, 'rb') as f:
        size = os.path.getsize(synthetic_ntfs_image)
        driver = NTFSDriver(f, size)
        extents = driver.get_file_extents(4)
        
        assert len(extents) == 1
        run = extents[0]
        assert run["logical_offset"] == 0
        assert run["physical_offset"] == 10 * 4096 # LCN 10 * cluster_size
        assert run["length"] == 1 * 4096 # 1 cluster

def test_bounds_checking():
    with tempfile.NamedTemporaryFile(delete=False, suffix=".bin") as f:
        boot = bytearray(512)
        boot[3:11] = b'NTFS    '
        struct.pack_into('<H', boot, 11, 512)
        struct.pack_into('<B', boot, 13, 8)
        # Point MFT way out of bounds
        struct.pack_into('<Q', boot, 48, 9999999) 
        struct.pack_into('<Q', boot, 56, 10)
        struct.pack_into('<b', boot, 64, -10)
        f.write(boot)
        path = f.name
        
    try:
        with open(path, 'rb') as f:
            size = os.path.getsize(path)
            driver = NTFSDriver(f, size)
            # Should not identify because MFT is out of bounds
            assert driver.identify() is False
    finally:
        os.remove(path)

def test_malformed_runlist():
    # Construct a runlist that says it has an offset byte but it's truncated
    # 0x11 means 1 byte length, 1 byte offset
    # We provide length, but cut off the offset
    data = b'\x11\x01'
    driver = NTFSDriver.__new__(NTFSDriver) # avoid init
    driver.boot_sector = {'cluster_size': 4096}
    runs = driver._parse_runlist(data, 0)
    assert len(runs) == 0 # Should safely abort without crashing

