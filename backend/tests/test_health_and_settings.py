from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_ok"] is True
    assert body["app_name"] == "CausalTwin API"


def test_sample_datasets_endpoint(client: TestClient) -> None:
    res = client.get("/api/datasets/samples")
    assert res.status_code == 200
    samples = res.json()
    assert len(samples) >= 1
    metro = samples[0]
    assert metro["id"] == "sample-metropt3-air-compressor"
    assert metro["is_sample"] is True
    assert metro["is_readonly"] is True
    assert metro["benchmark_metadata"]["is_historical_benchmark"] is True
    assert "DV_eletric" in metro["columns"]


def test_settings_get_and_update(client: TestClient) -> None:
    res = client.get("/api/settings")
    assert res.status_code == 200
    data = res.json()
    assert data["about"]["name"] == "CausalTwin"
    assert "model_configuration" in data

    upd = client.put(
        "/api/settings",
        json={
            "user_profile": {"display_name": "Lead Reliability Engineer"},
            "model_configuration": {"anomaly_contamination": 0.03},
        },
    )
    assert upd.status_code == 200
    updated = upd.json()
    assert updated["user_profile"]["display_name"] == "Lead Reliability Engineer"
    assert updated["model_configuration"]["anomaly_contamination"] == 0.03
