import os
import uuid
import hashlib
import json
from pathlib import Path
from sqlalchemy.orm import Session
from datetime import datetime

from app import models
from .validators import is_safe_evidence_path
from .hashing import calculate_sha256, calculate_directory_sha256
from .artifact_detector import detect_artifacts
from audit import append_event
from storage import get_storage_provider

def _deterministic_hash(*args) -> str:
    h = hashlib.sha256()
    for arg in args:
        h.update(str(arg).encode('utf-8'))
    return h.hexdigest()[:16]

def _algorithmic_confidence(has_fs: bool, has_sig: bool, fs_meta: dict, sig_meta: dict) -> tuple:
    """
    Deterministic confidence scoring.
    """
    score = 0.0
    reasons = []
    
    if has_fs and has_sig:
        score = 0.99
        reasons.append("+ Valid MFT entry")
        reasons.append(f"+ Valid Signature ({sig_meta.get('signature')})")
        if sig_meta.get('structural_validation'):
            reasons.append("+ Structural validation passed")
    elif has_fs:
        score = 0.90
        reasons.append("+ Valid MFT entry")
    elif has_sig:
        score = 0.60
        reasons.append(f"+ Valid Signature ({sig_meta.get('signature')})")
        if sig_meta.get('structural_validation'):
            score += 0.20
            reasons.append("+ Structural validation passed")
        else:
            reasons.append("- Missing structural validation")
            
    if score >= 0.95:
        level = "VERY_HIGH"
    elif score >= 0.8:
        level = "HIGH"
    elif score >= 0.5:
        level = "MEDIUM"
    else:
        level = "LOW"
        
    return score, level, "; ".join(reasons)

