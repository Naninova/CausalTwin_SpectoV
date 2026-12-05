from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
    normalize_project_id,
)


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a < 1e-12 or norm_b < 1e-12:
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def _sequence_similarity(seq_a: List[Dict[str, Any]], seq_b: List[Dict[str, Any]]) -> float:
    types_a = [str(e.get("event_type", "")) for e in seq_a if e.get("event_type")]
    types_b = [str(e.get("event_type", "")) for e in seq_b if e.get("event_type")]
    if not types_a or not types_b:
        return 0.0
    set_a, set_b = set(types_a), set(types_b)
    jaccard = len(set_a & set_b) / max(1, len(set_a | set_b))
    min_len = min(len(types_a), len(types_b))
    order_matches = sum(1 for i in range(min_len) if types_a[i] == types_b[i]) / max(1, min_len)
    return round(0.6 * jaccard + 0.4 * order_matches, 4)


class MemoryEngine:
    """Project-isolated Temporal Failure Memory for storing and retrieving similar incidents."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo

    def find_similar_incidents(
        self,
        sensor_measurements: Dict[str, Any],
        project_id: Optional[str],
        event_sequence: Optional[List[Dict[str, Any]]] = None,
        exclude_incident_id: Optional[str] = None,
        machine_id: Optional[str] = None,
        regime_label: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        eff_proj = normalize_project_id(project_id)
        # Strict project isolation: NEVER fall back to global incidents across projects
        candidates = self.repo.list_incidents(
            project_id=eff_proj, machine_id=machine_id, limit=200
        )
        if not candidates and machine_id:
            candidates = self.repo.list_incidents(project_id=eff_proj, limit=200)

        scored: List[Dict[str, Any]] = []
        seq_a = event_sequence or []

        for inc in candidates:
            if exclude_incident_id and inc["id"] == exclude_incident_id:
                continue
            other_sensors = inc.get("sensor_measurements") or {}
            common_keys = [
                k
                for k in sensor_measurements
                if k in other_sensors
                and isinstance(sensor_measurements[k], (int, float))
                and isinstance(other_sensors[k], (int, float))
            ]
            if not common_keys:
                sensor_sim = 0.0
            else:
                vec_a = [float(sensor_measurements[k]) for k in common_keys]
                vec_b = [float(other_sensors[k]) for k in common_keys]
                cos_sim = _cosine_similarity(vec_a, vec_b)
                diffs = [
                    abs(a - b) / max(1.0, abs(a), abs(b))
                    for a, b in zip(vec_a, vec_b)
                ]
                mag_sim = max(0.0, 1.0 - (sum(diffs) / len(diffs)))
                sensor_sim = round(0.5 * cos_sim + 0.5 * mag_sim, 4)

            seq_sim = _sequence_similarity(seq_a, inc.get("event_sequence") or [])
            other_regime = (inc.get("operating_regime") or {}).get("regime_label")
            regime_match = bool(regime_label and other_regime and regime_label == other_regime)
            regime_bonus = 0.05 if regime_match else 0.0

            base = round(0.75 * sensor_sim + 0.25 * seq_sim, 4) if seq_a else sensor_sim
            combined = round(min(1.0, base + regime_bonus), 4)

            if combined > 0.25:
                reasons = [f"Sensor pattern similarity={sensor_sim:.2f} across {len(common_keys)} shared sensor(s)"]
                if seq_a:
                    reasons.append(f"Event sequence similarity={seq_sim:.2f}")
                if regime_match:
                    reasons.append(f"Matching operating regime '{regime_label}'")
                scored.append(
                    {
                        "incident_id": inc["id"],
                        "project_id": inc["project_id"],
                        "title": inc["title"],
                        "machine_id": inc["machine_id"],
                        "timestamp": inc["timestamp"],
                        "resolution_status": inc["resolution_status"],
                        "engineer_verified": inc["engineer_verified"],
                        "engineer_notes": inc["engineer_notes"],
                        "operating_regime": other_regime,
                        "sensor_similarity": sensor_sim,
                        "sequence_similarity": seq_sim,
                        "overall_similarity": combined,
                        "similarity_explanation": "; ".join(reasons) + " (similarity is NOT a failure probability).",
                        "is_synthetic_scenario": inc.get("is_synthetic_scenario", False),
                        "matched_sensors": common_keys,
                    }
                )

        scored.sort(key=lambda x: x["overall_similarity"], reverse=True)
        return scored[:top_k]

    def summarize_recurring_patterns(
        self, project_id: Optional[str], machine_id: Optional[str] = None
    ) -> Dict[str, Any]:
        eff_proj = normalize_project_id(project_id)
        incidents = self.repo.list_incidents(
            project_id=eff_proj, machine_id=machine_id, limit=200
        )
        verified_resolved = [
            i for i in incidents if i["resolution_status"] == "resolved_verified"
        ]
        unresolved = [
            i for i in incidents if i["resolution_status"] in ("open", "investigating", "unresolved")
        ]
        by_regime: Dict[str, int] = {}
        for inc in incidents:
            reg = (inc.get("operating_regime") or {}).get("regime_label", "unknown")
            by_regime[reg] = by_regime.get(reg, 0) + 1
        return {
            "project_id": eff_proj,
            "total_stored_incidents": len(incidents),
            "verified_resolved_count": len(verified_resolved),
            "unresolved_count": len(unresolved),
            "regime_breakdown": by_regime,
        }
