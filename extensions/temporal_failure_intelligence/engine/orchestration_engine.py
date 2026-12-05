from __future__ import annotations

from typing import Any, Dict, List, Optional

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
)
from extensions.temporal_failure_intelligence.engine.anomaly_explainer import (
    AnomalyExplainer,
)
from extensions.temporal_failure_intelligence.engine.branch_engine import BranchEngine
from extensions.temporal_failure_intelligence.engine.hypothesis_engine import (
    HypothesisEngine,
)
from extensions.temporal_failure_intelligence.engine.memory_engine import MemoryEngine
from extensions.temporal_failure_intelligence.engine.regime_engine import RegimeEngine
from extensions.temporal_failure_intelligence.engine.resolution_engine import (
    ResolutionEngine,
)


class InvestigationOrchestrator:
    """Stateful 14-step investigation workflow with SQLite checkpointing."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo
        self.memory = MemoryEngine(repo)
        self.regime = RegimeEngine()
        self.explainer = AnomalyExplainer()
        self.hypotheses = HypothesisEngine()
        self.branches = BranchEngine(repo)
        self.resolutions = ResolutionEngine(repo)

    def run_investigation(
        self,
        incident_payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        # Step 1: Receive anomaly event & persist incident
        incident = self.repo.create_incident(incident_payload)
        inc_id = incident["id"]
        proj_id = incident["project_id"]
        self.repo.add_incident_event(
            inc_id,
            event_type="anomaly_received",
            description=incident["title"],
            timestamp=incident["timestamp"],
            sensor_snapshot=incident["sensor_measurements"],
        )
        self.repo.save_checkpoint(inc_id, "01_incident_created", {"incident_id": inc_id, "project_id": proj_id})

        # Step 2: Identify operating regime
        regime = self.regime.classify_snapshot(
            sensor_values=incident["sensor_measurements"],
            timestamp=incident["timestamp"],
        )
        self.repo.update_incident(inc_id, operating_regime=regime)
        self.repo.save_regimes(
            [{**regime, "dataset_ref": incident["dataset_ref"], "incident_id": inc_id}],
            project_id=proj_id,
        )
        self.repo.save_checkpoint(inc_id, "02_regime_classified", {"regime": regime["regime_label"]})

        # Step 3: Retrieve relevant historical incidents from project-scoped temporal memory
        similar = self.memory.find_similar_incidents(
            sensor_measurements=incident["sensor_measurements"],
            project_id=proj_id,
            event_sequence=incident.get("event_sequence"),
            exclude_incident_id=inc_id,
            machine_id=incident["machine_id"],
            regime_label=regime["regime_label"],
        )
        self.repo.save_checkpoint(
            inc_id, "03_memory_retrieved", {"similar_count": len(similar), "project_id": proj_id}
        )

        # Step 4: Explain anomaly
        explanation = self.explainer.explain(
            sensor_values=incident["sensor_measurements"],
            timestamp=incident["timestamp"],
            regime=regime,
            detected_anomaly=incident.get("detected_anomaly"),
            gap_seconds=incident_payload.get("preceding_gap_seconds"),
        )
        self.repo.add_incident_event(
            inc_id,
            event_type="anomaly_explained",
            description=explanation["what_happened"],
            metadata={"out_of_band": explanation["out_of_band_sensors"]},
        )
        self.repo.save_checkpoint(inc_id, "04_anomaly_explained", {"out_of_band": explanation["out_of_band_sensors"]})

        # Step 5: Generate competing hypotheses
        hyps = self.hypotheses.generate(
            sensor_values=incident["sensor_measurements"],
            regime=regime,
            explanation=explanation,
            similar_incidents=similar,
        )
        saved_hyps = self.repo.save_hypotheses(inc_id, hyps, project_id=proj_id)
        self.repo.save_checkpoint(inc_id, "05_hypotheses_generated", {"count": len(saved_hyps)})

        # Step 6–9: Create TFBI investigation branches & initial scoring
        created_branches = self.branches.create_investigation_tree(
            incident=incident,
            hypotheses=saved_hyps,
            similar_incidents=similar,
        )
        self.repo.save_checkpoint(inc_id, "06_branches_created", {"branch_count": len(created_branches)})

        # Step 10: Generate resolution verification paths
        suggested_resolutions = self.resolutions.generate_for_incident(inc_id)
        self.repo.save_checkpoint(inc_id, "10_resolutions_suggested", {"count": len(suggested_resolutions)})

        return {
            "incident": self.repo.get_incident(inc_id),
            "regime": regime,
            "explanation": explanation,
            "similar_incidents": similar,
            "hypotheses": saved_hyps,
            "branches": created_branches,
            "resolutions": suggested_resolutions,
        }
