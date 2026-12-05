from __future__ import annotations

from typing import Any, Dict, List, Optional

import networkx as nx

from extensions.temporal_failure_intelligence.database.extension_repository import (
    ExtensionRepository,
)


class BranchEngine:
    """Temporal Failure Branch Intelligence (TFBI) multi-level branching engine."""

    def __init__(self, repo: ExtensionRepository) -> None:
        self.repo = repo

    def create_investigation_tree(
        self,
        incident: Dict[str, Any],
        hypotheses: List[Dict[str, Any]],
        similar_incidents: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        created: List[Dict[str, Any]] = []
        inc_id = incident["id"]
        sensors = incident.get("sensor_measurements") or {}

        # Root Investigation Node
        root = self.repo.create_branch(
            {
                "incident_id": inc_id,
                "project_id": incident["project_id"],
                "parent_branch_id": None,
                "branch_code": "ROOT",
                "depth": 0,
                "title": incident["title"],
                "hypothesis_text": f"Root abnormal event detected on {incident['machine_id']} at {incident['timestamp']}.",
                "observed_behaviour": sensors,
                "supporting_evidence": [
                    f"Anomaly event recorded at {incident['timestamp']}."
                ],
                "historical_references": similar_incidents[:3],
                "evidence_score": 0.5,
                "score_explanation": "Root investigation anchor node.",
                "status": "investigating",
                "suggested_next_investigation": "Compare competing hypothesis branches below.",
            }
        )
        created.append(root)

        letters = ["A", "B", "C", "D", "E", "F"]
        for idx, hyp in enumerate(hypotheses[:4]):
            code = letters[idx] if idx < len(letters) else f"H{idx + 1}"
            score = float(hyp.get("heuristic_score", 0.3))
            sup_cnt = len(hyp.get("supporting_evidence") or [])
            con_cnt = len(hyp.get("contradicting_evidence") or [])

            if sup_cnt >= 2 and con_cnt == 0 and score >= 0.55:
                status = "supported"
            elif con_cnt >= 2 and sup_cnt == 0 and score < 0.25:
                status = "contradicted"
            elif sup_cnt >= 1:
                status = "investigating"
            else:
                status = "active"

            branch = self.repo.create_branch(
                {
                    "incident_id": inc_id,
                    "project_id": incident["project_id"],
                    "parent_branch_id": root["id"],
                    "hypothesis_id": hyp.get("id"),
                    "branch_code": code,
                    "depth": 1,
                    "title": hyp["title"],
                    "hypothesis_text": hyp["description"],
                    "expected_behaviour": hyp.get("expected_behaviour", {}),
                    "observed_behaviour": hyp.get("observed_behaviour", {}),
                    "supporting_evidence": hyp.get("supporting_evidence", []),
                    "contradicting_evidence": hyp.get("contradicting_evidence", []),
                    "missing_evidence": hyp.get("missing_evidence", []),
                    "historical_references": similar_incidents[:2],
                    "evidence_score": score,
                    "score_explanation": hyp.get("score_explanation", ""),
                    "status": status,
                    "pruning_reason": (
                        "Contradicted by initial telemetry checks." if status == "contradicted" else ""
                    ),
                    "suggested_next_investigation": hyp.get("suggested_verification", ""),
                }
            )
            created.append(branch)

            # Create Level-2 nested sub-branches for top 2 competing branches
            if idx < 2:
                sub_specs = self._sub_branch_specs(code, hyp, similar_incidents, sensors)
                for sub in sub_specs:
                    child = self.repo.create_branch(
                        {
                            "incident_id": inc_id,
                            "project_id": incident["project_id"],
                            "parent_branch_id": branch["id"],
                            "hypothesis_id": hyp.get("id"),
                            "branch_code": sub["code"],
                            "depth": 2,
                            "title": sub["title"],
                            "hypothesis_text": sub["text"],
                            "supporting_evidence": sub["supporting"],
                            "missing_evidence": sub["missing"],
                            "historical_references": sub.get("refs", []),
                            "evidence_score": sub["score"],
                            "score_explanation": "Sub-branch diagnostic check.",
                            "status": sub["status"],
                            "suggested_next_investigation": sub["next"],
                        }
                    )
                    created.append(child)

        return created

    def create_child_branch(
        self,
        incident_id: str,
        parent_branch_id: str,
        title: str,
        hypothesis_text: str,
        suggested_next: str = "",
    ) -> Dict[str, Any]:
        parent = self.repo.get_branch(parent_branch_id)
        if not parent:
            raise ValueError(f"Parent branch {parent_branch_id} not found.")
        siblings = [
            b for b in self.repo.list_branches(incident_id)
            if b.get("parent_branch_id") == parent_branch_id
        ]
        code = f"{parent['branch_code']}.{len(siblings) + 1}"
        return self.repo.create_branch(
            {
                "incident_id": incident_id,
                "project_id": parent["project_id"],
                "parent_branch_id": parent_branch_id,
                "branch_code": code,
                "depth": int(parent["depth"]) + 1,
                "title": title,
                "hypothesis_text": hypothesis_text,
                "evidence_score": 0.4,
                "score_explanation": "Engineer/agent spawned child investigation branch.",
                "status": "investigating",
                "suggested_next_investigation": suggested_next,
            }
        )

    def build_networkx_tree(self, incident_id: str) -> Dict[str, Any]:
        branches = self.repo.list_branches(incident_id)
        history = self.repo.list_branch_history(incident_id)

        g = nx.DiGraph()
        for b in branches:
            g.add_node(b["id"], **b)
            if b["parent_branch_id"]:
                g.add_edge(b["parent_branch_id"], b["id"])

        # Hierarchical layout by depth
        by_depth: Dict[int, List[Dict[str, Any]]] = {}
        for b in branches:
            by_depth.setdefault(int(b["depth"]), []).append(b)

        positioned_nodes: List[Dict[str, Any]] = []
        max_depth = max(by_depth.keys(), default=0)
        for depth, group in sorted(by_depth.items()):
            y = 90 + depth * (440 // max(1, max_depth)) if max_depth > 0 else 280
            count = len(group)
            for idx, b in enumerate(group):
                x = round(((idx + 1) / (count + 1)) * 960 + 20, 2)
                positioned_nodes.append({**b, "x": x, "y": y})

        edges = [
            {"source": u, "target": v}
            for u, v in g.edges()
        ]

        return {
            "incident_id": incident_id,
            "node_count": len(positioned_nodes),
            "edge_count": len(edges),
            "nodes": positioned_nodes,
            "edges": edges,
            "timeline": history,
        }

    def compare_branches(
        self, branch_id: str, other_branch_id: str
    ) -> Dict[str, Any]:
        b1 = self.repo.get_branch(branch_id)
        b2 = self.repo.get_branch(other_branch_id)
        if not b1 or not b2:
            raise ValueError("One or both branches were not found.")
        if b1["project_id"] != b2["project_id"]:
            raise PermissionError("Cross-project branch comparison is prohibited.")

        sup1 = set(b1.get("supporting_evidence") or [])
        sup2 = set(b2.get("supporting_evidence") or [])
        con1 = set(b1.get("contradicting_evidence") or [])
        con2 = set(b2.get("contradicting_evidence") or [])
        miss1 = set(b1.get("missing_evidence") or [])
        miss2 = set(b2.get("missing_evidence") or [])

        return {
            "left_branch": b1,
            "right_branch": b2,
            "score_difference": round(float(b1["evidence_score"]) - float(b2["evidence_score"]), 3),
            "shared_supporting": sorted(sup1 & sup2),
            "left_only_supporting": sorted(sup1 - sup2),
            "right_only_supporting": sorted(sup2 - sup1),
            "left_only_contradicting": sorted(con1 - con2),
            "right_only_contradicting": sorted(con2 - con1),
            "left_only_missing": sorted(miss1 - miss2),
            "right_only_missing": sorted(miss2 - miss1),
            "note": "Evidence-strength scores are heuristic indicators, not calibrated probabilities.",
        }

    def _sub_branch_specs(
        self,
        parent_code: str,
        hyp: Dict[str, Any],
        similar_incidents: List[Dict[str, Any]],
        sensors: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        cat = hyp.get("category", "")
        if cat == "air_leakage":
            return [
                {
                    "code": f"{parent_code}1",
                    "title": "Pressure Loss Pattern",
                    "text": "Evaluate TP3/Reservoirs drop magnitude relative to load.",
                    "supporting": hyp.get("supporting_evidence", [])[:1],
                    "missing": [],
                    "score": hyp["heuristic_score"],
                    "status": "investigating",
                    "next": "Inspect TP3 decay slope over preceding 5 minutes.",
                },
                {
                    "code": f"{parent_code}2",
                    "title": "Pressure Recovery Behaviour",
                    "text": "Check whether compressor rebuilds pressure when Motor_current >= 6A.",
                    "supporting": [],
                    "missing": ["Post-load pressure recovery window."],
                    "score": 0.45,
                    "status": "active",
                    "next": "Observe next loaded cycle recovery rate.",
                },
                {
                    "code": f"{parent_code}3",
                    "title": "Historical Incident Similarity",
                    "text": "Compare signature against stored temporal memory incidents.",
                    "supporting": (
                        [f"Matched {len(similar_incidents)} historical incident(s)."]
                        if similar_incidents
                        else []
                    ),
                    "missing": ([] if similar_incidents else ["No prior verified match in memory."]),
                    "refs": similar_incidents[:2],
                    "score": round(max(0.2, hyp.get("historical_similarity", 0.2)), 3),
                    "status": "supported" if similar_incidents else "unresolved",
                    "next": "Review engineer notes from matched historical incidents.",
                },
                {
                    "code": f"{parent_code}4",
                    "title": "Additional Sensor Verification",
                    "text": "Cross-check Caudal_impulses and DV_pressure tower discharge.",
                    "supporting": [],
                    "missing": ["Physical acoustic/soap leak check on manifold."],
                    "score": 0.35,
                    "status": "active",
                    "next": "Verify air-dryer tower seal integrity.",
                },
            ]

        return [
            {
                "code": f"{parent_code}1",
                "title": "Primary Signal Deviation Check",
                "text": f"Verify observed deviation for {hyp['title']}.",
                "supporting": hyp.get("supporting_evidence", [])[:1],
                "missing": [],
                "score": hyp["heuristic_score"],
                "status": "investigating",
                "next": hyp.get("suggested_verification", "Inspect sensor trace."),
            },
            {
                "code": f"{parent_code}2",
                "title": "Cross-Channel Consistency Check",
                "text": "Verify whether correlated sensors confirm or contradict this hypothesis.",
                "supporting": [],
                "missing": hyp.get("missing_evidence", [])[:1],
                "score": 0.4,
                "status": "active",
                "next": "Inspect correlated sensor channels in Causal Graph.",
            },
        ]
