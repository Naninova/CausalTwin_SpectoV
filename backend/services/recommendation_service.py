from __future__ import annotations

from typing import Any, Dict, List, Optional

from backend.core.exceptions import AppError
from backend.database.repositories import (
    AnalysisRepository,
    RecommendationRepository,
    RelationshipGraphRepository,
    SimulationRepository,
)


def generate_recommendations_for_run(
    db_path: str,
    analysis_run_id: str,
    project_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Generate traceable investigation guidance strictly from a stored analysis run."""
    analysis_repo = AnalysisRepository(db_path)
    run = analysis_repo.get_run(analysis_run_id)
    if not run:
        raise AppError("Analysis run not found.", status_code=404, code="ANALYSIS_RUN_NOT_FOUND")
    if run["status"] != "completed":
        raise AppError(
            "Recommendations can only be generated from a completed analysis run.",
            status_code=400,
            code="ANALYSIS_NOT_COMPLETED",
        )
    if run["analysis_type"] != "anomaly_detection":
        raise AppError(
            "Recommendation generation requires an anomaly detection run.",
            status_code=400,
            code="UNSUPPORTED_RUN_TYPE",
        )

    effective_project_id = project_id or run.get("project_id")
    dataset_id = run["dataset_id"]
    summary = run.get("summary") or {}
    anomaly_rate = float(run.get("anomaly_rate") or 0.0)
    anomaly_count = int(run.get("detected_anomalies_count") or 0)
    total_records = int(run.get("total_records_analyzed") or 0)

    # Exact priority rules from specification
    if anomaly_rate >= 5.0:
        priority = "high"
        evidence_strength = "strong"
        title = "Elevated Anomaly Concentration — Prioritize Immediate Telemetry & Hardware Inspection"
        rationale = (
            f"Isolation Forest flagged {anomaly_count:,} unusual records out of {total_records:,} "
            f"({anomaly_rate:.2f}%), exceeding the 5.00% high-priority threshold."
        )
    elif anomaly_rate >= 2.0:
        priority = "medium"
        evidence_strength = "moderate"
        title = "Monitor Unusual Sensor Behaviour and Inspect Supporting Evidence"
        rationale = (
            f"Isolation Forest flagged {anomaly_count:,} unusual records out of {total_records:,} "
            f"({anomaly_rate:.2f}%), falling within the 2.00%–5.00% medium-priority investigation band."
        )
    else:
        priority = "low"
        evidence_strength = "preliminary"
        title = "Baseline Telemetry Within Expected Bounds — Continue Routine Monitoring"
        rationale = (
            f"Isolation Forest flagged {anomaly_count:,} unusual records out of {total_records:,} "
            f"({anomaly_rate:.2f}%), below the 2.00% escalation threshold."
        )

    sensor_comp = summary.get("sensor_comparison") or []
    top_deviating = [
        {
            "sensor": s["sensor"],
            "normal_mean": s.get("normal_mean"),
            "anomaly_mean": s.get("anomaly_mean"),
            "mean_z_shift": s.get("mean_z_shift"),
        }
        for s in sensor_comp[:4]
    ]
    top_sensor_names = [s["sensor"] for s in top_deviating]

    # Attach latest statistical sensor relationships if available for the same dataset
    latest_graph = RelationshipGraphRepository(db_path).get_latest_by_dataset(dataset_id)
    related_pairs = (latest_graph.get("edges") or [])[:4] if latest_graph else []

    # Attach latest simulator metrics if available for the same dataset
    sims = SimulationRepository(db_path).list(dataset_id=dataset_id, limit=1)
    latest_sim = sims[0] if sims else None

    actions: List[str] = [
        f"Inspect the highest-severity anomaly timestamps from run {run['id'][:8]} in the Analysis anomaly table.",
    ]
    if top_sensor_names:
        actions.append(
            f"Cross-check physical calibration and operating state transitions on top deviating sensors: {', '.join(top_sensor_names)}."
        )
    if related_pairs:
        pair_desc = ", ".join(
            f"{e['source']}↔{e['target']} (r={e['correlation']:+.2f})" for e in related_pairs[:2]
        )
        actions.append(
            f"Review co-varying sensor pairs in the Causal Graph ({pair_desc}) while accounting for compressor load cycles."
        )
    if priority == "high":
        actions.append(
            "Schedule physical inspection of air intake valves, pressure seals, and oil cooling circuit per maintenance log."
        )
    elif priority == "medium":
        actions.append(
            "Compare flagged anomaly windows against maintenance logs before scheduling intrusive teardown."
        )
    else:
        actions.append(
            "Retain run in Investigation History as baseline reference for future telemetry batches."
        )

    uncertainty_note = (
        "Investigation guidance only — NOT a confirmed machine diagnosis. "
        "Isolation Forest detects multivariate statistical outliers without row-level failure labels, "
        "and correlated sensors do not prove causal fault propagation."
    )

    supporting_evidence = {
        "analysis_run_id": run["id"],
        "model_name": run["model_name"],
        "total_records_analyzed": total_records,
        "detected_anomalies_count": anomaly_count,
        "anomaly_rate_percent": anomaly_rate,
        "top_deviating_sensors": top_deviating,
        "related_correlations": [
            {
                "source": e["source"],
                "target": e["target"],
                "correlation": e["correlation"],
                "method": e.get("method", "pearson"),
            }
            for e in related_pairs
        ],
        "latest_simulation_id": latest_sim["id"] if latest_sim else None,
        "subset_note": summary.get("subset_note"),
    }

    rec_repo = RecommendationRepository(db_path)
    created = rec_repo.create(
        project_id=effective_project_id,
        dataset_id=dataset_id,
        analysis_run_id=run["id"],
        priority=priority,
        title=title,
        rationale=rationale,
        supporting_evidence=supporting_evidence,
        uncertainty_note=uncertainty_note,
        suggested_actions=actions,
        evidence_strength=evidence_strength,
    )
    return [created]
