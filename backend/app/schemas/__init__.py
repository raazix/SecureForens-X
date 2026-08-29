from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class PaginationParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)

class OrganizationResponse(BaseModel):
    id: str
    name: str
    status: str
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class UserResponse(BaseModel):
    id: str
    username: str
    display_name: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class OrganizationMembershipResponse(BaseModel):
    id: str
    organization_id: str
    user_id: str
    role: str
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class SensitiveOperationRequestCreate(BaseModel):
    operation_type: str
    resource_id: str
    reason: Optional[str] = None

class SensitiveOperationRequestResponse(BaseModel):
    id: str
    organization_id: str
    requested_by: str
    operation_type: str
    resource_id: str
    status: str
    approved_by: Optional[str] = None
    requested_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    reason: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class AgentBase(BaseModel):
    agent_name: str
    agent_version: Optional[str] = None
    platform: Optional[str] = None
    status: Optional[str] = "ONLINE"
    capabilities: Optional[Dict[str, Any]] = None

class AgentCreate(AgentBase):
    pass

class AgentResponse(AgentBase):
    id: str
    organization_id: str
    last_seen: Optional[datetime] = None
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class DeviceBase(BaseModel):
    device_id: str
    name: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    device_type: Optional[str] = None
    bus_type: Optional[str] = None
    capacity: Optional[int] = None
    filesystem: Optional[str] = None
    drive_letter: Optional[str] = None
    removable: Optional[bool] = None
    system_disk: Optional[bool] = None
    boot_disk: Optional[bool] = None
    read_only: Optional[bool] = None
    risk_level: Optional[str] = None
    physical_disk_identity: Optional[str] = None

class DeviceCreate(DeviceBase):
    pass

class DeviceResponse(DeviceBase):
    id: str
    physical_disk_identity: Optional[str] = None
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class ForensicCaseBase(BaseModel):
    case_id: str
    name: str
    description: Optional[str] = None
    investigator: Optional[str] = None
    status: Optional[str] = "DRAFT"

class ForensicCaseCreate(ForensicCaseBase):
    device_id: Optional[str] = None

class ForensicCaseResponse(ForensicCaseBase):
    id: str
    device_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class EvidenceBase(BaseModel):
    case_id: str
    source_device_id: Optional[str] = None
    evidence_type: Optional[str] = None
    source_path: Optional[str] = None
    storage_path: Optional[str] = None
    size: Optional[int] = None
    sha256: Optional[str] = None
    acquisition_status: Optional[str] = None
    status: Optional[str] = "REGISTERED"
    read_only_flag: Optional[bool] = None
    metadata_json: Optional[Dict[str, Any]] = None

class EvidenceCreate(EvidenceBase):
    pass

class EvidenceResponse(EvidenceBase):
    id: str
    acquisition_timestamp: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    images: List['EvidenceImageResponse'] = []
    model_config = ConfigDict(from_attributes=True)

class AcquisitionJobBase(BaseModel):
    evidence_id: str
    status: str = "QUEUED"

class AcquisitionJobCreate(AcquisitionJobBase):
    pass

class AcquisitionStartRequest(BaseModel):
    evidence_id: str
    agent_id: Optional[str] = None
    device_id: Optional[str] = None

class AcquisitionJobResponse(AcquisitionJobBase):
    id: str
    progress: Optional[int] = None
    processed_bytes: Optional[int] = None
    total_bytes: Optional[int] = None
    current_stage: Optional[str] = None
    celery_task_id: Optional[str] = None
    retry_count: Optional[int] = None
    operation_id: Optional[str] = None
    source_sha256: Optional[str] = None
    source_md5: Optional[str] = None
    output_sha256: Optional[str] = None
    output_md5: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class EvidenceImageBase(BaseModel):
    evidence_id: str
    acquisition_job_id: str
    image_type: str
    image_path: str
    source_size: int
    sha256_hash: str
    md5_hash: str
    status: str
    metadata_json: Optional[Dict[str, Any]] = None

class EvidenceImageCreate(EvidenceImageBase):
    pass

class EvidenceImageResponse(EvidenceImageBase):
    id: str
    storage_provider: Optional[str] = "LOCAL"
    is_immutable: Optional[bool] = False
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)



class ScanJobBase(BaseModel):
    evidence_id: str
    status: str = "CREATED"
    source_hash: Optional[str] = None
    configuration: Optional[Dict[str, Any]] = None

class ScanJobCreate(ScanJobBase):
    scan_job_id: str

