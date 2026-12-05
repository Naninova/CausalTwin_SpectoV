from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    equipment_name: str = Field(default="", max_length=150)
    dataset_id: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)
    equipment_name: Optional[str] = Field(default=None, max_length=150)
    dataset_id: Optional[str] = None
    clear_dataset: bool = False
    status: Optional[str] = Field(default=None, pattern="^(active|archived)$")


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    equipment_name: str
    dataset_id: Optional[str] = None
    dataset_name: Optional[str] = None
    status: str
    last_analysis_at: Optional[str] = None
    created_at: str
    updated_at: str
