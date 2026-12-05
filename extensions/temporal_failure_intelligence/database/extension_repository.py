from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

SCHEMA_PATH = Path(__file__).resolve().parent / "extension_schema.sql"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_project_id(project_id: Optional[str]) -> str:
    cleaned = (project_id or "").strip()
    return cleaned if cleaned else "unassigned"


def _parse_json(val: Optional[str], default: Any) -> Any:
    if not val:
        return default
    try:
        return json.loads(val)
    except json.JSONDecodeError:
        return default


@contextmanager
def get_ext_connection(db_path: str) -> Iterator[sqlite3.Connection]:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cols = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    return any(r["name"] == column for r in cols)


def init_extension_database(db_path: str) -> None:
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_ext_connection(db_path) as conn:
        # Safe additive migrations for existing extension databases
        existing_tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "incidents" in existing_tables:
            for tbl in (
                "operating_regimes",
                "hypotheses",
                "branches",
                "resolutions",
                "alerts",
            ):
                if tbl in existing_tables and not _column_exists(conn, tbl, "project_id"):
                    conn.execute(
                        f'ALTER TABLE "{tbl}" ADD COLUMN project_id TEXT NOT NULL DEFAULT "unassigned"'
                    )
            if "alerts" in existing_tables and not _column_exists(
                conn, "alerts", "alert_source"
            ):
                conn.execute(
                    'ALTER TABLE alerts ADD COLUMN alert_source TEXT NOT NULL DEFAULT "tfbi_monitor"'
                )
            conn.execute(
                "UPDATE incidents SET project_id = 'unassigned' WHERE project_id IS NULL OR project_id = ''"
            )
            conn.execute(
                "UPDATE jarvis_messages SET project_id = 'unassigned' WHERE project_id IS NULL OR project_id = ''"
            )

        conn.executescript(sql)


def check_extension_db_integrity(db_path: str) -> bool:
    with get_ext_connection(db_path) as conn:
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()
        fks = conn.execute("PRAGMA foreign_key_check;").fetchall()
        return bool(integrity and integrity[0] == "ok" and len(fks) == 0)


class CrossProjectAccessError(PermissionError):
    """Raised when an operation attempts to access another project's isolated memory."""


