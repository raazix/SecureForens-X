from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime

class CaseExportCreate(BaseModel):
    # For now, default to metadata only. Future extension can add include_evidence_content: bool = False
    pass

class CaseExportResponse(BaseModel):
    id: str
    case_id: str
    organization_id: str
    requested_by: str
    status: str
    format_version: str
    package_size: Optional[int] = None
    package_sha256: Optional[str] = None
    manifest_sha256: Optional[str] = None
    certificate_id: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class CaseExportVerifyResponse(BaseModel):
    export_id: str
    status: str
    is_valid: bool
    details: str
