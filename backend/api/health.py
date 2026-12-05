from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from backend.core.config import Settings, get_settings
from backend.database.connection import check_database_integrity
from backend.schemas.common import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    db_ok = check_database_integrity(str(settings.resolved_database_path))
    sample_ok = settings.resolved_sample_metropt3_path.exists()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database_ok=db_ok,
        sample_dataset_available=sample_ok,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
