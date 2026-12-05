from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import networkx as nx
import pandas as pd

from backend.core.exceptions import AppError
from backend.database.repositories import RelationshipGraphRepository
from backend.services.analysis_service import _clean_float, resolve_dataset_and_columns


def build_relationship_graph(
    db_path: str,
    dataset_id: str,
    sensors: List[str],
    threshold: float = 0.40,
    method: str = "pearson",
    max_rows: int = 100000,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an undirected NetworkX statistical sensor relationship graph."""
    ds, csv_path, _, selected_sensors = resolve_dataset_and_columns(
        db_path, dataset_id, sensors, project_id
    )
    if len(selected_sensors) < 2:
        raise AppError(
            "Select at least 2 numeric sensor columns to build a relationship graph.",
            status_code=400,
            code="INSUFFICIENT_SENSORS",
        )

    df = pd.read_csv(csv_path, usecols=selected_sensors, nrows=max_rows, low_memory=False)
    for col in selected_sensors:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    clean_df = df.dropna(subset=selected_sensors)
    if len(clean_df) < 5:
        raise AppError(
            "Insufficient valid numeric rows to construct sensor graph.",
            status_code=400,
            code="INSUFFICIENT_DATA",
        )

    corr_pearson = clean_df[selected_sensors].corr(method="pearson")
    corr_spearman = clean_df[selected_sensors].corr(method="spearman")
    primary_corr = corr_spearman if method == "spearman" else corr_pearson

    graph = nx.Graph()
    for s in selected_sensors:
        graph.add_node(
            s,
            mean=_clean_float(clean_df[s].mean()),
            std=_clean_float(clean_df[s].std(ddof=0)),
        )

    edges: List[Dict[str, Any]] = []
    for i, s1 in enumerate(selected_sensors):
        for j in range(i + 1, len(selected_sensors)):
            s2 = selected_sensors[j]
            val = _clean_float(primary_corr.loc[s1, s2])
            pr = _clean_float(corr_pearson.loc[s1, s2])
            sr = _clean_float(corr_spearman.loc[s1, s2])
            if val is None or abs(val) < threshold:
                continue

            abs_val = abs(val)
            strength = (
                "very_strong"
                if abs_val >= 0.8
                else "strong"
                if abs_val >= 0.6
                else "moderate"
            )
            graph.add_edge(s1, s2, weight=abs_val)
            edges.append(
                {
                    "id": f"{s1}__{s2}",
                    "source": s1,
                    "target": s2,
                    "method": method,
                    "correlation": val,
                    "pearson_r": pr,
                    "spearman_r": sr,
                    "abs_weight": round(abs_val, 4),
                    "polarity": "positive" if val >= 0 else "negative",
                    "strength": strength,
                    "relationship_type": "statistical_correlation",
                    "is_directed": False,
                    "hypothesis_note": (
                        f"Candidate co-variation between {s1} and {s2} ({method} r={val:+.4f}). "
                        "Requires domain inspection; statistical correlation does not prove causality."
                    ),
                }
            )

    edges.sort(key=lambda e: e["abs_weight"], reverse=True)

    # Deterministic circular layout (normalized to 1000x600 SVG canvas)
    n = len(selected_sensors)
    cx, cy = 500.0, 300.0
    rx, ry = 320.0, 210.0
    betweenness = nx.betweenness_centrality(graph) if graph.number_of_edges() > 0 else {s: 0.0 for s in selected_sensors}

    nodes: List[Dict[str, Any]] = []
    for idx, s in enumerate(selected_sensors):
        angle = (2.0 * math.pi * idx) / max(1, n) - (math.pi / 2.0)
        x = round(cx + rx * math.cos(angle), 2)
        y = round(cy + ry * math.sin(angle), 2)
        weighted_deg = sum(
            graph[s][nbr].get("weight", 0.0) for nbr in graph.neighbors(s)
        )
        nodes.append(
            {
                "id": s,
                "label": s,
                "x": x,
                "y": y,
                "degree": int(graph.degree(s)),
                "weighted_degree": round(float(weighted_deg), 4),
                "betweenness": round(float(betweenness.get(s, 0.0)), 4),
                "mean": _clean_float(clean_df[s].mean()),
                "std": _clean_float(clean_df[s].std(ddof=0)),
            }
        )

    dataset_total_rows = ds.get("row_count")
    evidence_notes = (
        f"Exploratory NetworkX undirected relationship graph ({method} |r| >= {threshold:.2f}) "
        f"computed on {len(clean_df):,} valid rows"
        + (f" of {dataset_total_rows:,} total." if dataset_total_rows else ".")
        + " Edges represent statistical relationships / candidate hypotheses, NOT validated causal links."
    )

    saved = RelationshipGraphRepository(db_path).save(
        dataset_id=dataset_id,
        project_id=project_id,
        method=f"{method}_correlation",
        threshold=threshold,
        nodes=nodes,
        edges=edges,
        evidence_notes=evidence_notes,
    )

    return {
        **saved,
        "causal_discovery_validated": False,
        "is_directed": False,
        "rows_evaluated": int(len(clean_df)),
        "limitations": [
            "Undirected statistical correlation only; correlation does not prove causation.",
            "No causal direction or intervention effect is claimed or inferred.",
            "Confounding operating states (load vs offloaded compressor cycles) can drive strong co-variation.",
        ],
    }
