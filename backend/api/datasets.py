from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile

from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.core.jobs import JobManager
from backend.database.repositories import ColumnMappingRepository, DatasetRepository
from backend.schemas.datasets import (
    ColumnMappingRequest,
    ColumnMappingResponse,
    DatasetPreviewResponse,
    DatasetResponse,
    DatasetUploadResponse,
    DatasetValidateRequest,
)
from backend.services.dataset_service import (
    get_dataset_preview,
    inspect_csv_structure,
    save_column_mapping,
    save_uploaded_csv,
    suggest_column_mapping,
    validate_dataset_file,
)

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def _get_job_manager(request: Request) -> JobManager:
    return request.app.state.job_manager


@router.get("/samples", response_model=List[DatasetResponse])
def list_sample_datasets(
    settings: Settings = Depends(get_settings),
) -> List[DatasetResponse]:
    repo = DatasetRepository(str(settings.resolved_database_path))
    rows = repo.list(samples_only=True)
    return [DatasetResponse(**r) for r in rows]


@router.get("", response_model=List[DatasetResponse])
def list_datasets(
    samples_only: Optional[bool] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> List[DatasetResponse]:
    repo = DatasetRepository(str(settings.resolved_database_path))
    rows = repo.list(samples_only=samples_only)
    return [DatasetResponse(**r) for r in rows]


@router.post("/upload", response_model=DatasetUploadResponse, status_code=201)
async def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    name: Optional[str] = Form(default=None),
    auto_validate: bool = Form(default=True),
    settings: Settings = Depends(get_settings),
) -> DatasetUploadResponse:
    db_path = str(settings.resolved_database_path)
    saved_path, dataset_name, file_size = await save_uploaded_csv(
        file, settings, display_name=name
    )
    struct = inspect_csv_structure(saved_path)
    suggested = suggest_column_mapping(struct["columns"])

    repo = DatasetRepository(db_path)
    dataset = repo.create(
        name=dataset_name,
        original_filename=file.filename or saved_path.name,
        stored_path=str(saved_path),
        file_size_bytes=file_size,
        row_count=None,
        column_count=struct["column_count"],
        columns=struct["columns"],
        dtypes=struct["dtypes"],
        validation_status="validating" if auto_validate else "pending",
        validation_summary=None,
    )

    job_id: Optional[str] = None
    if auto_validate:
        job_manager = _get_job_manager(request)
        job = job_manager.submit(
            job_type="dataset_validation",
            dataset_id=dataset["id"],
            fn=lambda cb: validate_dataset_file(
                db_path=db_path,
                dataset_id=dataset["id"],
                progress_cb=cb,
            ),
        )
        job_id = job["id"]

    return DatasetUploadResponse(
        dataset=DatasetResponse(**dataset),
        job_id=job_id,
        suggested_mapping=suggested,
    )


@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(
    dataset_id: str,
    settings: Settings = Depends(get_settings),
) -> DatasetResponse:
    repo = DatasetRepository(str(settings.resolved_database_path))
    ds = repo.get(dataset_id)
    if not ds:
        raise AppError("Dataset not found.", status_code=404, code="DATASET_NOT_FOUND")
    return DatasetResponse(**ds)


@router.get("/{dataset_id}/preview", response_model=DatasetPreviewResponse)
def preview_dataset(
    dataset_id: str,
    limit: int = Query(default=15, ge=1, le=25),
    settings: Settings = Depends(get_settings),
) -> DatasetPreviewResponse:
    data = get_dataset_preview(
        db_path=str(settings.resolved_database_path),
        dataset_id=dataset_id,
        limit=limit,
    )
    return DatasetPreviewResponse(**data)


@router.post("/{dataset_id}/validate")
def validate_dataset(
    dataset_id: str,
    request: Request,
    payload: Optional[DatasetValidateRequest] = None,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    db_path = str(settings.resolved_database_path)
    ds = DatasetRepository(db_path).get(dataset_id)
    if not ds:
        raise AppError("Dataset not found.", status_code=404, code="DATASET_NOT_FOUND")

    req = payload or DatasetValidateRequest()
    if req.async_mode:
        DatasetRepository(db_path).update_validation(
            dataset_id, "validating", ds.get("validation_summary")
        )
        job = _get_job_manager(request).submit(
            job_type="dataset_validation",
            dataset_id=dataset_id,
            fn=lambda cb: validate_dataset_file(
                db_path=db_path,
                dataset_id=dataset_id,
                timestamp_column=req.timestamp_column,
                gap_threshold_seconds=req.gap_threshold_seconds,
                progress_cb=cb,
            ),
        )
        return {
            "mode": "async",
            "job": job,
            "dataset_id": dataset_id,
        }

    summary = validate_dataset_file(
        db_path=db_path,
        dataset_id=dataset_id,
        timestamp_column=req.timestamp_column,
        gap_threshold_seconds=req.gap_threshold_seconds,
    )
    updated = DatasetRepository(db_path).get(dataset_id)
    return {
        "mode": "sync",
        "dataset": updated,
        "validation_summary": summary,
    }


@router.get("/{dataset_id}/mapping", response_model=Optional[ColumnMappingResponse])
def get_dataset_mapping(
    dataset_id: str,
    settings: Settings = Depends(get_settings),
) -> Optional[ColumnMappingResponse]:
    db_path = str(settings.resolved_database_path)
    if not DatasetRepository(db_path).get(dataset_id):
        raise AppError("Dataset not found.", status_code=404, code="DATASET_NOT_FOUND")
    mapping = ColumnMappingRepository(db_path).get_by_dataset(dataset_id)
    return ColumnMappingResponse(**mapping) if mapping else None


@router.post("/{dataset_id}/mapping", response_model=ColumnMappingResponse)
def map_dataset_columns(
    dataset_id: str,
    payload: ColumnMappingRequest,
    settings: Settings = Depends(get_settings),
) -> ColumnMappingResponse:
    saved = save_column_mapping(
        db_path=str(settings.resolved_database_path),
        dataset_id=dataset_id,
        timestamp_column=payload.timestamp_column,
        sensor_mappings=payload.sensor_mappings,
        confirm=payload.confirm,
    )
    return ColumnMappingResponse(**saved)
