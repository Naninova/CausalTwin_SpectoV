from __future__ import annotations

import math
import os
import re
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from fastapi import UploadFile

from backend.core.config import Settings
from backend.core.exceptions import AppError
from backend.database.repositories import ColumnMappingRepository, DatasetRepository

REQUIRED_SENSOR_FIELDS = [
    "TP2",
    "TP3",
    "H1",
    "DV_pressure",
    "Reservoirs",
    "Oil_temperature",
    "Motor_current",
]

OPTIONAL_SIGNAL_FIELDS = [
    "COMP",
    "DV_eletric",
    "Towers",
    "MPG",
    "LPS",
    "Pressure_switch",
    "Oil_level",
    "Caudal_impulses",
]

FIELD_ALIASES: Dict[str, List[str]] = {
    "timestamp": ["timestamp", "time", "datetime", "date_time", "date", "ts", "recorded_at"],
    "TP2": ["tp2", "tp_2", "compressor_pressure"],
    "TP3": ["tp3", "tp_3", "pneumatic_panel_pressure"],
    "H1": ["h1", "h_1", "separator_pressure"],
    "DV_pressure": ["dv_pressure", "dvpressure", "dryer_pressure"],
    "Reservoirs": ["reservoirs", "reservoir", "reservoir_pressure"],
    "Oil_temperature": ["oil_temperature", "oil_temp", "oiltemperature", "temp_oil"],
    "Motor_current": ["motor_current", "motorcurrent", "current", "motor_amps"],
    "COMP": ["comp", "air_intake_valve"],
    "DV_eletric": ["dv_eletric", "dv_electric", "dveletric", "dvelectric"],
    "Towers": ["towers", "tower"],
    "MPG": ["mpg"],
    "LPS": ["lps"],
    "Pressure_switch": ["pressure_switch", "pressureswitch"],
    "Oil_level": ["oil_level", "oillevel"],
    "Caudal_impulses": ["caudal_impulses", "caudalimpulses", "caudal"],
}


def _normalize_col_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.strip().lower())


def _clean_scalar(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (float, np.floating)):
        if math.isnan(float(val)) or math.isinf(float(val)):
            return None
        return round(float(val), 6)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, pd.Timestamp):
        return None if pd.isna(val) else val.isoformat()
    return str(val)


def suggest_column_mapping(columns: List[str]) -> Dict[str, Any]:
    """Suggest timestamp and sensor mappings without mutating original source column names."""
    normalized_lookup: Dict[str, str] = {}
    for col in columns:
        norm = _normalize_col_name(col)
        if norm and norm not in normalized_lookup:
            normalized_lookup[norm] = col

    timestamp_col: Optional[str] = None
    for alias in FIELD_ALIASES["timestamp"]:
        norm_alias = _normalize_col_name(alias)
        if norm_alias in normalized_lookup:
            timestamp_col = normalized_lookup[norm_alias]
            break

    sensor_mappings: Dict[str, str] = {}
    for target_field in REQUIRED_SENSOR_FIELDS + OPTIONAL_SIGNAL_FIELDS:
        aliases = FIELD_ALIASES.get(target_field, [target_field])
        for alias in aliases:
            norm_alias = _normalize_col_name(alias)
            if norm_alias in normalized_lookup:
                sensor_mappings[target_field] = normalized_lookup[norm_alias]
                break

    missing_required = [
        f for f in REQUIRED_SENSOR_FIELDS if f not in sensor_mappings
    ]
    return {
        "timestamp_column": timestamp_col,
        "sensor_mappings": sensor_mappings,
        "required_fields": REQUIRED_SENSOR_FIELDS,
        "optional_fields": OPTIONAL_SIGNAL_FIELDS,
        "missing_required_fields": missing_required,
        "required_fields_satisfied": bool(timestamp_col and len(missing_required) == 0),
    }


def _safe_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned or "dataset.csv"


