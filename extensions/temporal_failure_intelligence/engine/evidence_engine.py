from __future__ import annotations

from typing import Any, Dict, List, Optional

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
)


class EvidenceEngine:
    """Evaluates new evidence against investigation branches without double-counting."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo

    def add_and_score_evidence(
        self,
        branch_id: str,
        polarity: str,
        source: str,
        description: str,
        sensor_name: Optional[str] = None,
        observed_value: Optional[float] = None,
        expected_range: Optional[str] = None,
        weight: float = 0.15,
    ) -> Dict[str, Any]:
        branch = self.repo.get_branch(branch_id)
        if not branch:
            raise ValueError(f"Branch {branch_id} not found.")

        supporting: List[str] = list(branch.get("supporting_evidence") or [])
        contradicting: List[str] = list(branch.get("contradicting_evidence") or [])
        missing: List[str] = list(branch.get("missing_evidence") or [])

        # Avoid double-counting identical evidence or collinear TP3/Reservoirs duplicates
        normalized_desc = description.strip()
        if polarity == "supporting":
            if normalized_desc not in supporting:
                supporting.append(normalized_desc)
        elif polarity == "contradicting":
            if normalized_desc not in contradicting:
                contradicting.append(normalized_desc)
        elif polarity == "missing":
            if normalized_desc not in missing:
                missing.append(normalized_desc)

        # Remove resolved missing items if new supporting/contradicting evidence mentions the sensor
        if polarity in ("supporting", "contradicting") and sensor_name:
            missing = [m for m in missing if sensor_name.lower() not in m.lower()]

        self.repo.add_branch_evidence_record(
            branch_id=branch_id,
            incident_id=branch["incident_id"],
            polarity=polarity,
            source=source,
            description=description,
            sensor_name=sensor_name,
            observed_value=observed_value,
            expected_range=expected_range,
            weight=weight,
        )

        raw = 0.35 + (0.18 * len(supporting)) - (0.20 * len(contradicting)) - (0.04 * len(missing))
        new_score = round(max(0.05, min(0.95, raw)), 3)
        explanation = (
            f"Updated deterministic score {new_score:.3f} (heuristic, non-probabilistic): "
            f"{len(supporting)} supporting, {len(contradicting)} contradicting, {len(missing)} missing."
        )

        return {
            "branch": branch,
            "supporting_evidence": supporting,
            "contradicting_evidence": contradicting,
            "missing_evidence": missing,
            "new_score": new_score,
            "score_explanation": explanation,
        }
