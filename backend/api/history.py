from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from backend.core.config import Settings, get_settings
from backend.services.report_service import (
    export_history_report,
    get_history_run_detail,
    list_history_entries,
)

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
def get_history(
    project_id: Optional[str] = Query(default=None),
    dataset_id: Optional[str] = Query(default=None),
    analysis_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    sort: str = Query(default="desc", pattern="^(asc|desc)$"),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    return list_history_entries(
        db_path=str(settings.resolved_database_path),
        project_id=project_id,
        dataset_id=dataset_id,
        analysis_type=analysis_type,
        search=search,
        sort=sort,
    )


@router.get("/{run_id}")
def get_history_detail(
    run_id: str,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    return get_history_run_detail(
        db_path=str(settings.resolved_database_path),
        run_id=run_id,
    )


@router.get("/{run_id}/export")
def export_history(
    run_id: str,
    format: str = Query(default="json", pattern="^(json|csv|md)$"),
    settings: Settings = Depends(get_settings),
) -> Response:
    content, media_type, filename = export_history_report(
        db_path=str(settings.resolved_database_path),
        run_id=run_id,
        fmt=format,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
