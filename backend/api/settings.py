from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends

from backend.core.config import Settings, get_settings
from backend.database.repositories import SettingsRepository
from backend.database.seed import DEFAULT_SETTINGS
from backend.schemas.settings import SettingsResponse, SettingsUpdateRequest

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _build_settings_response(settings: Settings) -> SettingsResponse:
    db_path = settings.resolved_database_path
    upload_dir = settings.resolved_upload_dir
    repo = SettingsRepository(str(db_path))
    stored = repo.get_all()

    upload_bytes = 0
    upload_files = 0
    if upload_dir.exists():
        for item in upload_dir.iterdir():
            if item.is_file():
                upload_files += 1
                upload_bytes += item.stat().st_size

    db_size = db_path.stat().st_size if db_path.exists() else 0

    return SettingsResponse(
        user_profile=stored.get("user_profile", DEFAULT_SETTINGS["user_profile"]),
        application_preferences=stored.get(
            "application_preferences", DEFAULT_SETTINGS["application_preferences"]
        ),
        model_configuration=stored.get(
            "model_configuration", DEFAULT_SETTINGS["model_configuration"]
        ),
        storage_info={
            "database_path": str(db_path),
            "database_size_bytes": db_size,
            "upload_dir": str(upload_dir),
            "uploaded_file_count": upload_files,
            "uploaded_total_bytes": upload_bytes,
            "sample_dataset_path": str(settings.resolved_sample_metropt3_path),
            "sample_dataset_exists": settings.resolved_sample_metropt3_path.exists(),
        },
        about={
            "name": "CausalTwin",
            "tagline": "From sensor anomalies to evidence-based failure investigation.",
            "workflow": "DETECT -> UNDERSTAND -> EXPERIMENT -> ACT",
            "version": settings.app_version,
            "authentication": "Disabled (local engineering workspace; no fake auth)",
        },
    )


@router.get("", response_model=SettingsResponse)
def get_app_settings(settings: Settings = Depends(get_settings)) -> SettingsResponse:
    return _build_settings_response(settings)


@router.put("", response_model=SettingsResponse)
def update_app_settings(
    payload: SettingsUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> SettingsResponse:
    repo = SettingsRepository(str(settings.resolved_database_path))
    current = repo.get_all()
    updates: Dict[str, Any] = {}
    if payload.user_profile is not None:
        merged = {**current.get("user_profile", DEFAULT_SETTINGS["user_profile"]), **payload.user_profile}
        updates["user_profile"] = merged
    if payload.application_preferences is not None:
        merged = {
            **current.get("application_preferences", DEFAULT_SETTINGS["application_preferences"]),
            **payload.application_preferences,
        }
        updates["application_preferences"] = merged
    if payload.model_configuration is not None:
        merged = {
            **current.get("model_configuration", DEFAULT_SETTINGS["model_configuration"]),
            **payload.model_configuration,
        }
        updates["model_configuration"] = merged
    if updates:
        repo.set_many(updates)
    return _build_settings_response(settings)
