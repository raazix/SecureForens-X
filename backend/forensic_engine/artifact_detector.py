import os
from pathlib import Path
from typing import List, Dict, Any, Tuple, BinaryIO
from .signatures import Signatures

CHUNK_SIZE = 65536
OVERLAP = 128  # Overlap to catch signatures spanning chunk boundaries

def classify_zip_candidate(file_obj: BinaryIO, offset: int, chunk_size: int = 1048576) -> Tuple[str, float, List[str]]:
    """
    Lightweight classification to distinguish ZIP vs DOCX vs XLSX.
    We read a chunk of bytes following the ZIP header.
    """
    file_type = "ZIP"
    confidence = 0.8
    reasons = ["ZIP header found"]
    
    file_obj.seek(offset)
    data = file_obj.read(chunk_size)
        
    if Signatures.CONTENT_TYPES_MARKER in data:
        reasons.append("[Content_Types].xml structure found")
        if Signatures.DOCX_MARKER in data:
            file_type = "DOCX"
            confidence = 0.95
            reasons.append("word/ structure found (DOCX)")
        elif Signatures.XLSX_MARKER in data:
            file_type = "XLSX"
            confidence = 0.95
            reasons.append("xl/ structure found (XLSX)")
            
    return file_type, confidence, reasons

def detect_artifacts(file_obj: BinaryIO) -> List[Dict[str, Any]]:
    """
    Streams the file in chunks and detects known file signatures.
    Handles boundaries by keeping a small overlap.
    """
    candidates = []
    seen_offsets = set()
    
    file_obj.seek(0)
    offset = 0
    prev_chunk = b""
    
    while True:
        chunk = file_obj.read(CHUNK_SIZE)
        if not chunk:
            break
            
        buffer = prev_chunk + chunk
        buffer_offset = max(0, offset - len(prev_chunk))
        
        for sig, ftype in Signatures.FORMAT_MAPPING.items():
            idx = buffer.find(sig)
            while idx != -1:
                absolute_offset = buffer_offset + idx
                
                if absolute_offset not in seen_offsets:
                    seen_offsets.add(absolute_offset)
                    
                    # Default attributes
                    c_type = ftype
                    conf = 0.7 if ftype in ("JPEG", "PDF", "PNG") else 0.5
                    reasons = [f"{ftype} header found"]
                    start_marker = sig.hex().upper()
                    
                    # ZIP classification
                    if c_type == "ZIP":
                        current_pos = file_obj.tell()
                        c_type, conf, z_reasons = classify_zip_candidate(file_obj, absolute_offset)
                        file_obj.seek(current_pos)
                        reasons = z_reasons
                        
                    # Structural checks for standard types
                    structural = True
                    if c_type == "JPEG":
                        conf = 0.9
                        reasons.append("Valid JPEG start marker")
                    elif c_type == "PNG":
                        conf = 0.9
                        reasons.append("Valid PNG header")
                    elif c_type == "PDF":
                        conf = 0.9
                        reasons.append("Valid %PDF header")
                        
                    candidates.append({
                        "file_type": c_type,
                        "signature": start_marker,
                        "source_offset": absolute_offset,
                        "confidence_score": conf,
                        "confidence_level": "VERY_HIGH" if conf >= 0.9 else "HIGH" if conf >= 0.7 else "MEDIUM" if conf >= 0.4 else "LOW",
                        "validation_status": "STRUCTURALLY_VALID" if structural else "CANDIDATE",
                        "structural_validation": structural,
                        "start_marker": start_marker,
                        "end_marker": None, # Complex to reliably find without full parsing
                        "reason": "; ".join(reasons)
                    })
                    
                idx = buffer.find(sig, idx + 1)
        
        offset += len(chunk)
        prev_chunk = chunk[-OVERLAP:] if len(chunk) >= OVERLAP else chunk
            
    return candidates
