from __future__ import annotations

from typing import Any, Dict, List

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
)


RESOLUTION_TEMPLATES: Dict[str, Dict[str, str]] = {
    "air": {
        "title": "Inspect Pneumatic Connections & Air-Dryer Seals",
        "expected": "Absence of audible/pressure-drop leak during offloaded pressure hold.",
        "method": "Perform soap-solution or ultrasonic leak inspection on manifold couplings and tower seals.",
        "safety": "Isolate and depressurize pneumatic line before loosening any fittings.",
    },
    "pressure": {
        "title": "Verify Pressure Regulator & Separator Discharge Valve",
        "expected": "H1 and TP2 track load/offload transitions cleanly without stalling.",
        "method": "Inspect cyclonic separator filter drain and DV_eletric valve actuation timing.",
        "safety": "Lock out compressor starter and verify zero stored pressure before servicing valves.",
    },
    "sensor": {
        "title": "Verify Pressure/Temperature Transducer Calibration",
        "expected": "Transducer reading aligns within tolerance of calibrated reference gauge.",
        "method": "Check transducer wiring harness, 4–20 mA / voltage signal integrity, and zero offset.",
        "safety": "Follow electrical isolation procedures when testing sensor loop wiring.",
    },
    "electrical": {
        "title": "Examine Motor-Current Behaviour & Starter Contactor",
        "expected": "Three-phase current draw stabilizes near ~4A offloaded / ~7A loaded.",
        "method": "Inspect three-phase motor contactor contacts, overload relay, and phase balance.",
        "safety": "Qualified electrical technician required; follow lockout/tagout (LOTO) before panel access.",
    },
    "thermal": {
        "title": "Inspect Oil Level & Cooling Circuit",
        "expected": "Oil_temperature stabilizes within 45–68 °C under normal duty cycle.",
        "method": "Verify oil level sight glass, clean cooler fins, and check thermal bypass valve.",
        "safety": "Allow hot compressor oil surfaces to cool before opening oil fill/drain ports.",
    },
    "default": {
        "title": "Review Operating Conditions & Maintenance Log",
        "expected": "Confirm whether shift aligns with scheduled load cycle or maintenance window.",
        "method": "Cross-reference incident timestamps with train duty cycle and recent service records.",
        "safety": "Do not alter compressor control setpoints without engineering sign-off.",
    },
}


class ResolutionEngine:
    """Generates engineer-supervised verification and corrective-action paths."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo

    def generate_for_incident(self, incident_id: str) -> List[Dict[str, Any]]:
        branches = self.repo.list_branches(incident_id)
        candidate_branches = [
            b
            for b in branches
            if b["depth"] == 1 and b["status"] in ("supported", "investigating", "active")
        ]
        candidate_branches.sort(key=lambda b: b["evidence_score"], reverse=True)

        existing = self.repo.list_resolutions(incident_id)
        if existing:
            return existing

        items: List[Dict[str, Any]] = []
        for branch in candidate_branches[:3]:
            title_lower = branch["title"].lower()
            if "leak" in title_lower:
                tpl = RESOLUTION_TEMPLATES["air"]
            elif "pressure" in title_lower:
                tpl = RESOLUTION_TEMPLATES["pressure"]
            elif "sensor" in title_lower or "transducer" in title_lower:
                tpl = RESOLUTION_TEMPLATES["sensor"]
            elif "electrical" in title_lower or "motor" in title_lower:
                tpl = RESOLUTION_TEMPLATES["electrical"]
            elif "thermal" in title_lower or "oil" in title_lower:
                tpl = RESOLUTION_TEMPLATES["thermal"]
            else:
                tpl = RESOLUTION_TEMPLATES["default"]

            items.append(
                {
                    "branch_id": branch["id"],
                    "title": tpl["title"],
                    "reason": f"Generated for Branch {branch['branch_code']} ({branch['title']}, score={branch['evidence_score']:.3f}).",
                    "supporting_evidence": branch.get("supporting_evidence") or [
                        f"Branch {branch['branch_code']} status: {branch['status']}"
                    ],
                    "expected_observation": tpl["expected"],
                    "verification_method": tpl["method"],
                    "safety_considerations": tpl["safety"],
                }
            )

        inc = self.repo.get_incident(incident_id)
        proj_id = inc["project_id"] if inc else "unassigned"
        return self.repo.save_resolutions(incident_id, items, project_id=proj_id)
