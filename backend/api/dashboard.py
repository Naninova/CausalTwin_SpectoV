from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Query

from backend.core.config import Settings, get_settings
from backend.database.repositories import (
    ColumnMappingRepository,
    DashboardRepository,
    DatasetRepository,
)
from backend.database.seed import METROPT3_HISTORICAL_BENCHMARK

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _safe_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    try:
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 4)
    except (TypeError, ValueError):
        return None


@router.get("/overview")
def get_dashboard_overview(
    project_id: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    db_path = str(settings.resolved_database_path)
    overview = DashboardRepository(db_path).get_overview(project_id=project_id)

    selected_project = overview["selected_project"]
    latest_run = overview["latest_run"]

    # Sample actual sensor activity slice if the selected project has a valid dataset on disk
    sensor_series: List[Dict[str, Any]] = []
    sensor_health_summary: List[Dict[str, Any]] = []
    dataset_info: Optional[Dict[str, Any]] = None

    if selected_project and selected_project.get("dataset_id"):
        ds = DatasetRepository(db_path).get(selected_project["dataset_id"])
        mapping = ColumnMappingRepository(db_path).get_by_dataset(selected_project["dataset_id"])
        if ds:
            dataset_info = {
                "id": ds["id"],
                "name": ds["name"],
                "validation_status": ds["validation_status"],
                "row_count": ds["row_count"],
                "column_count": ds["column_count"],
                "is_sample": ds["is_sample"],
                "is_readonly": ds["is_readonly"],
                "mapping_confirmed": bool(mapping and mapping.get("confirmed_at")),
            }
            csv_path = Path(ds["stored_path"])
            if csv_path.exists():
                try:
                    df_slice = pd.read_csv(csv_path, nrows=120)
                    ts_col = (mapping or {}).get("timestamp_column") or (
                        "timestamp" if "timestamp" in df_slice.columns else None
                    )
                    sensor_map = (mapping or {}).get("sensor_mappings") or {}
                    candidate_sensors = [
                        sensor_map.get("TP2", "TP2"),
                        sensor_map.get("TP3", "TP3"),
                        sensor_map.get("Oil_temperature", "Oil_temperature"),
                        sensor_map.get("Motor_current", "Motor_current"),
                        sensor_map.get("Reservoirs", "Reservoirs"),
                        sensor_map.get("H1", "H1"),
                        sensor_map.get("DV_pressure", "DV_pressure"),
                    ]
                    active_sensors = [s for s in candidate_sensors if s in df_slice.columns]
                    if not active_sensors:
                        active_sensors = [
                            c for c in df_slice.select_dtypes(include="number").columns
                            if not str(c).lower().startswith("unnamed")
                        ][:5]

                    # Build up to 60 evenly spaced points from the 120-row preview slice
                    step = max(1, len(df_slice) // 60)
                    for idx in range(0, len(df_slice), step):
                        row = df_slice.iloc[idx]
                        point: Dict[str, Any] = {
                            "index": int(idx),
                            "timestamp": str(row[ts_col]) if ts_col and ts_col in df_slice.columns else f"Row {idx}",
                        }
                        for s in active_sensors[:5]:
                            point[s] = _safe_float(row[s])
                        sensor_series.append(point)

                    val_stats = ((ds.get("validation_summary") or {}).get("numeric_sensor_validation") or {}).get(
                        "sensor_statistics", {}
                    )
                    for s in active_sensors:
                        st = val_stats.get(s)
                        if st:
                            sensor_health_summary.append(
                                {
                                    "sensor": s,
                                    "min": st.get("min"),
                                    "max": st.get("max"),
                                    "mean": st.get("mean"),
                                    "std": st.get("std"),
                                    "missing_count": st.get("missing_count", 0),
                                    "source": "validated_dataset",
                                }
                            )
                        else:
                            num = pd.to_numeric(df_slice[s], errors="coerce").dropna()
                            sensor_health_summary.append(
                                {
                                    "sensor": s,
                                    "min": _safe_float(num.min()) if not num.empty else None,
                                    "max": _safe_float(num.max()) if not num.empty else None,
                                    "mean": _safe_float(num.mean()) if not num.empty else None,
                                    "std": _safe_float(num.std(ddof=0)) if len(num) > 1 else 0.0,
                                    "missing_count": int(df_slice[s].isna().sum()),
                                    "source": "preview_window_120_rows",
                                }
                            )
                except Exception:
                    pass

    live_metrics = {
        "has_live_analysis": latest_run is not None,
        "total_records_analyzed": latest_run["total_records_analyzed"] if latest_run else None,
        "detected_anomalies": latest_run["detected_anomalies_count"] if latest_run else None,
        "anomaly_percentage": latest_run["anomaly_rate"] if latest_run else None,
        "latest_analysis_status": latest_run["status"] if latest_run else "not_run",
        "latest_model_name": latest_run["model_name"] if latest_run else None,
    }

    return {
        "summary": {
            "active_projects": overview["active_project_count"],
            "total_datasets": overview["dataset_count"],
            "uploaded_datasets": overview["user_dataset_count"],
        },
        "selected_project": selected_project,
        "dataset_info": dataset_info,
        "live_metrics": live_metrics,
        "sensor_series": sensor_series,
        "sensor_health_overview": sensor_health_summary,
        "recent_runs": overview["recent_runs"],
        "recent_recommendations": overview["recent_recommendations"],
        "recent_jobs": overview["recent_jobs"],
        "historical_benchmark": METROPT3_HISTORICAL_BENCHMARK,
    }
