from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient


def test_project_crud_and_dashboard_overview(client: TestClient) -> None:
    # Create project linked to sample dataset
    create_res = client.post(
        "/api/projects",
        json={
            "name": "APU Compressor Investigation #1",
            "description": "Investigating pressure drop and oil temperature behavior.",
            "equipment_name": "MetroPT-3 Air Production Unit",
            "dataset_id": "sample-metropt3-air-compressor",
        },
    )
    assert create_res.status_code == 201
    proj = create_res.json()
    assert proj["status"] == "active"
    assert proj["dataset_id"] == "sample-metropt3-air-compressor"
    project_id = proj["id"]

    # List & search
    list_res = client.get("/api/projects", params={"search": "APU"})
    assert list_res.status_code == 200
    assert any(p["id"] == project_id for p in list_res.json())

    # Edit
    patch_res = client.patch(
        f"/api/projects/{project_id}",
        json={"description": "Updated investigation scope"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["description"] == "Updated investigation scope"

    # Dashboard overview reflects real project data
    dash_res = client.get("/api/dashboard/overview", params={"project_id": project_id})
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["selected_project"]["id"] == project_id
    assert dash["live_metrics"]["has_live_analysis"] is False
    assert dash["historical_benchmark"]["is_historical_benchmark"] is True

    # Archive & restore
    arch_res = client.post(f"/api/projects/{project_id}/archive")
    assert arch_res.status_code == 200
    assert arch_res.json()["status"] == "archived"

    rest_res = client.post(f"/api/projects/{project_id}/restore")
    assert rest_res.status_code == 200
    assert rest_res.json()["status"] == "active"


def test_project_persists_across_app_restart(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient
    from backend.core.config import get_settings
    from backend.main import create_app

    db_file = tmp_path / "restart_test.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))

    get_settings.cache_clear()
    with TestClient(create_app()) as c1:
        r = c1.post(
            "/api/projects",
            json={
                "name": "Restart Persistence Check",
                "equipment_name": "Compressor Unit",
                "description": "Verify SQLite survives restart",
            },
        )
        assert r.status_code == 201
        pid = r.json()["id"]

    get_settings.cache_clear()
    with TestClient(create_app()) as c2:
        r2 = c2.get(f"/api/projects/{pid}")
        assert r2.status_code == 200
        assert r2.json()["name"] == "Restart Persistence Check"
    get_settings.cache_clear()

