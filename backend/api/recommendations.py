from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.database.repositories import RecommendationRepository
from backend.schemas.analysis import RecommendationGenerateRequest
from backend.services.recommendation_service import generate_recommendations_for_run

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


@router.post("/generate")
def generate_recommendations(
    payload: RecommendationGenerateRequest,
    settings: Settings = Depends(get_settings),
) -> List[Dict[str, Any]]:
    return generate_recommendations_for_run(
        db_path=str(settings.resolved_database_path),
        analysis_run_id=payload.analysis_run_id,
        project_id=payload.project_id,
    )


@router.get("")
def list_recommendations(
    project_id: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    analysis_run_id: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> List[Dict[str, Any]]:
    return RecommendationRepository(str(settings.resolved_database_path)).list(
        project_id=project_id,
        priority=priority,
        analysis_run_id=analysis_run_id,
        date_from=date_from,
    )


@router.get("/{rec_id}")
def get_recommendation(
    rec_id: str,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    rec = RecommendationRepository(str(settings.resolved_database_path)).get(rec_id)
    if not rec:
        raise AppError("Recommendation not found.", status_code=404, code="RECOMMENDATION_NOT_FOUND")
    return rec
