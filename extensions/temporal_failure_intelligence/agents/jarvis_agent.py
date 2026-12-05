from __future__ import annotations

from typing import Any, Dict, List, Optional

from extensions.temporal_failure_intelligence.agents.llm_adapter import OptionalLlmAdapter
from extensions.temporal_failure_intelligence.config.settings import ExtensionSettings
from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
    normalize_project_id,
)
from extensions.temporal_failure_intelligence.engine.anomaly_explainer import (
    AnomalyExplainer,
)
from extensions.temporal_failure_intelligence.engine.memory_engine import MemoryEngine


class JarvisAgent:
    """JARVIS — Project-isolated, evidence-grounded Industrial Intelligence Assistant."""

    def __init__(
        self,
        repo: ExtensionRepository,
        settings: Optional[ExtensionSettings] = None,
    ) -> None:
        self.repo = repo
        self.memory = MemoryEngine(repo)
        self.explainer = AnomalyExplainer()
        self.llm = OptionalLlmAdapter(settings) if settings else None

    def answer(
        self,
        question: str,
        incident_id: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        eff_proj = normalize_project_id(project_id)

        self.repo.save_jarvis_message(
            role="engineer",
            content=question,
            incident_id=incident_id,
            project_id=eff_proj,
        )

        # Strict project isolation: verify incident belongs to eff_proj if incident_id given
        if incident_id:
            incident = self.repo.ensure_incident_in_project(incident_id, eff_proj)
        else:
            proj_incidents = self.repo.list_incidents(project_id=eff_proj, limit=20)
            incident = proj_incidents[0] if proj_incidents else None

        if not incident:
            reply = (
                f"No investigation incident is stored for project '{eff_proj}' yet. "
                "Create an incident or import a baseline anomaly run for this project so I can "
                "ground my analysis in actual sensor telemetry, branches, and project memory."
            )
            return self.repo.save_jarvis_message(
                role="jarvis",
                content=reply,
                project_id=eff_proj,
                suggested_actions=[
                    "Create an incident or import a baseline anomaly run in Incident Memory."
                ],
            )

        inc_id = incident["id"]
        branches = self.repo.list_branches(inc_id)
        hyps = self.repo.list_hypotheses(inc_id)
        events = self.repo.list_incident_events(inc_id)
        resolutions = self.repo.list_resolutions(inc_id)
        alerts = self.repo.list_alerts(project_id=eff_proj, unacknowledged_only=True)
        proj_incidents = self.repo.list_incidents(project_id=eff_proj, limit=50)
        unresolved = [
            i for i in proj_incidents if i["resolution_status"] in ("open", "investigating", "unresolved")
        ]
        similar = self.memory.find_similar_incidents(
            sensor_measurements=incident.get("sensor_measurements") or {},
            project_id=eff_proj,
            event_sequence=incident.get("event_sequence") or [],
            exclude_incident_id=inc_id,
            machine_id=incident["machine_id"],
            regime_label=(incident.get("operating_regime") or {}).get("regime_label"),
        )
        explanation = self.explainer.explain(
            sensor_values=incident.get("sensor_measurements") or {},
            timestamp=incident["timestamp"],
            regime=incident.get("operating_regime") or {},
            detected_anomaly=incident.get("detected_anomaly"),
        )

        latest_causal = self.repo.get_latest_causal_discovery_run(eff_proj)
        latest_sims = self.repo.list_intervention_simulations(eff_proj, limit=3)
        latest_opt = self.repo.get_latest_intervention_optimization(eff_proj)

        q_lower = question.lower()
        level1 = sorted(
            [b for b in branches if b["depth"] == 1],
            key=lambda b: b["evidence_score"],
            reverse=True,
        )
        contradicted_or_pruned = [
            b for b in branches if b["status"] in ("contradicted", "pruned")
        ]

        evidence_refs: List[str] = [f"project:{eff_proj}", f"incident:{inc_id}"]
        suggested_actions: List[str] = []
        lines: List[str] = []

        if any(k in q_lower for k in ("minimal", "smallest", "optim", "prevent", "reduce failure")):
            if latest_opt:
                evidence_refs.append(f"optimization:{latest_opt['id']}")
                lines.append(f"Minimal Intervention Optimization result (Project: {eff_proj}):")
                lines.append(f"- {latest_opt['explanation']}")
                lines.append(f"- Uncertainty & constraint note: {latest_opt['uncertainty_note']}")
                if latest_opt.get("recommended"):
                    rec = latest_opt["recommended"]
                    suggested_actions.append(
                        f"Evaluate {rec['sensor']} ({rec['delta_percent']:+.1f}%) with engineer sign-off"
                    )
            else:
                lines.append(
                    f"No Minimal Intervention Optimization has been run for project '{eff_proj}' yet. "
                    "Run Causal Discovery and Intervention Optimization first so I can cite real model outputs."
                )
        elif any(k in q_lower for k in ("what-if", "what if", "interven", "change a parameter", "if we")):
            if latest_sims:
                lines.append(f"Recent What-If Intervention Simulation results (Project: {eff_proj}):")
                for s in latest_sims:
                    evidence_refs.append(f"simulation:{s['id']}")
                    lines.append(
                        f"- do({s['intervened_sensor']} {s['delta_percent']:+.1f}%) → {s['target_sensor']}: "
                        f"{s['baseline_outcome']} → {s['intervention_outcome']} ({s['outcome_change_percent']:+.2f}%), "
                        f"risk proxy {s['failure_risk_before']} → {s['failure_risk_after']} (σ={s['uncertainty_std']})."
                    )
            else:
                lines.append(
                    f"No What-If Intervention Simulation has been run for project '{eff_proj}' yet."
                )
        elif any(k in q_lower for k in ("causal", "cause", "lag", "granger", "pcmci")):
            if latest_causal and latest_causal.get("edges"):
                evidence_refs.append(f"causal:{latest_causal['id']}")
                cand_edges = [
                    e for e in latest_causal["edges"] if e.get("relationship_tier") == "candidate_causal"
                ]
                lines.append(
                    f"Discovered Candidate Causal Relationships ({len(cand_edges)} causal / {len(latest_causal['edges'])} total edges, "
                    f"source={latest_causal['source_mode']}, n={latest_causal['sample_count']}):"
                )
                for e in (cand_edges or latest_causal["edges"])[:5]:
                    lines.append(
                        f"- {e['source']}(t-{e['lag']}) → {e['target']}(t) [{e['relationship_tier']}, "
                        f"partial_r={e['partial_r']:+.3f}, p={e['p_value']:.2e}]"
                    )
                lines.append(
                    "Note: Candidate causal edges come from observational time-series conditioning and are not proven physical laws."
                )
            else:
                lines.append(
                    f"No Causal Discovery run with surviving edges exists for project '{eff_proj}' yet."
                )
        elif any(k in q_lower for k in ("sensor", "contribut", "reading", "deviat")):
            lines.append(
                f"Measured sensor contributions for '{incident['title']}' at {incident['timestamp']}:"
            )
            for s in explanation["involved_sensors"]:
                flag = " [OUT OF BAND]" if s["out_of_band"] else ""
                lines.append(
                    f"- {s['sensor']}: observed={s['observed_value']} (ref {s['reference_band']}) — {s['deviation_summary']}{flag}"
                )
                evidence_refs.append(f"sensor:{s['sensor']}")
            lines.append(
                f"\nModel interpretation: {explanation['what_happened']} "
                f"(Inferred regime: {explanation['active_regime']})."
            )
        elif any(k in q_lower for k in ("unresolved", "attention", "open incident")):
            lines.append(f"Unresolved incidents in project '{eff_proj}' ({len(unresolved)}):")
            for inc_u in unresolved[:5]:
                evidence_refs.append(f"incident:{inc_u['id']}")
                lines.append(
                    f"- '{inc_u['title']}' ({inc_u['timestamp']}, status={inc_u['resolution_status']})"
                )
        elif any(k in q_lower for k in ("contradict", "prune", "downgrad", "reject", "why was a branch")):
            if contradicted_or_pruned:
                lines.append(
                    f"For incident '{incident['title']}', {len(contradicted_or_pruned)} branch(es) "
                    "were downgraded/pruned while remaining preserved in audit history:"
                )
                for b in contradicted_or_pruned:
                    evidence_refs.append(f"branch:{b['branch_code']}")
                    lines.append(
                        f"- Branch {b['branch_code']} ({b['title']}, status={b['status']}, "
                        f"evidence_score={b['evidence_score']:.3f}): {b['pruning_reason'] or 'Contradicting evidence outweighed support.'}"
                    )
            else:
                lines.append(
                    f"No branches have been contradicted or pruned yet for '{incident['title']}'. "
                    "All active hypothesis branches remain under investigation."
                )
        elif any(k in q_lower for k in ("seen", "similar", "pattern", "history", "resolved", "memory")):
            if similar:
                lines.append(
                    f"Retrieved {len(similar)} similar historical incident(s) within project '{eff_proj}':"
                )
                for m in similar[:3]:
                    evidence_refs.append(f"memory:{m['incident_id']}")
                    lines.append(
                        f"- '{m['title']}' (similarity={m['overall_similarity']:.2f}, "
                        f"status={m['resolution_status']}, verified={m['engineer_verified']}) — {m['similarity_explanation']}"
                    )
            else:
                lines.append(
                    f"No matching historical incidents with similarity > 0.25 were found in project '{eff_proj}'."
                )
        elif any(k in q_lower for k in ("changed before", "happened before", "sequence", "timeline", "event")):
            lines.append(f"Recorded temporal event sequence for '{incident['title']}':")
            for ev in events:
                lines.append(f"- [{ev['timestamp']}] {ev['event_type']}: {ev['description']}")
        elif any(k in q_lower for k in ("missing", "gap", "uncertain")):
            all_missing: List[str] = []
            for b in level1:
                for m in b.get("missing_evidence") or []:
                    if m not in all_missing:
                        all_missing.append(m)
            lines.append(f"Missing evidence & uncertainty for '{incident['title']}':")
            for m in all_missing[:6]:
                lines.append(f"- {m}")
            for u in explanation["uncertainty"]:
                lines.append(f"- {u}")
        elif any(k in q_lower for k in ("next", "investigate", "recommend", "action", "resolution")):
            lines.append(f"Recommended next investigation steps for '{incident['title']}':")
            for r in resolutions[:3]:
                evidence_refs.append(f"resolution:{r['id']}")
                lines.append(
                    f"- {r['title']} ({r['status']}): {r['verification_method']} [Safety: {r['safety_considerations']}]"
                )
                suggested_actions.append(r["title"])
        else:
            regime_lbl = (incident.get("operating_regime") or {}).get("regime_label", "unknown")
            lines.append(
                f"Investigation Summary for '{incident['title']}' (Project: {eff_proj}, Machine: {incident['machine_id']}):"
            )
            lines.append(
                f"- Measured facts: Timestamp {incident['timestamp']}; out-of-band sensors: "
                + (", ".join(explanation["out_of_band_sensors"]) or "none individually outside reference bounds")
                + "."
            )
            lines.append(f"- Model interpretation: Inferred operating regime '{regime_lbl}'.")
            if level1:
                lines.append(f"\n{len(level1)} competing investigation branches (evidence-strength scores, NOT probabilities):")
                for idx, b in enumerate(level1, 1):
                    evidence_refs.append(f"branch:{b['branch_code']}")
                    sup_txt = (
                        "; ".join(b["supporting_evidence"][:2])
                        if b.get("supporting_evidence")
                        else "insufficient supporting evidence"
                    )
                    lines.append(
                        f"{idx}. Branch {b['branch_code']} — {b['title']} "
                        f"[{b['status']}, score={b['evidence_score']:.3f}]: {sup_txt}."
                    )
                    if b.get("suggested_next_investigation"):
                        suggested_actions.append(b["suggested_next_investigation"])
            if similar:
                top_m = similar[0]
                evidence_refs.append(f"memory:{top_m['incident_id']}")
                lines.append(
                    f"\nProject memory match: '{top_m['title']}' "
                    f"(similarity={top_m['overall_similarity']:.2f}, status={top_m['resolution_status']})."
                )
            if alerts:
                lines.append(f"\nActive unacknowledged alerts in this project: {len(alerts)}.")

        if hyps and not any("No root cause" in l for l in lines):
            lines.append(
                "\nNo root cause has been confirmed automatically; engineer verification is required."
            )

        deterministic_text = "\n".join(lines)
        final_text = deterministic_text
        if self.llm and self.llm.is_enabled:
            llm_out = self.llm.summarize_grounded(
                question=question,
                deterministic_answer=deterministic_text,
                evidence_context={
                    "project_id": eff_proj,
                    "incident_id": inc_id,
                    "out_of_band_sensors": explanation["out_of_band_sensors"],
                    "branch_count": len(level1),
                },
            )
            final_text = llm_out["text"]

        return self.repo.save_jarvis_message(
            role="jarvis",
            content=final_text,
            incident_id=inc_id,
            project_id=eff_proj,
            evidence_refs=list(dict.fromkeys(evidence_refs)),
            suggested_actions=list(dict.fromkeys(suggested_actions))[:4],
        )
