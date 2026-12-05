from __future__ import annotations

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class AlertModel(BaseModel):
    id: str
    dedup_key: str
    severity: str
    incident_id: Optional[str] = None
    branch_id: Optional[str] = None
    description: str
    supporting_evidence: Dict[str, Any] = Field(default_factory=dict)
    recommended_next_step: str
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[str] = None
    occurrence_count: int = 1
    timestamp: str
    updated_at: str
