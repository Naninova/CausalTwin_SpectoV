from __future__ import annotations

from typing import Any, Dict, List

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
)


class PruningEngine:
    """Explainable, non-destructive branch evolution and pruning."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo

    def evaluate_and_evolve(
        self,
        branch_id: str,
        supporting_evidence: List[str],
        contradicting_evidence: List[str],
        missing_evidence: List[str],
        new_score: float,
        score_explanation: str,
        change_reason: str,
        allow_prune: bool = True,
    ) -> Dict[str, Any]:
        branch = self.repo.get_branch(branch_id)
        if not branch:
            raise ValueError(f"Branch {branch_id} not found.")

        sup_n = len(supporting_evidence)
        con_n = len(contradicting_evidence)
        miss_n = len(missing_evidence)

        pruning_reason = branch.get("pruning_reason") or ""

        # Explainable state transitions — NEVER prune just because another branch scored higher
        if branch["status"] == "verified":
            new_status = "verified"
        elif con_n >= 2 and sup_n == 0 and new_score < 0.25:
            new_status = "pruned" if allow_prune else "contradicted"
            pruning_reason = (
                f"Pruned due to {con_n} contradicting evidence item(s) with 0 supporting evidence "
                f"(score {new_score:.3f} < 0.25). Preserved in audit history."
            )
        elif con_n > sup_n and new_score < 0.35:
            new_status = "contradicted"
            pruning_reason = (
                f"Contradicting evidence ({con_n}) outweighs supporting evidence ({sup_n})."
            )
        elif sup_n >= 2 and con_n == 0 and new_score >= 0.65:
            new_status = "supported"
            pruning_reason = ""
        elif sup_n == 0 and con_n == 0 and miss_n >= 2:
            new_status = "unresolved"
        else:
            new_status = "investigating"

        updated = self.repo.update_branch_evolution(
            branch_id=branch_id,
            supporting_evidence=supporting_evidence,
            contradicting_evidence=contradicting_evidence,
            missing_evidence=missing_evidence,
            evidence_score=new_score,
            score_explanation=score_explanation,
            status=new_status,
            pruning_reason=pruning_reason,
            change_reason=change_reason,
        )
        return updated  # type: ignore[return-value]
