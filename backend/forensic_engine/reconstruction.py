import os
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, BinaryIO
from sqlalchemy.orm import Session
from datetime import datetime
import hashlib

from app import models
from .hashing import calculate_sha256
from .signatures import Signatures
from .fragment_graph import FragmentGraph, FragmentNode, FragmentEdge
from storage import get_storage_provider

CHUNK_SIZE = 65536
MAX_SEARCH = 10 * 1024 * 1024

def _find_end_marker(file_obj: BinaryIO, offset: int, file_type: str) -> Tuple[int, bool]:
    # Returns (length, end_found)
    file_obj.seek(offset)
    data = file_obj.read(MAX_SEARCH)
        
    if file_type == "JPEG":
        end_idx = data.find(Signatures.JPEG_END)
        if end_idx != -1: return end_idx + 2, True
    elif file_type == "PNG":
        end_idx = data.find(Signatures.PNG_END)
        if end_idx != -1: return end_idx + 8, True # IEND is 8 bytes
    elif file_type == "PDF":
        end_idx = data.find(Signatures.PDF_END)
        if end_idx != -1: return end_idx + 5, True # %%EOF is 5 bytes
        
    return len(data), False

def attempt_reconstruction(candidate_id: str, db: Session, project_root: Path) -> models.RecoveredFile:
    from audit import append_event
    candidate = db.query(models.ArtifactCandidate).filter(models.ArtifactCandidate.id == candidate_id).first()
    if not candidate:
        raise ValueError("Candidate not found")
        
    evidence = db.query(models.Evidence).filter(models.Evidence.id == candidate.evidence_id).first()
    case = db.query(models.ForensicCase).filter(models.ForensicCase.id == evidence.case_id).first()
    
    append_event(db, "FORENSIC_ANALYSIS", "RECONSTRUCTION_STARTED", {"candidate_id": candidate.candidate_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
    
    # 1. Source Determination and Integrity Verification
    provider = get_storage_provider()
    
    # Try to find a verified EvidenceImage first (like scanner.py)
    evidence_image = db.query(models.EvidenceImage).filter(
        models.EvidenceImage.evidence_id == evidence.id,
        models.EvidenceImage.status == "VERIFIED"
    ).order_by(models.EvidenceImage.created_at.desc()).first()
    
    if evidence_image:
        source_key = evidence_image.image_path
        expected_hash = evidence_image.sha256_hash
        
        if not provider.exists(source_key):
            raise ValueError("Verified EvidenceImage storage object is missing")
            
        current_hash_obj = hashlib.sha256()
        for chunk in provider.stream(source_key):
            current_hash_obj.update(chunk)
        current_hash = current_hash_obj.hexdigest()
        
        file_obj = provider.get(source_key)
    else:
        # Fallback to RAW_EVIDENCE
        source_path = Path(evidence.source_path).resolve()
        if not source_path.exists():
            raise ValueError("Raw evidence file does not exist")
            
        expected_hash = evidence.sha256
        current_hash = calculate_sha256(str(source_path))
        file_obj = open(source_path, 'rb')

    if current_hash != expected_hash:
        file_obj.close()
        raise ValueError("Evidence integrity failed before reconstruction")
        
    try:
        if candidate.file_type not in ["JPEG", "PNG", "PDF"]:
            candidate.validation_status = "RECONSTRUCTION_FAILED"
            candidate.reason = f"Reconstruction for {candidate.file_type} not currently supported"
            append_event(db, "FORENSIC_ANALYSIS", "RECONSTRUCTION_FAILED", {"candidate_id": candidate.candidate_id, "reason": candidate.reason}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            db.commit()
            raise ValueError("Reconstruction Failed: " + candidate.reason)
        
        # 2. Build Fragment Graph
        append_event(db, "FORENSIC_ANALYSIS", "FRAGMENT_GRAPH_CREATED", {"candidate_id": candidate.candidate_id}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        
        graph = FragmentGraph(file_obj, candidate.file_type)
        
        extents = candidate.filesystem_extents
        if extents:
            # NTFS-guided reconstruction
            for ext in extents:
                # We assume physical_offset is provided in extents, along with length
                length = ext.get("length", 0)
                phys_off = ext.get("physical_offset", 0)
                log_off = ext.get("logical_offset", 0)
                if length > 0:
                    node = FragmentNode(
                        fragment_id=f"FRAG-{phys_off}-{log_off}",
                        source_offset=phys_off,
                        length=length,
                        format=candidate.file_type,
                        source_type="NTFS_EXTENT",
                        logical_offset=log_off,
                        physical_offset=phys_off,
                        mft_reference=candidate.metadata_json.get("mft_record") if candidate.metadata_json else None,
                        hash=None
                    )
                    graph.add_node(node)
        else:
            # Pure signature carving reconstruction
            length, end_found = _find_end_marker(file_obj, candidate.source_offset, candidate.file_type)
            if length > 0:
                node = FragmentNode(
                    fragment_id=f"FRAG-{candidate.source_offset}-0",
                    source_offset=candidate.source_offset,
                    length=length,
                    format=candidate.file_type,
                    source_type="SIGNATURE_CARVE",
                    logical_offset=0,
                    physical_offset=candidate.source_offset,
                    mft_reference=None,
                    hash=None
                )
                graph.add_node(node)
                
        append_event(db, "FORENSIC_ANALYSIS", "FRAGMENT_COMPATIBILITY_EVALUATED", {"nodes": len(graph.nodes)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        
        path = graph.find_best_path()
        
        if path.status == "AMBIGUOUS":
            append_event(db, "FORENSIC_ANALYSIS", "RECONSTRUCTION_AMBIGUOUS", {"reasons": path.reasons}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
        if path.status == "FAILED":
            append_event(db, "FORENSIC_ANALYSIS", "RECONSTRUCTION_FAILED", {"candidate_id": candidate.candidate_id, "reason": path.reasons}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            candidate.validation_status = "RECONSTRUCTION_FAILED"
            candidate.reason = "; ".join(path.reasons)
            db.commit()
            raise ValueError("Reconstruction Failed: " + candidate.reason)
            
        # 3. Write Recovered File
        storage_key = None
        output_hash = None
        if path.status in ["COMPLETE", "PARTIAL", "AMBIGUOUS"] and path.nodes:
            ext = candidate.file_type.lower()
            if ext.startswith("unknown"):
                ext = "bin"
                
            file_id = str(uuid.uuid4())
            storage_key = f"organization/{case.organization_id}/case/{evidence.case_id}/evidence/{evidence.id}/recovered/{file_id}.{ext}"
            
            # Sort nodes by logical offset for writing
            nodes_to_write = sorted(path.nodes, key=lambda n: n.logical_offset)
            
            def reconstruction_stream():
                for node in nodes_to_write:
                    file_obj.seek(node.physical_offset)
                    remaining = node.length
                    while remaining > 0:
                        chunk = file_obj.read(min(remaining, CHUNK_SIZE))
                        if not chunk: break
                        yield chunk
                        remaining -= len(chunk)
                        
            put_result = provider.put(
                storage_key=storage_key,
                data_iterator=reconstruction_stream(),
                expected_size=path.total_length
            )
            
            output_hash = put_result["sha256"]
            
            # Phase 24: Explicit Verification
            try:
                verify_meta = provider.verify(
                    storage_key=storage_key,
                    expected_size=path.total_length,
                    expected_sha256=output_hash
                )
                if not verify_meta.get("verified"):
                    raise ValueError("Reconstructed file verification failed")
            except Exception as e:
                append_event(db, "STORAGE_POLICY", "STORAGE_INTEGRITY_FAILED", {"storage_key": storage_key, "error": str(e)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                candidate.validation_status = "RECONSTRUCTION_FAILED"
                candidate.reason = f"Storage verification failed: {e}"
                db.commit()
                raise ValueError("Reconstruction Failed: Storage verification failed")
            
            append_event(db, "STORAGE_POLICY", "STORAGE_OBJECT_VERIFIED", {"storage_key": storage_key}, case_id=evidence.case_id, device_id=evidence.source_device_id)

        # 4. Verify Integrity After
        if 'evidence_image' in locals() and evidence_image:
            post_hash_obj = hashlib.sha256()
            for chunk in provider.stream(source_key):
                post_hash_obj.update(chunk)
            post_hash = post_hash_obj.hexdigest()
        else:
            post_hash = calculate_sha256(str(source_path))
            
        if post_hash != expected_hash:
            raise ValueError("Critical Error: Evidence was modified during reconstruction")
            
        # 5. Save Record
        
        append_event(db, "FORENSIC_ANALYSIS", "RECONSTRUCTION_PATH_SELECTED", {"status": path.status, "score": path.confidence_score}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        
        # Store graph in source_fragments
        fragments_json = {
            "nodes": [n.to_dict() for n in path.nodes],
            "edges": [e.to_dict() for e in path.edges]
        }
            
        rec_file = models.RecoveredFile(
            recovered_file_id=f"REC-{uuid.uuid4().hex[:8]}",
            scan_job_id=candidate.scan_job_id,
            case_id=evidence.case_id,
            filename=f"reconstructed_{candidate.candidate_id}.{ext}" if storage_key else None,
            file_type=candidate.file_type,
            size=path.total_length,
            source_offset=candidate.source_offset,
            storage_path=storage_key, # Repurposed as storage_key
            storage_provider="LOCAL",
            is_immutable=True,
            sha256=output_hash,
            recovery_method="FRAGMENT_RECONSTRUCTION",
            confidence_score=path.confidence_score,
            confidence_explanation="; ".join(path.reasons),
            validation_status=path.status,
            reconstruction_status=path.status,
            source_candidate_id=candidate.id,
            source_fragments=fragments_json
        )
        
        db.add(rec_file)
        
        candidate.validation_status = path.status
        candidate.reason = "; ".join(path.reasons)
        
        db.flush()
        if path.status == "COMPLETE":
            append_event(db, "FORENSIC_ANALYSIS", "RECONSTRUCTION_COMPLETED", {"recovered_file_id": rec_file.recovered_file_id, "hash": output_hash}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        
        db.commit()
        db.refresh(rec_file)
        
        return rec_file
        
    finally:
        if 'file_obj' in locals() and not file_obj.closed:
            file_obj.close()
