from __future__ import annotations

from typing import Any, Dict, List
from pydantic import BaseModel, Field


class HypothesisModel(BaseModel):
    id: str
    incident_id: str
    category: str
    title: str
    description: str
    expected_behaviour: Dict[str, Any] = Field(default_factory=dict)
    observed_behaviour: Dict[str, Any] = Field(default_factory=dict)
    supporting_evidence: List[str] = Field(default_factory=list)
    contradicting_evidence: List[str] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    temporal_consistency: float = 0.0
    historical_similarity: float = 0.0
    evidence_quality: float = 0.0
    heuristic_score: float = 0.0
    score_explanation: str = ""
    suggested_verification: str = ""
    created_at: str
