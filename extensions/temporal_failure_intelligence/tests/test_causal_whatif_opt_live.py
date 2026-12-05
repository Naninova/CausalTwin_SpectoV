from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from extensions.temporal_failure_intelligence.engine.causal_discovery_engine import (
    CausalDiscoveryEngine,
)
from extensions.temporal_failure_intelligence.engine.intervention_optimizer import (
    InterventionOptimizer,
)
from extensions.temporal_failure_intelligence.engine.intervention_simulator import (
    InterventionSimulator,
)


def test_causal_discovery_on_metropt3_and_insufficient_data(ext_client: TestClient) -> None:
    # 1. API endpoint on MetroPT-3 historical CSV
    resp = ext_client.post(
        "/api/temporal-intelligence/causal-discovery/run",
        json={
            "source_mode": "historical_csv",
            "regime_filter": "all",
            "max_lag": 2,
            "alpha": 0.05,
            "max_rows": 1200,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "completed"
    assert data["sample_count"] > 0
    assert isinstance(data["nodes"], list) and len(data["nodes"]) > 0
    assert isinstance(data["edges"], list) and len(data["edges"]) > 0
    edge = data["edges"][0]
    assert "source" in edge and "target" in edge and "lag" in edge
    assert "p_value" in edge and "partial_r" in edge
    assert "assumptions" in data and len(data["assumptions"]) > 0

    # Latest endpoint returns saved run
    latest = ext_client.get("/api/temporal-intelligence/causal-discovery/latest")
    assert latest.status_code == 200
    assert latest.json()["id"] == data["id"]

    # 2. Insufficient data handling directly on engine
    tiny_df = pd.DataFrame(
        {
            "TP2": [8.1, 8.2, 8.15, 8.2, 8.3],
            "Oil_temperature": [55.0, 55.2, 55.1, 55.3, 55.4],
        }
    )
    insufficient = CausalDiscoveryEngine().discover(tiny_df, sensors=["TP2", "Oil_temperature"])
    assert insufficient["status"] == "insufficient_data"
    assert insufficient["edges"] == []


def test_what_if_simulation_and_edge_cases(ext_client: TestClient) -> None:
    # Run causal discovery first
    cd = ext_client.post(
        "/api/temporal-intelligence/causal-discovery/run",
        json={"source_mode": "historical_csv", "max_rows": 1200, "max_lag": 2},
    )
    assert cd.status_code == 200
    cd_data = cd.json()
    run_id = cd_data["id"]
    edges = cd_data["edges"]
    assert len(edges) > 0
    intervened_sensor = edges[0]["source"]
    target_sensor = edges[0]["target"]

    # Valid what-if simulation
    sim = ext_client.post(
        "/api/temporal-intelligence/what-if/simulate",
        json={
            "causal_run_id": run_id,
            "intervened_sensor": intervened_sensor,
            "target_sensor": target_sensor,
            "delta_percent": -10.0,
            "max_rows": 1200,
        },
    )
    assert sim.status_code == 200, sim.text
    sdata = sim.json()
    assert sdata["estimable"] is True
    assert sdata["baseline_outcome"] is not None
    assert sdata["intervention_outcome"] is not None
    assert sdata["uncertainty_std"] is not None
    assert sdata["failure_risk_before"] is not None
    assert sdata["failure_risk_after"] is not None

    # History returns saved simulation list
    hist = ext_client.get("/api/temporal-intelligence/what-if/history")
    assert hist.status_code == 200
    assert isinstance(hist.json(), list) and len(hist.json()) >= 1

    # Invalid delta range -> 422 validation error
    bad_delta = ext_client.post(
        "/api/temporal-intelligence/what-if/simulate",
        json={
            "causal_run_id": run_id,
            "intervened_sensor": intervened_sensor,
            "target_sensor": target_sensor,
            "delta_percent": 95.0,
            "max_rows": 1200,
        },
    )
    assert bad_delta.status_code == 422

    # Insufficient causal path -> estimable=False
    df = pd.DataFrame(
        {
            "A": np.linspace(1.0, 2.0, 60),
            "B": np.linspace(10.0, 12.0, 60),
        }
    )
    no_path = InterventionSimulator().simulate(
        df=df,
        causal_edges=[],
        intervened_sensor="A",
        target_sensor="B",
        delta_percent=-10.0,
    )
    assert no_path["estimable"] is False


def test_minimal_intervention_optimization_and_infeasible_case(ext_client: TestClient) -> None:
    cd = ext_client.post(
        "/api/temporal-intelligence/causal-discovery/run",
        json={"source_mode": "historical_csv", "max_rows": 1200, "max_lag": 2},
    )
    assert cd.status_code == 200
    cd_data = cd.json()
    edge = cd_data["edges"][0]

    opt = ext_client.post(
        "/api/temporal-intelligence/optimization/minimal-intervention",
        json={
            "causal_run_id": cd_data["id"],
            "target_sensor": edge["target"],
            "target_improvement_percent": 0.5,
            "direction": "reduce",
            "candidate_sensors": [edge["source"]],
            "max_rows": 1200,
        },
    )
    assert opt.status_code == 200, opt.text
    odata = opt.json()
    assert odata["advisory_only"] is True
    assert isinstance(odata["candidates"], list)
    assert "explanation" in odata
    if odata["feasible_found"]:
        rec = odata["recommended"]
        assert rec is not None
        assert -25.0 <= rec["delta_percent"] <= 25.0

    latest_opt = ext_client.get("/api/temporal-intelligence/optimization/latest")
    assert latest_opt.status_code == 200

    # No-feasible-intervention case when no edges exist
    df = pd.DataFrame(
        {
            "TP2": np.linspace(8.0, 9.0, 60),
            "Oil_temperature": np.linspace(55.0, 60.0, 60),
        }
    )
    infeasible = InterventionOptimizer().optimize(
        df=df,
        causal_edges=[],
        target_sensor="Oil_temperature",
        target_improvement_percent=10.0,
        direction="reduce",
        candidate_sensors=["TP2"],
    )
    assert infeasible["feasible_found"] is False
    assert infeasible["recommended"] is None


def test_simulated_live_stream_lifecycle_and_fault_detection(ext_client: TestClient) -> None:
    start = ext_client.post(
        "/api/temporal-intelligence/live-stream/start",
        json={"scenario": "air_leak", "interval_seconds": 1.0, "seed_initial_rows": 20},
    )
    assert start.status_code == 200, start.text
    s = start.json()
    assert s["state"] == "running"
    assert s["data_source"] == "SIMULATED_LIVE_DATA"
    assert s["is_hardware"] is False
    assert s["total_readings"] >= 20

    step = ext_client.post(
        "/api/temporal-intelligence/live-stream/step",
        json={"scenario": "air_leak"},
    )
    assert step.status_code == 200
    st = step.json()
    assert st["status"]["total_readings"] >= s["total_readings"] + 1
    assert "is_anomaly" in st["reading"]

    pause = ext_client.post("/api/temporal-intelligence/live-stream/pause")
    assert pause.status_code == 200
    assert pause.json()["state"] == "paused"

    resume = ext_client.post("/api/temporal-intelligence/live-stream/resume")
    assert resume.status_code == 200
    assert resume.json()["state"] == "running"

    status = ext_client.get("/api/temporal-intelligence/live-stream/status")
    assert status.status_code == 200
    assert status.json()["data_source"] == "SIMULATED_LIVE_DATA"

    stop = ext_client.post("/api/temporal-intelligence/live-stream/stop")
    assert stop.status_code == 200
    assert stop.json()["state"] == "stopped"


def test_jarvis_grounded_explanations_for_causal_whatif_opt(ext_client: TestClient) -> None:
    cd = ext_client.post(
        "/api/temporal-intelligence/causal-discovery/run",
        json={"source_mode": "historical_csv", "max_rows": 1200, "max_lag": 2},
    ).json()
    edge = cd["edges"][0]

    ext_client.post(
        "/api/temporal-intelligence/what-if/simulate",
        json={
            "causal_run_id": cd["id"],
            "intervened_sensor": edge["source"],
            "target_sensor": edge["target"],
            "delta_percent": -10.0,
            "max_rows": 1200,
        },
    )
    ext_client.post(
        "/api/temporal-intelligence/optimization/minimal-intervention",
        json={
            "causal_run_id": cd["id"],
            "target_sensor": edge["target"],
            "target_improvement_percent": 0.5,
            "direction": "reduce",
            "candidate_sensors": [edge["source"]],
            "max_rows": 1200,
        },
    )

    q_causal = ext_client.post(
        "/api/temporal-intelligence/assistant/chat",
        json={"question": "What causal relationships were discovered?"},
    )
    assert q_causal.status_code == 200
    assert len(q_causal.json()["content"]) > 20

    q_whatif = ext_client.post(
        "/api/temporal-intelligence/assistant/chat",
        json={"question": "What happens in the what-if simulation?"},
    )
    assert q_whatif.status_code == 200
    assert len(q_whatif.json()["content"]) > 20

    q_opt = ext_client.post(
        "/api/temporal-intelligence/assistant/chat",
        json={"question": "What is the minimal intervention recommended?"},
    )
    assert q_opt.status_code == 200
    assert len(q_opt.json()["content"]) > 20

    q_unsupported = ext_client.post(
        "/api/temporal-intelligence/assistant/chat",
        json={"question": "What is the weather in Tokyo tomorrow?"},
    )
    assert q_unsupported.status_code == 200
    assert len(q_unsupported.json()["content"]) > 10
