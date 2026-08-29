import struct
import os
from typing import List, Dict, Any, Optional, Tuple
from .driver import FilesystemDriver

MAX_MFT_RECORDS_TO_PARSE = 50000

class NTFSError(Exception):
    pass

class NTFSDriver(FilesystemDriver):
    def __init__(self, file_obj, image_size: int):
        super().__init__(file_obj, image_size)
        self.f = file_obj
        self.boot_sector = {}
        self.identified = False
        self._parse_boot_sector()
        
    def _parse_boot_sector(self):
        self.f.seek(0)
        data = self.f.read(512)
        if len(data) < 512:
            return
            
        if data[3:11] != b'NTFS    ':
            return
            
        bps = struct.unpack_from('<H', data, 11)[0]
        spc = struct.unpack_from('<B', data, 13)[0]
        mft_cluster = struct.unpack_from('<Q', data, 48)[0]
        mft_mirror_cluster = struct.unpack_from('<Q', data, 56)[0]
        cpr = struct.unpack_from('<b', data, 64)[0]
        
        if bps == 0 or spc == 0:
            return
            
        self.boot_sector = {
            'bytes_per_sector': bps,
            'sectors_per_cluster': spc,
            'cluster_size': bps * spc,
            'mft_cluster': mft_cluster,
            'mft_mirror_cluster': mft_mirror_cluster,
        }
        
        if cpr < 0:
            self.boot_sector['mft_record_size'] = 2 ** abs(cpr)
        else:
            self.boot_sector['mft_record_size'] = cpr * self.boot_sector['cluster_size']
            
        if self.boot_sector['mft_record_size'] <= 0 or self.boot_sector['mft_record_size'] > 65536:
            return
            
        # Basic bounds check
        mft_offset = mft_cluster * self.boot_sector['cluster_size']
        if mft_offset >= self.image_size or mft_offset < 0:
            return
            
        self.identified = True

    def identify(self) -> bool:
        return self.identified
        
    def get_metadata(self) -> Dict[str, Any]:
        if not self.identified:
            return {}
        return {
            "filesystem": "NTFS",
            "cluster_size": self.boot_sector.get('cluster_size'),
            "mft_cluster": self.boot_sector.get('mft_cluster'),
            "mft_record_size": self.boot_sector.get('mft_record_size'),
        }

    def _read_cluster(self, cluster_idx: int, length: int) -> bytes:
        offset = cluster_idx * self.boot_sector['cluster_size']
        if offset < 0 or offset + length > self.image_size:
            raise NTFSError("Out of bounds read")
        self.f.seek(offset)
        return self.f.read(length)

    def _read_mft_record_raw(self, record_idx: int) -> bytes:
        # In a real implementation we need the $MFT data runs.
        # For this minimal prototype and synthetic tests, we assume MFT is contiguous for the records we parse
        # or we just read directly from the mft_cluster offset assuming it's unfragmented for the first N records.
        # A robust implementation would parse the $MFT data runs first (record 0).
        mft_start = self.boot_sector['mft_cluster'] * self.boot_sector['cluster_size']
        offset = mft_start + (record_idx * self.boot_sector['mft_record_size'])
        if offset < 0 or offset + self.boot_sector['mft_record_size'] > self.image_size:
            return b""
            
        self.f.seek(offset)
        return self.f.read(self.boot_sector['mft_record_size'])
        
    def _parse_runlist(self, data: bytes, start_offset: int) -> List[Dict[str, int]]:
        runs = []
        offset = start_offset
        current_lcn = 0
        
        while offset < len(data):
            header = data[offset]
            if header == 0:
                break
                
            length_bytes = header & 0x0F
            offset_bytes = (header & 0xF0) >> 4
            
            offset += 1
            if offset + length_bytes + offset_bytes > len(data):
                break
                
            # Read length
            run_length = 0
            for i in range(length_bytes):
                run_length |= (data[offset + i] << (8 * i))
            offset += length_bytes
            
            # Read offset (signed)
            run_offset = 0
            if offset_bytes > 0:
                # Signed read
                val = data[offset:offset+offset_bytes]
                run_offset = int.from_bytes(val, byteorder='little', signed=True)
                
            offset += offset_bytes
            
            if run_offset != 0:
                current_lcn += run_offset
                runs.append({
                    "logical_offset": 0, # To be computed properly
                    "physical_offset": current_lcn * self.boot_sector['cluster_size'],
                    "length": run_length * self.boot_sector['cluster_size']
                })
            else:
                # Sparse run
                pass
                
        # Fix logical offsets
        curr_logical = 0
        for run in runs:
            run["logical_offset"] = curr_logical
            curr_logical += run["length"]
            
        return runs

    def _parse_mft_record(self, record_data: bytes, record_idx: int) -> Optional[Dict[str, Any]]:
        if len(record_data) < 48:
            return None
            
        magic = record_data[0:4]
        if magic != b'FILE':
            return None
            
        usa_ofs = struct.unpack_from('<H', record_data, 4)[0]
        usa_count = struct.unpack_from('<H', record_data, 6)[0]
        lsn = struct.unpack_from('<Q', record_data, 8)[0]
        sequence = struct.unpack_from('<H', record_data, 16)[0]
        link_count = struct.unpack_from('<H', record_data, 18)[0]
        attr_ofs = struct.unpack_from('<H', record_data, 20)[0]
        flags = struct.unpack_from('<H', record_data, 22)[0]
        used_size = struct.unpack_from('<I', record_data, 24)[0]
        alloc_size = struct.unpack_from('<I', record_data, 28)[0]
        base_ref = struct.unpack_from('<Q', record_data, 32)[0]
        
        is_in_use = (flags & 0x01) != 0
        is_directory = (flags & 0x02) != 0
        
        status = "ACTIVE" if is_in_use else "DELETED"
        
        result = {
            "record_number": record_idx,
            "status": status,
            "is_directory": is_directory,
            "file_name": "",
            "timestamps": {},
            "extents": [],
            "size": 0
        }
        
        # Apply fixups (simplified for now, omitting strict USA application to avoid complexity)
        
        # Parse attributes
        ofs = attr_ofs
        while ofs < used_size and ofs + 8 <= len(record_data):
            attr_type = struct.unpack_from('<I', record_data, ofs)[0]
            if attr_type == 0xFFFFFFFF:
                break # End of attributes
                
            attr_len = struct.unpack_from('<I', record_data, ofs + 4)[0]
            if attr_len == 0 or ofs + attr_len > used_size:
                break
                
            non_resident = record_data[ofs + 8]
            
            if attr_type == 0x10: # STANDARD_INFORMATION
                if not non_resident and ofs + 72 <= len(record_data):
                    res_ofs = struct.unpack_from('<H', record_data, ofs + 20)[0]
                    # timestamps are at res_ofs
                    # simplification: extract raw bytes or parse Windows FILETIME
                    pass 
                    
            elif attr_type == 0x30: # FILE_NAME
                if not non_resident:
                    res_ofs = struct.unpack_from('<H', record_data, ofs + 20)[0]
                    res_len = struct.unpack_from('<I', record_data, ofs + 16)[0]
                    if ofs + res_ofs + res_len <= len(record_data):
                        fn_data = record_data[ofs+res_ofs : ofs+res_ofs+res_len]
                        if len(fn_data) >= 66:
                            name_len = fn_data[64]
                            name_bytes = fn_data[66:66+name_len*2]
                            try:
                                result["file_name"] = name_bytes.decode('utf-16le')
                            except UnicodeDecodeError:
                                pass
                                
            elif attr_type == 0x80: # DATA
                if non_resident:
                    runlist_ofs = struct.unpack_from('<H', record_data, ofs + 32)[0]
                    if ofs + runlist_ofs < len(record_data):
                        runs = self._parse_runlist(record_data, ofs + runlist_ofs)
                        result["extents"] = runs
                else:
                    res_ofs = struct.unpack_from('<H', record_data, ofs + 20)[0]
                    res_len = struct.unpack_from('<I', record_data, ofs + 16)[0]
                    result["size"] = res_len
                    # For resident, the extent is within the MFT record itself
                    mft_start = self.boot_sector['mft_cluster'] * self.boot_sector['cluster_size']
                    mft_physical_offset = mft_start + (record_idx * self.boot_sector['mft_record_size'])
                    result["extents"] = [{
                        "logical_offset": 0,
                        "physical_offset": mft_physical_offset + ofs + res_ofs,
                        "length": res_len
                    }]
            
            ofs += attr_len
            
        return result

    def enumerate_files(self) -> List[Dict[str, Any]]:
        if not self.identified:
            return []
            
        # Simplified: read first N records
        files = []
        for i in range(min(1000, MAX_MFT_RECORDS_TO_PARSE)):
            record_data = self._read_mft_record_raw(i)
            if not record_data:
                continue
            parsed = self._parse_mft_record(record_data, i)
            if parsed and parsed["file_name"]:
                files.append(parsed)
        return files

    def find_deleted_entries(self) -> List[Dict[str, Any]]:
        all_files = self.enumerate_files()
        return [f for f in all_files if f["status"] == "DELETED"]

    def get_file_extents(self, file_reference: int) -> List[Dict[str, Any]]:
        record_data = self._read_mft_record_raw(file_reference)
        if not record_data:
            return []
        parsed = self._parse_mft_record(record_data, file_reference)
        if parsed:
            return parsed.get("extents", [])
        return []

    def close(self):
        if self.f:
            self.f.close()
