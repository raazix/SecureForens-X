from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime

# Phase 29: Enterprise Intelligence Schemas

class RiskSummary(BaseModel):
    risk_level: str
    score: int
    reasons: List[str]

class PendingAction(BaseModel):
    action_id: str
    case_id: Optional[str] = None
    resource_id: Optional[str] = None
    action_type: str
    priority: str
    reason: str
    required_role: str
    created_at: Optional[datetime] = None

class AgentHealthStatus(BaseModel):
    agent_id: str
    agent_name: str
    platform: Optional[str] = None
    agent_version: Optional[str] = None
    status: str
    credential_status: str
    last_seen: Optional[datetime] = None
    last_authenticated_at: Optional[datetime] = None
    capabilities: Optional[Dict[str, Any]] = None

class CaseIntelligenceView(BaseModel):
    case_id: str
    name: str
    status: str
    risk_level: str
    risk_score: int
    risk_reasons: List[str]
    evidence_status: str
    acquisition_status: str
    scan_status: str
    review_status: str
    certificate_status: str
    pending_actions: List[PendingAction]
    last_activity: Optional[datetime] = None

class EvidenceGovernanceSummary(BaseModel):
    total_registered: int
    total_acquired: int
    total_verified: int
    total_sealed: int
    images_verified: int
    images_failed: int
    legal_holds: int
    retention_warnings: int
    immutable_objects: int
    integrity_failures: int

class PipelineHealthSummary(BaseModel):
    acquisitions_total: int
    acquisitions_running: int
    acquisitions_completed: int
    acquisitions_failed: int
    scans_total: int
    scans_running: int
    scans_completed: int
    scans_failed: int

class AuditActivitySummary(BaseModel):
    events: List[Dict[str, Any]]

class ArtifactReviewIntelligence(BaseModel):
    total_candidates: int
    reviewed: int
    pending: int
    relevant: int
    not_relevant: int
    needs_reconstruction: int
    verified: int
    rejected: int

class DashboardOverviewResponse(BaseModel):
    organization_id: str
    generated_at: datetime
    active_cases: int
    cases_by_status: Dict[str, int]
    evidence_governance: EvidenceGovernanceSummary
    pipeline_health: PipelineHealthSummary
    artifact_review: ArtifactReviewIntelligence
    agents_total: int
    agents_online: int
    agents_offline: int
    agents_error: int
    pending_sensitive_operations: int
    recent_activity: List[Dict[str, Any]]
