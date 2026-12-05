from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query

from backend.core.config import Settings, get_settings
from backend.database.repositories import RelationshipGraphRepository
from backend.schemas.analysis import CausalGraphRequest
from backend.services.graph_service import build_relationship_graph

router = APIRouter(prefix="/api/causal-graph", tags=["causal-graph"])


@router.post("")
def generate_causal_graph(
    payload: CausalGraphRequest,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    return build_relationship_graph(
        db_path=str(settings.resolved_database_path),
        dataset_id=payload.dataset_id,
        sensors=payload.sensors,
        threshold=payload.threshold,
        method=payload.method,
        max_rows=payload.max_rows,
        project_id=payload.project_id,
    )


@router.get("/{dataset_id}")
def get_dataset_causal_graph(
    dataset_id: str,
    threshold: float = Query(default=0.40, ge=0.0, le=1.0),
    method: str = Query(default="pearson", pattern="^(pearson|spearman)$"),
    project_id: Optional[str] = Query(default=None),
    refresh: bool = Query(default=False),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    db_path = str(settings.resolved_database_path)
    if not refresh:
        latest = RelationshipGraphRepository(db_path).get_latest_by_dataset(dataset_id)
        if latest and abs(float(latest["threshold"]) - threshold) < 1e-6 and latest["method"].startswith(method):
            return {
                **latest,
                "causal_discovery_validated": False,
                "is_directed": False,
                "limitations": [
                    "Undirected statistical correlation only; correlation does not prove causation.",
                    "No causal direction or intervention effect is claimed or inferred.",
                ],
            }

    return build_relationship_graph(
        db_path=db_path,
        dataset_id=dataset_id,
        sensors=[],
        threshold=threshold,
        method=method,
        project_id=project_id,
    )
