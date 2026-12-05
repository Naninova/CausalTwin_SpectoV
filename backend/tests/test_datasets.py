from __future__ import annotations

import io
from fastapi.testclient import TestClient


SAMPLE_CSV = (
    "timestamp,TP2,TP3,H1,DV_pressure,Reservoirs,Oil_temperature,Motor_current,DV_eletric\n"
    "2020-02-01 00:00:00,0.01,9.35,9.34,-0.02,9.35,53.6,0.04,0.0\n"
    "2020-02-01 00:00:10,0.02,9.34,9.33,-0.02,9.34,53.7,0.04,0.0\n"
    "2020-02-01 00:08:00,0.01,9.33,9.32,-0.02,9.33,53.5,0.04,0.0\n"
    "2020-02-01 00:08:00,0.01,9.33,9.32,-0.02,9.33,53.5,0.04,0.0\n"
)


def test_upload_rejects_non_csv(client: TestClient) -> None:
    res = client.post(
        "/api/datasets/upload",
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_FILE_TYPE"


def test_upload_validate_preview_and_mapping(client: TestClient) -> None:
    # Upload valid CSV synchronously (auto_validate=false, then explicit sync validate)
    res = client.post(
        "/api/datasets/upload",
        data={"name": "Compressor Batch A", "auto_validate": "false"},
        files={"file": ("batch_a.csv", io.BytesIO(SAMPLE_CSV.encode("utf-8")), "text/csv")},
    )
    assert res.status_code == 201
    body = res.json()
    dataset_id = body["dataset"]["id"]
    assert body["suggested_mapping"]["timestamp_column"] == "timestamp"
    assert body["suggested_mapping"]["sensor_mappings"]["DV_eletric"] == "DV_eletric"

    # Synchronous validation
    val_res = client.post(
        f"/api/datasets/{dataset_id}/validate",
        json={"async_mode": False, "gap_threshold_seconds": 310},
    )
    assert val_res.status_code == 200
    summary = val_res.json()["validation_summary"]
    assert summary["row_count"] == 4
    assert summary["duplicate_rows"] == 1
    assert summary["timestamp_validation"]["irregular_gap_count"] == 1
    assert summary["timestamp_validation"]["interpolation_applied"] is False

    # Preview returns actual rows
    prev_res = client.get(f"/api/datasets/{dataset_id}/preview", params={"limit": 10})
    assert prev_res.status_code == 200
    prev = prev_res.json()
    assert len(prev["preview_rows"]) == 4
    assert prev["preview_rows"][0]["TP2"] == 0.01

    # Save column mapping
    map_res = client.post(
        f"/api/datasets/{dataset_id}/mapping",
        json={
            "timestamp_column": "timestamp",
            "sensor_mappings": body["suggested_mapping"]["sensor_mappings"],
            "confirm": True,
        },
    )
    assert map_res.status_code == 200
    assert map_res.json()["required_fields_satisfied"] is True


def test_upload_missing_required_columns_reported(client: TestClient) -> None:
    bad_csv = "recorded_at,sensor_a,sensor_b\n2020-01-01 00:00:00,1.2,3.4\n2020-01-01 00:00:10,1.5,3.6\n"
    res = client.post(
        "/api/datasets/upload",
        data={"name": "Partial Sensors", "auto_validate": "false"},
        files={"file": ("partial.csv", io.BytesIO(bad_csv.encode("utf-8")), "text/csv")},
    )
    assert res.status_code == 201
    dataset_id = res.json()["dataset"]["id"]
    val_res = client.post(
        f"/api/datasets/{dataset_id}/validate",
        json={"async_mode": False},
    )
    assert val_res.status_code == 200
    summary = val_res.json()["validation_summary"]
    assert summary["required_fields"]["satisfied"] is False
    assert "TP2" in summary["required_fields"]["missing"]


def test_metropt3_sample_preview_and_async_validation(client: TestClient) -> None:
    # Preview MetroPT-3 sample directly without copying
    prev = client.get(
        "/api/datasets/sample-metropt3-air-compressor/preview",
        params={"limit": 12},
    )
    assert prev.status_code == 200
    body = prev.json()
    assert body["is_sample"] is True
    assert body["is_readonly"] is True
    assert len(body["preview_rows"]) == 12
    assert "DV_eletric" in body["columns"]
    assert body["current_mapping"]["required_fields_satisfied"] is True

    # Async validation job on uploaded CSV
    import time

    up = client.post(
        "/api/datasets/upload",
        data={"name": "Async Job CSV", "auto_validate": "true"},
        files={"file": ("async.csv", io.BytesIO(SAMPLE_CSV.encode("utf-8")), "text/csv")},
    )
    assert up.status_code == 201
    job_id = up.json()["job_id"]
    assert job_id is not None

    status = None
    for _ in range(30):
        jr = client.get(f"/api/jobs/{job_id}")
        assert jr.status_code == 200
        status = jr.json()["status"]
        if status in ("completed", "failed"):
            break
        time.sleep(0.1)
    assert status == "completed"

