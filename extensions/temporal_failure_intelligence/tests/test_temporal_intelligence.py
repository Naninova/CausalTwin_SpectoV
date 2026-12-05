from __future__ import annotations

from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from extensions.temporal_failure_intelligence.agents.llm_adapter import OptionalLlmAdapter
from extensions.temporal_failure_intelligence.config.settings import ExtensionSettings
from extensions.temporal_failure_intelligence.services.notification_service import (
    NotificationService,
)


def test_full_tfbi_jarvis_monitoring_and_resolutions(ext_client: TestClient) -> None:
    # 1. Health & extension DB integrity
    h = ext_client.get("/api/temporal-intelligence/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["extension_db_ok"] is True

    # 2. Store verified historical incident in project-alpha
    hist_res = ext_client.post(
        "/api/temporal-intelligence/incidents",
        json={
            "project_id": "project-alpha",
            "machine_id": "MetroPT-3 APU",
            "title": "Prior Air Leak Scenario (Synthetic Test)",
            "timestamp": "2020-04-18T10:00:00Z",
            "is_synthetic_scenario": True,
            "sensor_measurements": {
                "TP2": 6.4,
                "TP3": 7.9,
                "H1": 1.2,
                "Reservoirs": 7.9,
                "Oil_temperature": 66.0,
                "Motor_current": 7.2,
            },
            "event_sequence": [
                {"event_type": "pressure_drop", "timestamp": "2020-04-18T09:58:00Z"},
                {"event_type": "anomaly_received", "timestamp": "2020-04-18T10:00:00Z"},
            ],
        },
    )
    assert hist_res.status_code == 201
    hist_inc_id = hist_res.json()["incident"]["id"]
    hist_resolutions = hist_res.json()["resolutions"]
    assert len(hist_resolutions) >= 1

    # Resolution approval & verification
    ver = ext_client.post(
        f"/api/temporal-intelligence/resolutions/{hist_resolutions[0]['id']}/verify",
        json={
            "project_id": "project-alpha",
            "status": "verified",
            "verified_by": "Reliability Lead",
            "verification_notes": "Manifold coupling leak confirmed and tightened.",
        },
    )
    assert ver.status_code == 200
    assert ver.json()["status"] == "verified"

    # 3. Create new incident in project-alpha -> retrieves project-alpha match
    inc_res = ext_client.post(
        "/api/temporal-intelligence/incidents",
        json={
            "project_id": "project-alpha",
            "machine_id": "MetroPT-3 APU",
            "title": "Abnormal Pressure Behaviour Detected",
            "timestamp": "2020-06-05T11:15:00Z",
            "is_synthetic_scenario": True,
            "preceding_gap_seconds": 420.0,
            "sensor_measurements": {
                "TP2": 6.2,
                "TP3": 7.85,
                "H1": 1.4,
                "Reservoirs": 7.85,
                "Oil_temperature": 65.5,
                "Motor_current": 7.1,
            },
            "event_sequence": [
                {"event_type": "pressure_drop", "timestamp": "2020-06-05T11:12:00Z"},
                {"event_type": "anomaly_received", "timestamp": "2020-06-05T11:15:00Z"},
            ],
        },
    )
    assert inc_res.status_code == 201
    body = inc_res.json()
    inc_id = body["incident"]["id"]
    assert body["regime"]["regime_label"] == "high_load"
    assert body["explanation"]["missing_or_gap_info"]["has_large_gap"] is True
    assert len(body["similar_incidents"]) >= 1
    assert body["similar_incidents"][0]["incident_id"] == hist_inc_id

    # Verify correlated TP3 & Reservoirs were NOT double-counted in air_leakage hypothesis
    air_hyp = next(h for h in body["hypotheses"] if h["category"] == "air_leakage")
    assert len(air_hyp["supporting_evidence"]) <= 2

    # Multi-level branches & NetworkX graph
    branches = body["branches"]
    assert {0, 1, 2}.issubset({b["depth"] for b in branches})
    graph_res = ext_client.get(
        f"/api/temporal-intelligence/incidents/{inc_id}/graph",
        params={"project_id": "project-alpha"},
    )
    assert graph_res.status_code == 200
    assert graph_res.json()["node_count"] == len(branches)

    # Branch comparison
    lvl1 = [b for b in branches if b["depth"] == 1]
    cmp_res = ext_client.get(
        f"/api/temporal-intelligence/branches/{lvl1[0]['id']}/compare/{lvl1[1]['id']}",
        params={"project_id": "project-alpha"},
    )
    assert cmp_res.status_code == 200
    assert "score_difference" in cmp_res.json()

    # Custom child branch
    child_res = ext_client.post(
        f"/api/temporal-intelligence/incidents/{inc_id}/branches",
        json={
            "project_id": "project-alpha",
            "parent_branch_id": lvl1[0]["id"],
            "title": "Custom Manifold Inspection",
            "hypothesis_text": "Check downstream valve seal.",
        },
    )
    assert child_res.status_code == 201
    assert child_res.json()["depth"] == 2

    # Evidence submission (supporting, contradicting, missing) & pruning history preservation
    target_branch = lvl1[-1]
    ext_client.post(
        f"/api/temporal-intelligence/branches/{target_branch['id']}/evidence",
        json={
            "project_id": "project-alpha",
            "polarity": "missing",
            "source": "engineer_check",
            "description": "Acoustic check pending.",
        },
    )
    ext_client.post(
        f"/api/temporal-intelligence/branches/{target_branch['id']}/evidence",
        json={
            "project_id": "project-alpha",
            "polarity": "contradicting",
            "source": "engineer_check",
            "description": "Bench gauge check showed normal transducer reading.",
        },
    )
    ev2 = ext_client.post(
        f"/api/temporal-intelligence/branches/{target_branch['id']}/evidence",
        json={
            "project_id": "project-alpha",
            "polarity": "contradicting",
            "source": "engineer_check",
            "description": "Zero-offset calibration passed within 0.01 bar.",
        },
    )
    assert ev2.status_code == 200
    assert ev2.json()["status"] in ("contradicted", "pruned")

    # Ensure branch is preserved in detail & history
    detail = ext_client.get(
        f"/api/temporal-intelligence/incidents/{inc_id}",
        params={"project_id": "project-alpha"},
    )
    assert detail.status_code == 200
    assert len(detail.json()["branch_history"]) > len(branches)

    # Explainability endpoint
    exp_res = ext_client.get(
        f"/api/temporal-intelligence/incidents/{inc_id}/explain",
        params={"project_id": "project-alpha"},
    )
    assert exp_res.status_code == 200
    assert "TP2" in exp_res.json()["explanation"]["out_of_band_sensors"]

    # JARVIS sensor contribution, history, downgrade & voice endpoints
    q_sensor = ext_client.post(
        "/api/temporal-intelligence/assistant/chat",
        json={
            "project_id": "project-alpha",
            "incident_id": inc_id,
            "question": "Which sensors contributed to this anomaly?",
        },
    )
    assert q_sensor.status_code == 200
    assert "TP2" in q_sensor.json()["content"]

    q_hist = ext_client.post(
        "/api/temporal-intelligence/assistant/chat",
        json={
            "project_id": "project-alpha",
            "incident_id": inc_id,
            "question": "Have we seen a similar incident before?",
        },
    )
    assert q_hist.status_code == 200
    assert "Prior Air Leak Scenario" in q_hist.json()["content"]

    q_prune = ext_client.post(
        "/api/temporal-intelligence/assistant/chat",
        json={
            "project_id": "project-alpha",
            "incident_id": inc_id,
            "question": "Why was a branch downgraded?",
        },
    )
    assert q_prune.status_code == 200
    assert target_branch["branch_code"] in q_prune.json()["content"]

    voice = ext_client.post(
        "/api/temporal-intelligence/assistant/voice",
        json={
            "project_id": "project-alpha",
            "incident_id": inc_id,
            "transcript": "What should I investigate next?",
        },
    )
    assert voice.status_code == 200
    assert voice.json()["voice_mode"] == "text_grounded_tts_ready"


def test_strict_project_memory_isolation_and_cross_project_rejection(
    ext_client: TestClient,
) -> None:
    # Create incident in project-one
    r1 = ext_client.post(
        "/api/temporal-intelligence/incidents",
        json={
            "project_id": "project-one",
            "machine_id": "MetroPT-3 APU",
            "title": "Project One Secret Leak Incident",
            "sensor_measurements": {"TP2": 6.5, "TP3": 7.8, "Motor_current": 7.0},
        },
    )
    assert r1.status_code == 201
    inc1_id = r1.json()["incident"]["id"]
    branch1_id = r1.json()["branches"][0]["id"]

    # Create identical-signature incident in project-two -> MUST NOT retrieve project-one!
    r2 = ext_client.post(
        "/api/temporal-intelligence/incidents",
        json={
            "project_id": "project-two",
            "machine_id": "MetroPT-3 APU",
            "title": "Project Two Isolated Incident",
            "sensor_measurements": {"TP2": 6.5, "TP3": 7.8, "Motor_current": 7.0},
        },
    )
    assert r2.status_code == 201
    assert r2.json()["similar_incidents"] == []

    # List incidents in project-two must not include project-one
    list2 = ext_client.get(
        "/api/temporal-intelligence/incidents", params={"project_id": "project-two"}
    )
    assert list2.status_code == 200
    assert all(i["project_id"] == "project-two" for i in list2.json())

    # Cross-project access to incident, branch, evidence, and JARVIS must return 403
    assert (
        ext_client.get(
            f"/api/temporal-intelligence/incidents/{inc1_id}",
            params={"project_id": "project-two"},
        ).status_code
        == 403
    )
    assert (
        ext_client.post(
            f"/api/temporal-intelligence/branches/{branch1_id}/evidence",
            json={
                "project_id": "project-two",
                "polarity": "supporting",
                "description": "Cross-project probe",
            },
        ).status_code
        == 403
    )
    assert (
        ext_client.post(
            "/api/temporal-intelligence/assistant/chat",
            json={
                "project_id": "project-two",
                "incident_id": inc1_id,
                "question": "Summarize this",
            },
        ).status_code
        == 403
    )


def test_baseline_listing_import_monitoring_scan_and_alert_dedup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from backend.core.config import get_settings as get_base_settings
    from backend.database.connection import init_database
    from backend.database.seed import seed_initial_data
    from backend.services.analysis_service import run_anomaly_detection
    from extensions.temporal_failure_intelligence.api.app import create_extension_app
    from extensions.temporal_failure_intelligence.config.settings import get_extension_settings

    base_db = tmp_path / "scan_base.db"
    ext_db = tmp_path / "scan_ext.db"
    monkeypatch.setenv("DATABASE_PATH", str(base_db))
    monkeypatch.setenv("CT_TFI_BASELINE_DB_PATH", str(base_db))
    monkeypatch.setenv("CT_TFI_EXTENSION_DB_PATH", str(ext_db))
    monkeypatch.delenv("CT_DISABLE_SAMPLE_SEED", raising=False)
    get_base_settings.cache_clear()
    init_database(str(base_db))
    seed_initial_data(get_base_settings())
    run_anomaly_detection(
        db_path=str(base_db),
        dataset_id="sample-metropt3-air-compressor",
        sensors=["TP2", "Oil_temperature", "Motor_current"],
        contamination=0.02,
        n_estimators=20,
        max_rows=200,
    )
    get_extension_settings.cache_clear()
    app = create_extension_app()
    with TestClient(app) as ext_client:
        _run_baseline_scan_assertions(ext_client)
    get_extension_settings.cache_clear()
    get_base_settings.cache_clear()


def _run_baseline_scan_assertions(ext_client: TestClient) -> None:
    runs = ext_client.get("/api/temporal-intelligence/baseline/runs")
    assert runs.status_code == 200
    run_list = runs.json()
    assert len(run_list) >= 1
    anom_run = next((r for r in run_list if r["analysis_type"] == "anomaly_detection"), None)
    assert anom_run is not None

    # Import baseline run read-only into project-scan
    imp = ext_client.post(
        f"/api/temporal-intelligence/incidents/from-baseline/{anom_run['id']}",
        json={"project_id": "project-scan", "machine_id": "MetroPT-3 APU"},
    )
    assert imp.status_code == 201
    assert imp.json()["incident"]["source_run_id"] == anom_run["id"]

    # Run proactive scan twice with configurable threshold -> verify alert deduplication
    s1 = ext_client.post(
        "/api/temporal-intelligence/monitor/scan",
        json={"project_id": "project-scan", "anomaly_rate_threshold": 0.5},
    )
    assert s1.status_code == 200
    assert s1.json()["is_live_streaming"] is False
    assert s1.json()["alerts_emitted_or_updated"] >= 1

    s2 = ext_client.post(
        "/api/temporal-intelligence/monitor/scan",
        json={"project_id": "project-scan", "anomaly_rate_threshold": 0.5},
    )
    assert s2.status_code == 200

    alerts = ext_client.get(
        "/api/temporal-intelligence/alerts", params={"project_id": "project-scan"}
    ).json()
    assert any(a["occurrence_count"] >= 2 for a in alerts)

    ack = ext_client.post(
        f"/api/temporal-intelligence/alerts/{alerts[0]['id']}/acknowledge",
        json={"project_id": "project-scan", "acknowledged_by": "Engineer"},
    )
    assert ack.status_code == 200
    assert ack.json()["acknowledged"] is True


def test_optional_llm_and_mocked_notifications() -> None:
    # LLM disabled mode
    s_disabled = ExtensionSettings()
    llm_off = OptionalLlmAdapter(s_disabled)
    assert llm_off.is_enabled is False
    res_off = llm_off.summarize_grounded("Q", "Deterministic text", {})
    assert res_off["used_llm"] is False
    assert res_off["text"] == "Deterministic text"

    # LLM graceful fallback on network/API failure
    s_enabled = ExtensionSettings(
        llm_api_url="http://127.0.0.1:59999/v1/chat/completions",
        llm_api_key="test-key",
        llm_model="test-model",
    )
    llm_on = OptionalLlmAdapter(s_enabled)
    with patch("httpx.post", side_effect=RuntimeError("connection refused")):
        res_err = llm_on.summarize_grounded("Q", "Fallback deterministic", {})
        assert res_err["used_llm"] is False
        assert res_err["text"] == "Fallback deterministic"

    # Mocked Telegram & Webhook notifications (zero real network calls)
    s_notif = ExtensionSettings(
        telegram_bot_token="fake-token",
        telegram_chat_id="12345",
        webhook_url="https://example.invalid/hook",
    )
    notif = NotificationService(s_notif)
    mock_resp = MagicMock(is_success=True, status_code=200)
    with patch("httpx.post", return_value=mock_resp) as post_mock:
        out = notif.dispatch_alert(
            {
                "severity": "high",
                "description": "Test alert",
                "recommended_next_step": "Inspect manifold",
            }
        )
        assert out["telegram"] == "sent"
        assert out["webhook"] == "sent"
        assert post_mock.call_count == 2


def test_real_metropt3_window_dashboard_and_explicit_branch_downgrade(
    ext_client: TestClient,
) -> None:
    # 1. Dashboard before any incident in project-metro
    dash0 = ext_client.get(
        "/api/temporal-intelligence/dashboard", params={"project_id": "project-metro"}
    )
    assert dash0.status_code == 200
    assert dash0.json()["metropt3"]["dataset_available"] is True
    assert len(dash0.json()["metropt3"]["failure_windows"]) == 4

    # 2. Launch real MetroPT-3 window-1 investigation
    win_res = ext_client.post(
        "/api/temporal-intelligence/incidents/from-metropt3-window",
        json={"project_id": "project-metro", "window_id": "window-1"},
    )
    assert win_res.status_code == 201
    win_body = win_res.json()
    assert win_body["incident"]["is_synthetic_scenario"] is False
    assert "TP3" in win_body["incident"]["sensor_measurements"]

    # 3. Explicit branch downgrade & archive with audit reason
    lvl1_branch = next(b for b in win_body["branches"] if b["depth"] == 1)
    downgrade = ext_client.post(
        f"/api/temporal-intelligence/branches/{lvl1_branch['id']}/status",
        json={
            "project_id": "project-metro",
            "status": "pruned",
            "reason": "Archived by investigator after manifold check.",
        },
    )
    assert downgrade.status_code == 200
    assert downgrade.json()["status"] == "pruned"
    assert "Archived by investigator" in downgrade.json()["pruning_reason"]

    # 4. Resolve alert
    alerts = ext_client.get(
        "/api/temporal-intelligence/alerts", params={"project_id": "project-metro"}
    ).json()
    assert len(alerts) >= 1
    res_al = ext_client.post(
        f"/api/temporal-intelligence/alerts/{alerts[0]['id']}/resolve",
        json={"project_id": "project-metro", "acknowledged_by": "Lead Engineer"},
    )
    assert res_al.status_code == 200
    assert res_al.json()["acknowledged"] is True

