from __future__ import annotations

from typing import Optional
from pydantic import BaseModel


class EvidenceModel(BaseModel):
    id: str
    branch_id: str
    incident_id: str
    polarity: str
    source: str
    description: str
    sensor_name: Optional[str] = None
    observed_value: Optional[float] = None
    expected_range: Optional[str] = None
    weight: float = 0.1
    created_at: str
