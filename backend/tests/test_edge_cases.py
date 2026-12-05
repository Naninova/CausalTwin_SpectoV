from __future__ import annotations

from fastapi.testclient import TestClient


def test_invalid_inputs_and_scientific_boundaries(client: TestClient) -> None:
    # Invalid sensor name on MetroPT-3 sample
    bad_sensor = client.post(
        "/api/analysis/anomaly",
        json={
            "dataset_id": "sample-metropt3-air-compressor",
            "sensors": ["NON_EXISTENT_SENSOR"],
            "max_rows": 100,
        },
    )
    assert bad_sensor.status_code == 400
    assert bad_sensor.json()["error"]["code"] == "INVALID_SENSOR_SELECTION"

    # Invalid export format
    runs = client.get("/api/analysis")
    assert runs.status_code == 200
    bad_hist = client.get("/api/history/nonexistent-id/export", params={"format": "xml"})
    assert bad_hist.status_code == 422


def test_real_metropt3_sample_analysis_graph_simulator_and_recommendations(
    client: TestClient,
) -> None:
    # Run Isolation Forest on a small 1,000-row slice of the real MetroPT-3 sample CSV
    anom = client.post(
        "/api/analysis/anomaly",
        json={
            "dataset_id": "sample-metropt3-air-compressor",
            "sensors": ["TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current"],
            "contamination": 0.02,
            "n_estimators": 50,
            "random_state": 42,
            "max_rows": 1000,
            "async_mode": False,
        },
    )
    assert anom.status_code == 200
    run = anom.json()["run"]
    assert run["total_records_analyzed"] == 1000
    assert 10 <= run["detected_anomalies_count"] <= 30

    # Generate recommendation -> priority matches exact rate rule
    rec_res = client.post(
        "/api/recommendations/generate",
        json={"analysis_run_id": run["id"]},
    )
    assert rec_res.status_code == 200
    rec = rec_res.json()[0]
    expected_priority = (
        "high" if run["anomaly_rate"] >= 5.0 else "medium" if run["anomaly_rate"] >= 2.0 else "low"
    )
    assert rec["priority"] == expected_priority

    # Build NetworkX graph on real MetroPT-3 slice
    graph = client.post(
        "/api/causal-graph",
        json={
            "dataset_id": "sample-metropt3-air-compressor",
            "sensors": ["TP2", "TP3", "H1", "Reservoirs", "Oil_temperature", "Motor_current"],
            "threshold": 0.40,
            "max_rows": 1000,
        },
    )
    assert graph.status_code == 200
    assert graph.json()["causal_discovery_validated"] is False
    assert len(graph.json()["nodes"]) == 6

    # Run predictive simulator on real MetroPT-3 slice
    sim = client.post(
        "/api/simulator/run",
        json={
            "dataset_id": "sample-metropt3-air-compressor",
            "target_sensor": "Oil_temperature",
            "feature_sensors": ["Motor_current", "Oil_temperature"],
            "horizon_rows": 30,
            "gap_threshold_seconds": 310,
            "n_estimators": 30,
            "max_rows": 1000,
            "scenario_inputs": {"Motor_current": 7.0, "Oil_temperature": 55.0},
        },
    )
    assert sim.status_code == 200
    assert sim.json()["metrics"]["evaluated_pairs"] > 500
