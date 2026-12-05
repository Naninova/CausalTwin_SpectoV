from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.core.config import get_settings as get_baseline_settings
from backend.database.connection import init_database
from backend.database.seed import seed_initial_data
from extensions.temporal_failure_intelligence.api.app import create_extension_app
from extensions.temporal_failure_intelligence.config.settings import get_extension_settings


@pytest.fixture()
def isolated_pred_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    baseline_db = tmp_path / "isolated_baseline.db"
    ext_db = tmp_path / "isolated_tfi.db"
    monkeypatch.setenv("DATABASE_PATH", str(baseline_db))
    monkeypatch.setenv("CT_TFI_BASELINE_DB_PATH", str(baseline_db))
    monkeypatch.setenv("CT_TFI_EXTENSION_DB_PATH", str(ext_db))
    monkeypatch.delenv("CT_DISABLE_SAMPLE_SEED", raising=False)

    get_baseline_settings.cache_clear()
    init_database(str(baseline_db))
    seed_initial_data(get_baseline_settings())

    get_extension_settings.cache_clear()
    app = create_extension_app()
    with TestClient(app) as client:
        yield client
    get_extension_settings.cache_clear()
    get_baseline_settings.cache_clear()


def test_predictive_simulator_datasets_and_metropt3_run(
    isolated_pred_client: TestClient,
) -> None:
    # 1. List datasets from isolated seeded baseline DB (read-only)
    ds_resp = isolated_pred_client.get("/api/temporal-intelligence/predictive-simulator/datasets")
    assert ds_resp.status_code == 200, ds_resp.text
    datasets = ds_resp.json()
    assert len(datasets) >= 1
    sample = next((d for d in datasets if d["id"] == "sample-metropt3-air-compressor"), None)
    assert sample is not None
    assert "Oil_temperature" in sample["numeric_columns"]
    assert "Motor_current" in sample["numeric_columns"]

    # 2. Run predictive simulation using reused RandomForest engine on MetroPT-3
    sim_resp = isolated_pred_client.post(
        "/api/temporal-intelligence/predictive-simulator/run",
        json={
            "dataset_id": "sample-metropt3-air-compressor",
            "target_sensor": "Oil_temperature",
            "feature_sensors": ["Motor_current", "TP2", "Oil_temperature"],
            "horizon_rows": 10,
            "gap_threshold_seconds": 310,
            "n_estimators": 20,
            "max_rows": 500,
            "scenario_inputs": {"Motor_current": 4.0, "Oil_temperature": 62.0},
        },
    )
    assert sim_resp.status_code == 200, sim_resp.text
    data = sim_resp.json()
    assert isinstance(data["baseline_prediction"], (int, float))
    assert isinstance(data["scenario_prediction"], (int, float))

    metrics = data["metrics"]
    assert metrics["model"] == "RandomForestRegressor"
    assert "prediction_difference" in metrics
    assert "mae" in metrics and "rmse" in metrics
    assert "persistence_mae" in metrics
    assert "evaluated_pairs" in metrics and "excluded_gap_pairs" in metrics
    assert len(metrics["evaluation_series"]) > 0
    point = metrics["evaluation_series"][0]
    assert {"actual", "predicted", "persistence", "error"}.issubset(point.keys())
    assert any("NOT causal interventions" in s for s in metrics["scientific_limitations"])

    # 3. History endpoint includes the saved simulation
    hist_resp = isolated_pred_client.get(
        "/api/temporal-intelligence/predictive-simulator/history?dataset_id=sample-metropt3-air-compressor"
    )
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert len(hist) >= 1

    # 4. Invalid dataset returns 404
    bad_resp = isolated_pred_client.post(
        "/api/temporal-intelligence/predictive-simulator/run",
        json={
            "dataset_id": "nonexistent-dataset",
            "target_sensor": "Oil_temperature",
            "feature_sensors": ["Motor_current", "Oil_temperature"],
            "horizon_rows": 10,
            "gap_threshold_seconds": 310,
            "max_rows": 200,
            "scenario_inputs": {},
        },
    )
    assert bad_resp.status_code == 404
