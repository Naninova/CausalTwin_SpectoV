from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.database.repositories import SimulationRepository
from backend.schemas.analysis import SimulatorRunRequest
from backend.services.simulator_service import run_predictive_simulation

router = APIRouter(prefix="/api/simulator", tags=["simulator"])


@router.post("/run")
def execute_simulation(
    payload: SimulatorRunRequest,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    return run_predictive_simulation(
        db_path=str(settings.resolved_database_path),
        dataset_id=payload.dataset_id,
        target_sensor=payload.target_sensor,
        feature_sensors=payload.feature_sensors,
        horizon_rows=payload.horizon_rows,
        gap_threshold_seconds=payload.gap_threshold_seconds,
        n_estimators=payload.n_estimators,
        max_rows=payload.max_rows,
        scenario_inputs=payload.scenario_inputs,
        project_id=payload.project_id,
    )


@router.get("")
def list_simulations(
    project_id: Optional[str] = Query(default=None),
    dataset_id: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> List[Dict[str, Any]]:
    return SimulationRepository(str(settings.resolved_database_path)).list(
        project_id=project_id, dataset_id=dataset_id
    )


@router.get("/{run_id}")
def get_simulation(
    run_id: str,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    sim = SimulationRepository(str(settings.resolved_database_path)).get(run_id)
    if not sim:
        raise AppError("Simulation run not found.", status_code=404, code="SIMULATION_NOT_FOUND")
    return sim
