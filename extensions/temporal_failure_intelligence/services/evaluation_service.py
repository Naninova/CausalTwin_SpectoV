from __future__ import annotations

from typing import Any, Dict

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
    normalize_project_id,
)


class EvaluationService:
    """Computes deterministic quality & consistency metrics for a project's investigations."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo

    def summarize_project_investigation_health(
        self, project_id: Optional[str]
    ) -> Dict[str, Any]:
        eff_proj = normalize_project_id(project_id)
        incidents = self.repo.list_incidents(project_id=eff_proj, limit=200)
        alerts = self.repo.list_alerts(project_id=eff_proj)
        verified = sum(1 for i in incidents if i["engineer_verified"])
        return {
            "project_id": eff_proj,
            "incident_count": len(incidents),
            "engineer_verified_count": verified,
            "open_alerts": sum(1 for a in alerts if not a["acknowledged"]),
            "total_alerts": len(alerts),
        }
