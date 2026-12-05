from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class ResolutionModel(BaseModel):
    id: str
    incident_id: str
    branch_id: Optional[str] = None
    title: str
    reason: str
    supporting_evidence: List[str] = Field(default_factory=list)
    expected_observation: str
    verification_method: str
    safety_considerations: str
    requires_engineer_approval: bool = True
    status: str = "suggested"
    verified_by: Optional[str] = None
    verification_notes: str = ""
    verified_at: Optional[str] = None
    created_at: str