class ScanJobResponse(ScanJobBase):
    id: str
    scan_job_id: str
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result_summary: Optional[str] = None
    error_information: Optional[str] = None
    
    # Async Job Fields
    celery_task_id: Optional[str] = None
    progress: Optional[int] = None
    current_stage: Optional[str] = None
    retry_count: Optional[int] = None
    operation_id: Optional[str] = None
    source_type: Optional[str] = None
    evidence_image_id: Optional[str] = None
    source_path: Optional[str] = None
    source_size: Optional[int] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class RecoveredFileResponse(BaseModel):
    id: str
    recovered_file_id: str
    scan_job_id: str
    case_id: str
    filename: Optional[str] = None
    file_type: Optional[str] = None
    size: Optional[int] = None
    source_offset: Optional[int] = None
    source_length: Optional[int] = None
    storage_path: Optional[str] = None
    sha256: Optional[str] = None
    recovery_method: Optional[str] = None
    confidence_score: Optional[float] = None
    confidence_explanation: Optional[str] = None
    validation_status: Optional[str] = None
    reconstruction_status: Optional[str] = None
    candidate_number: Optional[int] = None
    source_candidate_id: Optional[str] = None
    source_fragments: Optional[Any] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class ArtifactCandidateResponse(BaseModel):
    id: str
    candidate_id: str
    scan_job_id: str
    evidence_id: str
    file_type: Optional[str] = None
    signature: Optional[str] = None
    source_offset: Optional[int] = None
    estimated_length: Optional[int] = None
    confidence_score: Optional[float] = None
    confidence_level: Optional[str] = None
    validation_status: Optional[str] = None
    structural_validation: Optional[bool] = None
    start_marker: Optional[str] = None
    end_marker: Optional[str] = None
    reason: Optional[str] = None
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class SanitizationJobBase(BaseModel):
    device_id: Optional[str] = None
    execution_mode: Optional[str] = None
    requested_method: Optional[str] = None
    target_type: Optional[str] = None
    target_path: Optional[str] = None
    pre_operation_hash: Optional[str] = None
    assurance_level: Optional[str] = None

class SanitizationJobCreate(SanitizationJobBase):
    sanitization_job_id: str

class SanitizationJobResponse(SanitizationJobBase):
    id: str
    sanitization_job_id: str
    actual_method: Optional[str] = None
    operation_status: str = "CREATED"
    assurance_status: Optional[str] = None
    snapshot_a: Optional[Dict[str, Any]] = None
    snapshot_b: Optional[Dict[str, Any]] = None
    identity_match_result: Optional[bool] = None
    verification_result: Optional[str] = None
    error_reason: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class VerificationResultResponse(BaseModel):
    id: str
    verification_id: str
    operation_type: Optional[str] = None
    sanitization_job_id: Optional[str] = None
    reference_id: Optional[str] = None
    verification_method: Optional[str] = None
    expected_value: Optional[str] = None
    observed_value: Optional[str] = None
    result: Optional[str] = None
    assurance_level: Optional[str] = None
    verified_at: Optional[datetime] = None
    details: Optional[str] = None
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class AuditLogResponse(BaseModel):
    id: str
    audit_id: str
    case_id: Optional[str] = None
    device_id: Optional[str] = None
    operation_type: Optional[str] = None
    event_type: Optional[str] = None
    event_data: Optional[Dict[str, Any]] = None
    operator: Optional[str] = None
    timestamp: Optional[datetime] = None
    previous_hash: Optional[str] = None
    current_hash: Optional[str] = None
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class CertificateResponse(BaseModel):
    id: str
    certificate_id: str
    sanitization_job_id: Optional[str] = None
    device_id: Optional[str] = None
    case_id: Optional[str] = None
    certificate_number: Optional[str] = None
    certificate_type: Optional[str] = None
    file_path: Optional[str] = None
    json_path: Optional[str] = None
    export_path: Optional[str] = None
    certificate_hash: Optional[str] = None
    audit_root_hash: Optional[str] = None
    audit_chain_hash: Optional[str] = None
    evidence_hash: Optional[str] = None
    signature: Optional[str] = None
    verification_status: Optional[str] = None
    status: Optional[str] = None
    metadata_info: Optional[Dict[str, Any]] = None
    generated_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

# Phase 26: Agent Security Schemas

class AgentChallengeRequest(BaseModel):
    pass # Currently no payload needed, but future expansion possible

class AgentEnrollRequest(BaseModel):
    certificate_fingerprint: str
    certificate_serial: str
    certificate_subject: str
    issued_at: str
    expires_at: str

class AgentChallengeResponse(BaseModel):
    nonce: str
    expires_in_seconds: int

class AgentAuthenticateRequest(BaseModel):
    nonce: str
    signature: str # base64 encoded signature
    public_key_pem: str

class AgentAuthenticateResponse(BaseModel):
    agent_token: str
    status: str

class AgentCapabilitiesResponse(BaseModel):
    capabilities: Dict[str, bool]


# Phase 28: Review and Case Governance

class ArtifactReviewBase(BaseModel):
    decision: str
    reason: Optional[str] = None

class ArtifactReviewCreate(ArtifactReviewBase):
    pass

class ArtifactReviewResponse(ArtifactReviewBase):
    id: str
    artifact_candidate_id: str
    reviewer_id: str
    version: int
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class ReviewChecklistItem(BaseModel):
    check: str
    status: str # PASS, FAIL, WARNING, NOT_APPLICABLE
    reason: str

class CaseReviewChecklistResponse(BaseModel):
    items: List[ReviewChecklistItem]
    can_submit: bool
    can_approve: bool
from .intelligence import *
from .export import *