class BaselineReadOnlyAdapter:
    """Strictly read-only SQLite adapter for inspecting existing CausalTwin baseline data."""

    def __init__(self, baseline_db_path: str) -> None:
        self.baseline_db_path = baseline_db_path

    def _connect_ro(self) -> Optional[sqlite3.Connection]:
        p = Path(self.baseline_db_path)
        if not p.exists():
            return None
        uri = f"file:{p.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def list_projects(self) -> List[Dict[str, Any]]:
        conn = self._connect_ro()
        if not conn:
            return []
        try:
            rows = conn.execute(
                "SELECT id, name, equipment_name, dataset_id, status FROM projects ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def list_datasets(self) -> List[Dict[str, Any]]:
        conn = self._connect_ro()
        if not conn:
            return []
        try:
            rows = conn.execute(
                "SELECT id, name, original_filename, row_count, column_count, is_sample, is_readonly FROM datasets ORDER BY is_sample DESC, created_at DESC"
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "original_filename": r["original_filename"],
                    "row_count": r["row_count"],
                    "column_count": r["column_count"],
                    "is_sample": bool(r["is_sample"]),
                    "is_readonly": bool(r["is_readonly"]),
                }
                for r in rows
            ]
        finally:
            conn.close()

    def get_dataset(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        conn = self._connect_ro()
        if not conn:
            return None
        try:
            row = conn.execute(
                "SELECT id, name, original_filename, stored_path, row_count, column_count, columns_json, validation_summary_json, is_sample, is_readonly FROM datasets WHERE id = ?",
                (dataset_id,),
            ).fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "name": row["name"],
                "original_filename": row["original_filename"],
                "stored_path": row["stored_path"],
                "row_count": row["row_count"],
                "column_count": row["column_count"],
                "columns": _parse_json(row["columns_json"], []),
                "validation_summary": _parse_json(row["validation_summary_json"], {}),
                "is_sample": bool(row["is_sample"]),
                "is_readonly": bool(row["is_readonly"]),
            }
        finally:
            conn.close()

    def list_analysis_runs(self, limit: int = 25) -> List[Dict[str, Any]]:
        conn = self._connect_ro()
        if not conn:
            return []
        try:
            rows = conn.execute(
                """
                SELECT ar.id, ar.project_id, ar.dataset_id, d.name AS dataset_name,
                       ar.analysis_type, ar.model_name, ar.status,
                       ar.total_records_analyzed, ar.detected_anomalies_count,
                       ar.anomaly_rate, ar.summary_json, ar.created_at
                FROM analysis_runs ar
                LEFT JOIN datasets d ON ar.dataset_id = d.id
                WHERE ar.is_historical_benchmark = 0
                ORDER BY ar.created_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "project_id": r["project_id"],
                    "dataset_id": r["dataset_id"],
                    "dataset_name": r["dataset_name"],
                    "analysis_type": r["analysis_type"],
                    "model_name": r["model_name"],
                    "status": r["status"],
                    "total_records_analyzed": r["total_records_analyzed"],
                    "detected_anomalies_count": r["detected_anomalies_count"],
                    "anomaly_rate": r["anomaly_rate"],
                    "summary": _parse_json(r["summary_json"], {}),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    def get_analysis_run_and_anomalies(
        self, run_id: str, limit: int = 50
    ) -> Optional[Dict[str, Any]]:
        conn = self._connect_ro()
        if not conn:
            return None
        try:
            run = conn.execute(
                "SELECT * FROM analysis_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
            if not run:
                return None
            records = conn.execute(
                "SELECT * FROM anomaly_records WHERE analysis_run_id = ? ORDER BY anomaly_score ASC LIMIT ?",
                (run_id, limit),
            ).fetchall()
            return {
                "run": {
                    "id": run["id"],
                    "project_id": run["project_id"],
                    "dataset_id": run["dataset_id"],
                    "analysis_type": run["analysis_type"],
                    "model_name": run["model_name"],
                    "total_records_analyzed": run["total_records_analyzed"],
                    "detected_anomalies_count": run["detected_anomalies_count"],
                    "anomaly_rate": run["anomaly_rate"],
                    "summary": _parse_json(run["summary_json"], {}),
                    "created_at": run["created_at"],
                },
                "anomaly_records": [
                    {
                        "id": r["id"],
                        "row_index": r["row_index"],
                        "timestamp_value": r["timestamp_value"],
                        "anomaly_score": r["anomaly_score"],
                        "severity": r["severity"],
                        "sensor_values": _parse_json(r["sensor_values_json"], {}),
                    }
                    for r in records
                ],
            }
        finally:
            conn.close()


class ExtensionRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def ensure_incident_in_project(
        self, incident_id: str, project_id: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        inc = self.get_incident(incident_id)
        if not inc:
            return None
        req_proj = normalize_project_id(project_id)
        if inc["project_id"] != req_proj:
            raise CrossProjectAccessError(
                f"Access denied: incident belongs to project '{inc['project_id']}', not '{req_proj}'."
            )
        return inc

    def ensure_branch_in_project(
        self, branch_id: str, project_id: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        branch = self.get_branch(branch_id)
        if not branch:
            return None
        req_proj = normalize_project_id(project_id)
        if branch["project_id"] != req_proj:
            raise CrossProjectAccessError(
                f"Access denied: branch belongs to project '{branch['project_id']}', not '{req_proj}'."
            )
        return branch

    # --- Incidents & Events ---
    def create_incident(self, data: Dict[str, Any]) -> Dict[str, Any]:
        inc_id = data.get("id") or str(uuid.uuid4())
        proj_id = normalize_project_id(data.get("project_id"))
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO incidents (
                    id, project_id, machine_id, dataset_ref, source_run_id,
                    timestamp, title, summary, sensor_measurements_json,
                    detected_anomaly_json, operating_regime_json, event_sequence_json,
                    resolution_status, engineer_verified, engineer_notes,
                    is_synthetic_scenario, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inc_id,
                    proj_id,
                    data.get("machine_id", "MetroPT-3 APU"),
                    data.get("dataset_ref", "sample-metropt3-air-compressor"),
                    data.get("source_run_id"),
                    data.get("timestamp") or now,
                    data.get("title", "Abnormal Sensor Event"),
                    data.get("summary", ""),
                    json.dumps(data.get("sensor_measurements", {})),
                    json.dumps(data.get("detected_anomaly", {})),
                    json.dumps(data.get("operating_regime", {})),
                    json.dumps(data.get("event_sequence", [])),
                    data.get("resolution_status", "investigating"),
                    1 if data.get("engineer_verified") else 0,
                    data.get("engineer_notes", ""),
                    1 if data.get("is_synthetic_scenario") else 0,
                    now,
                    now,
                ),
            )
        return self.get_incident(inc_id)  # type: ignore[return-value]

    def _incident_row(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "machine_id": row["machine_id"],
            "dataset_ref": row["dataset_ref"],
            "source_run_id": row["source_run_id"],
            "timestamp": row["timestamp"],
            "title": row["title"],
            "summary": row["summary"],
            "sensor_measurements": _parse_json(row["sensor_measurements_json"], {}),
            "detected_anomaly": _parse_json(row["detected_anomaly_json"], {}),
            "operating_regime": _parse_json(row["operating_regime_json"], {}),
            "event_sequence": _parse_json(row["event_sequence_json"], []),
            "resolution_status": row["resolution_status"],
            "engineer_verified": bool(row["engineer_verified"]),
            "engineer_notes": row["engineer_notes"],
            "is_synthetic_scenario": bool(row["is_synthetic_scenario"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def get_incident(self, incident_id: str) -> Optional[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM incidents WHERE id = ?", (incident_id,)
            ).fetchone()
            return self._incident_row(row) if row else None

    def list_incidents(
        self,
        project_id: Optional[str] = None,
        machine_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        # Strict project isolation: never return global memory across projects
        eff_project = normalize_project_id(project_id)
        query = "SELECT * FROM incidents WHERE project_id = ?"
        params: List[Any] = [eff_project]
        if machine_id:
            query += " AND machine_id = ?"
            params.append(machine_id)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._incident_row(r) for r in rows]

    def update_incident(
        self,
        incident_id: str,
        resolution_status: Optional[str] = None,
        engineer_verified: Optional[bool] = None,
        engineer_notes: Optional[str] = None,
        operating_regime: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        existing = self.get_incident(incident_id)
        if not existing:
            return None
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE incidents
                SET resolution_status = ?,
                    engineer_verified = ?,
                    engineer_notes = ?,
                    operating_regime_json = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    resolution_status or existing["resolution_status"],
                    1 if (engineer_verified if engineer_verified is not None else existing["engineer_verified"]) else 0,
                    engineer_notes if engineer_notes is not None else existing["engineer_notes"],
                    json.dumps(operating_regime if operating_regime is not None else existing["operating_regime"]),
                    now,
                    incident_id,
                ),
            )
        return self.get_incident(incident_id)

    def add_incident_event(
        self,
        incident_id: str,
        event_type: str,
        description: str,
        timestamp: Optional[str] = None,
        sensor_snapshot: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        ev_id = str(uuid.uuid4())
        now = utc_now_iso()
        ts = timestamp or now
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO incident_events (
                    id, incident_id, event_type, timestamp, description,
                    sensor_snapshot_json, metadata_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev_id,
                    incident_id,
                    event_type,
                    ts,
                    description,
                    json.dumps(sensor_snapshot or {}),
                    json.dumps(metadata or {}),
                    now,
                ),
            )
        return {
            "id": ev_id,
            "incident_id": incident_id,
            "event_type": event_type,
            "timestamp": ts,
            "description": description,
            "sensor_snapshot": sensor_snapshot or {},
            "metadata": metadata or {},
            "created_at": now,
        }

    def list_incident_events(self, incident_id: str) -> List[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM incident_events WHERE incident_id = ? ORDER BY created_at ASC",
                (incident_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "incident_id": r["incident_id"],
                    "event_type": r["event_type"],
                    "timestamp": r["timestamp"],
                    "description": r["description"],
                    "sensor_snapshot": _parse_json(r["sensor_snapshot_json"], {}),
                    "metadata": _parse_json(r["metadata_json"], {}),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    # --- Operating Regimes ---
    def save_regimes(
        self, regimes: List[Dict[str, Any]], project_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        now = utc_now_iso()
        eff_proj = normalize_project_id(project_id)
        saved: List[Dict[str, Any]] = []
        with get_ext_connection(self.db_path) as conn:
            for reg in regimes:
                rid = reg.get("id") or str(uuid.uuid4())
                row_proj = normalize_project_id(reg.get("project_id") or eff_proj)
                conn.execute(
                    """
                    INSERT INTO operating_regimes (
                        id, project_id, dataset_ref, incident_id, regime_label,
                        start_timestamp, end_timestamp, sensor_summary_json,
                        classification_method, supporting_evidence_json,
                        confidence_note, data_quality_json, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rid,
                        row_proj,
                        reg["dataset_ref"],
                        reg.get("incident_id"),
                        reg["regime_label"],
                        reg["start_timestamp"],
                        reg["end_timestamp"],
                        json.dumps(reg.get("sensor_summary", {})),
                        reg["classification_method"],
                        json.dumps(reg.get("supporting_evidence", [])),
                        reg.get("confidence_note", ""),
                        json.dumps(reg.get("data_quality", {})),
                        now,
                    ),
                )
                saved.append({**reg, "id": rid, "project_id": row_proj, "created_at": now})
        return saved

    def list_regimes(
        self,
        project_id: Optional[str] = None,
        dataset_ref: Optional[str] = None,
        incident_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        eff_proj = normalize_project_id(project_id)
        query = "SELECT * FROM operating_regimes WHERE project_id = ?"
        params: List[Any] = [eff_proj]
        if dataset_ref:
            query += " AND dataset_ref = ?"
            params.append(dataset_ref)
        if incident_id:
            query += " AND incident_id = ?"
            params.append(incident_id)
        query += " ORDER BY created_at DESC LIMIT 50"
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                {
                    "id": r["id"],
                    "project_id": r["project_id"],
                    "dataset_ref": r["dataset_ref"],
                    "incident_id": r["incident_id"],
                    "regime_label": r["regime_label"],
                    "start_timestamp": r["start_timestamp"],
                    "end_timestamp": r["end_timestamp"],
                    "sensor_summary": _parse_json(r["sensor_summary_json"], {}),
                    "classification_method": r["classification_method"],
                    "supporting_evidence": _parse_json(r["supporting_evidence_json"], []),
                    "confidence_note": r["confidence_note"],
                    "data_quality": _parse_json(r["data_quality_json"], {}),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    # --- Hypotheses ---
    def save_hypotheses(
        self, incident_id: str, items: List[Dict[str, Any]], project_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        now = utc_now_iso()
        eff_proj = normalize_project_id(project_id)
        saved: List[Dict[str, Any]] = []
        with get_ext_connection(self.db_path) as conn:
            for h in items:
                hid = h.get("id") or str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO hypotheses (
                        id, project_id, incident_id, category, title, description,
                        expected_behaviour_json, observed_behaviour_json,
                        supporting_evidence_json, contradicting_evidence_json,
                        missing_evidence_json, temporal_consistency,
                        historical_similarity, evidence_quality, heuristic_score,
                        score_explanation, suggested_verification, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        hid,
                        eff_proj,
                        incident_id,
                        h["category"],
                        h["title"],
                        h["description"],
                        json.dumps(h.get("expected_behaviour", {})),
                        json.dumps(h.get("observed_behaviour", {})),
                        json.dumps(h.get("supporting_evidence", [])),
                        json.dumps(h.get("contradicting_evidence", [])),
                        json.dumps(h.get("missing_evidence", [])),
                        float(h.get("temporal_consistency", 0.0)),
                        float(h.get("historical_similarity", 0.0)),
                        float(h.get("evidence_quality", 0.0)),
                        float(h.get("heuristic_score", 0.0)),
                        h.get("score_explanation", ""),
                        h.get("suggested_verification", ""),
                        now,
                    ),
                )
                saved.append({**h, "id": hid, "project_id": eff_proj, "incident_id": incident_id, "created_at": now})
        return saved

    def list_hypotheses(self, incident_id: str) -> List[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM hypotheses WHERE incident_id = ? ORDER BY heuristic_score DESC",
                (incident_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "project_id": r["project_id"],
                    "incident_id": r["incident_id"],
                    "category": r["category"],
                    "title": r["title"],
                    "description": r["description"],
                    "expected_behaviour": _parse_json(r["expected_behaviour_json"], {}),
                    "observed_behaviour": _parse_json(r["observed_behaviour_json"], {}),
                    "supporting_evidence": _parse_json(r["supporting_evidence_json"], []),
                    "contradicting_evidence": _parse_json(r["contradicting_evidence_json"], []),
                    "missing_evidence": _parse_json(r["missing_evidence_json"], []),
                    "temporal_consistency": r["temporal_consistency"],
                    "historical_similarity": r["historical_similarity"],
                    "evidence_quality": r["evidence_quality"],
                    "heuristic_score": r["heuristic_score"],
                    "score_explanation": r["score_explanation"],
                    "suggested_verification": r["suggested_verification"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    # --- Branches, History & Evidence ---
    def _branch_row(self, r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "project_id": r["project_id"],
            "parent_branch_id": r["parent_branch_id"],
            "incident_id": r["incident_id"],
            "hypothesis_id": r["hypothesis_id"],
            "branch_code": r["branch_code"],
            "depth": r["depth"],
            "title": r["title"],
            "hypothesis_text": r["hypothesis_text"],
            "expected_behaviour": _parse_json(r["expected_behaviour_json"], {}),
            "observed_behaviour": _parse_json(r["observed_behaviour_json"], {}),
            "supporting_evidence": _parse_json(r["supporting_evidence_json"], []),
            "contradicting_evidence": _parse_json(r["contradicting_evidence_json"], []),
            "missing_evidence": _parse_json(r["missing_evidence_json"], []),
            "historical_references": _parse_json(r["historical_references_json"], []),
            "evidence_score": r["evidence_score"],
            "score_explanation": r["score_explanation"],
            "status": r["status"],
            "pruning_reason": r["pruning_reason"],
            "suggested_next_investigation": r["suggested_next_investigation"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_branch(self, data: Dict[str, Any]) -> Dict[str, Any]:
        bid = data.get("id") or str(uuid.uuid4())
        proj_id = normalize_project_id(data.get("project_id"))
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO branches (
                    id, project_id, parent_branch_id, incident_id, hypothesis_id, branch_code,
                    depth, title, hypothesis_text, expected_behaviour_json,
                    observed_behaviour_json, supporting_evidence_json,
                    contradicting_evidence_json, missing_evidence_json,
                    historical_references_json, evidence_score, score_explanation,
                    status, pruning_reason, suggested_next_investigation,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bid,
                    proj_id,
                    data.get("parent_branch_id"),
                    data["incident_id"],
                    data.get("hypothesis_id"),
                    data.get("branch_code", "B"),
                    int(data.get("depth", 0)),
                    data["title"],
                    data["hypothesis_text"],
                    json.dumps(data.get("expected_behaviour", {})),
                    json.dumps(data.get("observed_behaviour", {})),
                    json.dumps(data.get("supporting_evidence", [])),
                    json.dumps(data.get("contradicting_evidence", [])),
                    json.dumps(data.get("missing_evidence", [])),
                    json.dumps(data.get("historical_references", [])),
                    float(data.get("evidence_score", 0.0)),
                    data.get("score_explanation", ""),
                    data.get("status", "active"),
                    data.get("pruning_reason", ""),
                    data.get("suggested_next_investigation", ""),
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO branch_history (
                    id, branch_id, incident_id, previous_status, new_status,
                    previous_score, new_score, change_reason, evidence_summary_json, created_at
                )
                VALUES (?, ?, ?, NULL, ?, NULL, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    bid,
                    data["incident_id"],
                    data.get("status", "active"),
                    float(data.get("evidence_score", 0.0)),
                    "Initial branch created",
                    json.dumps({"supporting_count": len(data.get("supporting_evidence", []))}),
                    now,
                ),
            )
        return self.get_branch(bid)  # type: ignore[return-value]

    def get_branch(self, branch_id: str) -> Optional[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM branches WHERE id = ?", (branch_id,)).fetchone()
            return self._branch_row(row) if row else None

    def list_branches(self, incident_id: str) -> List[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM branches WHERE incident_id = ? ORDER BY depth ASC, created_at ASC",
                (incident_id,),
            ).fetchall()
            return [self._branch_row(r) for r in rows]

    def update_branch_evolution(
        self,
        branch_id: str,
        supporting_evidence: List[Any],
        contradicting_evidence: List[Any],
        missing_evidence: List[Any],
        evidence_score: float,
        score_explanation: str,
        status: str,
        pruning_reason: str,
        change_reason: str,
    ) -> Optional[Dict[str, Any]]:
        existing = self.get_branch(branch_id)
        if not existing:
            return None
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                UPDATE branches
                SET supporting_evidence_json = ?,
                    contradicting_evidence_json = ?,
                    missing_evidence_json = ?,
                    evidence_score = ?,
                    score_explanation = ?,
                    status = ?,
                    pruning_reason = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps(supporting_evidence),
                    json.dumps(contradicting_evidence),
                    json.dumps(missing_evidence),
                    float(evidence_score),
                    score_explanation,
                    status,
                    pruning_reason,
                    now,
                    branch_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO branch_history (
                    id, branch_id, incident_id, previous_status, new_status,
                    previous_score, new_score, change_reason, evidence_summary_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    branch_id,
                    existing["incident_id"],
                    existing["status"],
                    status,
                    existing["evidence_score"],
                    float(evidence_score),
                    change_reason,
                    json.dumps(
                        {
                            "supporting_count": len(supporting_evidence),
                            "contradicting_count": len(contradicting_evidence),
                            "missing_count": len(missing_evidence),
                        }
                    ),
                    now,
                ),
            )
        return self.get_branch(branch_id)

    def add_branch_evidence_record(
        self,
        branch_id: str,
        incident_id: str,
        polarity: str,
        source: str,
        description: str,
        sensor_name: Optional[str] = None,
        observed_value: Optional[float] = None,
        expected_range: Optional[str] = None,
        weight: float = 0.1,
    ) -> Dict[str, Any]:
        eid = str(uuid.uuid4())
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO branch_evidence (
                    id, branch_id, incident_id, polarity, source, description,
                    sensor_name, observed_value, expected_range, weight, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    branch_id,
                    incident_id,
                    polarity,
                    source,
                    description,
                    sensor_name,
                    observed_value,
                    expected_range,
                    weight,
                    now,
                ),
            )
        return {
            "id": eid,
            "branch_id": branch_id,
            "incident_id": incident_id,
            "polarity": polarity,
            "source": source,
            "description": description,
            "sensor_name": sensor_name,
            "observed_value": observed_value,
            "expected_range": expected_range,
            "weight": weight,
            "created_at": now,
        }

    def list_branch_history(self, incident_id: str) -> List[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM branch_history WHERE incident_id = ? ORDER BY created_at ASC",
                (incident_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "branch_id": r["branch_id"],
                    "incident_id": r["incident_id"],
                    "previous_status": r["previous_status"],
                    "new_status": r["new_status"],
                    "previous_score": r["previous_score"],
                    "new_score": r["new_score"],
                    "change_reason": r["change_reason"],
                    "evidence_summary": _parse_json(r["evidence_summary_json"], {}),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    # --- Resolutions ---
    def save_resolutions(
        self, incident_id: str, items: List[Dict[str, Any]], project_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        now = utc_now_iso()
        eff_proj = normalize_project_id(project_id)
        saved: List[Dict[str, Any]] = []
        with get_ext_connection(self.db_path) as conn:
            for item in items:
                rid = item.get("id") or str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO resolutions (
                        id, project_id, incident_id, branch_id, title, reason,
                        supporting_evidence_json, expected_observation,
                        verification_method, safety_considerations,
                        requires_engineer_approval, status, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'awaiting_approval', ?)
                    """,
                    (
                        rid,
                        eff_proj,
                        incident_id,
                        item.get("branch_id"),
                        item["title"],
                        item["reason"],
                        json.dumps(item.get("supporting_evidence", [])),
                        item["expected_observation"],
                        item["verification_method"],
                        item["safety_considerations"],
                        now,
                    ),
                )
                saved.append(
                    {
                        **item,
                        "id": rid,
                        "project_id": eff_proj,
                        "incident_id": incident_id,
                        "requires_engineer_approval": True,
                        "status": "awaiting_approval",
                        "created_at": now,
                    }
                )
        return saved

    def get_resolution(self, resolution_id: str) -> Optional[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            r = conn.execute(
                "SELECT * FROM resolutions WHERE id = ?", (resolution_id,)
            ).fetchone()
            return self._resolution_row(r) if r else None

    def _resolution_row(self, r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "project_id": r["project_id"],
            "incident_id": r["incident_id"],
            "branch_id": r["branch_id"],
            "title": r["title"],
            "reason": r["reason"],
            "supporting_evidence": _parse_json(r["supporting_evidence_json"], []),
            "expected_observation": r["expected_observation"],
            "verification_method": r["verification_method"],
            "safety_considerations": r["safety_considerations"],
            "requires_engineer_approval": bool(r["requires_engineer_approval"]),
            "status": r["status"],
            "verified_by": r["verified_by"],
            "verification_notes": r["verification_notes"],
            "verified_at": r["verified_at"],
            "created_at": r["created_at"],
        }

    def list_resolutions(self, incident_id: str) -> List[Dict[str, Any]]:
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM resolutions WHERE incident_id = ? ORDER BY created_at DESC",
                (incident_id,),
            ).fetchall()
            return [self._resolution_row(r) for r in rows]

    def verify_resolution(
        self,
        resolution_id: str,
        status: str,
        verified_by: str,
        verification_notes: str = "",
        project_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM resolutions WHERE id = ?", (resolution_id,)
            ).fetchone()
            if not row:
                return None
            if project_id is not None and row["project_id"] != normalize_project_id(project_id):
                raise CrossProjectAccessError(
                    f"Access denied: resolution belongs to project '{row['project_id']}'."
                )
            conn.execute(
                """
                UPDATE resolutions
                SET status = ?, verified_by = ?, verification_notes = ?, verified_at = ?
                WHERE id = ?
                """,
                (status, verified_by, verification_notes, now, resolution_id),
            )
            if status == "verified":
                conn.execute(
                    """
                    UPDATE incidents
                    SET resolution_status = 'resolved_verified',
                        engineer_verified = 1,
                        engineer_notes = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (verification_notes, now, row["incident_id"]),
                )
                if row["branch_id"]:
                    conn.execute(
                        "UPDATE branches SET status = 'verified', updated_at = ? WHERE id = ?",
                        (now, row["branch_id"]),
                    )
        return self.get_resolution(resolution_id)

    # --- Alerts ---
    def create_or_dedup_alert(
        self,
        dedup_key: str,
        severity: str,
        description: str,
        recommended_next_step: str,
        supporting_evidence: Dict[str, Any],
        project_id: Optional[str] = None,
        alert_source: str = "tfbi_monitor",
        incident_id: Optional[str] = None,
        branch_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        eff_proj = normalize_project_id(project_id)
        scoped_dedup = f"{eff_proj}::{dedup_key}"
        with get_ext_connection(self.db_path) as conn:
            existing = conn.execute(
                "SELECT * FROM alerts WHERE dedup_key = ? AND project_id = ? AND acknowledged = 0 LIMIT 1",
                (scoped_dedup, eff_proj),
            ).fetchone()
            if existing:
                new_count = int(existing["occurrence_count"]) + 1
                conn.execute(
                    """
                    UPDATE alerts
                    SET occurrence_count = ?, updated_at = ?, description = ?
                    WHERE id = ?
                    """,
                    (new_count, now, description, existing["id"]),
                )
                aid = existing["id"]
            else:
                aid = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO alerts (
                        id, project_id, alert_source, dedup_key, severity, incident_id, branch_id,
                        description, supporting_evidence_json, recommended_next_step,
                        acknowledged, occurrence_count, timestamp, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?)
                    """,
                    (
                        aid,
                        eff_proj,
                        alert_source,
                        scoped_dedup,
                        severity,
                        incident_id,
                        branch_id,
                        description,
                        json.dumps(supporting_evidence),
                        recommended_next_step,
                        now,
                        now,
                    ),
                )
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (aid,)).fetchone()
            return self._alert_row(row)

    def _alert_row(self, r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "project_id": r["project_id"],
            "alert_source": r["alert_source"],
            "dedup_key": r["dedup_key"],
            "severity": r["severity"],
            "incident_id": r["incident_id"],
            "branch_id": r["branch_id"],
            "description": r["description"],
            "supporting_evidence": _parse_json(r["supporting_evidence_json"], {}),
            "recommended_next_step": r["recommended_next_step"],
            "acknowledged": bool(r["acknowledged"]),
            "acknowledged_by": r["acknowledged_by"],
            "acknowledged_at": r["acknowledged_at"],
            "occurrence_count": r["occurrence_count"],
            "timestamp": r["timestamp"],
            "updated_at": r["updated_at"],
        }

    def list_alerts(
        self,
        project_id: Optional[str] = None,
        unacknowledged_only: bool = False,
        severity: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        eff_proj = normalize_project_id(project_id)
        query = "SELECT * FROM alerts WHERE project_id = ?"
        params: List[Any] = [eff_proj]
        if unacknowledged_only:
            query += " AND acknowledged = 0"
        if severity and severity != "all":
            query += " AND severity = ?"
            params.append(severity)
        query += " ORDER BY updated_at DESC LIMIT 100"
        with get_ext_connection(self.db_path) as conn:
            return [self._alert_row(r) for r in conn.execute(query, params).fetchall()]

    def acknowledge_alert(
        self,
        alert_id: str,
        acknowledged_by: str = "Engineer",
        project_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
            if not row:
                return None
            if project_id is not None and row["project_id"] != normalize_project_id(project_id):
                raise CrossProjectAccessError(
                    f"Access denied: alert belongs to project '{row['project_id']}'."
                )
            conn.execute(
                """
                UPDATE alerts
                SET acknowledged = 1, acknowledged_by = ?, acknowledged_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (acknowledged_by, now, now, alert_id),
            )
            updated = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
            return self._alert_row(updated)

    # --- JARVIS Messages & Checkpoints ---
    def save_jarvis_message(
        self,
        role: str,
        content: str,
        incident_id: Optional[str] = None,
        project_id: Optional[str] = None,
        evidence_refs: Optional[List[str]] = None,
        suggested_actions: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        mid = str(uuid.uuid4())
        eff_proj = normalize_project_id(project_id)
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO jarvis_messages (
                    id, incident_id, project_id, role, content,
                    evidence_refs_json, suggested_actions_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid,
                    incident_id,
                    eff_proj,
                    role,
                    content,
                    json.dumps(evidence_refs or []),
                    json.dumps(suggested_actions or []),
                    now,
                ),
            )
        return {
            "id": mid,
            "incident_id": incident_id,
            "project_id": eff_proj,
            "role": role,
            "content": content,
            "evidence_refs": evidence_refs or [],
            "suggested_actions": suggested_actions or [],
            "created_at": now,
        }

    def list_jarvis_messages(
        self,
        project_id: Optional[str] = None,
        incident_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        eff_proj = normalize_project_id(project_id)
        query = "SELECT * FROM jarvis_messages WHERE project_id = ?"
        params: List[Any] = [eff_proj]
        if incident_id:
            query += " AND incident_id = ?"
            params.append(incident_id)
        query += " ORDER BY created_at ASC LIMIT ?"
        params.append(limit)
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                {
                    "id": r["id"],
                    "incident_id": r["incident_id"],
                    "project_id": r["project_id"],
                    "role": r["role"],
                    "content": r["content"],
                    "evidence_refs": _parse_json(r["evidence_refs_json"], []),
                    "suggested_actions": _parse_json(r["suggested_actions_json"], []),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def save_checkpoint(
        self, incident_id: str, step_name: str, state: Dict[str, Any]
    ) -> None:
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO orchestration_checkpoints (id, incident_id, step_name, state_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), incident_id, step_name, json.dumps(state), utc_now_iso()),
            )

    # --- Causal Discovery, What-If Simulations & Minimal Intervention Optimizations ---
    def save_causal_discovery_run(
        self, project_id: Optional[str], dataset_ref: str, source_mode: str, result: Dict[str, Any]
    ) -> Dict[str, Any]:
        cid = str(uuid.uuid4())
        eff_proj = normalize_project_id(project_id)
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO causal_discovery_runs (
                    id, project_id, dataset_ref, source_mode, regime_filter,
                    max_lag, alpha, sample_count, nodes_json, edges_json,
                    assumptions_json, limitations_json, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid,
                    eff_proj,
                    dataset_ref,
                    source_mode,
                    result.get("regime_filter", "all"),
                    int(result.get("max_lag", 3)),
                    float(result.get("alpha", 0.05)),
                    int(result.get("sample_count", 0)),
                    json.dumps(result.get("nodes", [])),
                    json.dumps(result.get("edges", [])),
                    json.dumps(result.get("assumptions", [])),
                    json.dumps(result.get("limitations", [])),
                    result.get("status", "completed"),
                    now,
                ),
            )
        return {**result, "id": cid, "project_id": eff_proj, "dataset_ref": dataset_ref, "source_mode": source_mode, "created_at": now}

    def get_latest_causal_discovery_run(
        self, project_id: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        eff_proj = normalize_project_id(project_id)
        with get_ext_connection(self.db_path) as conn:
            r = conn.execute(
                "SELECT * FROM causal_discovery_runs WHERE project_id = ? ORDER BY created_at DESC LIMIT 1",
                (eff_proj,),
            ).fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "project_id": r["project_id"],
                "dataset_ref": r["dataset_ref"],
                "source_mode": r["source_mode"],
                "regime_filter": r["regime_filter"],
                "max_lag": r["max_lag"],
                "alpha": r["alpha"],
                "sample_count": r["sample_count"],
                "nodes": _parse_json(r["nodes_json"], []),
                "edges": _parse_json(r["edges_json"], []),
                "assumptions": _parse_json(r["assumptions_json"], []),
                "limitations": _parse_json(r["limitations_json"], []),
                "status": r["status"],
                "created_at": r["created_at"],
            }

    def save_intervention_simulation(
        self, project_id: Optional[str], causal_run_id: Optional[str], sim: Dict[str, Any]
    ) -> Dict[str, Any]:
        sid = str(uuid.uuid4())
        eff_proj = normalize_project_id(project_id)
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO intervention_simulations (
                    id, project_id, causal_run_id, target_sensor, intervened_sensor,
                    delta_percent, baseline_value, intervened_value, baseline_outcome,
                    intervention_outcome, outcome_change_percent, failure_risk_before,
                    failure_risk_after, uncertainty_std, affected_downstream_json,
                    causal_paths_json, confidence_note, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    eff_proj,
                    causal_run_id,
                    sim["target_sensor"],
                    sim["intervened_sensor"],
                    float(sim["delta_percent"]),
                    float(sim["baseline_value"]),
                    float(sim["intervened_value"]),
                    float(sim["baseline_outcome"]),
                    float(sim["intervention_outcome"]),
                    float(sim["outcome_change_percent"]),
                    float(sim["failure_risk_before"]),
                    float(sim["failure_risk_after"]),
                    float(sim["uncertainty_std"]),
                    json.dumps(sim.get("affected_downstream", [])),
                    json.dumps(sim.get("causal_paths", [])),
                    sim.get("confidence_note", ""),
                    now,
                ),
            )
        return {**sim, "id": sid, "project_id": eff_proj, "causal_run_id": causal_run_id, "created_at": now}

    def list_intervention_simulations(
        self, project_id: Optional[str], limit: int = 20
    ) -> List[Dict[str, Any]]:
        eff_proj = normalize_project_id(project_id)
        with get_ext_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM intervention_simulations WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (eff_proj, limit),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "project_id": r["project_id"],
                    "causal_run_id": r["causal_run_id"],
                    "target_sensor": r["target_sensor"],
                    "intervened_sensor": r["intervened_sensor"],
                    "delta_percent": r["delta_percent"],
                    "baseline_value": r["baseline_value"],
                    "intervened_value": r["intervened_value"],
                    "baseline_outcome": r["baseline_outcome"],
                    "intervention_outcome": r["intervention_outcome"],
                    "outcome_change_percent": r["outcome_change_percent"],
                    "failure_risk_before": r["failure_risk_before"],
                    "failure_risk_after": r["failure_risk_after"],
                    "uncertainty_std": r["uncertainty_std"],
                    "affected_downstream": _parse_json(r["affected_downstream_json"], []),
                    "causal_paths": _parse_json(r["causal_paths_json"], []),
                    "confidence_note": r["confidence_note"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def save_intervention_optimization(
        self, project_id: Optional[str], causal_run_id: Optional[str], opt: Dict[str, Any]
    ) -> Dict[str, Any]:
        oid = str(uuid.uuid4())
        eff_proj = normalize_project_id(project_id)
        now = utc_now_iso()
        with get_ext_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO intervention_optimizations (
                    id, project_id, causal_run_id, target_sensor,
                    target_improvement_percent, direction, feasible_found,
                    recommended_json, candidates_json, explanation,
                    uncertainty_note, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    oid,
                    eff_proj,
                    causal_run_id,
                    opt.get("target_sensor", "Oil_temperature"),
                    float(opt.get("target_improvement_percent", 0.0)),
                    opt.get("direction", "reduce"),
                    1 if opt.get("feasible_found") else 0,
                    json.dumps(opt.get("recommended")) if opt.get("recommended") else None,
                    json.dumps(opt.get("candidates", [])),
                    opt.get("explanation", ""),
                    opt.get("uncertainty_note", ""),
                    now,
                ),
            )
        return {**opt, "id": oid, "project_id": eff_proj, "causal_run_id": causal_run_id, "created_at": now}

    def get_latest_intervention_optimization(
        self, project_id: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        eff_proj = normalize_project_id(project_id)
        with get_ext_connection(self.db_path) as conn:
            r = conn.execute(
                "SELECT * FROM intervention_optimizations WHERE project_id = ? ORDER BY created_at DESC LIMIT 1",
                (eff_proj,),
            ).fetchone()
            if not r:
                return None
            return {
                "id": r["id"],
                "project_id": r["project_id"],
                "causal_run_id": r["causal_run_id"],
                "target_sensor": r["target_sensor"],
                "target_improvement_percent": r["target_improvement_percent"],
                "direction": r["direction"],
                "feasible_found": bool(r["feasible_found"]),
                "recommended": _parse_json(r["recommended_json"], None),
                "candidates": _parse_json(r["candidates_json"], []),
                "explanation": r["explanation"],
                "uncertainty_note": r["uncertainty_note"],
                "created_at": r["created_at"],
            }