async def save_uploaded_csv(
    upload_file: UploadFile,
    settings: Settings,
    display_name: Optional[str] = None,
) -> Tuple[Path, str, int]:
    """Safely stream an uploaded CSV file to the managed upload directory."""
    if not upload_file.filename:
        raise AppError("No file was provided.", status_code=400, code="MISSING_FILE")

    safe_name = _safe_filename(upload_file.filename)
    if not safe_name.lower().endswith(".csv"):
        raise AppError(
            "Invalid file format. Only .csv files are supported.",
            status_code=400,
            code="INVALID_FILE_TYPE",
            details={"filename": safe_name},
        )

    dest_filename = f"{uuid.uuid4().hex}_{safe_name}"
    dest_path = (settings.resolved_upload_dir / dest_filename).resolve()

    # Ensure destination stays inside managed upload directory
    upload_root = settings.resolved_upload_dir.resolve()
    if upload_root not in dest_path.parents:
        raise AppError("Unsafe upload path rejected.", status_code=400, code="UNSAFE_PATH")

    total_bytes = 0
    chunk_size = 1024 * 1024  # 1 MB chunks
    try:
        with open(dest_path, "wb") as out:
            while True:
                chunk = await upload_file.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > settings.max_upload_bytes:
                    out.close()
                    dest_path.unlink(missing_ok=True)
                    raise AppError(
                        f"File exceeds the maximum allowed size of {settings.max_upload_bytes // (1024 * 1024)} MB.",
                        status_code=413,
                        code="FILE_TOO_LARGE",
                        details={"max_bytes": settings.max_upload_bytes},
                    )
                out.write(chunk)
    except AppError:
        raise
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise AppError(
            f"Failed to save uploaded CSV: {exc}",
            status_code=500,
            code="UPLOAD_WRITE_ERROR",
        ) from exc

    if total_bytes == 0:
        dest_path.unlink(missing_ok=True)
        raise AppError("Uploaded CSV file is empty.", status_code=400, code="EMPTY_FILE")

    # Quick readability check on header + first 5 rows
    try:
        sample_df = pd.read_csv(dest_path, nrows=5)
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise AppError(
            f"File could not be parsed as a valid CSV: {exc}",
            status_code=400,
            code="INVALID_CSV",
        ) from exc

    if sample_df.empty or len(sample_df.columns) == 0:
        dest_path.unlink(missing_ok=True)
        raise AppError(
            "Uploaded CSV contains no data rows or columns.",
            status_code=400,
            code="EMPTY_DATASET",
        )

    dataset_name = (display_name or Path(safe_name).stem).strip() or "Uploaded Dataset"
    return dest_path, dataset_name, total_bytes


def inspect_csv_structure(csv_path: Path) -> Dict[str, Any]:
    """Quickly inspect column names and dtypes from the top of the CSV."""
    df_head = pd.read_csv(csv_path, nrows=200)
    columns = [str(c) for c in df_head.columns]
    dtypes = {str(col): str(dtype) for col, dtype in df_head.dtypes.items()}
    return {
        "columns": columns,
        "dtypes": dtypes,
        "column_count": len(columns),
    }


