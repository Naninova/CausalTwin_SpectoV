from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.database.connection import init_database
from backend.schemas.analysis import SimulatorRunRequest
from backend.services.simulator_service import run_predictive_simulation
from extensions.temporal_failure_intelligence.config.settings import ExtensionSettings
from extensions.temporal_failure_intelligence.database.extension_repository import (
    BaselineReadOnlyAdapter,
)


def _sync_readonly_tables_to_cache(baseline_db: Path, cache_db: Path) -> None:
    """Mirror datasets, column_mappings, and projects read-only into extension-owned cache DB."""
    init_database(str(cache_db))
    if not baseline_db.exists():
        return

    ro_conn = sqlite3.connect(f"file:{baseline_db}?mode=ro", uri=True)
    ro_conn.row_factory = sqlite3.Row
    rw_conn = sqlite3.connect(str(cache_db))
    try:
        for table in ("datasets", "column_mappings", "projects"):
            cols_info = ro_conn.execute(f'PRAGMA table_info("{table}")').fetchall()
            if not cols_info:
                continue
            col_names = [r["name"] for r in cols_info]
            col_list = ", ".join(f'"{c}"' for c in col_names)
            placeholders = ", ".join("?" for _ in col_names)
            rows = ro_conn.execute(f'SELECT {col_list} FROM "{table}"').fetchall()
            rw_conn.execute(f'DELETE FROM "{table}"')
            if rows:
                rw_conn.executemany(
                    f'INSERT OR REPLACE INTO "{table}" ({col_list}) VALUES ({placeholders})',
                    [tuple(r[c] for c in col_names) for r in rows],
                )
        rw_conn.commit()
    finally:
        ro_conn.close()
        rw_conn.close()


def list_predictive_datasets(settings: ExtensionSettings) -> List[Dict[str, Any]]:
    """Return available datasets from baseline DB (read-only) for Predictive Sensor Simulator."""
    baseline_db = settings.resolved_baseline_db_path
    if not baseline_db.exists():
        return []
    ro_conn = sqlite3.connect(f"file:{baseline_db}?mode=ro", uri=True)
    ro_conn.row_factory = sqlite3.Row
    try:
        rows = ro_conn.execute(
            """
            SELECT id, name, original_filename, row_count, column_count,
                   columns_json, dtypes_json, validation_status,
                   validation_summary_json, is_sample, created_at
            FROM datasets
            ORDER BY is_sample DESC, created_at DESC
            """
        ).fetchall()
    finally:
        ro_conn.close()

    result: List[Dict[str, Any]] = []
    for r in rows:
        cols = json.loads(r["columns_json"]) if r["columns_json"] else []
        dtypes = json.loads(r["dtypes_json"]) if r["dtypes_json"] else {}
        val_sum = (
            json.loads(r["validation_summary_json"]) if r["validation_summary_json"] else {}
        )
        numeric_cols = [
            c
            for c in cols
            if c != "Unnamed: 0"
            and ("float" in str(dtypes.get(c, "")).lower() or "int" in str(dtypes.get(c, "")).lower())
        ]
        if not numeric_cols:
            numeric_cols = [c for c in cols if c not in ("Unnamed: 0", "timestamp")]
        sensor_stats = (
            (val_sum.get("numeric_sensor_validation") or {}).get("sensor_statistics") or {}
        )
        result.append(
            {
                "id": r["id"],
                "name": r["name"],
                "original_filename": r["original_filename"],
                "row_count": r["row_count"],
                "column_count": r["column_count"],
                "columns": cols,
                "numeric_columns": numeric_cols,
                "sensor_statistics": sensor_stats,
                "validation_status": r["validation_status"],
                "is_sample": bool(r["is_sample"]),
            }
        )
    return result


def execute_reused_predictive_simulation(
    settings: ExtensionSettings,
    payload: SimulatorRunRequest,
) -> Dict[str, Any]:
    """
    Execute the original RandomForest predictive simulator without duplicating the engine
    and without writing to the protected baseline database.
    """
    cache_db = settings.resolved_extension_db_path.parent / "predictive_sim_cache.db"
    _sync_readonly_tables_to_cache(settings.resolved_baseline_db_path, cache_db)
    return run_predictive_simulation(
        db_path=str(cache_db),
        dataset_id=payload.dataset_id,
        target_sensor=payload.target_sensor,
        feature_sensors=payload.feature_sensors,
        horizon_rows=payload.horizon_rows,
        gap_threshold_seconds=payload.gap_threshold_seconds,
        n_estimators=payload.n_estimators,
        max_rows=payload.max_rows,
        scenario_inputs=payload.scenario_inputs,
        project_id=payload.project_id,
    )


def list_predictive_simulation_history(
    settings: ExtensionSettings,
    dataset_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Read predictive simulation runs from extension cache DB + baseline DB (read-only)."""
    runs: List[Dict[str, Any]] = []
    seen_ids = set()
    cache_db = settings.resolved_extension_db_path.parent / "predictive_sim_cache.db"
    for db_path in (cache_db, settings.resolved_baseline_db_path):
        if not db_path.exists():
            continue
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            tables = {
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if "simulation_runs" not in tables:
                continue
            query = "SELECT * FROM simulation_runs"
            params: List[Any] = []
            if dataset_id:
                query += " WHERE dataset_id = ?"
                params.append(dataset_id)
            query += " ORDER BY created_at DESC LIMIT 20"
            for r in conn.execute(query, params).fetchall():
                if r["id"] in seen_ids:
                    continue
                seen_ids.add(r["id"])
                runs.append(
                    {
                        "id": r["id"],
                        "dataset_id": r["dataset_id"],
                        "project_id": r["project_id"],
                        "target_sensor": r["target_sensor"],
                        "feature_sensors": json.loads(r["feature_sensors_json"])
                        if r["feature_sensors_json"]
                        else [],
                        "horizon_rows": r["horizon_rows"],
                        "scenario_inputs": json.loads(r["scenario_inputs_json"])
                        if r["scenario_inputs_json"]
                        else {},
                        "baseline_prediction": r["baseline_prediction"],
                        "scenario_prediction": r["scenario_prediction"],
                        "metrics": json.loads(r["metrics_json"]) if r["metrics_json"] else {},
                        "created_at": r["created_at"],
                    }
                )
        finally:
            conn.close()
    runs.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return runs[:20]
