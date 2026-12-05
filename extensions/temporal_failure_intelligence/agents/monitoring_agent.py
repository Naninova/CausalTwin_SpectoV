from __future__ import annotations

from typing import Any, Dict, List, Optional

from extensions.temporal_failure_intelligence.config.settings import ExtensionSettings
from extensions.temporal_failure_intelligence.database.extension_repository import (
    BaselineReadOnlyAdapter,
    ExtensionRepository,
    normalize_project_id,
)
from extensions.temporal_failure_intelligence.services.alert_service import AlertService


class MonitoringAgent:
    """Proactive, project-scoped telemetry & baseline analysis monitor."""

    def __init__(
        self,
        repo: ExtensionRepository,
        baseline_adapter: BaselineReadOnlyAdapter,
        alert_service: AlertService,
        settings: Optional[ExtensionSettings] = None,
    ) -> None:
        self.repo = repo
        self.baseline = baseline_adapter
        self.alerts = alert_service
        self.score_threshold = settings.alert_score_threshold if settings else 0.60
        self.sim_threshold = settings.alert_similarity_threshold if settings else 0.60
        self.rate_threshold = settings.alert_anomaly_rate_threshold if settings else 2.0
        self.escalating_delta = settings.alert_escalating_delta_percent if settings else 1.0

    def evaluate_incident_for_alerts(
        self,
        incident: Dict[str, Any],
        branches: List[Dict[str, Any]],
        similar_incidents: List[Dict[str, Any]],
        monitoring_mode: str = "historical_dataset_analysis",
    ) -> List[Dict[str, Any]]:
        generated_alerts: List[Dict[str, Any]] = []
        inc_id = incident["id"]
        proj_id = normalize_project_id(incident.get("project_id"))
        sensors = incident.get("sensor_measurements") or {}

        top_branches = [
            b for b in branches if b["depth"] == 1 and b["status"] in ("supported", "investigating")
        ]
        top_branches.sort(key=lambda b: b["evidence_score"], reverse=True)
        if top_branches:
            top = top_branches[0]
            sev = "high" if top["evidence_score"] >= self.score_threshold else "warning"
            alert = self.alerts.emit_alert(
                project_id=proj_id,
                alert_source="tfbi_branch_monitor",
                dedup_key=f"incident:{incident['machine_id']}:{top['branch_code']}:{top['title']}",
                severity=sev,
                description=(
                    f"[{monitoring_mode}] {incident['title']} — Leading candidate branch "
                    f"{top['branch_code']} ({top['title']}, evidence_score={top['evidence_score']:.2f})."
                ),
                recommended_next_step=top.get("suggested_next_investigation")
                or "Review branch evidence in Failure Branch Explorer.",
                supporting_evidence={
                    "monitoring_mode": monitoring_mode,
                    "is_live_streaming": False,
                    "threshold_used": self.score_threshold,
                    "branch_code": top["branch_code"],
                    "evidence_score": top["evidence_score"],
                    "sensors": sensors,
                },
                incident_id=inc_id,
                branch_id=top["id"],
            )
            generated_alerts.append(alert)

        if similar_incidents and similar_incidents[0]["overall_similarity"] >= self.sim_threshold:
            match = similar_incidents[0]
            alert = self.alerts.emit_alert(
                project_id=proj_id,
                alert_source="tfbi_memory_monitor",
                dedup_key=f"recurring:{incident['machine_id']}:{match['incident_id']}",
                severity="info",
                description=(
                    f"Recurring pattern in project '{proj_id}': matches '{match['title']}' "
                    f"(similarity={match['overall_similarity']:.2f})."
                ),
                recommended_next_step="Compare current branch evidence with matched historical resolution notes.",
                supporting_evidence={
                    "matched_incident_id": match["incident_id"],
                    "similarity": match["overall_similarity"],
                    "threshold_used": self.sim_threshold,
                    "monitoring_mode": monitoring_mode,
                },
                incident_id=inc_id,
            )
            generated_alerts.append(alert)

        return generated_alerts

    def scan_baseline_and_project(
        self,
        project_id: Optional[str] = None,
        monitoring_mode: str = "periodic_monitoring",
        anomaly_rate_threshold: Optional[float] = None,
    ) -> Dict[str, Any]:
        eff_proj = normalize_project_id(project_id)
        rate_thr = anomaly_rate_threshold if anomaly_rate_threshold is not None else self.rate_threshold
        emitted: List[Dict[str, Any]] = []

        runs = self.baseline.list_analysis_runs(limit=20)
        anom_runs = [r for r in runs if r["analysis_type"] == "anomaly_detection"]

        # 1. Check baseline anomaly runs exceeding threshold
        for run in anom_runs:
            rate = float(run.get("anomaly_rate") or 0.0)
            if rate >= rate_thr:
                sev = "high" if rate >= 5.0 else "warning"
                al = self.alerts.emit_alert(
                    project_id=eff_proj,
                    alert_source="baseline_run_scanner",
                    dedup_key=f"baseline_run:{run['id']}",
                    severity=sev,
                    description=(
                        f"[{monitoring_mode}] Baseline run {run['id'][:8]} on '{run.get('dataset_name') or run['dataset_id']}' "
                        f"reported {rate:.2f}% anomalies (>= {rate_thr:.2f}% threshold)."
                    ),
                    recommended_next_step="Import this baseline run into TFBI to generate competing hypotheses and branches.",
                    supporting_evidence={
                        "monitoring_mode": monitoring_mode,
                        "is_live_streaming": False,
                        "baseline_run_id": run["id"],
                        "anomaly_rate": rate,
                        "threshold_used": rate_thr,
                    },
                )
                emitted.append(al)

        # 2. Check escalating anomaly frequency across last 2 runs
        if len(anom_runs) >= 2:
            latest_rate = float(anom_runs[0].get("anomaly_rate") or 0.0)
            prev_rate = float(anom_runs[1].get("anomaly_rate") or 0.0)
            if latest_rate - prev_rate >= self.escalating_delta:
                al = self.alerts.emit_alert(
                    project_id=eff_proj,
                    alert_source="frequency_escalation_monitor",
                    dedup_key=f"escalating:{anom_runs[0]['dataset_id']}:{anom_runs[0]['id']}",
                    severity="high",
                    description=(
                        f"[{monitoring_mode}] Escalating anomaly rate detected: increased from "
                        f"{prev_rate:.2f}% to {latest_rate:.2f}% (+{latest_rate - prev_rate:.2f}%)."
                    ),
                    recommended_next_step="Review recent runs and launch a TFBI investigation.",
                    supporting_evidence={
                        "monitoring_mode": monitoring_mode,
                        "latest_rate": latest_rate,
                        "previous_rate": prev_rate,
                    },
                )
                emitted.append(al)

        # 3. Check unresolved project incidents
        unresolved = [
            i
            for i in self.repo.list_incidents(project_id=eff_proj, limit=50)
            if i["resolution_status"] in ("open", "investigating", "unresolved")
        ]
        if unresolved:
            al = self.alerts.emit_alert(
                project_id=eff_proj,
                alert_source="unresolved_incident_monitor",
                dedup_key=f"unresolved_summary:{eff_proj}",
                severity="info",
                description=(
                    f"[{monitoring_mode}] {len(unresolved)} unresolved investigation(s) in project '{eff_proj}' require engineer review."
                ),
                recommended_next_step="Inspect open branches and verify proposed resolutions.",
                supporting_evidence={
                    "monitoring_mode": monitoring_mode,
                    "unresolved_incident_ids": [u["id"] for u in unresolved[:5]],
                },
                incident_id=unresolved[0]["id"],
            )
            emitted.append(al)

        return {
            "project_id": eff_proj,
            "monitoring_mode": monitoring_mode,
            "is_live_streaming": False,
            "scanned_baseline_runs": len(anom_runs),
            "unresolved_project_incidents": len(unresolved),
            "alerts_emitted_or_updated": len(emitted),
            "alerts": emitted,
        }

    def inspect_baseline_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        return self.baseline.get_analysis_run_and_anomalies(run_id, limit=25)