def execute_pipeline(job: models.ScanJob, db: Session, project_root: Path):
    """
    Phase 21 Hardened Analytical Pipeline.
    Runs synchronously but updates job status and progress in DB.
    """
    try:
        # STEP 1: CANONICAL SOURCE SELECTION
        job.current_stage = "QUEUED"
        db.commit()
        
        evidence = db.query(models.Evidence).filter(models.Evidence.id == job.evidence_id).first()
        if not evidence:
            raise ValueError("Evidence not found")

        # 1. VERIFIED EvidenceImage takes absolute priority
        evidence_image = db.query(models.EvidenceImage).filter(
            models.EvidenceImage.evidence_id == evidence.id,
            models.EvidenceImage.status == "VERIFIED"
        ).order_by(models.EvidenceImage.created_at.desc()).first()

        if evidence_image:
            source_key = evidence_image.image_path # repurposed as storage key
            job.source_type = "EVIDENCE_IMAGE"
            job.evidence_image_id = evidence_image.id
            job.source_size = evidence_image.source_size
            expected_hash = evidence_image.sha256_hash
            
            provider = get_storage_provider()
            if not provider.exists(source_key):
                raise ValueError("Verified EvidenceImage storage object is missing")
            
            try:
                verify_meta = provider.verify(source_key, expected_size=evidence_image.source_size, expected_sha256=expected_hash)
            except Exception as e:
                append_event(db, "FORENSIC_ANALYSIS", "SCAN_INTEGRITY_VERIFICATION_FAILED", {"error": str(e)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                raise ValueError(f"Source verification failed before scan (SCAN_INTEGRITY_VERIFICATION_FAILED): {e}")
                
            current_hash = verify_meta["sha256"]
            job.source_hash = current_hash
            append_event(db, "FORENSIC_ANALYSIS", "SOURCE_INTEGRITY_VERIFIED", {"sha256": current_hash}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
            job.started_at = datetime.utcnow()
            append_event(db, "FORENSIC_ANALYSIS", "SCAN_STARTED", {"scan_job_id": job.scan_job_id, "source_type": job.source_type}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
            file_obj = provider.get(source_key)
            image_size = provider.size(source_key)
            
        else:
            # Fallback to raw evidence file if no evidence image exists
            source_path = evidence.source_path
            job.source_type = "RAW_EVIDENCE"
            job.source_size = evidence.size
            expected_hash = evidence.sha256
            job.source_path = source_path
            
            # Verify path safety
            is_safe, err = is_safe_evidence_path(source_path, project_root)
            if not is_safe:
                raise ValueError(f"Safety block: {err}")
                
            target_path = Path(source_path).resolve()
            
            if not target_path.exists():
                raise ValueError("Resolved source path does not exist")
                
            job.status = "RUNNING"
            job.current_stage = "HASHING_SOURCE"
            job.progress = 5
            db.commit()
            
            if target_path.is_file():
                current_hash = calculate_sha256(str(target_path))
            else:
                current_hash = calculate_directory_sha256(str(target_path))
                
            if current_hash != expected_hash:
                append_event(db, "FORENSIC_ANALYSIS", "SCAN_INTEGRITY_VERIFICATION_FAILED", {"expected": expected_hash, "observed": current_hash}, case_id=evidence.case_id, device_id=evidence.source_device_id)
                raise ValueError("Source hash mismatch before scan (SCAN_INTEGRITY_VERIFICATION_FAILED)")
                
            job.source_hash = current_hash
            append_event(db, "FORENSIC_ANALYSIS", "SOURCE_INTEGRITY_VERIFIED", {"sha256": current_hash}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
            job.started_at = datetime.utcnow()
            append_event(db, "FORENSIC_ANALYSIS", "SCAN_STARTED", {"scan_job_id": job.scan_job_id, "source_type": job.source_type}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
            if not target_path.is_file():
                job.status = "COMPLETED"
                job.current_stage = "COMPLETED"
                job.progress = 100
                job.completed_at = datetime.utcnow()
                job.result_summary = "Directory scanning not implemented"
                db.commit()
                return
                
            file_obj = open(target_path, 'rb')
            image_size = target_path.stat().st_size
        
        # End of source preparation
            
        # STEP 3: FILESYSTEM DETECTING & ANALYZING
        job.current_stage = "FILESYSTEM_DETECTING"
        job.progress = 20
        db.commit()
        
        append_event(db, "FORENSIC_ANALYSIS", "FILESYSTEM_DETECTION_STARTED", {}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        
        from .filesystem.ntfs import NTFSDriver
        
        # Directly attempt to instantiate NTFSDriver since we only support NTFS right now
        # identify_filesystem typically takes a string path, so we instantiate it manually
        fs_driver = NTFSDriver(file_obj, image_size)
        
        fs_candidates = []
        if fs_driver.identify():
            append_event(db, "FORENSIC_ANALYSIS", "FILESYSTEM_IDENTIFIED", {"filesystem": fs_driver.get_metadata().get("filesystem")}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
            job.current_stage = "FILESYSTEM_ANALYZING"
            job.progress = 30
            db.commit()
            append_event(db, "FORENSIC_ANALYSIS", "FILESYSTEM_ANALYSIS_STARTED", {}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
            try:
                fs_files = fs_driver.enumerate_files()
                for f in fs_files:
                    primary_offset = 0
                    if f.get("extents"):
                        primary_offset = f["extents"][0].get("physical_offset", 0)
                        
                    # Basic type guessing
                    ftype = "UNKNOWN"
                    fname = f.get("file_name", "").lower()
                    if fname.endswith(".jpg") or fname.endswith(".jpeg"): ftype = "JPEG"
                    elif fname.endswith(".pdf"): ftype = "PDF"
                    elif fname.endswith(".docx"): ftype = "DOCX"
                    elif fname.endswith(".png"): ftype = "PNG"
                        
                    fs_candidates.append({
                        "source": "FILESYSTEM",
                        "file_type": ftype,
                        "source_offset": primary_offset,
                        "estimated_length": f.get("size", 0),
                        "fs_metadata": {
                            "filesystem": "NTFS",
                            "mft_record": f.get("record_number"),
                            "file_name": f.get("file_name"),
                            "status": f.get("status"),
                            "is_directory": f.get("is_directory"),
                        },
                        "filesystem_extents": f.get("extents")
                    })
            except Exception as e:
                # Malformed NTFS protection - fail safely without crashing
                append_event(db, "FORENSIC_ANALYSIS", "FILESYSTEM_ANALYSIS_FAILED", {"error": str(e)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            finally:
                # We don't close file_obj yet, because we need it for detect_artifacts
                pass
                
            append_event(db, "FORENSIC_ANALYSIS", "FILESYSTEM_ANALYSIS_COMPLETED", {"fs_candidates": len(fs_candidates)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            
        # STEP 4: SIGNATURE SCAN
        job.current_stage = "SCANNING"
        job.progress = 50
        db.commit()
        
        append_event(db, "FORENSIC_ANALYSIS", "SIGNATURE_SCAN_STARTED", {}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        
        sig_candidates_data = detect_artifacts(file_obj)
        sig_candidates = []
        for c in sig_candidates_data:
            sig_candidates.append({
                "source": "SIGNATURE",
                "file_type": c.get("file_type"),
                "source_offset": c.get("source_offset"),
                "estimated_length": c.get("estimated_length"),
                "signature": c.get("signature"),
                "validation_status": c.get("validation_status"),
                "structural_validation": c.get("structural_validation"),
                "start_marker": c.get("start_marker"),
                "end_marker": c.get("end_marker")
            })
            
        # STEP 5: CANDIDATE MERGING & DEDUPLICATION
        job.current_stage = "CLASSIFYING"
        job.progress = 80
        db.commit()
        
        merged_candidates = {}
        
        # Helper to merge a candidate into the dictionary
        def _add_candidate(cand_dict):
            # Deterministic dedup key based on evidence_id, physical offset, logical offset (0 for now), format
            offset = cand_dict.get("source_offset", 0)
            fmt = cand_dict.get("file_type", "UNKNOWN")
            dedup_key = _deterministic_hash(evidence.id, offset, 0, fmt)
            
            if dedup_key in merged_candidates:
                existing = merged_candidates[dedup_key]
                if cand_dict["source"] == "SIGNATURE":
                    existing["has_sig"] = True
                    existing["sig_meta"] = cand_dict
                    if existing["file_type"] == "UNKNOWN" or existing["file_type"] == "UNKNOWN (FS)":
                        existing["file_type"] = cand_dict["file_type"]
                else:
                    existing["has_fs"] = True
                    existing["fs_meta"] = cand_dict["fs_metadata"]
                    existing["filesystem_extents"] = cand_dict.get("filesystem_extents")
            else:
                new_cand = {
                    "deduplication_key": dedup_key,
                    "file_type": cand_dict["file_type"],
                    "source_offset": cand_dict["source_offset"],
                    "estimated_length": cand_dict["estimated_length"],
                    "has_fs": cand_dict["source"] == "FILESYSTEM",
                    "has_sig": cand_dict["source"] == "SIGNATURE",
                    "fs_meta": cand_dict.get("fs_metadata", {}),
                    "sig_meta": cand_dict if cand_dict["source"] == "SIGNATURE" else {},
                    "filesystem_extents": cand_dict.get("filesystem_extents")
                }
                merged_candidates[dedup_key] = new_cand

        for c in fs_candidates:
            _add_candidate(c)
        for c in sig_candidates:
            _add_candidate(c)
            
        # Max candidate protection
        MAX_CANDIDATES = 100000
        cand_list = list(merged_candidates.values())
        if len(cand_list) > MAX_CANDIDATES:
            append_event(db, "FORENSIC_ANALYSIS", "RESOURCE_LIMIT_EXCEEDED", {"limit": "MAX_CANDIDATES", "count": len(cand_list)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
            cand_list = cand_list[:MAX_CANDIDATES]

        # STEP 6: CONFIDENCE SCORING & DATABASE INSERTION
        # Sort candidates deterministically for DB insertion
        cand_list.sort(key=lambda x: (x["source_offset"], x["file_type"]))
        
        for cand in cand_list:
            score, level, reason = _algorithmic_confidence(cand["has_fs"], cand["has_sig"], cand["fs_meta"], cand["sig_meta"])
            
            sig_meta = cand["sig_meta"]
            
            # Create deterministic candidate ID per run or universally?
            # It should be scoped to scan_job_id, so generating unique ID is fine, 
            # deduplication_key handles the deterministic uniqueness per scan_job.
            # Using uuid for the primary key is fine as long as dedup_key is deterministic.
            
            ac = models.ArtifactCandidate(
                candidate_id=f"CAND-{uuid.uuid4().hex[:8]}",
                scan_job_id=job.id,
                evidence_id=evidence.id,
                deduplication_key=cand["deduplication_key"],
                file_type=cand["file_type"],
                signature=sig_meta.get("signature", "NTFS_MFT" if cand["has_fs"] else "UNKNOWN"),
                source_offset=cand["source_offset"],
                estimated_length=cand["estimated_length"] if cand["estimated_length"] else sig_meta.get("estimated_length"),
                confidence_score=score,
                confidence_level=level,
                validation_status=sig_meta.get("validation_status", "VALID" if cand["has_fs"] else "UNKNOWN"),
                structural_validation=sig_meta.get("structural_validation", True if cand["has_fs"] else False),
                start_marker=sig_meta.get("start_marker"),
                end_marker=sig_meta.get("end_marker"),
                reason=reason,
                metadata_json={"fs_meta": cand["fs_meta"], "sig_meta": {k:v for k,v in sig_meta.items() if k not in ["start_marker", "end_marker", "validation_status", "structural_validation", "signature", "file_type", "estimated_length", "source_offset", "source"]}},
                filesystem_extents=cand.get("filesystem_extents")
            )
            db.add(ac)
            db.flush()
            append_event(db, "FORENSIC_ANALYSIS", "CANDIDATE_CREATED", {"candidate_id": ac.candidate_id, "type": ac.file_type}, case_id=evidence.case_id, device_id=evidence.source_device_id)

        append_event(db, "FORENSIC_ANALYSIS", "CANDIDATES_MERGED", {"total": len(cand_list)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        
        # STEP 7: FINAL INTEGRITY CHECK (HASHING_OUTPUTS)
        job.current_stage = "HASHING_OUTPUTS"
        job.progress = 95
        db.commit()
        
        file_obj.close()
        
        # Verify hash again to ensure no post-scan corruption
        if job.source_type == "EVIDENCE_IMAGE":
            final_hash_obj = hashlib.sha256()
            for chunk in provider.stream(source_key):
                final_hash_obj.update(chunk)
            final_hash = final_hash_obj.hexdigest()
        else:
            final_hash = calculate_sha256(str(target_path))
            
        if final_hash != expected_hash:
            raise ValueError("Source hash mutated during scan (POST_SCAN_CORRUPTION)")
            
        # STEP 8: COMPLETED
        job.status = "COMPLETED"
        job.current_stage = "COMPLETED"
        job.progress = 100
        job.completed_at = datetime.utcnow()
        job.result_summary = f"Detected {len(cand_list)} artifacts"
        append_event(db, "FORENSIC_ANALYSIS", "SCAN_COMPLETED", {"scan_job_id": job.scan_job_id, "candidates": len(cand_list)}, case_id=evidence.case_id, device_id=evidence.source_device_id)
        db.commit()

    except Exception as e:
        if 'file_obj' in locals() and not file_obj.closed:
            file_obj.close()
        job.status = "FAILED"
        job.error_information = str(e)
        job.current_stage = "FAILED"
        append_event(db, "FORENSIC_ANALYSIS", "SCAN_FAILED", {"scan_job_id": job.scan_job_id, "error": str(e)}, case_id=job.evidence.case_id if job.evidence else None, device_id=job.evidence.source_device_id if job.evidence else None)
        db.commit()
        raise
