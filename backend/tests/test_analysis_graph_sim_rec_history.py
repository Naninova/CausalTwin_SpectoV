from __future__ import annotations

import io
import math
from fastapi.testclient import TestClient


def _build_telemetry_csv(rows: int = 120) -> str:
    lines = ["timestamp,TP2,TP3,H1,DV_pressure,Reservoirs,Oil_temperature,Motor_current"]
    from datetime import datetime, timedelta

    base = datetime(2020, 2, 1, 0, 0, 0)
    for i in range(rows):
        # Introduce one timestamp gap > 310s at index 60
        offset_sec = i * 10 + (600 if i >= 60 else 0)
        ts = (base + timedelta(seconds=offset_sec)).strftime("%Y-%m-%d %H:%M:%S")
        motor = 4.0 + 3.0 * math.sin(i * 0.2)
        oil = 52.0 + 0.5 * motor + 0.05 * i
        tp3 = 9.3 + 0.02 * math.cos(i * 0.1)
        res = tp3
        tp2 = 0.01 if i not in (15, 45, 90, 91, 92, 93) else 7.8
        h1 = 9.3 - tp2
        dv = -0.02
        lines.append(
            f"{ts},{tp2:.4f},{tp3:.4f},{h1:.4f},{dv:.4f},{res:.4f},{oil:.4f},{motor:.4f}"
        )
    return "\n".join(lines) + "\n"


def test_m5_m6_m7_end_to_end_pipeline(client: TestClient) -> None:
    # 1. Upload dataset & create project
    csv_text = _build_telemetry_csv(140)
    up = client.post(
        "/api/datasets/upload",
        data={"name": "M5-M7 Compressor Telemetry", "auto_validate": "false"},
        files={"file": ("m5_test.csv", io.BytesIO(csv_text.encode("utf-8")), "text/csv")},
    )
    assert up.status_code == 201
    dataset_id = up.json()["dataset"]["id"]

    proj = client.post(
        "/api/projects",
        json={
            "name": "M5-M7 Full Workflow Project",
            "equipment_name": "Air Compressor Unit",
            "dataset_id": dataset_id,
        },
    )
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    # 2. Milestone 5A — Isolation Forest anomaly detection
    anom = client.post(
        "/api/analysis/anomaly",
        json={
            "dataset_id": dataset_id,
            "project_id": project_id,
            "sensors": ["TP2", "TP3", "H1", "Oil_temperature", "Motor_current"],
            "contamination": 0.04,
            "n_estimators": 50,
            "random_state": 42,
            "max_rows": 500,
            "async_mode": False,
        },
    )
    assert anom.status_code == 200
    anom_body = anom.json()
    run = anom_body["run"]
    run_id = run["id"]
    assert run["status"] == "completed"
    assert run["total_records_analyzed"] == 140
    assert run["detected_anomalies_count"] > 0
    assert len(anom_body["anomaly_records"]) > 0

    # Fetch run via GET /api/analysis/{run_id}
    run_get = client.get(f"/api/analysis/{run_id}")
    assert run_get.status_code == 200
    assert run_get.json()["run"]["id"] == run_id

    # 3. Milestone 5B — Pearson & Spearman correlation analysis
    corr = client.post(
        "/api/analysis/correlation",
        json={
            "dataset_id": dataset_id,
            "project_id": project_id,
            "sensors": ["TP2", "TP3", "H1", "Reservoirs", "Oil_temperature", "Motor_current"],
            "threshold": 0.40,
        },
    )
    assert corr.status_code == 200
    corr_summary = corr.json()["run"]["summary"]
    assert "TP3" in corr_summary["pearson_matrix"]
    assert len(corr_summary["pairs_above_threshold"]) >= 2

    # 4. Milestone 6A — NetworkX Causal / Relationship Graph
    graph_res = client.post(
        "/api/causal-graph",
        json={
            "dataset_id": dataset_id,
            "project_id": project_id,
            "sensors": ["TP2", "TP3", "H1", "Reservoirs", "Oil_temperature", "Motor_current"],
            "threshold": 0.40,
            "method": "pearson",
        },
    )
    assert graph_res.status_code == 200
    g = graph_res.json()
    assert g["causal_discovery_validated"] is False
    assert g["is_directed"] is False
    assert len(g["nodes"]) == 6
    assert len(g["edges"]) >= 2

    graph_get = client.get(f"/api/causal-graph/{dataset_id}")
    assert graph_get.status_code == 200
    assert len(graph_get.json()["nodes"]) == 6

    # 5. Milestone 6B — Chronological Random Forest Simulator
    sim_res = client.post(
        "/api/simulator/run",
        json={
            "dataset_id": dataset_id,
            "project_id": project_id,
            "target_sensor": "Oil_temperature",
            "feature_sensors": ["Motor_current", "Oil_temperature"],
            "horizon_rows": 10,
            "gap_threshold_seconds": 310,
            "n_estimators": 30,
            "scenario_inputs": {"Motor_current": 8.5, "Oil_temperature": 58.0},
        },
    )
    assert sim_res.status_code == 200
    sim = sim_res.json()
    assert sim["metrics"]["excluded_gap_pairs"] >= 1
    assert "mae" in sim["metrics"]
    assert "persistence_mae" in sim["metrics"]
    assert sim["baseline_prediction"] is not None
    assert sim["scenario_prediction"] is not None

    sim_get = client.get(f"/api/simulator/{sim['id']}")
    assert sim_get.status_code == 200

    # 6. Milestone 7A — Recommendations generated from actual run
    rec_res = client.post(
        "/api/recommendations/generate",
        json={"analysis_run_id": run_id, "project_id": project_id},
    )
    assert rec_res.status_code == 200
    recs = rec_res.json()
    assert len(recs) == 1
    rec = recs[0]
    assert rec["analysis_run_id"] == run_id
    assert rec["priority"] in ("high", "medium", "low")
    assert "NOT a confirmed machine diagnosis" in rec["uncertainty_note"]

    rec_get = client.get(f"/api/recommendations/{rec['id']}")
    assert rec_get.status_code == 200

    # 7. Milestone 7C — Investigation History & Report Exports (JSON, CSV, Markdown)
    hist_res = client.get("/api/history", params={"project_id": project_id})
    assert hist_res.status_code == 200
    assert len(hist_res.json()["analysis_runs"]) >= 2

    hist_detail = client.get(f"/api/history/{run_id}")
    assert hist_detail.status_code == 200
    assert len(hist_detail.json()["recommendations"]) == 1

    for fmt in ("json", "csv", "md"):
        exp = client.get(f"/api/history/{run_id}/export", params={"format": fmt})
        assert exp.status_code == 200
        assert len(exp.text) > 50
