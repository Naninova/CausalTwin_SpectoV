from __future__ import annotations

from typing import Any, Dict, Optional
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str
    database_ok: bool
    sample_dataset_available: bool
    timestamp: str


class JobResponse(BaseModel):
    id: str
    job_type: str
    dataset_id: Optional[str] = None
    project_id: Optional[str] = None
    status: str
    progress: int
    message: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: str
    updated_at: str
