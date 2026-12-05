from __future__ import annotations

from typing import Any, Dict
from pydantic import BaseModel, Field


class EventModel(BaseModel):
    id: str
    incident_id: str
    event_type: str
    timestamp: str
    description: str
    sensor_snapshot: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: str
