from sqlalchemy import Column, String, Integer, BigInteger, DateTime, Boolean, ForeignKey, Text, JSON, Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from .database import Base

def generate_uuid():
    return str(uuid.uuid4())

class Device(Base):
    __tablename__ = 'devices'
    id = Column(String, primary_key=True, default=generate_uuid)
    device_id = Column(String, unique=True, nullable=False) # e.g. DEV-000001
    name = Column(String)
    manufacturer = Column(String)
    model = Column(String)
    serial_number = Column(String, index=True)
    device_type = Column(String)
    bus_type = Column(String)
    capacity = Column(BigInteger)
    filesystem = Column(String)
    physical_disk_identity = Column(String, index=True)
    drive_letter = Column(String)
    removable = Column(Boolean)
    system_disk = Column(Boolean)
    boot_disk = Column(Boolean)
    read_only = Column(Boolean)
    risk_level = Column(String)
    first_seen = Column(DateTime(timezone=True), default=func.now())
    last_seen = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    cases = relationship("ForensicCase", back_populates="device")
    sanitization_jobs = relationship("SanitizationJob", back_populates="device")

class Organization(Base):
    __tablename__ = 'organizations'
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False, unique=True)
    status = Column(String, default="ACTIVE")
    created_at = Column(DateTime(timezone=True), default=func.now())

    memberships = relationship("OrganizationMembership", back_populates="organization")
    cases = relationship("ForensicCase", back_populates="organization")

class User(Base):
    __tablename__ = 'users'
    id = Column(String, primary_key=True, default=generate_uuid)
    username = Column(String, nullable=False, unique=True, index=True)
    display_name = Column(String)
    password_hash = Column(String)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=func.now())

    memberships = relationship("OrganizationMembership", back_populates="user")

class OrganizationMembership(Base):
    __tablename__ = 'organization_memberships'
    id = Column(String, primary_key=True, default=generate_uuid)
    organization_id = Column(String, ForeignKey('organizations.id'), index=True)
    user_id = Column(String, ForeignKey('users.id'), index=True)
    role = Column(String, nullable=False) # ADMIN, INVESTIGATOR, REVIEWER, AUDITOR
    created_at = Column(DateTime(timezone=True), default=func.now())

    organization = relationship("Organization", back_populates="memberships")
    user = relationship("User", back_populates="memberships")

class Agent(Base):
    __tablename__ = 'agents'
    id = Column(String, primary_key=True, default=generate_uuid)
    agent_name = Column(String, nullable=False)
    agent_version = Column(String)
    platform = Column(String)
    status = Column(String, default="ONLINE") # ONLINE, OFFLINE, DISABLED, ERROR
    organization_id = Column(String, ForeignKey('organizations.id'), index=True, nullable=False)
    last_seen = Column(DateTime(timezone=True), default=func.now())
    capabilities = Column(JSON, nullable=True)
    
    # Phase 26: Authentication Security Fields
    authentication_mode = Column(String, default="API_TOKEN") # API_TOKEN or CHALLENGE_RESPONSE or MTLS
    certificate_fingerprint = Column(String, nullable=True)
    certificate_serial = Column(String, nullable=True)
    certificate_subject = Column(String, nullable=True)
    certificate_issued_at = Column(DateTime(timezone=True), nullable=True)
    certificate_expires_at = Column(DateTime(timezone=True), nullable=True)
    certificate_status = Column(String, nullable=True) # PENDING, ACTIVE, EXPIRED, REVOKED, DISABLED
    public_key_fingerprint = Column(String, nullable=True)
    last_authenticated_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    revocation_reason = Column(String, nullable=True)
    credential_status = Column(String, default="ACTIVE") # ACTIVE, REVOKED, EXPIRED, DISABLED

    created_at = Column(DateTime(timezone=True), default=func.now())

    organization = relationship("Organization")

class SensitiveOperationRequest(Base):
    __tablename__ = 'sensitive_operation_requests'
    id = Column(String, primary_key=True, default=generate_uuid)
    organization_id = Column(String, ForeignKey('organizations.id'), index=True)
    requested_by = Column(String, ForeignKey('users.id'))
    operation_type = Column(String, nullable=False)
    resource_id = Column(String, nullable=False)
    status = Column(String, default="PENDING")
    approved_by = Column(String, ForeignKey('users.id'), nullable=True)
    requested_at = Column(DateTime(timezone=True), default=func.now())
    approved_at = Column(DateTime(timezone=True), nullable=True)
    reason = Column(Text)

