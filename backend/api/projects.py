from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.database.repositories import DatasetRepository, ProjectRepository
from backend.schemas.projects import ProjectCreate, ProjectResponse, ProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=List[ProjectResponse])
def list_projects(
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> List[ProjectResponse]:
    repo = ProjectRepository(str(settings.resolved_database_path))
    rows = repo.list(status=status, search=search)
    return [ProjectResponse(**r) for r in rows]


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(
    payload: ProjectCreate,
    settings: Settings = Depends(get_settings),
) -> ProjectResponse:
    db_path = str(settings.resolved_database_path)
    if payload.dataset_id:
        ds = DatasetRepository(db_path).get(payload.dataset_id)
        if not ds:
            raise AppError(
                "Associated dataset not found.",
                status_code=404,
                code="DATASET_NOT_FOUND",
            )
    repo = ProjectRepository(db_path)
    created = repo.create(
        name=payload.name.strip(),
        description=payload.description.strip(),
        equipment_name=payload.equipment_name.strip(),
        dataset_id=payload.dataset_id,
    )
    return ProjectResponse(**created)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    settings: Settings = Depends(get_settings),
) -> ProjectResponse:
    repo = ProjectRepository(str(settings.resolved_database_path))
    row = repo.get(project_id)
    if not row:
        raise AppError("Project not found.", status_code=404, code="PROJECT_NOT_FOUND")
    return ProjectResponse(**row)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    settings: Settings = Depends(get_settings),
) -> ProjectResponse:
    db_path = str(settings.resolved_database_path)
    if payload.dataset_id:
        ds = DatasetRepository(db_path).get(payload.dataset_id)
        if not ds:
            raise AppError(
                "Associated dataset not found.",
                status_code=404,
                code="DATASET_NOT_FOUND",
            )
    repo = ProjectRepository(db_path)
    updated = repo.update(
        project_id=project_id,
        name=payload.name.strip() if payload.name is not None else None,
        description=payload.description.strip() if payload.description is not None else None,
        equipment_name=payload.equipment_name.strip() if payload.equipment_name is not None else None,
        dataset_id=payload.dataset_id,
        clear_dataset=payload.clear_dataset,
        status=payload.status,
    )
    if not updated:
        raise AppError("Project not found.", status_code=404, code="PROJECT_NOT_FOUND")
    return ProjectResponse(**updated)


@router.post("/{project_id}/archive", response_model=ProjectResponse)
def archive_project(
    project_id: str,
    settings: Settings = Depends(get_settings),
) -> ProjectResponse:
    repo = ProjectRepository(str(settings.resolved_database_path))
    updated = repo.update(project_id=project_id, status="archived")
    if not updated:
        raise AppError("Project not found.", status_code=404, code="PROJECT_NOT_FOUND")
    return ProjectResponse(**updated)


@router.post("/{project_id}/restore", response_model=ProjectResponse)
def restore_project(
    project_id: str,
    settings: Settings = Depends(get_settings),
) -> ProjectResponse:
    repo = ProjectRepository(str(settings.resolved_database_path))
    updated = repo.update(project_id=project_id, status="active")
    if not updated:
        raise AppError("Project not found.", status_code=404, code="PROJECT_NOT_FOUND")
    return ProjectResponse(**updated)
