from pydantic import BaseModel, ConfigDict
from typing import List, Dict, Any, Optional
from datetime import datetime

class ComplianceControl(BaseModel):
    control_id: str
    status: str
    severity: str
    description: str
    evidence: List[Dict[str, Any]]

class IntegritySummary(BaseModel):
    audit_chain: str
    custody_chain: str
    evidence_hashes: str
    acquisition_hashes: str
    storage_verification: str
    certificate_verification: str
    export_verification: str

class CaseComplianceReport(BaseModel):
    case_id: str
    organization_id: str
    lifecycle_state: str
    evidence_summary: Dict[str, Any]
    acquisition_summary: Dict[str, Any]
    storage_integrity: Dict[str, Any]
    scan_health: Dict[str, Any]
    artifact_summary: Dict[str, Any]
    review_summary: Dict[str, Any]
    certificate_summary: Dict[str, Any]
    custody_chain: Dict[str, Any]
    governance: Dict[str, Any]
    retention: Dict[str, Any]
    legal_hold: Dict[str, Any]
    agent_provenance: Dict[str, Any]
    audit_summary: Dict[str, Any]
    export_summary: Dict[str, Any]
    controls: List[ComplianceControl]
    compliance_score: int
    compliance_status: str
    critical_failures: int
    warnings: int
    passed_controls: int
    failed_controls: int
    integrity_summary: IntegritySummary
    
    schema_version: str
    generated_from: str
    source_records_summary: Dict[str, Any]
    report_hash: str
    
    model_config = ConfigDict(from_attributes=True)

class OrganizationComplianceReport(BaseModel):
    organization_id: str
    total_cases: int
    active_cases: int
    archived_cases: int
    evidence_totals: int
    sealed_evidence: int
    unsealed_evidence: int
    acquisition_failures: int
    scan_failures: int
    certificate_failures: int
    custody_failures: int
    governance_failures: int
    review_backlog: int
    agent_health: Dict[str, Any]
    storage_health: Dict[str, Any]
    retention_status: Dict[str, Any]
    legal_holds: int
    export_activity: Dict[str, Any]
    audit_activity: Dict[str, Any]
    compliance_score: int
    compliance_status: str
    
    schema_version: str
    generated_from: str
    source_records_summary: Dict[str, Any]
    report_hash: str
    
    model_config = ConfigDict(from_attributes=True)

class ReadinessCheck(BaseModel):
    name: str
    status: str
    message: str

class OperationalReadiness(BaseModel):
    overall_status: str
    checks: List[ReadinessCheck]
    
    model_config = ConfigDict(from_attributes=True)

class ComplianceExportResponse(BaseModel):
    export_id: str
    status: str
    message: str
