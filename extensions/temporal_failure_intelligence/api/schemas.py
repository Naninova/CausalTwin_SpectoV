from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CreateIncidentRequest(BaseModel):
    project_id: Optional[str] = None
    machine_id: str = Field(default="MetroPT-3 APU", min_length=1, max_length=120)
    dataset_ref: str = Field(default="sample-metropt3-air-compressor")
    source_run_id: Optional[str] = None
    timestamp: Optional[str] = None
    title: str = Field(..., min_length=3, max_length=200)
    summary: str = Field(default="", max_length=1000)
    sensor_measurements: Dict[str, Any] = Field(default_factory=dict)
    detected_anomaly: Dict[str, Any] = Field(default_factory=dict)
    event_sequence: List[Dict[str, Any]] = Field(default_factory=list)
    preceding_gap_seconds: Optional[float] = None
    monitoring_mode: str = Field(
        default="historical_dataset_analysis",
        pattern="^(historical_dataset_analysis|periodic_monitoring|simulated_streaming|live_telemetry)$",
    )
    is_synthetic_scenario: bool = False


class ImportBaselineRequest(BaseModel):
    project_id: Optional[str] = None
    machine_id: str = Field(default="MetroPT-3 APU", min_length=1, max_length=120)


class MonitorScanRequest(BaseModel):
    project_id: Optional[str] = None
    monitoring_mode: str = Field(
        default="periodic_monitoring",
        pattern="^(historical_dataset_analysis|periodic_monitoring|simulated_streaming)$",
    )
    anomaly_rate_threshold: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class CreateChildBranchRequest(BaseModel):
    project_id: Optional[str] = None
    parent_branch_id: str
    title: str = Field(..., min_length=2, max_length=160)
    hypothesis_text: str = Field(..., min_length=3, max_length=1000)
    suggested_next: str = Field(default="", max_length=400)


class AddEvidenceRequest(BaseModel):
    project_id: Optional[str] = None
    polarity: str = Field(..., pattern="^(supporting|contradicting|missing)$")
    source: str = Field(default="engineer_observation", min_length=1, max_length=120)
    description: str = Field(..., min_length=3, max_length=800)
    sensor_name: Optional[str] = None
    observed_value: Optional[float] = None
    expected_range: Optional[str] = None
    allow_prune: bool = True


class EvaluateBranchRequest(BaseModel):
    project_id: Optional[str] = None
    change_reason: str = Field(default="Manual re-evaluation triggered by engineer")
    allow_prune: bool = True


class VerifyResolutionRequest(BaseModel):
    project_id: Optional[str] = None
    status: str = Field(
        ...,
        pattern="^(proposed|awaiting_approval|approved_for_inspection|verified|rejected|unresolved)$",
    )
    verified_by: str = Field(default="Lead Engineer", min_length=1, max_length=120)
    verification_notes: str = Field(default="", max_length=1000)


class RegimeDetectRequest(BaseModel):
    project_id: Optional[str] = None
    dataset_ref: str = "sample-metropt3-air-compressor"
    max_rows: int = Field(default=500, ge=20, le=20000)


class AcknowledgeAlertRequest(BaseModel):
    project_id: Optional[str] = None
    acknowledged_by: str = Field(default="Engineer", min_length=1, max_length=120)


class JarvisChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    incident_id: Optional[str] = None
    project_id: Optional[str] = None


class JarvisVoiceRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=2000)
    incident_id: Optional[str] = None
    project_id: Optional[str] = None


class MetroPT3WindowIncidentRequest(BaseModel):
    project_id: Optional[str] = None
    window_id: str = Field(default="window-1", pattern="^window-[1-4]$")
    machine_id: str = Field(default="MetroPT-3 APU", min_length=1, max_length=120)


class BranchStatusUpdateRequest(BaseModel):
    project_id: Optional[str] = None
    status: str = Field(
        ...,
        pattern="^(active|investigating|supported|contradicted|pruned|unresolved)$",
    )
    reason: str = Field(..., min_length=3, max_length=600)


class CausalDiscoveryRequest(BaseModel):
    project_id: Optional[str] = None
    dataset_ref: str = "sample-metropt3-air-compressor"
    source_mode: str = Field(default="historical_csv", pattern="^(historical_csv|simulated_live)$")
    regime_filter: str = Field(
        default="all", pattern="^(all|idle|normal_operation|high_load)$"
    )
    sensors: List[str] = Field(default_factory=list)
    max_lag: int = Field(default=3, ge=1, le=5)
    alpha: float = Field(default=0.05, gt=0.0, le=0.25)
    max_rows: int = Field(default=5000, ge=30, le=50000)


class WhatIfSimulateRequest(BaseModel):
    project_id: Optional[str] = None
    dataset_ref: str = "sample-metropt3-air-compressor"
    source_mode: str = Field(default="historical_csv", pattern="^(historical_csv|simulated_live)$")
    causal_run_id: Optional[str] = None
    intervened_sensor: str
    target_sensor: str = "Oil_temperature"
    delta_percent: float = Field(..., ge=-50.0, le=50.0)
    max_rows: int = Field(default=5000, ge=30, le=50000)


class MinimalInterventionRequest(BaseModel):
    project_id: Optional[str] = None
    dataset_ref: str = "sample-metropt3-air-compressor"
    source_mode: str = Field(default="historical_csv", pattern="^(historical_csv|simulated_live)$")
    causal_run_id: Optional[str] = None
    target_sensor: str = "Oil_temperature"
    target_improvement_percent: float = Field(default=2.0, gt=0.0, le=40.0)
    direction: str = Field(default="reduce", pattern="^(reduce|increase)$")
    candidate_sensors: List[str] = Field(default_factory=list)
    max_rows: int = Field(default=5000, ge=30, le=50000)


class LiveStreamStartRequest(BaseModel):
    scenario: str = Field(default="normal", pattern="^(normal|air_leak|thermal_drift)$")
    interval_seconds: float = Field(default=1.0, ge=0.2, le=10.0)
    seed_initial_rows: int = Field(default=35, ge=5, le=100)


class LiveStreamStepRequest(BaseModel):
    scenario: Optional[str] = Field(default=None, pattern="^(normal|air_leak|thermal_drift)$")
