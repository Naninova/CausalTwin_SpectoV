from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class IncidentModel(BaseModel):
    id: str
    project_id: Optional[str] = None
    machine_id: str
    dataset_ref: str
    source_run_id: Optional[str] = None
    timestamp: str
    title: str
    summary: str = ""
    sensor_measurements: Dict[str, Any] = Field(default_factory=dict)
    detected_anomaly: Dict[str, Any] = Field(default_factory=dict)
    operating_regime: Dict[str, Any] = Field(default_factory=dict)
    event_sequence: List[Dict[str, Any]] = Field(default_factory=list)
    resolution_status: str = "investigating"
    engineer_verified: bool = False
    engineer_notes: str = ""
    is_synthetic_scenario: bool = False
    created_at: str
    updated_at: str
