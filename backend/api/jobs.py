from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.database.repositories import JobRepository
from backend.schemas.common import JobResponse

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobResponse)
def get_job_status(
    job_id: str,
    settings: Settings = Depends(get_settings),
) -> JobResponse:
    repo = JobRepository(str(settings.resolved_database_path))
    job = repo.get(job_id)
    if not job:
        raise AppError("Background job not found.", status_code=404, code="JOB_NOT_FOUND")
    return JobResponse(**job)