def validate_dataset_file(
    db_path: str,
    dataset_id: str,
    timestamp_column: Optional[str] = None,
    gap_threshold_seconds: int = 310,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> Dict[str, Any]:
    """Run comprehensive validation on a CSV dataset without modifying the source file."""
    repo = DatasetRepository(db_path)
    mapping_repo = ColumnMappingRepository(db_path)
    dataset = repo.get(dataset_id)
    if not dataset:
        raise AppError("Dataset not found.", status_code=404, code="DATASET_NOT_FOUND")

    csv_path = Path(dataset["stored_path"])
    if not csv_path.exists():
        raise AppError(
            f"Source CSV file does not exist on disk: {csv_path.name}",
            status_code=404,
            code="SOURCE_FILE_MISSING",
        )

    if progress_cb:
        progress_cb(10, "Inspecting CSV headers and structure")

    try:
        header_df = pd.read_csv(csv_path, nrows=100)
    except Exception as exc:
        summary = {"readable": False, "errors": [f"CSV read error: {exc}"], "warnings": []}
        repo.update_validation(dataset_id, "invalid", summary)
        raise AppError(f"CSV cannot be read: {exc}", status_code=400, code="INVALID_CSV") from exc

    columns = [str(c) for c in header_df.columns]
    dtypes = {str(c): str(dt) for c, dt in header_df.dtypes.items()}
    suggestion = suggest_column_mapping(columns)
    existing_mapping = mapping_repo.get_by_dataset(dataset_id)

    ts_col = timestamp_column or (
        existing_mapping["timestamp_column"] if existing_mapping else None
    ) or suggestion["timestamp_column"]

    if ts_col and ts_col not in columns:
        ts_col = None

    sensor_map = (
        existing_mapping["sensor_mappings"]
        if existing_mapping and existing_mapping.get("sensor_mappings")
        else suggestion["sensor_mappings"]
    )

    if progress_cb:
        progress_cb(25, "Streaming CSV records for validation")

    file_size = csv_path.stat().st_size
    chunksize = 100_000

    row_count = 0
    missing_counts: Dict[str, int] = {col: 0 for col in columns}
    duplicate_count = 0

    # Numeric running accumulators per column
    numeric_stats: Dict[str, Dict[str, Any]] = {
        col: {
            "count": 0,
            "non_numeric_count": 0,
            "sum": 0.0,
            "sum_sq": 0.0,
            "min": None,
            "max": None,
        }
        for col in columns
        if col != ts_col and not col.lower().startswith("unnamed")
    }

    # Timestamp tracking across chunks
    ts_valid_count = 0
    ts_invalid_count = 0
    ts_min: Optional[pd.Timestamp] = None
    ts_max: Optional[pd.Timestamp] = None
    out_of_order_count = 0
    irregular_gap_count = 0
    max_gap_seconds = 0.0
    positive_diffs_sample: List[float] = []
    prev_last_ts: Optional[pd.Timestamp] = None

    seen_hashes: Optional[set] = set() if file_size <= 80 * 1024 * 1024 else None
    approx_total_chunks = max(1, int(file_size / (14 * 1024 * 1024)))
    chunk_idx = 0

    for chunk in pd.read_csv(csv_path, chunksize=chunksize, low_memory=False):
        chunk_idx += 1
        chunk_len = len(chunk)
        row_count += chunk_len

        for col in columns:
            missing_counts[col] += int(chunk[col].isna().sum())

        if seen_hashes is not None:
            row_hashes = pd.util.hash_pandas_object(chunk, index=False)
            for h in row_hashes.tolist():
                if h in seen_hashes:
                    duplicate_count += 1
                else:
                    seen_hashes.add(h)
        else:
            duplicate_count += int(chunk.duplicated().sum())

        # Timestamp checks
        if ts_col and ts_col in chunk.columns:
            raw_non_null = int(chunk[ts_col].notna().sum())
            parsed = pd.to_datetime(chunk[ts_col], errors="coerce")
            valid_mask = parsed.notna()
            chunk_valid = int(valid_mask.sum())
            ts_valid_count += chunk_valid
            ts_invalid_count += max(0, raw_non_null - chunk_valid)

            valid_ts = parsed[valid_mask]
            if not valid_ts.empty:
                c_min = valid_ts.min()
                c_max = valid_ts.max()
                ts_min = c_min if ts_min is None or c_min < ts_min else ts_min
                ts_max = c_max if ts_max is None or c_max > ts_max else ts_max

                diffs = valid_ts.diff().dt.total_seconds()
                if prev_last_ts is not None:
                    first_diff = (valid_ts.iloc[0] - prev_last_ts).total_seconds()
                    if first_diff < 0:
                        out_of_order_count += 1
                    elif first_diff > gap_threshold_seconds:
                        irregular_gap_count += 1
                        max_gap_seconds = max(max_gap_seconds, float(first_diff))
                    if first_diff > 0 and len(positive_diffs_sample) < 20000:
                        positive_diffs_sample.append(float(first_diff))

                neg_diffs = diffs[diffs < 0]
                out_of_order_count += int(len(neg_diffs))

                gap_diffs = diffs[diffs > gap_threshold_seconds]
                irregular_gap_count += int(len(gap_diffs))
                if not gap_diffs.empty:
                    max_gap_seconds = max(max_gap_seconds, float(gap_diffs.max()))

                pos_diffs = diffs[diffs > 0]
                if not pos_diffs.empty and len(positive_diffs_sample) < 20000:
                    take = min(2000, len(pos_diffs))
                    positive_diffs_sample.extend(pos_diffs.iloc[:take].astype(float).tolist())

                prev_last_ts = valid_ts.iloc[-1]

        # Numeric sensor validation
        for col, st in numeric_stats.items():
            if col not in chunk.columns:
                continue
            series = chunk[col]
            non_null_count = int(series.notna().sum())
            num_series = pd.to_numeric(series, errors="coerce")
            valid_num = num_series.dropna()
            valid_len = int(len(valid_num))
            st["non_numeric_count"] += max(0, non_null_count - valid_len)
            if valid_len > 0:
                st["count"] += valid_len
                st["sum"] += float(valid_num.sum())
                st["sum_sq"] += float((valid_num ** 2).sum())
                cmin = float(valid_num.min())
                cmax = float(valid_num.max())
                st["min"] = cmin if st["min"] is None else min(st["min"], cmin)
                st["max"] = cmax if st["max"] is None else max(st["max"], cmax)

        if progress_cb:
            pct = min(90, 25 + int((chunk_idx / max(approx_total_chunks, chunk_idx)) * 65))
            progress_cb(pct, f"Validated {row_count:,} records")

    # Finalize sensor stats
    sensor_statistics: Dict[str, Dict[str, Any]] = {}
    non_numeric_columns: List[str] = []
    for col, st in numeric_stats.items():
        cnt = st["count"]
        mean_val = (st["sum"] / cnt) if cnt > 0 else None
        std_val = None
        if cnt > 1 and mean_val is not None:
            variance = max(0.0, (st["sum_sq"] / cnt) - (mean_val ** 2))
            std_val = math.sqrt(variance)
        if st["non_numeric_count"] > 0:
            non_numeric_columns.append(col)
        sensor_statistics[col] = {
            "valid_count": cnt,
            "missing_count": missing_counts.get(col, 0),
            "non_numeric_count": st["non_numeric_count"],
            "min": _clean_scalar(st["min"]),
            "max": _clean_scalar(st["max"]),
            "mean": _clean_scalar(mean_val),
            "std": _clean_scalar(std_val),
        }

    errors: List[str] = []
    warnings: List[str] = []

    if row_count == 0:
        errors.append("Dataset contains zero rows.")
    if not ts_col:
        errors.append("No timestamp column was detected or mapped.")
    elif ts_valid_count == 0:
        errors.append(f"Timestamp column '{ts_col}' has zero parseable datetime values.")
    elif ts_invalid_count > 0:
        warnings.append(
            f"Timestamp column '{ts_col}' has {ts_invalid_count:,} unparseable timestamp values."
        )

    if out_of_order_count > 0:
        warnings.append(
            f"Timestamps are not strictly monotonic: {out_of_order_count:,} out-of-order transitions detected."
        )

    if irregular_gap_count > 0:
        warnings.append(
            f"Detected {irregular_gap_count:,} timestamp gaps exceeding {gap_threshold_seconds}s "
            f"(max gap: {round(max_gap_seconds, 1)}s). Long gaps are preserved and NOT automatically interpolated."
        )

    if duplicate_count > 0:
        warnings.append(f"Detected {duplicate_count:,} duplicate records.")

    total_missing = sum(missing_counts.values())
    if total_missing > 0:
        warnings.append(f"Detected {total_missing:,} total missing cell values across columns.")

    if non_numeric_columns:
        warnings.append(
            f"Non-numeric entries found in sensor columns: {', '.join(non_numeric_columns)}."
        )

    missing_required = [f for f in REQUIRED_SENSOR_FIELDS if f not in sensor_map]
    if missing_required:
        warnings.append(
            f"Unmapped canonical sensor fields: {', '.join(missing_required)}."
        )

    validation_status = "invalid" if errors else ("warning" if warnings else "valid")
    median_interval = (
        round(float(np.median(positive_diffs_sample)), 2)
        if positive_diffs_sample
        else None
    )

    summary: Dict[str, Any] = {
        "readable": True,
        "row_count": row_count,
        "column_count": len(columns),
        "missing_values_total": total_missing,
        "missing_values_by_column": missing_counts,
        "duplicate_rows": duplicate_count,
        "duplicate_note": (
            "Chunk-local duplicate check applied for >80 MB file."
            if seen_hashes is None
            else "Exact dataset-wide duplicate check."
        ),
        "timestamp_validation": {
            "exists": bool(ts_col),
            "column": ts_col,
            "valid_count": ts_valid_count,
            "invalid_count": ts_invalid_count,
            "is_monotonic_increasing": out_of_order_count == 0 and ts_valid_count > 0,
            "out_of_order_count": out_of_order_count,
            "min_timestamp": ts_min.isoformat() if ts_min is not None else None,
            "max_timestamp": ts_max.isoformat() if ts_max is not None else None,
            "gap_threshold_seconds": gap_threshold_seconds,
            "irregular_gap_count": irregular_gap_count,
            "max_gap_seconds": round(max_gap_seconds, 2) if irregular_gap_count > 0 else 0.0,
            "median_interval_seconds": median_interval,
            "interpolation_applied": False,
        },
        "numeric_sensor_validation": {
            "columns_with_non_numeric": non_numeric_columns,
            "sensor_statistics": sensor_statistics,
        },
        "required_fields": {
            "required": REQUIRED_SENSOR_FIELDS,
            "mapped": sensor_map,
            "missing": missing_required,
            "satisfied": bool(ts_col and len(missing_required) == 0),
        },
        "errors": errors,
        "warnings": warnings,
    }

    repo.update_validation(
        dataset_id=dataset_id,
        validation_status=validation_status,
        validation_summary=summary,
        row_count=row_count,
        column_count=len(columns),
        columns=columns,
        dtypes=dtypes,
    )

    if progress_cb:
        progress_cb(100, "Validation finished")

    return summary


def get_dataset_preview(
    db_path: str,
    dataset_id: str,
    limit: int = 15,
) -> Dict[str, Any]:
    """Return actual first N rows, dtypes, stats, and mapping info for a dataset."""
    repo = DatasetRepository(db_path)
    mapping_repo = ColumnMappingRepository(db_path)
    dataset = repo.get(dataset_id)
    if not dataset:
        raise AppError("Dataset not found.", status_code=404, code="DATASET_NOT_FOUND")

    csv_path = Path(dataset["stored_path"])
    if not csv_path.exists():
        raise AppError(
            "Dataset CSV file is missing on disk.",
            status_code=404,
            code="SOURCE_FILE_MISSING",
        )

    bounded_limit = max(1, min(25, limit))
    try:
        df_preview = pd.read_csv(csv_path, nrows=bounded_limit)
    except Exception as exc:
        raise AppError(
            f"Unable to read dataset preview: {exc}",
            status_code=400,
            code="PREVIEW_READ_ERROR",
        ) from exc

    columns = [str(c) for c in df_preview.columns]
    dtypes = dataset["dtypes"] or {str(c): str(dt) for c, dt in df_preview.dtypes.items()}
    preview_rows: List[Dict[str, Any]] = []
    for _, row in df_preview.iterrows():
        preview_rows.append({str(col): _clean_scalar(row[col]) for col in columns})

    val_summary = dataset.get("validation_summary") or {}
    missing_summary = val_summary.get("missing_values_by_column") or {
        col: int(df_preview[col].isna().sum()) for col in columns
    }
    duplicate_count = val_summary.get("duplicate_rows")
    timestamp_info = val_summary.get("timestamp_validation")
    sensor_stats = (val_summary.get("numeric_sensor_validation") or {}).get(
        "sensor_statistics"
    )

    if not sensor_stats:
        # Lightweight sample stats from first 2,000 rows for instant UI feedback before full validation
        df_sample = pd.read_csv(csv_path, nrows=2000)
        sensor_stats = {}
        for col in columns:
            if col.lower().startswith("unnamed"):
                continue
            num = pd.to_numeric(df_sample[col], errors="coerce").dropna()
            if not num.empty:
                sensor_stats[col] = {
                    "valid_count": int(len(num)),
                    "missing_count": int(df_sample[col].isna().sum()),
                    "non_numeric_count": int(df_sample[col].notna().sum() - len(num)),
                    "min": _clean_scalar(float(num.min())),
                    "max": _clean_scalar(float(num.max())),
                    "mean": _clean_scalar(float(num.mean())),
                    "std": _clean_scalar(float(num.std(ddof=0))) if len(num) > 1 else 0.0,
                    "sample_only": True,
                }

    if not timestamp_info:
        ts_guess = suggest_column_mapping(columns).get("timestamp_column")
        if ts_guess and ts_guess in df_preview.columns:
            parsed = pd.to_datetime(df_preview[ts_guess], errors="coerce").dropna()
            if not parsed.empty:
                timestamp_info = {
                    "exists": True,
                    "column": ts_guess,
                    "min_timestamp": parsed.min().isoformat(),
                    "max_timestamp": parsed.max().isoformat(),
                    "preview_only": True,
                }

    suggested = suggest_column_mapping(columns)
    current_mapping = mapping_repo.get_by_dataset(dataset_id)

    return {
        "dataset_id": dataset["id"],
        "dataset_name": dataset["name"],
        "is_sample": dataset["is_sample"],
        "is_readonly": dataset["is_readonly"],
        "columns": columns,
        "dtypes": dtypes,
        "row_count": dataset["row_count"],
        "column_count": len(columns),
        "preview_rows": preview_rows,
        "missing_summary": missing_summary,
        "duplicate_count": duplicate_count,
        "timestamp_info": timestamp_info,
        "sensor_statistics": sensor_stats,
        "suggested_mapping": suggested,
        "current_mapping": current_mapping,
    }


def save_column_mapping(
    db_path: str,
    dataset_id: str,
    timestamp_column: Optional[str],
    sensor_mappings: Dict[str, str],
    confirm: bool = True,
) -> Dict[str, Any]:
    """Validate and persist column mappings for a dataset without renaming source columns."""
    dataset_repo = DatasetRepository(db_path)
    mapping_repo = ColumnMappingRepository(db_path)
    dataset = dataset_repo.get(dataset_id)
    if not dataset:
        raise AppError("Dataset not found.", status_code=404, code="DATASET_NOT_FOUND")

    available_cols = set(dataset.get("columns") or [])
    if not available_cols:
        struct = inspect_csv_structure(Path(dataset["stored_path"]))
        available_cols = set(struct["columns"])

    errors: List[str] = []
    warnings: List[str] = []

    if not timestamp_column:
        errors.append("Timestamp column mapping is required.")
    elif timestamp_column not in available_cols:
        errors.append(f"Mapped timestamp column '{timestamp_column}' does not exist in dataset.")

    for target_field, source_col in sensor_mappings.items():
        if source_col and source_col not in available_cols:
            errors.append(
                f"Mapped column '{source_col}' for '{target_field}' does not exist in dataset."
            )

    missing_required = [
        req for req in REQUIRED_SENSOR_FIELDS if not sensor_mappings.get(req)
    ]
    if missing_required:
        warnings.append(
            f"Missing required sensor mappings: {', '.join(missing_required)}."
        )

    # Check if mapped sensor columns appear numeric in preview rows
    csv_path = Path(dataset["stored_path"])
    if csv_path.exists() and not errors:
        df_head = pd.read_csv(csv_path, nrows=100)
        for target_field, source_col in sensor_mappings.items():
            if source_col in df_head.columns:
                non_null = int(df_head[source_col].notna().sum())
                numeric_valid = int(pd.to_numeric(df_head[source_col], errors="coerce").notna().sum())
                if non_null > 0 and numeric_valid == 0:
                    errors.append(
                        f"Column '{source_col}' mapped to '{target_field}' contains non-numeric values."
                    )

    if errors:
        raise AppError(
            "Column mapping validation failed.",
            status_code=400,
            code="INVALID_COLUMN_MAPPING",
            details={"errors": errors, "warnings": warnings},
        )

    required_satisfied = bool(timestamp_column and len(missing_required) == 0)
    feedback = {
        "status": "valid" if required_satisfied else "partial",
        "errors": errors,
        "warnings": warnings,
        "missing_required_fields": missing_required,
        "messages": (
            ["All required fields mapped and verified."]
            if required_satisfied
            else ["Mapping saved with missing optional/recommended sensor fields."]
        ),
    }

    return mapping_repo.save(
        dataset_id=dataset_id,
        timestamp_column=timestamp_column,
        sensor_mappings=sensor_mappings,
        required_fields_satisfied=required_satisfied,
        validation_feedback=feedback,
        confirmed=confirm,
    )
