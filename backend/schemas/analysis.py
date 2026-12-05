from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AnomalyDetectionRequest(BaseModel):
    dataset_id: str
    project_id: Optional[str] = None
    sensors: List[str] = Field(default_factory=list)
    contamination: float = Field(default=0.02, gt=0.0, le=0.25)
    n_estimators: int = Field(default=100, ge=10, le=500)
    random_state: int = Field(default=42, ge=0, le=100000)
    max_rows: int = Field(default=50000, ge=10, le=250000)
    async_mode: bool = False


class CorrelationAnalysisRequest(BaseModel):
    dataset_id: str
    project_id: Optional[str] = None
    sensors: List[str] = Field(default_factory=list)
    threshold: float = Field(default=0.40, ge=0.0, le=1.0)
    max_rows: int = Field(default=100000, ge=10, le=500000)


class CausalGraphRequest(BaseModel):
    dataset_id: str
    project_id: Optional[str] = None
    sensors: List[str] = Field(default_factory=list)
    threshold: float = Field(default=0.40, ge=0.0, le=1.0)
    method: str = Field(default="pearson", pattern="^(pearson|spearman)$")
    max_rows: int = Field(default=100000, ge=10, le=500000)


class SimulatorRunRequest(BaseModel):
    dataset_id: str
    project_id: Optional[str] = None
    target_sensor: str = "Oil_temperature"
    feature_sensors: List[str] = Field(default_factory=lambda: ["Motor_current", "Oil_temperature"])
    horizon_rows: int = Field(default=30, ge=1, le=300)
    gap_threshold_seconds: int = Field(default=310, ge=10, le=86400)
    n_estimators: int = Field(default=80, ge=10, le=300)
    max_rows: int = Field(default=50000, ge=50, le=250000)
    scenario_inputs: Dict[str, float] = Field(default_factory=dict)


class RecommendationGenerateRequest(BaseModel):
    analysis_run_id: str
    project_id: Optional[str] = None
