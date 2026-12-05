from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request

from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.core.jobs import JobManager
from backend.database.repositories import AnalysisRepository
from backend.schemas.analysis import AnomalyDetectionRequest, CorrelationAnalysisRequest
from backend.services.analysis_service import run_anomaly_detection, run_correlation_analysis

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


def _get_job_manager(request: Request) -> JobManager:
    return request.app.state.job_manager


@router.post("/anomaly")
def execute_anomaly_detection(
    payload: AnomalyDetectionRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    db_path = str(settings.resolved_database_path)
    if payload.async_mode:
        job = _get_job_manager(request).submit(
            job_type="anomaly_detection",
            dataset_id=payload.dataset_id,
            project_id=payload.project_id,
            fn=lambda cb: run_anomaly_detection(
                db_path=db_path,
                dataset_id=payload.dataset_id,
                sensors=payload.sensors,
                contamination=payload.contamination,
                n_estimators=payload.n_estimators,
                random_state=payload.random_state,
                max_rows=payload.max_rows,
                project_id=payload.project_id,
                progress_cb=cb,
            ),
        )
        return {"mode": "async", "job": job}

    res = run_anomaly_detection(
        db_path=db_path,
        dataset_id=payload.dataset_id,
        sensors=payload.sensors,
        contamination=payload.contamination,
        n_estimators=payload.n_estimators,
        random_state=payload.random_state,
        max_rows=payload.max_rows,
        project_id=payload.project_id,
    )
    return {"mode": "sync", **res}


@router.post("/correlation")
def execute_correlation_analysis(
    payload: CorrelationAnalysisRequest,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    db_path = str(settings.resolved_database_path)
    return run_correlation_analysis(
        db_path=db_path,
        dataset_id=payload.dataset_id,
        sensors=payload.sensors,
        threshold=payload.threshold,
        max_rows=payload.max_rows,
        project_id=payload.project_id,
    )


@router.get("")
def list_analysis_runs(
    project_id: Optional[str] = Query(default=None),
    dataset_id: Optional[str] = Query(default=None),
    analysis_type: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> List[Dict[str, Any]]:
    repo = AnalysisRepository(str(settings.resolved_database_path))
    return repo.list_runs(
        project_id=project_id,
        dataset_id=dataset_id,
        analysis_type=analysis_type,
    )


@router.get("/{run_id}")
def get_analysis_run(
    run_id: str,
    severity: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    repo = AnalysisRepository(str(settings.resolved_database_path))
    run = repo.get_run(run_id)
    if not run:
        raise AppError("Analysis run not found.", status_code=404, code="ANALYSIS_RUN_NOT_FOUND")
    records = repo.get_anomaly_records(run_id, limit=limit, severity=severity)
    return {
        "run": run,
        "anomaly_records": records,
    }
