from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.database.connection import get_connection


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_json(value: Optional[str], default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class ProjectRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "description": row["description"],
            "equipment_name": row["equipment_name"],
            "dataset_id": row["dataset_id"],
            "dataset_name": row["dataset_name"] if "dataset_name" in row.keys() else None,
            "status": row["status"],
            "last_analysis_at": row["last_analysis_at"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list(
        self,
        status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT p.*, d.name AS dataset_name
            FROM projects p
            LEFT JOIN datasets d ON p.dataset_id = d.id
            WHERE 1=1
        """
        params: List[Any] = []
        if status and status != "all":
            query += " AND p.status = ?"
            params.append(status)
        if search:
            query += " AND (LOWER(p.name) LIKE ? OR LOWER(p.description) LIKE ? OR LOWER(p.equipment_name) LIKE ?)"
            like = f"%{search.strip().lower()}%"
            params.extend([like, like, like])
        query += " ORDER BY p.updated_at DESC"

        with get_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def get(self, project_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT p.*, d.name AS dataset_name
                FROM projects p
                LEFT JOIN datasets d ON p.dataset_id = d.id
                WHERE p.id = ?
                """,
                (project_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def create(
        self,
        name: str,
        description: str = "",
        equipment_name: str = "",
        dataset_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        project_id = str(uuid.uuid4())
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO projects (
                    id, name, description, equipment_name, dataset_id,
                    status, last_analysis_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'active', NULL, ?, ?)
                """,
                (project_id, name, description, equipment_name, dataset_id, now, now),
            )
        return self.get(project_id)  # type: ignore[return-value]

    def update(
        self,
        project_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        equipment_name: Optional[str] = None,
        dataset_id: Optional[str] = None,
        clear_dataset: bool = False,
        status: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        existing = self.get(project_id)
        if not existing:
            return None
        new_dataset_id = None if clear_dataset else (dataset_id if dataset_id is not None else existing["dataset_id"])
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE projects
                SET name = ?, description = ?, equipment_name = ?,
                    dataset_id = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    name if name is not None else existing["name"],
                    description if description is not None else existing["description"],
                    equipment_name if equipment_name is not None else existing["equipment_name"],
                    new_dataset_id,
                    status if status is not None else existing["status"],
                    now,
                    project_id,
                ),
            )
        return self.get(project_id)


class DatasetRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "original_filename": row["original_filename"],
            "stored_path": row["stored_path"],
            "file_size_bytes": row["file_size_bytes"],
            "row_count": row["row_count"],
            "column_count": row["column_count"],
            "columns": _parse_json(row["columns_json"], []),
            "dtypes": _parse_json(row["dtypes_json"], {}),
            "validation_status": row["validation_status"],
            "validation_summary": _parse_json(row["validation_summary_json"], None),
            "is_sample": bool(row["is_sample"]),
            "is_readonly": bool(row["is_readonly"]),
            "benchmark_metadata": _parse_json(row["benchmark_metadata_json"], None),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list(self, samples_only: Optional[bool] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM datasets"
        params: List[Any] = []
        if samples_only is True:
            query += " WHERE is_sample = 1"
        elif samples_only is False:
            query += " WHERE is_sample = 0"
        query += " ORDER BY is_sample DESC, created_at DESC"
        with get_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def get(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM datasets WHERE id = ?",
                (dataset_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def upsert_sample(self, dataset_data: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        existing = self.get(dataset_data["id"])
        if existing:
            with get_connection(self.db_path) as conn:
                conn.execute(
                    """
                    UPDATE datasets
                    SET name = ?, original_filename = ?, stored_path = ?,
                        file_size_bytes = ?, row_count = ?, column_count = ?,
                        columns_json = ?, dtypes_json = ?, validation_status = ?,
                        validation_summary_json = ?, is_sample = ?, is_readonly = ?,
                        benchmark_metadata_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        dataset_data["name"],
                        dataset_data["original_filename"],
                        dataset_data["stored_path"],
                        dataset_data["file_size_bytes"],
                        dataset_data.get("row_count"),
                        dataset_data.get("column_count"),
                        json.dumps(dataset_data.get("columns", [])),
                        json.dumps(dataset_data.get("dtypes", {})),
                        dataset_data.get("validation_status", "pending"),
                        json.dumps(dataset_data["validation_summary"])
                        if dataset_data.get("validation_summary") is not None
                        else None,
                        1 if dataset_data.get("is_sample") else 0,
                        1 if dataset_data.get("is_readonly") else 0,
                        json.dumps(dataset_data["benchmark_metadata"])
                        if dataset_data.get("benchmark_metadata") is not None
                        else None,
                        now,
                        dataset_data["id"],
                    ),
                )
            return self.get(dataset_data["id"])  # type: ignore[return-value]

        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO datasets (
                    id, name, original_filename, stored_path, file_size_bytes,
                    row_count, column_count, columns_json, dtypes_json,
                    validation_status, validation_summary_json, is_sample,
                    is_readonly, benchmark_metadata_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_data["id"],
                    dataset_data["name"],
                    dataset_data["original_filename"],
                    dataset_data["stored_path"],
                    dataset_data["file_size_bytes"],
                    dataset_data.get("row_count"),
                    dataset_data.get("column_count"),
                    json.dumps(dataset_data.get("columns", [])),
                    json.dumps(dataset_data.get("dtypes", {})),
                    dataset_data.get("validation_status", "pending"),
                    json.dumps(dataset_data["validation_summary"])
                    if dataset_data.get("validation_summary") is not None
                    else None,
                    1 if dataset_data.get("is_sample") else 0,
                    1 if dataset_data.get("is_readonly") else 0,
                    json.dumps(dataset_data["benchmark_metadata"])
                    if dataset_data.get("benchmark_metadata") is not None
                    else None,
                    now,
                    now,
                ),
            )
        return self.get(dataset_data["id"])  # type: ignore[return-value]

    def create(
        self,
        name: str,
        original_filename: str,
        stored_path: str,
        file_size_bytes: int,
        row_count: Optional[int] = None,
        column_count: Optional[int] = None,
        columns: Optional[List[str]] = None,
        dtypes: Optional[Dict[str, str]] = None,
        validation_status: str = "pending",
        validation_summary: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        dataset_id = str(uuid.uuid4())
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO datasets (
                    id, name, original_filename, stored_path, file_size_bytes,
                    row_count, column_count, columns_json, dtypes_json,
                    validation_status, validation_summary_json, is_sample,
                    is_readonly, benchmark_metadata_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, NULL, ?, ?)
                """,
                (
                    dataset_id,
                    name,
                    original_filename,
                    stored_path,
                    file_size_bytes,
                    row_count,
                    column_count,
                    json.dumps(columns or []),
                    json.dumps(dtypes or {}),
                    validation_status,
                    json.dumps(validation_summary) if validation_summary is not None else None,
                    now,
                    now,
                ),
            )
        return self.get(dataset_id)  # type: ignore[return-value]

    def update_validation(
        self,
        dataset_id: str,
        validation_status: str,
        validation_summary: Optional[Dict[str, Any]] = None,
        row_count: Optional[int] = None,
        column_count: Optional[int] = None,
        columns: Optional[List[str]] = None,
        dtypes: Optional[Dict[str, str]] = None,
    ) -> Optional[Dict[str, Any]]:
        existing = self.get(dataset_id)
        if not existing:
            return None
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE datasets
                SET validation_status = ?,
                    validation_summary_json = ?,
                    row_count = COALESCE(?, row_count),
                    column_count = COALESCE(?, column_count),
                    columns_json = COALESCE(?, columns_json),
                    dtypes_json = COALESCE(?, dtypes_json),
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    validation_status,
                    json.dumps(validation_summary) if validation_summary is not None else None,
                    row_count,
                    column_count,
                    json.dumps(columns) if columns is not None else None,
                    json.dumps(dtypes) if dtypes is not None else None,
                    now,
                    dataset_id,
                ),
            )
        return self.get(dataset_id)


class ColumnMappingRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "dataset_id": row["dataset_id"],
            "timestamp_column": row["timestamp_column"],
            "sensor_mappings": _parse_json(row["sensor_mappings_json"], {}),
            "required_fields_satisfied": bool(row["required_fields_satisfied"]),
            "validation_feedback": _parse_json(row["validation_feedback_json"], {}),
            "confirmed_at": row["confirmed_at"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def get_by_dataset(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM column_mappings WHERE dataset_id = ? ORDER BY updated_at DESC LIMIT 1",
                (dataset_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def save(
        self,
        dataset_id: str,
        timestamp_column: Optional[str],
        sensor_mappings: Dict[str, str],
        required_fields_satisfied: bool,
        validation_feedback: Dict[str, Any],
        confirmed: bool = True,
    ) -> Dict[str, Any]:
        now = _now_iso()
        existing = self.get_by_dataset(dataset_id)
        confirmed_at = now if confirmed else (existing["confirmed_at"] if existing else None)
        if existing:
            with get_connection(self.db_path) as conn:
                conn.execute(
                    """
                    UPDATE column_mappings
                    SET timestamp_column = ?,
                        sensor_mappings_json = ?,
                        required_fields_satisfied = ?,
                        validation_feedback_json = ?,
                        confirmed_at = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        timestamp_column,
                        json.dumps(sensor_mappings),
                        1 if required_fields_satisfied else 0,
                        json.dumps(validation_feedback),
                        confirmed_at,
                        now,
                        existing["id"],
                    ),
                )
            return self.get_by_dataset(dataset_id)  # type: ignore[return-value]

        mapping_id = str(uuid.uuid4())
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO column_mappings (
                    id, dataset_id, timestamp_column, sensor_mappings_json,
                    required_fields_satisfied, validation_feedback_json,
                    confirmed_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mapping_id,
                    dataset_id,
                    timestamp_column,
                    json.dumps(sensor_mappings),
                    1 if required_fields_satisfied else 0,
                    json.dumps(validation_feedback),
                    confirmed_at,
                    now,
                    now,
                ),
            )
        return self.get_by_dataset(dataset_id)  # type: ignore[return-value]


class JobRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "job_type": row["job_type"],
            "dataset_id": row["dataset_id"],
            "project_id": row["project_id"],
            "status": row["status"],
            "progress": row["progress"],
            "message": row["message"],
            "result": _parse_json(row["result_json"], None),
            "error_message": row["error_message"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def create(
        self,
        job_id: str,
        job_type: str,
        status: str,
        progress: int,
        message: str,
        dataset_id: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    id, job_type, dataset_id, project_id, status,
                    progress, message, result_json, error_message,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?)
                """,
                (job_id, job_type, dataset_id, project_id, status, progress, message, now, now),
            )
        return self.get(job_id)  # type: ignore[return-value]

    def update_status(
        self,
        job_id: str,
        status: str,
        progress: int,
        message: str,
        result_json: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE jobs
                SET status = ?, progress = ?, message = ?,
                    result_json = COALESCE(?, result_json),
                    error_message = COALESCE(?, error_message),
                    updated_at = ?
                WHERE id = ?
                """,
                (status, progress, message, result_json, error_message, now, job_id),
            )
        return self.get(job_id)

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return self._row_to_dict(row) if row else None


class SettingsRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def get_all(self) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
            return {r["key"]: _parse_json(r["value_json"], None) for r in rows}

    def set_many(self, values: Dict[str, Any]) -> Dict[str, Any]:
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            for key, val in values.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value_json = excluded.value_json,
                        updated_at = excluded.updated_at
                    """,
                    (key, json.dumps(val), now),
                )
        return self.get_all()


class DashboardRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def get_overview(self, project_id: Optional[str] = None) -> Dict[str, Any]:
        with get_connection(self.db_path) as conn:
            projects = conn.execute(
                """
                SELECT p.*, d.name AS dataset_name, d.validation_status AS dataset_validation_status,
                       d.row_count AS dataset_row_count, d.is_sample AS dataset_is_sample
                FROM projects p
                LEFT JOIN datasets d ON p.dataset_id = d.id
                WHERE p.status = 'active'
                ORDER BY p.updated_at DESC
                """
            ).fetchall()

            selected_project = None
            if project_id:
                selected_project = conn.execute(
                    """
                    SELECT p.*, d.name AS dataset_name, d.validation_status AS dataset_validation_status,
                           d.row_count AS dataset_row_count, d.is_sample AS dataset_is_sample,
                           d.columns_json AS dataset_columns_json, d.validation_summary_json AS dataset_validation_summary_json
                    FROM projects p
                    LEFT JOIN datasets d ON p.dataset_id = d.id
                    WHERE p.id = ?
                    """,
                    (project_id,),
                ).fetchone()
            elif projects:
                first_id = projects[0]["id"]
                selected_project = conn.execute(
                    """
                    SELECT p.*, d.name AS dataset_name, d.validation_status AS dataset_validation_status,
                           d.row_count AS dataset_row_count, d.is_sample AS dataset_is_sample,
                           d.columns_json AS dataset_columns_json, d.validation_summary_json AS dataset_validation_summary_json
                    FROM projects p
                    LEFT JOIN datasets d ON p.dataset_id = d.id
                    WHERE p.id = ?
                    """,
                    (first_id,),
                ).fetchone()

            if selected_project:
                latest_run = conn.execute(
                    """
                    SELECT * FROM analysis_runs
                    WHERE project_id = ? AND is_historical_benchmark = 0
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (selected_project["id"],),
                ).fetchone()
                recent_runs = conn.execute(
                    """
                    SELECT ar.*, p.name AS project_name, d.name AS dataset_name
                    FROM analysis_runs ar
                    LEFT JOIN projects p ON ar.project_id = p.id
                    LEFT JOIN datasets d ON ar.dataset_id = d.id
                    WHERE ar.project_id = ? AND ar.is_historical_benchmark = 0
                    ORDER BY ar.created_at DESC LIMIT 8
                    """,
                    (selected_project["id"],),
                ).fetchall()
                recent_recs = conn.execute(
                    """
                    SELECT * FROM recommendations
                    WHERE project_id = ? AND is_historical_benchmark = 0
                    ORDER BY created_at DESC LIMIT 5
                    """,
                    (selected_project["id"],),
                ).fetchall()
            else:
                latest_run = conn.execute(
                    """
                    SELECT * FROM analysis_runs
                    WHERE is_historical_benchmark = 0
                    ORDER BY created_at DESC LIMIT 1
                    """
                ).fetchone()
                recent_runs = conn.execute(
                    """
                    SELECT ar.*, p.name AS project_name, d.name AS dataset_name
                    FROM analysis_runs ar
                    LEFT JOIN projects p ON ar.project_id = p.id
                    LEFT JOIN datasets d ON ar.dataset_id = d.id
                    WHERE ar.is_historical_benchmark = 0
                    ORDER BY ar.created_at DESC LIMIT 8
                    """
                ).fetchall()
                recent_recs = conn.execute(
                    """
                    SELECT * FROM recommendations
                    WHERE is_historical_benchmark = 0
                    ORDER BY created_at DESC LIMIT 5
                    """
                ).fetchall()

            dataset_count = conn.execute("SELECT COUNT(*) FROM datasets").fetchone()[0]
            user_dataset_count = conn.execute("SELECT COUNT(*) FROM datasets WHERE is_sample = 0").fetchone()[0]
            active_project_count = conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'active'").fetchone()[0]

            recent_jobs = conn.execute(
                """
                SELECT j.*, d.name AS dataset_name
                FROM jobs j
                LEFT JOIN datasets d ON j.dataset_id = d.id
                ORDER BY j.updated_at DESC LIMIT 8
                """
            ).fetchall()

            return {
                "active_project_count": active_project_count,
                "dataset_count": dataset_count,
                "user_dataset_count": user_dataset_count,
                "selected_project": dict(selected_project) if selected_project else None,
                "latest_run": dict(latest_run) if latest_run else None,
                "recent_runs": [dict(r) for r in recent_runs],
                "recent_recommendations": [dict(r) for r in recent_recs],
                "recent_jobs": [dict(j) for j in recent_jobs],
            }


class AnalysisRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        keys = set(row.keys())
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "project_name": row["project_name"] if "project_name" in keys else None,
            "dataset_id": row["dataset_id"],
            "dataset_name": row["dataset_name"] if "dataset_name" in keys else None,
            "analysis_type": row["analysis_type"],
            "model_name": row["model_name"],
            "parameters": _parse_json(row["parameters_json"], {}),
            "status": row["status"],
            "total_records_analyzed": row["total_records_analyzed"],
            "detected_anomalies_count": row["detected_anomalies_count"],
            "anomaly_rate": row["anomaly_rate"],
            "summary": _parse_json(row["summary_json"], {}),
            "is_historical_benchmark": bool(row["is_historical_benchmark"]),
            "created_at": row["created_at"],
            "completed_at": row["completed_at"],
        }

    def create_run(
        self,
        dataset_id: str,
        analysis_type: str,
        model_name: str,
        parameters: Dict[str, Any],
        project_id: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        rid = run_id or str(uuid.uuid4())
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO analysis_runs (
                    id, project_id, dataset_id, analysis_type, model_name,
                    parameters_json, status, total_records_analyzed,
                    detected_anomalies_count, anomaly_rate, summary_json,
                    is_historical_benchmark, created_at, completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'running', 0, 0, 0.0, '{}', 0, ?, NULL)
                """,
                (rid, project_id, dataset_id, analysis_type, model_name, json.dumps(parameters), now),
            )
        return self.get_run(rid)  # type: ignore[return-value]

    def complete_run(
        self,
        run_id: str,
        total_records_analyzed: int,
        detected_anomalies_count: int,
        anomaly_rate: float,
        summary: Dict[str, Any],
        anomaly_rows: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        now = _now_iso()
        run = self.get_run(run_id)
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE analysis_runs
                SET status = 'completed',
                    total_records_analyzed = ?,
                    detected_anomalies_count = ?,
                    anomaly_rate = ?,
                    summary_json = ?,
                    completed_at = ?
                WHERE id = ?
                """,
                (
                    total_records_analyzed,
                    detected_anomalies_count,
                    anomaly_rate,
                    json.dumps(summary),
                    now,
                    run_id,
                ),
            )
            if anomaly_rows:
                conn.executemany(
                    """
                    INSERT INTO anomaly_records (
                        id, analysis_run_id, row_index, timestamp_value,
                        anomaly_score, severity, sensor_values_json, notes, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            str(uuid.uuid4()),
                            run_id,
                            int(rec["row_index"]),
                            rec.get("timestamp_value"),
                            float(rec["anomaly_score"]),
                            rec.get("severity", "medium"),
                            json.dumps(rec.get("sensor_values", {})),
                            rec.get("notes", ""),
                            now,
                        )
                        for rec in anomaly_rows
                    ],
                )
            if run and run.get("project_id"):
                conn.execute(
                    "UPDATE projects SET last_analysis_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, run["project_id"]),
                )
        return self.get_run(run_id)  # type: ignore[return-value]

    def fail_run(self, run_id: str, error_message: str) -> Optional[Dict[str, Any]]:
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE analysis_runs
                SET status = 'failed',
                    summary_json = ?,
                    completed_at = ?
                WHERE id = ?
                """,
                (json.dumps({"error": error_message}), now, run_id),
            )
        return self.get_run(run_id)

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT ar.*, p.name AS project_name, d.name AS dataset_name
                FROM analysis_runs ar
                LEFT JOIN projects p ON ar.project_id = p.id
                LEFT JOIN datasets d ON ar.dataset_id = d.id
                WHERE ar.id = ?
                """,
                (run_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def get_anomaly_records(
        self,
        run_id: str,
        limit: int = 200,
        severity: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM anomaly_records WHERE analysis_run_id = ?"
        params: List[Any] = [run_id]
        if severity and severity != "all":
            query += " AND severity = ?"
            params.append(severity)
        query += " ORDER BY anomaly_score ASC LIMIT ?"
        params.append(limit)
        with get_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                {
                    "id": r["id"],
                    "analysis_run_id": r["analysis_run_id"],
                    "row_index": r["row_index"],
                    "timestamp_value": r["timestamp_value"],
                    "anomaly_score": r["anomaly_score"],
                    "severity": r["severity"],
                    "sensor_values": _parse_json(r["sensor_values_json"], {}),
                    "notes": r["notes"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def list_runs(
        self,
        project_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        analysis_type: Optional[str] = None,
        search: Optional[str] = None,
        sort: str = "desc",
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT ar.*, p.name AS project_name, d.name AS dataset_name
            FROM analysis_runs ar
            LEFT JOIN projects p ON ar.project_id = p.id
            LEFT JOIN datasets d ON ar.dataset_id = d.id
            WHERE ar.is_historical_benchmark = 0
        """
        params: List[Any] = []
        if project_id:
            query += " AND ar.project_id = ?"
            params.append(project_id)
        if dataset_id:
            query += " AND ar.dataset_id = ?"
            params.append(dataset_id)
        if analysis_type and analysis_type != "all":
            query += " AND ar.analysis_type = ?"
            params.append(analysis_type)
        if search:
            like = f"%{search.strip().lower()}%"
            query += (
                " AND (LOWER(ar.model_name) LIKE ? OR LOWER(ar.analysis_type) LIKE ? "
                "OR LOWER(COALESCE(p.name, '')) LIKE ? OR LOWER(COALESCE(d.name, '')) LIKE ?)"
            )
            params.extend([like, like, like, like])
        order = "ASC" if sort == "asc" else "DESC"
        query += f" ORDER BY ar.created_at {order} LIMIT ?"
        params.append(limit)
        with get_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_dict(r) for r in rows]


class RelationshipGraphRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        keys = set(row.keys())
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "dataset_id": row["dataset_id"],
            "dataset_name": row["dataset_name"] if "dataset_name" in keys else None,
            "analysis_run_id": row["analysis_run_id"],
            "method": row["method"],
            "threshold": row["threshold"],
            "nodes": _parse_json(row["nodes_json"], []),
            "edges": _parse_json(row["edges_json"], []),
            "evidence_notes": row["evidence_notes"],
            "is_historical_benchmark": bool(row["is_historical_benchmark"]),
            "created_at": row["created_at"],
        }

    def save(
        self,
        dataset_id: str,
        method: str,
        threshold: float,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        evidence_notes: str,
        project_id: Optional[str] = None,
        analysis_run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        gid = str(uuid.uuid4())
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO relationship_graphs (
                    id, project_id, dataset_id, analysis_run_id, method,
                    threshold, nodes_json, edges_json, evidence_notes,
                    is_historical_benchmark, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    gid,
                    project_id,
                    dataset_id,
                    analysis_run_id,
                    method,
                    threshold,
                    json.dumps(nodes),
                    json.dumps(edges),
                    evidence_notes,
                    now,
                ),
            )
        return self.get(gid)  # type: ignore[return-value]

    def get(self, graph_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT rg.*, d.name AS dataset_name
                FROM relationship_graphs rg
                LEFT JOIN datasets d ON rg.dataset_id = d.id
                WHERE rg.id = ?
                """,
                (graph_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def get_latest_by_dataset(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT rg.*, d.name AS dataset_name
                FROM relationship_graphs rg
                LEFT JOIN datasets d ON rg.dataset_id = d.id
                WHERE rg.dataset_id = ? AND rg.is_historical_benchmark = 0
                ORDER BY rg.created_at DESC LIMIT 1
                """,
                (dataset_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None


class SimulationRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        keys = set(row.keys())
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "project_name": row["project_name"] if "project_name" in keys else None,
            "dataset_id": row["dataset_id"],
            "dataset_name": row["dataset_name"] if "dataset_name" in keys else None,
            "target_sensor": row["target_sensor"],
            "feature_sensors": _parse_json(row["feature_sensors_json"], []),
            "horizon_rows": row["horizon_rows"],
            "scenario_inputs": _parse_json(row["scenario_inputs_json"], {}),
            "baseline_prediction": row["baseline_prediction"],
            "scenario_prediction": row["scenario_prediction"],
            "metrics": _parse_json(row["metrics_json"], {}),
            "is_historical_benchmark": bool(row["is_historical_benchmark"]),
            "created_at": row["created_at"],
        }

    def save(
        self,
        dataset_id: str,
        target_sensor: str,
        feature_sensors: List[str],
        horizon_rows: int,
        scenario_inputs: Dict[str, float],
        baseline_prediction: float,
        scenario_prediction: float,
        metrics: Dict[str, Any],
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sid = str(uuid.uuid4())
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO simulation_runs (
                    id, project_id, dataset_id, target_sensor, feature_sensors_json,
                    horizon_rows, scenario_inputs_json, baseline_prediction,
                    scenario_prediction, metrics_json, is_historical_benchmark, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    sid,
                    project_id,
                    dataset_id,
                    target_sensor,
                    json.dumps(feature_sensors),
                    horizon_rows,
                    json.dumps(scenario_inputs),
                    baseline_prediction,
                    scenario_prediction,
                    json.dumps(metrics),
                    now,
                ),
            )
            if project_id:
                conn.execute(
                    "UPDATE projects SET last_analysis_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, project_id),
                )
        return self.get(sid)  # type: ignore[return-value]

    def get(self, run_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT sr.*, p.name AS project_name, d.name AS dataset_name
                FROM simulation_runs sr
                LEFT JOIN projects p ON sr.project_id = p.id
                LEFT JOIN datasets d ON sr.dataset_id = d.id
                WHERE sr.id = ?
                """,
                (run_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def list(
        self,
        project_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT sr.*, p.name AS project_name, d.name AS dataset_name
            FROM simulation_runs sr
            LEFT JOIN projects p ON sr.project_id = p.id
            LEFT JOIN datasets d ON sr.dataset_id = d.id
            WHERE sr.is_historical_benchmark = 0
        """
        params: List[Any] = []
        if project_id:
            query += " AND sr.project_id = ?"
            params.append(project_id)
        if dataset_id:
            query += " AND sr.dataset_id = ?"
            params.append(dataset_id)
        query += " ORDER BY sr.created_at DESC LIMIT ?"
        params.append(limit)
        with get_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_dict(r) for r in rows]


class RecommendationRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        keys = set(row.keys())
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "project_name": row["project_name"] if "project_name" in keys else None,
            "dataset_id": row["dataset_id"],
            "dataset_name": row["dataset_name"] if "dataset_name" in keys else None,
            "analysis_run_id": row["analysis_run_id"],
            "priority": row["priority"],
            "title": row["title"],
            "rationale": row["rationale"],
            "supporting_evidence": _parse_json(row["supporting_evidence_json"], {}),
            "uncertainty_note": row["uncertainty_note"],
            "suggested_actions": _parse_json(row["suggested_actions_json"], []),
            "evidence_strength": row["evidence_strength"],
            "is_historical_benchmark": bool(row["is_historical_benchmark"]),
            "created_at": row["created_at"],
        }

    def create(
        self,
        priority: str,
        title: str,
        rationale: str,
        supporting_evidence: Dict[str, Any],
        uncertainty_note: str,
        suggested_actions: List[str],
        evidence_strength: str,
        project_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        analysis_run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        rec_id = str(uuid.uuid4())
        now = _now_iso()
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO recommendations (
                    id, project_id, dataset_id, analysis_run_id, priority,
                    title, rationale, supporting_evidence_json, uncertainty_note,
                    suggested_actions_json, evidence_strength,
                    is_historical_benchmark, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    rec_id,
                    project_id,
                    dataset_id,
                    analysis_run_id,
                    priority,
                    title,
                    rationale,
                    json.dumps(supporting_evidence),
                    uncertainty_note,
                    json.dumps(suggested_actions),
                    evidence_strength,
                    now,
                ),
            )
        return self.get(rec_id)  # type: ignore[return-value]

    def get(self, rec_id: str) -> Optional[Dict[str, Any]]:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT r.*, p.name AS project_name, d.name AS dataset_name
                FROM recommendations r
                LEFT JOIN projects p ON r.project_id = p.id
                LEFT JOIN datasets d ON r.dataset_id = d.id
                WHERE r.id = ?
                """,
                (rec_id,),
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def list(
        self,
        project_id: Optional[str] = None,
        priority: Optional[str] = None,
        analysis_run_id: Optional[str] = None,
        date_from: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT r.*, p.name AS project_name, d.name AS dataset_name
            FROM recommendations r
            LEFT JOIN projects p ON r.project_id = p.id
            LEFT JOIN datasets d ON r.dataset_id = d.id
            WHERE r.is_historical_benchmark = 0
        """
        params: List[Any] = []
        if project_id:
            query += " AND r.project_id = ?"
            params.append(project_id)
        if priority and priority != "all":
            query += " AND r.priority = ?"
            params.append(priority)
        if analysis_run_id:
            query += " AND r.analysis_run_id = ?"
            params.append(analysis_run_id)
        if date_from:
            query += " AND r.created_at >= ?"
            params.append(date_from)
        query += " ORDER BY r.created_at DESC LIMIT ?"
        params.append(limit)
        with get_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_dict(r) for r in rows]

