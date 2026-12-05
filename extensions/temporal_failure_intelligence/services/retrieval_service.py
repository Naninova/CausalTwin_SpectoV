from __future__ import annotations

from typing import Any, Dict, List, Optional

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
)
from extensions.temporal_failure_intelligence.engine.memory_engine import MemoryEngine


class RetrievalService:
    """Project-scoped historical incident and verified-resolution retrieval service."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo
        self.memory = MemoryEngine(repo)

    def retrieve_similar(
        self,
        project_id: Optional[str],
        sensor_measurements: Dict[str, Any],
        event_sequence: Optional[List[Dict[str, Any]]] = None,
        machine_id: Optional[str] = None,
        regime_label: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return self.memory.find_similar_incidents(
            sensor_measurements=sensor_measurements,
            project_id=project_id,
            event_sequence=event_sequence,
            machine_id=machine_id,
            regime_label=regime_label,
        )
