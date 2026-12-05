from __future__ import annotations

from typing import Any, Dict, List, Optional

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
)


class AlertService:
    """Manages project-scoped, deduplicated, severity-ranked alerts."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo

    def emit_alert(
        self,
        dedup_key: str,
        severity: str,
        description: str,
        recommended_next_step: str,
        supporting_evidence: Dict[str, Any],
        project_id: Optional[str] = None,
        alert_source: str = "tfbi_monitor",
        incident_id: Optional[str] = None,
        branch_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.repo.create_or_dedup_alert(
            dedup_key=dedup_key,
            severity=severity,
            description=description,
            recommended_next_step=recommended_next_step,
            supporting_evidence=supporting_evidence,
            project_id=project_id,
            alert_source=alert_source,
            incident_id=incident_id,
            branch_id=branch_id,
        )

    def list_alerts(
        self,
        project_id: Optional[str] = None,
        unacknowledged_only: bool = False,
        severity: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return self.repo.list_alerts(
            project_id=project_id,
            unacknowledged_only=unacknowledged_only,
            severity=severity,
        )

    def acknowledge(
        self,
        alert_id: str,
        acknowledged_by: str = "Engineer",
        project_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        return self.repo.acknowledge_alert(
            alert_id, acknowledged_by=acknowledged_by, project_id=project_id
        )
