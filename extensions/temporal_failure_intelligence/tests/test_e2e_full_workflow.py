from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from backend.main import create_app as create_baseline_app
from extensions.temporal_failure_intelligence.engine.intervention_optimizer import (
    InterventionOptimizer,
)


def test_optimizer_enforces_exact_target_threshold() -> None:
    """Verify a 1.37% improvement NEVER marks meets_target=True when requested target is 2.0%."""
    rng = np.random.default_rng(42)
    n = 200
    motor = 5.0 + rng.normal(0, 0.2, n)
    # Oil_temperature = 50 + 2.0 * motor(t-1) => 10% change in motor (~0.5) changes oil (~1.0 / 60 ~= 1.67%)
    oil = np.zeros(n)
    oil[0] = 60.0
    for i in range(1, n):
        oil[i] = 50.0 + 2.0 * motor[i - 1] + rng.normal(0, 0.05)

    df = pd.DataFrame({"Motor_current": motor, "Oil_temperature": oil})
    edges = [
        {
            "source": "Motor_current",
            "target": "Oil_temperature",
            "lag": 1,
            "partial_r": 0.9,
            "p_value": 1e-10,
            "relationship_tier": "candidate_causal",
        }
    ]
    res = InterventionOptimizer().optimize(
        df=df,
        causal_edges=edges,
        target_sensor="Oil_temperature",
        target_improvement_percent=2.0,
        direction="reduce",
        candidate_sensors=["Motor_current"],
    )
    for c in res["candidates"]:
        if c["achieved_improvement_percent"] < 2.0:
            assert c["meets_target"] is False
        else:
            assert c["meets_target"] is True
    assert "global multi-variable optimality" in res["uncertainty_note"]


def test_metropt3_window_investigate_deduplication(ext_client: TestClient) -> None:
    first = ext_client.post(
        "/api/temporal-intelligence/incidents/from-metropt3-window",
        json={"project_id": "dedup-test", "window_id": "window-1", "machine_id": "MetroPT-3 APU"},
    )
    assert first.status_code == 201
    second = ext_client.post(
        "/api/temporal-intelligence/incidents/from-metropt3-window",
        json={"project_id": "dedup-test", "window_id": "window-1", "machine_id": "MetroPT-3 APU"},
    )
    assert second.status_code == 201
    assert second.json().get("deduplicated") is True
    assert second.json()["incident"]["id"] == first.json()["incident"]["id"]

    incs = ext_client.get("/api/temporal-intelligence/incidents?project_id=dedup-test").json()
    assert len(incs) == 1


def test_e2e_baseline_upload_to_analysis_workflow(tmp_path: Path, monkeypatch) -> None:
    """Isolated end-to-end test on controlled synthetic CSV (never touches production DB)."""
    db_file = tmp_path / "e2e_baseline.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("CT_DISABLE_SAMPLE_SEED", "true")

    from backend.core.config import get_settings

    get_settings.cache_clear()
    app = create_baseline_app()

    # Create controlled 80-row CSV
    rng = np.random.default_rng(7)
    rows = 80
    ts = pd.date_range("2025-01-01", periods=rows, freq="10s")
    motor = 4.5 + 0.5 * np.sin(np.linspace(0, 6, rows)) + rng.normal(0, 0.05, rows)
    tp2 = 2.0 + 0.8 * motor + rng.normal(0, 0.05, rows)
    oil = 55.0 + 1.2 * motor + rng.normal(0, 0.1, rows)
    df = pd.DataFrame(
        {
            "timestamp": ts.astype(str),
            "TP2": tp2,
            "TP3": 9.0 + rng.normal(0, 0.05, rows),
            "H1": 7.0 + rng.normal(0, 0.05, rows),
            "DV_pressure": rng.normal(0, 0.01, rows),
            "Reservoirs": 9.0 + rng.normal(0, 0.05, rows),
            "Oil_temperature": oil,
            "Motor_current": motor,
        }
    )
    csv_path = tmp_path / "synthetic_e2e.csv"
    df.to_csv(csv_path, index=False)

    with TestClient(app) as client:
        # 1. Clean initial dataset state (no auto-seeded sample)
        assert client.get("/api/datasets").json() == []

        # 2. Create project
        proj = client.post(
            "/api/projects",
            json={"name": "E2E Test Project", "equipment_name": "Test Compressor"},
        )
        assert proj.status_code == 201
        project_id = proj.json()["id"]

        # 3. Upload & validate CSV
        with open(csv_path, "rb") as f:
            up = client.post(
                "/api/datasets/upload",
                files={"file": ("synthetic_e2e.csv", f, "text/csv")},
                data={"name": "Synthetic E2E", "auto_validate": "false"},
            )
        assert up.status_code == 201
        dataset_id = up.json()["dataset"]["id"]

        val = client.post(
            f"/api/datasets/{dataset_id}/validate",
            json={"timestamp_column": "timestamp", "gap_threshold_seconds": 310, "async_mode": False},
        )
        assert val.status_code == 200

        # 4. Column mapping
        mp = client.post(
            f"/api/datasets/{dataset_id}/mapping",
            json={
                "timestamp_column": "timestamp",
                "sensor_mappings": {c: c for c in ["TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current"]},
                "confirm": True,
            },
        )
        assert mp.status_code == 200

        # 5. Anomaly detection + Correlation + Recommendations
        anom = client.post(
            "/api/analysis/anomaly",
            json={"dataset_id": dataset_id, "project_id": project_id, "sensors": ["Motor_current", "Oil_temperature", "TP2"], "max_rows": 80},
        )
        assert anom.status_code == 200
        run_id = anom.json()["run"]["id"]

        corr = client.post(
            "/api/analysis/correlation",
            json={"dataset_id": dataset_id, "project_id": project_id, "sensors": ["Motor_current", "Oil_temperature", "TP2"], "max_rows": 80},
        )
        assert corr.status_code == 200

        rec = client.post(
            "/api/recommendations/generate",
            json={"analysis_run_id": run_id, "project_id": project_id},
        )
        assert rec.status_code == 200

    get_settings.cache_clear()
