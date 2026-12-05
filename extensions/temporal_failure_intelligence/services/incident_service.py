from __future__ import annotations

from typing import Any, Dict, Optional

from extensions.temporal_failure_intelligence.agents.monitoring_agent import (
    MonitoringAgent,
)
from extensions.temporal_failure_intelligence.config.settings import ExtensionSettings
from extensions.temporal_failure_intelligence.database.extension_repository import (
    BaselineReadOnlyAdapter,
    ExtensionRepository,
    normalize_project_id,
)
from extensions.temporal_failure_intelligence.engine.branch_engine import BranchEngine
from extensions.temporal_failure_intelligence.engine.evidence_engine import (
    EvidenceEngine,
)
from extensions.temporal_failure_intelligence.engine.memory_engine import MemoryEngine
from extensions.temporal_failure_intelligence.engine.orchestration_engine import (
    InvestigationOrchestrator,
)
from extensions.temporal_failure_intelligence.engine.pruning_engine import PruningEngine
from extensions.temporal_failure_intelligence.services.alert_service import AlertService
from extensions.temporal_failure_intelligence.services.notification_service import (
    NotificationService,
)


class IncidentService:
    """Coordinates project-isolated investigation creation, baseline import, branch evolution, and alerts."""

    def __init__(
        self,
        repo: ExtensionRepository,
        baseline: BaselineReadOnlyAdapter,
        alerts: AlertService,
        notifications: NotificationService,
        settings: Optional[ExtensionSettings] = None,
    ) -> None:
        self.repo = repo
        self.baseline = baseline
        self.alerts = alerts
        self.notifications = notifications
        self.orchestrator = InvestigationOrchestrator(repo)
        self.branches = BranchEngine(repo)
        self.evidence = EvidenceEngine(repo)
        self.pruning = PruningEngine(repo)
        self.memory = MemoryEngine(repo)
        self.monitor = MonitoringAgent(repo, baseline, alerts, settings=settings)

    def create_and_investigate(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        payload["project_id"] = normalize_project_id(payload.get("project_id"))

        if payload.get("source_run_id") and not payload.get("sensor_measurements"):
            run_data = self.baseline.get_analysis_run_and_anomalies(
                payload["source_run_id"], limit=5
            )
            if not run_data:
                raise ValueError(f"Baseline analysis run '{payload['source_run_id']}' not found.")
            run_meta = run_data["run"]
            payload["dataset_ref"] = run_meta.get("dataset_id") or payload.get("dataset_ref")
            if run_data["anomaly_records"]:
                top_rec = run_data["anomaly_records"][0]
                payload["sensor_measurements"] = top_rec["sensor_values"]
                payload["timestamp"] = payload.get("timestamp") or top_rec["timestamp_value"]
                payload["detected_anomaly"] = {
                    "run_id": payload["source_run_id"],
                    "anomaly_score": top_rec["anomaly_score"],
                    "severity": top_rec["severity"],
                    "anomaly_rate": run_meta.get("anomaly_rate"),
                }

        result = self.orchestrator.run_investigation(payload)
        emitted_alerts = self.monitor.evaluate_incident_for_alerts(
            incident=result["incident"],
            branches=result["branches"],
            similar_incidents=result["similar_incidents"],
            monitoring_mode=payload.get("monitoring_mode", "historical_dataset_analysis"),
        )
        for al in emitted_alerts:
            self.notifications.dispatch_alert(al)

        return {**result, "alerts": emitted_alerts}

    def import_from_baseline_run(
        self,
        run_id: str,
        project_id: Optional[str] = None,
        machine_id: str = "MetroPT-3 APU",
    ) -> Dict[str, Any]:
        run_data = self.baseline.get_analysis_run_and_anomalies(run_id, limit=5)
        if not run_data:
            raise ValueError(f"Baseline analysis run '{run_id}' not found.")
        run_meta = run_data["run"]
        top_rec = run_data["anomaly_records"][0] if run_data["anomaly_records"] else {}
        eff_proj = normalize_project_id(project_id or run_meta.get("project_id"))

        return self.create_and_investigate(
            {
                "project_id": eff_proj,
                "machine_id": machine_id,
                "dataset_ref": run_meta.get("dataset_id") or "sample-metropt3-air-compressor",
                "source_run_id": run_id,
                "timestamp": top_rec.get("timestamp_value") or run_meta.get("created_at"),
                "title": f"Imported Anomaly Event (Run {run_id[:8]} — {run_meta.get('anomaly_rate', 0):.2f}%)",
                "summary": f"Imported read-only from baseline {run_meta.get('model_name')} run.",
                "sensor_measurements": top_rec.get("sensor_values") or {},
                "detected_anomaly": {
                    "run_id": run_id,
                    "anomaly_score": top_rec.get("anomaly_score"),
                    "severity": top_rec.get("severity"),
                    "anomaly_rate": run_meta.get("anomaly_rate"),
                },
                "monitoring_mode": "historical_dataset_analysis",
                "is_synthetic_scenario": False,
            }
        )

    def add_evidence_and_evolve(
        self,
        branch_id: str,
        polarity: str,
        source: str,
        description: str,
        project_id: Optional[str] = None,
        sensor_name: Optional[str] = None,
        observed_value: Optional[float] = None,
        expected_range: Optional[str] = None,
        allow_prune: bool = True,
    ) -> Dict[str, Any]:
        self.repo.ensure_branch_in_project(branch_id, project_id)
        scored = self.evidence.add_and_score_evidence(
            branch_id=branch_id,
            polarity=polarity,
            source=source,
            description=description,
            sensor_name=sensor_name,
            observed_value=observed_value,
            expected_range=expected_range,
        )
        return self.pruning.evaluate_and_evolve(
            branch_id=branch_id,
            supporting_evidence=scored["supporting_evidence"],
            contradicting_evidence=scored["contradicting_evidence"],
            missing_evidence=scored["missing_evidence"],
            new_score=scored["new_score"],
            score_explanation=scored["score_explanation"],
            change_reason=f"Added {polarity} evidence from {source}: {description}",
            allow_prune=allow_prune,
        )
