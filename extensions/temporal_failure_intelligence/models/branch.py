from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class BranchModel(BaseModel):
    id: str
    parent_branch_id: Optional[str] = None
    incident_id: str
    hypothesis_id: Optional[str] = None
    branch_code: str
    depth: int = 0
    title: str
    hypothesis_text: str
    expected_behaviour: Dict[str, Any] = Field(default_factory=dict)
    observed_behaviour: Dict[str, Any] = Field(default_factory=dict)
    supporting_evidence: List[str] = Field(default_factory=list)
    contradicting_evidence: List[str] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    historical_references: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_score: float = 0.0
    score_explanation: str = ""
    status: str = "active"
    pruning_reason: str = ""
    suggested_next_investigation: str = ""
    created_at: str
    updated_at: str