class ForensicCase(Base):
    __tablename__ = 'forensic_cases'
    id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, unique=True, index=True, nullable=False) # e.g. CASE-000001
    organization_id = Column(String, ForeignKey('organizations.id'), nullable=True, index=True)
    device_id = Column(String, ForeignKey('devices.id'))
    name = Column(String, nullable=False)
    description = Column(Text)
    investigator = Column(String)
    status = Column(String, default="DRAFT")
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    organization = relationship("Organization", back_populates="cases")
    device = relationship("Device", back_populates="cases")
    evidence_items = relationship("Evidence", back_populates="forensic_case")

class Evidence(Base):
    __tablename__ = 'evidence'
    id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey('forensic_cases.id'), index=True)
    source_device_id = Column(String, ForeignKey('devices.id'))
    evidence_type = Column(String)
    source_path = Column(String)
    storage_path = Column(String)
    size = Column(BigInteger)
    sha256 = Column(String)
    acquisition_timestamp = Column(DateTime(timezone=True))
    acquisition_status = Column(String)
    status = Column(String, default="REGISTERED")
    read_only_flag = Column(Boolean)
    metadata_json = Column(JSON)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    forensic_case = relationship("ForensicCase", back_populates="evidence_items")
    scan_jobs = relationship("ScanJob", back_populates="evidence")
    acquisition_jobs = relationship("AcquisitionJob", back_populates="evidence")
    images = relationship("EvidenceImage", back_populates="evidence")

class AcquisitionJob(Base):
    __tablename__ = 'acquisition_jobs'
    id = Column(String, primary_key=True, default=generate_uuid)
    evidence_id = Column(String, ForeignKey('evidence.id'), index=True)
    status = Column(String) # QUEUED, VALIDATING, HASHING_SOURCE, ACQUIRING, HASHING_OUTPUT, VERIFYING, COMPLETED, FAILED
    progress = Column(Integer, default=0)
    processed_bytes = Column(BigInteger, default=0)
    total_bytes = Column(BigInteger, default=0)
    current_stage = Column(String, nullable=True)
    celery_task_id = Column(String, nullable=True)
    retry_count = Column(Integer, default=0)
    operation_id = Column(String, unique=True, nullable=True)
    source_sha256 = Column(String, nullable=True)
    source_md5 = Column(String, nullable=True)
    output_sha256 = Column(String, nullable=True)
    output_md5 = Column(String, nullable=True)
    
    # Phase 27 Resumable Acquisition Fields
    transfer_id = Column(String, unique=True, nullable=True)
    bytes_transferred = Column(BigInteger, default=0)
    chunk_size = Column(Integer, nullable=True)
    chunks_completed = Column(Integer, default=0)
    transfer_status = Column(String, nullable=True)
    destination_sha256 = Column(String, nullable=True)
    destination_md5 = Column(String, nullable=True)
    resumed_from_offset = Column(BigInteger, default=0)

    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    error_message = Column(Text, nullable=True)
    
    agent_id = Column(String, ForeignKey('agents.id'), nullable=True, index=True)
    device_id = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    evidence = relationship("Evidence", back_populates="acquisition_jobs")
    images = relationship("EvidenceImage", back_populates="acquisition_job")

