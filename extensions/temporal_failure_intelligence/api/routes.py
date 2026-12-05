from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.core.exceptions import AppError
from backend.schemas.analysis import SimulatorRunRequest
from extensions.temporal_failure_intelligence.agents.jarvis_agent import JarvisAgent
from extensions.temporal_failure_intelligence.agents.monitoring_agent import (
    MonitoringAgent,
)
from extensions.temporal_failure_intelligence.api.schemas import (
    AcknowledgeAlertRequest,
    AddEvidenceRequest,
    BranchStatusUpdateRequest,
    CausalDiscoveryRequest,
    CreateChildBranchRequest,
    CreateIncidentRequest,
    EvaluateBranchRequest,
    ImportBaselineRequest,
    JarvisChatRequest,
    JarvisVoiceRequest,
    LiveStreamStartRequest,
    LiveStreamStepRequest,
    MetroPT3WindowIncidentRequest,
    MinimalInterventionRequest,
    MonitorScanRequest,
    RegimeDetectRequest,
    VerifyResolutionRequest,
    WhatIfSimulateRequest,
)
from extensions.temporal_failure_intelligence.config.settings import (
    ExtensionSettings,
    get_extension_settings,
)
from extensions.temporal_failure_intelligence.database.extension_repository import (
    BaselineReadOnlyAdapter,
    CrossProjectAccessError,
    ExtensionRepository,
    check_extension_db_integrity,
    normalize_project_id,
)
from extensions.temporal_failure_intelligence.engine.anomaly_explainer import (
    AnomalyExplainer,
)
from extensions.temporal_failure_intelligence.engine.branch_engine import BranchEngine
from extensions.temporal_failure_intelligence.engine.causal_discovery_engine import (
    CausalDiscoveryEngine,
)
from extensions.temporal_failure_intelligence.services.predictive_simulator_bridge import (
    execute_reused_predictive_simulation,
    list_predictive_datasets,
    list_predictive_simulation_history,
)
from extensions.temporal_failure_intelligence.engine.intervention_optimizer import (
    InterventionOptimizer,
)
from extensions.temporal_failure_intelligence.engine.intervention_simulator import (
    InterventionSimulator,
)
from extensions.temporal_failure_intelligence.engine.memory_engine import MemoryEngine
from extensions.temporal_failure_intelligence.engine.pruning_engine import PruningEngine
from extensions.temporal_failure_intelligence.engine.regime_engine import RegimeEngine
from extensions.temporal_failure_intelligence.services.alert_service import AlertService
from extensions.temporal_failure_intelligence.services.incident_service import (
    IncidentService,
)
from extensions.temporal_failure_intelligence.services.live_stream_service import (
    SimulatedLiveStreamService,
)
from extensions.temporal_failure_intelligence.services.metropt3_window_service import (
    METROPT3_FAILURE_WINDOWS,
    extract_metropt3_window_snapshot,
)
from extensions.temporal_failure_intelligence.services.notification_service import (
    NotificationService,
)

router = APIRouter(prefix="/api/temporal-intelligence", tags=["temporal-intelligence"])
_live_stream = SimulatedLiveStreamService()


def _deps(settings: ExtensionSettings):
    repo = ExtensionRepository(str(settings.resolved_extension_db_path))
    baseline = BaselineReadOnlyAdapter(str(settings.resolved_baseline_db_path))
    alerts = AlertService(repo)
    notifications = NotificationService(settings)
    incidents = IncidentService(repo, baseline, alerts, notifications, settings=settings)
    jarvis = JarvisAgent(repo, settings=settings)
    monitor = MonitoringAgent(repo, baseline, alerts, settings=settings)
    return repo, baseline, alerts, notifications, incidents, jarvis, monitor


