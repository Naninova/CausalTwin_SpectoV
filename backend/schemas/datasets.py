from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DatasetResponse(BaseModel):
    id: str
    name: str
    original_filename: str
    file_size_bytes: int
    row_count: Optional[int] = None
    column_count: Optional[int] = None
    columns: List[str] = Field(default_factory=list)
    dtypes: Dict[str, str] = Field(default_factory=dict)
    validation_status: str
    validation_summary: Optional[Dict[str, Any]] = None
    is_sample: bool
    is_readonly: bool
    benchmark_metadata: Optional[Dict[str, Any]] = None
    created_at: str
    updated_at: str


class DatasetUploadResponse(BaseModel):
    dataset: DatasetResponse
    job_id: Optional[str] = None
    suggested_mapping: Dict[str, Any]


class ColumnMappingRequest(BaseModel):
    timestamp_column: Optional[str] = None
    sensor_mappings: Dict[str, str] = Field(default_factory=dict)
    confirm: bool = True


class ColumnMappingResponse(BaseModel):
    id: str
    dataset_id: str
    timestamp_column: Optional[str] = None
    sensor_mappings: Dict[str, str]
    required_fields_satisfied: bool
    validation_feedback: Dict[str, Any]
    confirmed_at: Optional[str] = None
    created_at: str
    updated_at: str


class DatasetValidateRequest(BaseModel):
    timestamp_column: Optional[str] = None
    gap_threshold_seconds: int = Field(default=310, ge=1, le=86400)
    async_mode: bool = True


class DatasetPreviewResponse(BaseModel):
    dataset_id: str
    dataset_name: str
    is_sample: bool
    is_readonly: bool
    columns: List[str]
    dtypes: Dict[str, str]
    row_count: Optional[int] = None
    column_count: int
    preview_rows: List[Dict[str, Any]]
    missing_summary: Dict[str, int]
    duplicate_count: Optional[int] = None
    timestamp_info: Optional[Dict[str, Any]] = None
    sensor_statistics: Dict[str, Dict[str, Any]]
    suggested_mapping: Dict[str, Any]
    current_mapping: Optional[ColumnMappingResponse] = None