class EvidenceImage(Base):
    __tablename__ = 'evidence_images'
    id = Column(String, primary_key=True, default=generate_uuid)
    evidence_id = Column(String, ForeignKey('evidence.id'), index=True)
    acquisition_job_id = Column(String, ForeignKey('acquisition_jobs.id'), index=True)
    image_type = Column(String)
    image_path = Column(String)
    source_size = Column(BigInteger)
    sha256_hash = Column(String)
    md5_hash = Column(String)
    status = Column(String)
    storage_provider = Column(String, default="LOCAL")
    is_immutable = Column(Boolean, default=False)
    retention_until = Column(DateTime(timezone=True), nullable=True)
    legal_hold = Column(Boolean, default=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
    
    agent_id = Column(String, ForeignKey('agents.id'), nullable=True, index=True)
    device_id = Column(String, nullable=True)

    evidence = relationship("Evidence", back_populates="images")
    acquisition_job = relationship("AcquisitionJob", back_populates="images")

from sqlalchemy import UniqueConstraint

class ArtifactCandidate(Base):
    __tablename__ = 'artifact_candidates'
    id = Column(String, primary_key=True, default=generate_uuid)
    candidate_id = Column(String, unique=True)
    scan_job_id = Column(String, ForeignKey('scan_jobs.id'), index=True)
    evidence_id = Column(String, ForeignKey('evidence.id'), index=True)
    deduplication_key = Column(String, index=True)
    file_type = Column(String)
    signature = Column(String)
    source_offset = Column(BigInteger)
    estimated_length = Column(BigInteger, nullable=True)
    confidence_score = Column(Float)
    confidence_level = Column(String)
    validation_status = Column(String)
    structural_validation = Column(Boolean)
    start_marker = Column(String, nullable=True)
    end_marker = Column(String, nullable=True)
    reason = Column(Text, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    filesystem_extents = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now())

    scan_job = relationship("ScanJob", back_populates="artifact_candidates")
    reviews = relationship("ArtifactReview", back_populates="artifact_candidate")
    
    __table_args__ = (
        UniqueConstraint('scan_job_id', 'deduplication_key', name='uq_scan_job_dedup_key'),
    )

class ArtifactReview(Base):
    __tablename__ = 'artifact_reviews'
    id = Column(String, primary_key=True, default=generate_uuid)
    artifact_candidate_id = Column(String, ForeignKey('artifact_candidates.id'), index=True)
    reviewer_id = Column(String, ForeignKey('users.id'))
    decision = Column(String, nullable=False)
    reason = Column(Text)
    version = Column(Integer, default=1)
    created_at = Column(DateTime(timezone=True), default=func.now())

    artifact_candidate = relationship("ArtifactCandidate", back_populates="reviews")

class ScanJob(Base):
    __tablename__ = 'scan_jobs'
    id = Column(String, primary_key=True, default=generate_uuid)
    scan_job_id = Column(String, unique=True)
    evidence_id = Column(String, ForeignKey('evidence.id'), index=True)
    status = Column(String) # CREATED, HASHING_SOURCE, SCANNING, etc.
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    
    # Analysis Source Metadata
    source_type = Column(String, nullable=True) # e.g. "EVIDENCE_IMAGE" or "RAW_EVIDENCE"
    evidence_image_id = Column(String, ForeignKey('evidence_images.id'), nullable=True)
    source_path = Column(String, nullable=True)
    source_size = Column(BigInteger, nullable=True)
    source_hash = Column(String)
    
    configuration = Column(JSON)
    result_summary = Column(Text)
    error_information = Column(Text)
    
    # Async Job Fields
    celery_task_id = Column(String, nullable=True)
    progress = Column(Integer, default=0)
    current_stage = Column(String, nullable=True)
    retry_count = Column(Integer, default=0)
    operation_id = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    evidence = relationship("Evidence", back_populates="scan_jobs")
    recovered_files = relationship("RecoveredFile", back_populates="scan_job")
    artifact_candidates = relationship("ArtifactCandidate", back_populates="scan_job")

class RecoveredFile(Base):
    __tablename__ = 'recovered_files'
    id = Column(String, primary_key=True, default=generate_uuid)
    recovered_file_id = Column(String, unique=True)
    scan_job_id = Column(String, ForeignKey('scan_jobs.id'), index=True)
    case_id = Column(String, ForeignKey('forensic_cases.id'))
    filename = Column(String)
    file_type = Column(String)
    size = Column(BigInteger)
    source_offset = Column(BigInteger)
    source_length = Column(BigInteger)
    storage_path = Column(String) # Being repurposed to storage_key logically
    storage_provider = Column(String, default="LOCAL")
    is_immutable = Column(Boolean, default=False)
    retention_until = Column(DateTime(timezone=True), nullable=True)
    legal_hold = Column(Boolean, default=False)
    sha256 = Column(String)
    recovery_method = Column(String)
    confidence_score = Column(Float)
    confidence_explanation = Column(Text)
    validation_status = Column(String)
    reconstruction_status = Column(String)
    candidate_number = Column(Integer)
    source_candidate_id = Column(String, ForeignKey('artifact_candidates.id'), nullable=True)
    source_fragments = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    scan_job = relationship("ScanJob", back_populates="recovered_files")
    artifact_candidate = relationship("ArtifactCandidate", foreign_keys=[source_candidate_id])

class SanitizationJob(Base):
    __tablename__ = 'sanitization_jobs'
    id = Column(String, primary_key=True, default=generate_uuid)
    sanitization_job_id = Column(String, unique=True)
    device_id = Column(String, ForeignKey('devices.id'), index=True)
    execution_mode = Column(String)
    requested_method = Column(String)
    actual_method = Column(String)
    operation_status = Column(String)
    assurance_status = Column(String)
    snapshot_a = Column(JSON)
    snapshot_b = Column(JSON)
    identity_match_result = Column(Boolean)
    verification_result = Column(String)
    error_reason = Column(Text)
    target_type = Column(String)
    target_path = Column(String)
    pre_operation_hash = Column(String)
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    device = relationship("Device", back_populates="sanitization_jobs")
    verification_results = relationship("VerificationResult", back_populates="sanitization_job")
    certificates = relationship("Certificate", back_populates="sanitization_job")

class VerificationResult(Base):
    __tablename__ = 'verification_results'
    id = Column(String, primary_key=True, default=generate_uuid)
    verification_id = Column(String, unique=True)
    operation_type = Column(String)
    sanitization_job_id = Column(String, ForeignKey('sanitization_jobs.id'), nullable=True)
    reference_id = Column(String) # For evidence/relevant operations if not sanitization
    verification_method = Column(String)
    expected_value = Column(String)
    observed_value = Column(String)
    result = Column(String)
    assurance_level = Column(String)
    verified_at = Column(DateTime(timezone=True))
    details = Column(Text)
    created_at = Column(DateTime(timezone=True), default=func.now())

    sanitization_job = relationship("SanitizationJob", back_populates="verification_results")

class AuditLog(Base):
    __tablename__ = 'audit_logs'
    id = Column(String, primary_key=True, default=generate_uuid)
    sequence_number = Column(Integer, unique=True, index=True, nullable=True) # Will be backfilled to non-null
    audit_id = Column(String, unique=True)
    case_id = Column(String, ForeignKey('forensic_cases.id'), nullable=True)
    device_id = Column(String, ForeignKey('devices.id'), nullable=True)
    operation_type = Column(String)
    event_type = Column(String)
    event_data = Column(JSON)
    operator = Column(String)
    timestamp = Column(DateTime(timezone=True), default=func.now(), index=True)
    previous_hash = Column(String)
    current_hash = Column(String)
    created_at = Column(DateTime(timezone=True), default=func.now())

class Certificate(Base):
    __tablename__ = 'certificates'
    id = Column(String, primary_key=True, default=generate_uuid)
    certificate_id = Column(String, unique=True)
    sanitization_job_id = Column(String, ForeignKey('sanitization_jobs.id'), index=True, nullable=True)
    device_id = Column(String, ForeignKey('devices.id'), nullable=True)
    case_id = Column(String, ForeignKey('forensic_cases.id'), index=True, nullable=True)
    certificate_number = Column(String)
    certificate_type = Column(String)
    file_path = Column(String)
    json_path = Column(String)
    export_path = Column(String)
    certificate_hash = Column(String)
    audit_root_hash = Column(String)
    audit_chain_hash = Column(String)
    evidence_hash = Column(String)
    signature = Column(String)
    verification_status = Column(String)
    status = Column(String)
    metadata_info = Column(JSON) # named metadata_info because metadata is reserved in SQLAlchemy
    generated_at = Column(DateTime(timezone=True), default=func.now())
    created_at = Column(DateTime(timezone=True), default=func.now())

    sanitization_job = relationship("SanitizationJob", back_populates="certificates")

class CaseExport(Base):
    __tablename__ = 'case_exports'
    id = Column(String, primary_key=True, default=generate_uuid)
    case_id = Column(String, ForeignKey('forensic_cases.id'), index=True)
    organization_id = Column(String, ForeignKey('organizations.id'), index=True)
    requested_by = Column(String, ForeignKey('users.id'))
    status = Column(String, default="QUEUED") # QUEUED, BUILDING, VERIFYING, COMPLETED, FAILED
    package_key = Column(String, nullable=True)
    package_sha256 = Column(String, nullable=True)
    package_size = Column(BigInteger, nullable=True)
    format_version = Column(String, default="1.0")
    certificate_id = Column(String, ForeignKey('certificates.id'), nullable=True)
    manifest_sha256 = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    case = relationship("ForensicCase")
    organization = relationship("Organization")
    requester = relationship("User")

class ChainOfCustodyEvent(Base):
    __tablename__ = 'chain_of_custody_events'
    id = Column(String, primary_key=True, default=generate_uuid)
    organization_id = Column(String, ForeignKey('organizations.id'), index=True, nullable=False)
    case_id = Column(String, ForeignKey('forensic_cases.id'), index=True, nullable=False)
    evidence_id = Column(String, ForeignKey('evidence.id'), index=True, nullable=True)
    evidence_image_id = Column(String, ForeignKey('evidence_images.id'), index=True, nullable=True)
    
    event_type = Column(String, nullable=False)
    actor_type = Column(String, nullable=False) # e.g. "USER", "AGENT", "SYSTEM"
    actor_id = Column(String, nullable=True)
    agent_id = Column(String, ForeignKey('agents.id'), nullable=True)
    
    sequence_number = Column(Integer, ForeignKey('audit_logs.sequence_number'), index=True, nullable=False)
    previous_event_hash = Column(String, nullable=False)
    event_hash = Column(String, unique=True, nullable=False)
    
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), index=True)

    organization = relationship("Organization")
    case = relationship("ForensicCase")
    evidence = relationship("Evidence")
    evidence_image = relationship("EvidenceImage")
    agent = relationship("Agent")