@router.get("/health")
def get_extension_health(
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    db_ok = check_extension_db_integrity(str(settings.resolved_extension_db_path))
    return {
        "status": "ok" if db_ok else "degraded",
        "module": "temporal_failure_intelligence",
        "version": settings.app_version,
        "extension_db_ok": db_ok,
        "baseline_db_present": settings.resolved_baseline_db_path.exists(),
        "llm_configured": bool(settings.llm_api_url and settings.llm_api_key),
        "notifications": NotificationService(settings).status(),
        "thresholds": {
            "alert_score_threshold": settings.alert_score_threshold,
            "alert_similarity_threshold": settings.alert_similarity_threshold,
            "alert_anomaly_rate_threshold": settings.alert_anomaly_rate_threshold,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/baseline/projects")
def list_baseline_projects(
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    _, baseline, *_ = _deps(settings)
    return baseline.list_projects()


@router.get("/baseline/runs")
def list_baseline_runs(
    limit: int = Query(default=25, ge=1, le=100),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    _, baseline, *_ = _deps(settings)
    return baseline.list_analysis_runs(limit=limit)


@router.get("/dashboard")
def get_tfi_dashboard(
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, baseline, alerts, *_ = _deps(settings)
    eff_proj = normalize_project_id(project_id)
    incidents = repo.list_incidents(project_id=eff_proj, limit=100)
    proj_alerts = alerts.list_alerts(project_id=eff_proj)
    regimes = repo.list_regimes(project_id=eff_proj)
    verified_count = sum(1 for i in incidents if i["engineer_verified"])
    unresolved_count = sum(
        1 for i in incidents if i["resolution_status"] in ("open", "investigating", "unresolved")
    )
    return {
        "project_id": eff_proj,
        "metrics": {
            "total_incidents": len(incidents),
            "unresolved_incidents": unresolved_count,
            "verified_resolutions": verified_count,
            "open_alerts": sum(1 for a in proj_alerts if not a["acknowledged"]),
            "total_alerts": len(proj_alerts),
            "regime_segments": len(regimes),
        },
        "metropt3": {
            "dataset_available": settings.resolved_sample_metropt3_path.exists(),
            "read_only": True,
            "failure_windows": METROPT3_FAILURE_WINDOWS,
            "note": "Failure windows are weak maintenance window labels, not row-level ground truth.",
        },
        "baseline_runs_count": len(baseline.list_analysis_runs(limit=25)),
        "recent_incidents": incidents[:5],
        "latest_causal_run": repo.get_latest_causal_discovery_run(eff_proj),
        "latest_optimization": repo.get_latest_intervention_optimization(eff_proj),
        "latest_simulations": repo.list_intervention_simulations(eff_proj, limit=5),
        "live_stream_status": _live_stream.status(),
    }


def _load_source_dataframe(
    source_mode: str,
    dataset_ref: str,
    max_rows: int,
    baseline: BaselineReadOnlyAdapter,
    settings: ExtensionSettings,
) -> pd.DataFrame:
    if source_mode == "simulated_live":
        df = _live_stream.get_dataframe()
        if df.empty:
            raise HTTPException(
                status_code=400,
                detail="Simulated live stream has no observations yet. Start or step the stream first.",
            )
        return df

    ds = baseline.get_dataset(dataset_ref)
    csv_path = (
        Path(ds["stored_path"])
        if ds and ds.get("stored_path")
        else settings.resolved_sample_metropt3_path
    )
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="Dataset CSV file not found.")
    return pd.read_csv(csv_path, nrows=max_rows, low_memory=False)


@router.post("/causal-discovery/run")
def run_causal_discovery(
    payload: CausalDiscoveryRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, baseline, *_ = _deps(settings)
    df = _load_source_dataframe(
        payload.source_mode, payload.dataset_ref, payload.max_rows, baseline, settings
    )
    res = CausalDiscoveryEngine().discover(
        df=df,
        sensors=payload.sensors or None,
        max_lag=payload.max_lag,
        alpha=payload.alpha,
        regime_filter=payload.regime_filter,
    )
    return repo.save_causal_discovery_run(
        project_id=payload.project_id,
        dataset_ref=payload.dataset_ref,
        source_mode=payload.source_mode,
        result=res,
    )


@router.get("/causal-discovery/latest")
def get_latest_causal_discovery(
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Optional[Dict[str, Any]]:
    repo, *_ = _deps(settings)
    return repo.get_latest_causal_discovery_run(project_id)


@router.post("/what-if/simulate")
def run_what_if_simulation(
    payload: WhatIfSimulateRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, baseline, *_ = _deps(settings)
    causal_run = repo.get_latest_causal_discovery_run(payload.project_id)
    if not causal_run:
        df_init = _load_source_dataframe(
            payload.source_mode, payload.dataset_ref, payload.max_rows, baseline, settings
        )
        discovered = CausalDiscoveryEngine().discover(df=df_init)
        causal_run = repo.save_causal_discovery_run(
            payload.project_id, payload.dataset_ref, payload.source_mode, discovered
        )

    df = _load_source_dataframe(
        payload.source_mode, payload.dataset_ref, payload.max_rows, baseline, settings
    )
    sim = InterventionSimulator().simulate(
        df=df,
        causal_edges=causal_run.get("edges") or [],
        intervened_sensor=payload.intervened_sensor,
        target_sensor=payload.target_sensor,
        delta_percent=payload.delta_percent,
    )
    if not sim.get("estimable"):
        return {**sim, "causal_run_id": causal_run["id"]}
    return repo.save_intervention_simulation(
        project_id=payload.project_id, causal_run_id=causal_run["id"], sim=sim
    )


@router.get("/what-if/history")
def list_what_if_simulations(
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    repo, *_ = _deps(settings)
    return repo.list_intervention_simulations(project_id)


@router.get("/predictive-simulator/datasets")
def get_predictive_simulator_datasets(
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    return list_predictive_datasets(settings)


@router.post("/predictive-simulator/run")
def run_predictive_sensor_simulator(
    payload: SimulatorRunRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    try:
        return execute_reused_predictive_simulation(settings, payload)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/predictive-simulator/history")
def get_predictive_simulator_history(
    dataset_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    return list_predictive_simulation_history(settings, dataset_id=dataset_id)


@router.post("/optimization/minimal-intervention")
def run_minimal_intervention_optimization(
    payload: MinimalInterventionRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, baseline, *_ = _deps(settings)
    causal_run = repo.get_latest_causal_discovery_run(payload.project_id)
    if not causal_run:
        df_init = _load_source_dataframe(
            payload.source_mode, payload.dataset_ref, payload.max_rows, baseline, settings
        )
        discovered = CausalDiscoveryEngine().discover(df=df_init)
        causal_run = repo.save_causal_discovery_run(
            payload.project_id, payload.dataset_ref, payload.source_mode, discovered
        )

    df = _load_source_dataframe(
        payload.source_mode, payload.dataset_ref, payload.max_rows, baseline, settings
    )
    opt = InterventionOptimizer().optimize(
        df=df,
        causal_edges=causal_run.get("edges") or [],
        target_sensor=payload.target_sensor,
        target_improvement_percent=payload.target_improvement_percent,
        direction=payload.direction,
        candidate_sensors=payload.candidate_sensors or None,
    )
    return repo.save_intervention_optimization(
        project_id=payload.project_id, causal_run_id=causal_run["id"], opt=opt
    )


@router.get("/optimization/latest")
def get_latest_optimization(
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Optional[Dict[str, Any]]:
    repo, *_ = _deps(settings)
    return repo.get_latest_intervention_optimization(project_id)


@router.post("/live-stream/start")
def start_live_stream(payload: Optional[LiveStreamStartRequest] = None) -> Dict[str, Any]:
    req = payload or LiveStreamStartRequest()
    return _live_stream.start(
        scenario=req.scenario,
        interval_seconds=req.interval_seconds,
        seed_initial_rows=req.seed_initial_rows,
    )


@router.post("/live-stream/pause")
def pause_live_stream() -> Dict[str, Any]:
    return _live_stream.pause()


@router.post("/live-stream/resume")
def resume_live_stream() -> Dict[str, Any]:
    return _live_stream.resume()


@router.post("/live-stream/stop")
def stop_live_stream() -> Dict[str, Any]:
    return _live_stream.stop()


@router.post("/live-stream/step")
def step_live_stream(payload: Optional[LiveStreamStepRequest] = None) -> Dict[str, Any]:
    return _live_stream.step_once(scenario=payload.scenario if payload else None)


@router.get("/live-stream/status")
def get_live_stream_status() -> Dict[str, Any]:
    return _live_stream.status()


@router.post("/incidents/from-metropt3-window", status_code=201)
def create_incident_from_metropt3_window(
    payload: MetroPT3WindowIncidentRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, _, _, _, incident_svc, *_ = _deps(settings)
    try:
        snap = extract_metropt3_window_snapshot(
            csv_path=settings.resolved_sample_metropt3_path,
            window_id=payload.window_id,
        )
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    win = snap["window"]
    title = f"MetroPT-3 {win['id'].upper()}: {win['failure']}"
    existing = next(
        (
            inc
            for inc in repo.list_incidents(project_id=payload.project_id, limit=100)
            if inc.get("title") == title and inc.get("dataset_ref") == "sample-metropt3-air-compressor"
        ),
        None,
    )
    if existing:
        return {
            "incident": existing,
            "hypotheses": repo.list_hypotheses(existing["id"]),
            "branches": repo.list_branches(existing["id"]),
            "resolutions": repo.list_resolutions(existing["id"]),
            "deduplicated": True,
        }

    return incident_svc.create_and_investigate(
        {
            "project_id": payload.project_id,
            "machine_id": payload.machine_id,
            "dataset_ref": "sample-metropt3-air-compressor",
            "timestamp": snap["timestamp"],
            "title": title,
            "summary": (
                f"Real telemetry snapshot extracted read-only from MetroPT-3 window {win['start']} to {win['end']} "
                f"({snap['window_sample_rows']} window rows inspected)."
            ),
            "sensor_measurements": snap["sensor_measurements"],
            "detected_anomaly": {
                "source": "MetroPT-3 documented maintenance window (weak label)",
                "window_id": win["id"],
                "severity": win["severity"],
            },
            "event_sequence": snap["event_sequence"],
            "monitoring_mode": "historical_dataset_analysis",
            "is_synthetic_scenario": False,
        }
    )


@router.post("/incidents", status_code=201)
def create_incident(
    payload: CreateIncidentRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    _, _, _, _, incident_svc, *_ = _deps(settings)
    try:
        return incident_svc.create_and_investigate(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/incidents/from-baseline/{run_id}", status_code=201)
def import_incident_from_baseline(
    run_id: str,
    payload: Optional[ImportBaselineRequest] = None,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    _, _, _, _, incident_svc, *_ = _deps(settings)
    req = payload or ImportBaselineRequest()
    try:
        return incident_svc.import_from_baseline_run(
            run_id=run_id,
            project_id=req.project_id,
            machine_id=req.machine_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/monitor/scan")
def run_proactive_monitor_scan(
    payload: Optional[MonitorScanRequest] = None,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    *_, monitor = _deps(settings)
    req = payload or MonitorScanRequest()
    return monitor.scan_baseline_and_project(
        project_id=req.project_id,
        monitoring_mode=req.monitoring_mode,
        anomaly_rate_threshold=req.anomaly_rate_threshold,
    )


@router.get("/incidents")
def list_incidents(
    project_id: Optional[str] = Query(default=None),
    machine_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    repo, *_ = _deps(settings)
    return repo.list_incidents(project_id=project_id, machine_id=machine_id, limit=limit)


@router.get("/incidents/{incident_id}")
def get_incident_detail(
    incident_id: str,
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        inc = repo.ensure_incident_in_project(incident_id, project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")

    similar = MemoryEngine(repo).find_similar_incidents(
        sensor_measurements=inc.get("sensor_measurements") or {},
        project_id=inc["project_id"],
        event_sequence=inc.get("event_sequence") or [],
        exclude_incident_id=incident_id,
        machine_id=inc["machine_id"],
        regime_label=(inc.get("operating_regime") or {}).get("regime_label"),
    )
    explanation = AnomalyExplainer().explain(
        sensor_values=inc.get("sensor_measurements") or {},
        timestamp=inc["timestamp"],
        regime=inc.get("operating_regime") or {},
        detected_anomaly=inc.get("detected_anomaly"),
    )
    return {
        "incident": inc,
        "explanation": explanation,
        "events": repo.list_incident_events(incident_id),
        "hypotheses": repo.list_hypotheses(incident_id),
        "branches": repo.list_branches(incident_id),
        "branch_history": repo.list_branch_history(incident_id),
        "resolutions": repo.list_resolutions(incident_id),
        "similar_incidents": similar,
    }


@router.get("/incidents/{incident_id}/explain")
def explain_incident_anomaly(
    incident_id: str,
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        inc = repo.ensure_incident_in_project(incident_id, project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    explanation = AnomalyExplainer().explain(
        sensor_values=inc.get("sensor_measurements") or {},
        timestamp=inc["timestamp"],
        regime=inc.get("operating_regime") or {},
        detected_anomaly=inc.get("detected_anomaly"),
    )
    return {
        "incident_id": inc["id"],
        "project_id": inc["project_id"],
        "explanation": explanation,
        "nearby_events": repo.list_incident_events(incident_id),
    }


@router.get("/incidents/{incident_id}/graph")
def get_incident_branch_graph(
    incident_id: str,
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        inc = repo.ensure_incident_in_project(incident_id, project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return BranchEngine(repo).build_networkx_tree(incident_id)


@router.post("/incidents/{incident_id}/branches", status_code=201)
def create_child_branch(
    incident_id: str,
    payload: CreateChildBranchRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        inc = repo.ensure_incident_in_project(incident_id, payload.project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    try:
        return BranchEngine(repo).create_child_branch(
            incident_id=incident_id,
            parent_branch_id=payload.parent_branch_id,
            title=payload.title,
            hypothesis_text=payload.hypothesis_text,
            suggested_next=payload.suggested_next,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/branches/{branch_id}/compare/{other_branch_id}")
def compare_branches(
    branch_id: str,
    other_branch_id: str,
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        b1 = repo.ensure_branch_in_project(branch_id, project_id)
        b2 = repo.ensure_branch_in_project(other_branch_id, project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not b1 or not b2:
        raise HTTPException(status_code=404, detail="Branch not found.")
    try:
        return BranchEngine(repo).compare_branches(branch_id, other_branch_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/branches/{branch_id}/evidence")
def add_branch_evidence(
    branch_id: str,
    payload: AddEvidenceRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    _, _, _, _, incident_svc, *_ = _deps(settings)
    try:
        return incident_svc.add_evidence_and_evolve(
            branch_id=branch_id,
            polarity=payload.polarity,
            source=payload.source,
            description=payload.description,
            project_id=payload.project_id,
            sensor_name=payload.sensor_name,
            observed_value=payload.observed_value,
            expected_range=payload.expected_range,
            allow_prune=payload.allow_prune,
        )
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/branches/{branch_id}/evaluate")
def evaluate_branch(
    branch_id: str,
    payload: EvaluateBranchRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        branch = repo.ensure_branch_in_project(branch_id, payload.project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not branch:
        raise HTTPException(status_code=404, detail="Branch not found.")
    return PruningEngine(repo).evaluate_and_evolve(
        branch_id=branch_id,
        supporting_evidence=branch.get("supporting_evidence") or [],
        contradicting_evidence=branch.get("contradicting_evidence") or [],
        missing_evidence=branch.get("missing_evidence") or [],
        new_score=branch["evidence_score"],
        score_explanation=branch["score_explanation"],
        change_reason=payload.change_reason,
        allow_prune=payload.allow_prune,
    )


@router.post("/branches/{branch_id}/status")
def update_branch_status_explicit(
    branch_id: str,
    payload: BranchStatusUpdateRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        branch = repo.ensure_branch_in_project(branch_id, payload.project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not branch:
        raise HTTPException(status_code=404, detail="Branch not found.")

    pruning_reason = (
        payload.reason if payload.status in ("contradicted", "pruned") else ""
    )
    updated = repo.update_branch_evolution(
        branch_id=branch_id,
        supporting_evidence=branch.get("supporting_evidence") or [],
        contradicting_evidence=branch.get("contradicting_evidence") or [],
        missing_evidence=branch.get("missing_evidence") or [],
        evidence_score=branch["evidence_score"],
        score_explanation=branch["score_explanation"],
        status=payload.status,
        pruning_reason=pruning_reason,
        change_reason=f"Investigator set status '{payload.status}': {payload.reason}",
    )
    return updated  # type: ignore[return-value]


@router.get("/incidents/{incident_id}/resolutions")
def get_incident_resolutions(
    incident_id: str,
    project_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    repo, *_ = _deps(settings)
    try:
        inc = repo.ensure_incident_in_project(incident_id, project_id)
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return repo.list_resolutions(incident_id)


@router.post("/resolutions/{resolution_id}/verify")
def verify_resolution(
    resolution_id: str,
    payload: VerifyResolutionRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    try:
        updated = repo.verify_resolution(
            resolution_id=resolution_id,
            status=payload.status,
            verified_by=payload.verified_by,
            verification_notes=payload.verification_notes,
            project_id=payload.project_id,
        )
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Resolution not found.")
    return updated


@router.get("/regimes")
def list_regimes(
    project_id: Optional[str] = Query(default=None),
    dataset_ref: Optional[str] = Query(default=None),
    incident_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    repo, *_ = _deps(settings)
    return repo.list_regimes(
        project_id=project_id, dataset_ref=dataset_ref, incident_id=incident_id
    )


@router.post("/regimes/detect")
def detect_regimes(
    payload: RegimeDetectRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    repo, baseline, *_ = _deps(settings)
    ds = baseline.get_dataset(payload.dataset_ref)
    csv_path = (
        Path(ds["stored_path"])
        if ds and ds.get("stored_path")
        else settings.resolved_sample_metropt3_path
    )
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="Dataset CSV file not found.")
    df = pd.read_csv(csv_path, nrows=payload.max_rows, low_memory=False)
    segments = RegimeEngine().detect_regimes_in_dataframe(
        df=df,
        dataset_ref=payload.dataset_ref,
        timestamp_col="timestamp" if "timestamp" in df.columns else None,
    )
    return repo.save_regimes(segments, project_id=payload.project_id)


@router.get("/alerts")
def list_alerts(
    project_id: Optional[str] = Query(default=None),
    unacknowledged_only: bool = Query(default=False),
    severity: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    _, _, alerts, *_ = _deps(settings)
    return alerts.list_alerts(
        project_id=project_id,
        unacknowledged_only=unacknowledged_only,
        severity=severity,
    )


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: str,
    payload: AcknowledgeAlertRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    _, _, alerts, *_ = _deps(settings)
    try:
        updated = alerts.acknowledge(
            alert_id,
            acknowledged_by=payload.acknowledged_by,
            project_id=payload.project_id,
        )
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return updated


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: str,
    payload: AcknowledgeAlertRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    _, _, alerts, *_ = _deps(settings)
    try:
        updated = alerts.acknowledge(
            alert_id,
            acknowledged_by=f"{payload.acknowledged_by} (resolved)",
            project_id=payload.project_id,
        )
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return updated


@router.post("/assistant/chat")
def jarvis_chat(
    payload: JarvisChatRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    *_, jarvis, _ = _deps(settings)
    try:
        return jarvis.answer(
            question=payload.question,
            incident_id=payload.incident_id,
            project_id=payload.project_id,
        )
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.get("/assistant/history")
def jarvis_history(
    project_id: Optional[str] = Query(default=None),
    incident_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> List[Dict[str, Any]]:
    repo, *_ = _deps(settings)
    return repo.list_jarvis_messages(project_id=project_id, incident_id=incident_id)


@router.post("/assistant/voice")
def jarvis_voice(
    payload: JarvisVoiceRequest,
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    *_, jarvis, _ = _deps(settings)
    try:
        reply = jarvis.answer(
            question=payload.transcript,
            incident_id=payload.incident_id,
            project_id=payload.project_id,
        )
    except CrossProjectAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {
        **reply,
        "voice_mode": "text_grounded_tts_ready",
        "spoken_summary": reply["content"].splitlines()[0] if reply.get("content") else "",
    }


@router.get("/memory/patterns")
def get_memory_patterns(
    project_id: Optional[str] = Query(default=None),
    machine_id: Optional[str] = Query(default=None),
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    repo, *_ = _deps(settings)
    return MemoryEngine(repo).summarize_recurring_patterns(
        project_id=project_id, machine_id=machine_id
    )


@router.get("/notifications/status")
def get_notification_status(
    settings: ExtensionSettings = Depends(get_extension_settings),
) -> Dict[str, Any]:
    return NotificationService(settings).status()
