from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List, Optional, Tuple

from backend.core.exceptions import AppError
from backend.database.repositories import (
    AnalysisRepository,
    RecommendationRepository,
    RelationshipGraphRepository,
    SimulationRepository,
)


def list_history_entries(
    db_path: str,
    project_id: Optional[str] = None,
    dataset_id: Optional[str] = None,
    analysis_type: Optional[str] = None,
    search: Optional[str] = None,
    sort: str = "desc",
) -> Dict[str, Any]:
    analysis_repo = AnalysisRepository(db_path)
    rec_repo = RecommendationRepository(db_path)
    sim_repo = SimulationRepository(db_path)

    runs = analysis_repo.list_runs(
        project_id=project_id,
        dataset_id=dataset_id,
        analysis_type=analysis_type,
        search=search,
        sort=sort,
    )
    recs = rec_repo.list(project_id=project_id, limit=200)
    recs_by_run: Dict[str, List[Dict[str, Any]]] = {}
    for r in recs:
        rid = r.get("analysis_run_id")
        if rid:
            recs_by_run.setdefault(rid, []).append(r)

    enriched_runs = []
    for run in runs:
        run_summary = run.get("summary") or {}
        compact_summary = {
            "sensors": run_summary.get("sensors", []),
            "subset_note": run_summary.get("subset_note"),
            "anomaly_rate_percent": run.get("anomaly_rate"),
            "pairs_count": len(run_summary.get("pairs_above_threshold", [])),
        }
        enriched_runs.append(
            {
                **run,
                "compact_summary": compact_summary,
                "recommendations": recs_by_run.get(run["id"], []),
            }
        )

    simulations = sim_repo.list(project_id=project_id, dataset_id=dataset_id, limit=50)
    return {
        "analysis_runs": enriched_runs,
        "simulation_runs": simulations,
    }


def get_history_run_detail(db_path: str, run_id: str) -> Dict[str, Any]:
    analysis_repo = AnalysisRepository(db_path)
    run = analysis_repo.get_run(run_id)
    if not run:
        raise AppError("History run not found.", status_code=404, code="HISTORY_RUN_NOT_FOUND")

    anomaly_records = analysis_repo.get_anomaly_records(run_id, limit=100)
    recommendations = RecommendationRepository(db_path).list(analysis_run_id=run_id)
    latest_graph = RelationshipGraphRepository(db_path).get_latest_by_dataset(run["dataset_id"])
    simulations = SimulationRepository(db_path).list(dataset_id=run["dataset_id"], limit=5)

    return {
        "run": run,
        "anomaly_records": anomaly_records,
        "recommendations": recommendations,
        "latest_relationship_graph": latest_graph,
        "related_simulations": simulations,
    }


def export_history_report(
    db_path: str,
    run_id: str,
    fmt: str = "json",
) -> Tuple[str, str, str]:
    """Return (content, media_type, filename) for JSON, Markdown, or CSV report export."""
    detail = get_history_run_detail(db_path, run_id)
    run = detail["run"]
    short_id = run_id[:8]

    if fmt == "json":
        content = json.dumps(detail, indent=2)
        return content, "application/json", f"causaltwin_report_{short_id}.json"

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        if detail["anomaly_records"]:
            sensors = list((detail["anomaly_records"][0].get("sensor_values") or {}).keys())
            writer.writerow(
                ["run_id", "row_index", "timestamp", "anomaly_score", "severity", *sensors]
            )
            for rec in detail["anomaly_records"]:
                vals = rec.get("sensor_values") or {}
                writer.writerow(
                    [
                        run["id"],
                        rec["row_index"],
                        rec.get("timestamp_value") or "",
                        rec["anomaly_score"],
                        rec["severity"],
                        *[vals.get(s, "") for s in sensors],
                    ]
                )
        else:
            writer.writerow(
                [
                    "run_id",
                    "project",
                    "dataset",
                    "analysis_type",
                    "model_name",
                    "status",
                    "records_analyzed",
                    "detected_anomalies",
                    "anomaly_rate",
                    "created_at",
                ]
            )
            writer.writerow(
                [
                    run["id"],
                    run.get("project_name") or "",
                    run.get("dataset_name") or "",
                    run["analysis_type"],
                    run["model_name"],
                    run["status"],
                    run["total_records_analyzed"],
                    run["detected_anomalies_count"],
                    run["anomaly_rate"],
                    run["created_at"],
                ]
            )
        return buf.getvalue(), "text/csv", f"causaltwin_report_{short_id}.csv"

    if fmt == "md":
        summary = run.get("summary") or {}
        lines: List[str] = [
            f"# CausalTwin Investigation Report — Run `{run['id']}`",
            "",
            "> **Scientific Safeguard:** Statistical anomalies and correlations are exploratory evidence only; they do not automatically confirm machine failures or causal fault links.",
            "",
            "## Run Metadata",
            f"- **Project:** {run.get('project_name') or 'Unassigned'}",
            f"- **Dataset:** {run.get('dataset_name') or run['dataset_id']}",
            f"- **Analysis Type:** `{run['analysis_type']}`",
            f"- **Model:** `{run['model_name']}`",
            f"- **Status:** `{run['status']}`",
            f"- **Executed At:** {run['created_at']}",
            f"- **Records Analyzed:** {run['total_records_analyzed']:,}",
            f"- **Flagged Count:** {run['detected_anomalies_count']:,} ({run['anomaly_rate']:.2f}%)",
        ]
        if summary.get("subset_note"):
            lines.append(f"- **Scope Note:** {summary['subset_note']}")
        lines.extend(["", "## Parameters", "```json", json.dumps(run.get("parameters", {}), indent=2), "```", ""])

        if detail["recommendations"]:
            lines.append("## Evidence-Based Investigation Recommendations")
            for rec in detail["recommendations"]:
                lines.extend(
                    [
                        f"### [{rec['priority'].upper()}] {rec['title']}",
                        f"- **Rationale:** {rec['rationale']}",
                        f"- **Evidence Strength:** {rec['evidence_strength']}",
                        f"- **Uncertainty Note:** {rec['uncertainty_note']}",
                        "- **Suggested Actions:**",
                        *[f"  - {act}" for act in rec.get("suggested_actions", [])],
                        "",
                    ]
                )

        if detail["anomaly_records"]:
            lines.append("## Top Flagged Anomaly Records (Sample)")
            lines.append("| Row Index | Timestamp | Score | Severity |")
            lines.append("| --- | --- | --- | --- |")
            for rec in detail["anomaly_records"][:20]:
                lines.append(
                    f"| {rec['row_index']} | {rec.get('timestamp_value') or '—'} | {rec['anomaly_score']} | {rec['severity']} |"
                )
            lines.append("")

        if detail["related_simulations"]:
            sim = detail["related_simulations"][0]
            m = sim.get("metrics") or {}
            lines.extend(
                [
                    "## Related Predictive Simulation",
                    f"- **Target:** `{sim['target_sensor']}` (Horizon: {sim['horizon_rows']} rows)",
                    f"- **MAE / RMSE / R²:** {m.get('mae')} / {m.get('rmse')} / {m.get('r2')}",
                    f"- **Persistence Baseline MAE:** {m.get('persistence_mae')} (Improvement: {m.get('mae_improvement_percent')}%)",
                    "",
                ]
            )

        return "\n".join(lines), "text/markdown", f"causaltwin_report_{short_id}.md"

    raise AppError(
        f"Unsupported export format '{fmt}'. Use json, csv, or md.",
        status_code=400,
        code="UNSUPPORTED_EXPORT_FORMAT",
    )
