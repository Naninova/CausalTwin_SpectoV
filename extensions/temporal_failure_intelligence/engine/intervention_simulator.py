from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import networkx as nx
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge


SAFE_OPERATING_BANDS: Dict[str, tuple] = {
    "TP2": (-0.05, 1.5),
    "TP3": (7.8, 10.2),
    "H1": (0.0, 10.2),
    "DV_pressure": (-0.05, 2.5),
    "Reservoirs": (7.8, 10.2),
    "Oil_temperature": (40.0, 72.0),
    "Motor_current": (0.0, 8.5),
}


def _risk_proxy(sensor: str, value: float) -> float:
    """Normalized distance outside safe operating band [0, 1] as a model-estimated risk proxy."""
    low, high = SAFE_OPERATING_BANDS.get(sensor, (value - 10.0, value + 10.0))
    span = max(1e-6, high - low)
    if low <= value <= high:
        # Soft proximity warning near upper/lower 15% of band
        dist_edge = min(value - low, high - value) / (span * 0.5)
        return round(max(0.0, 0.25 * (1.0 - dist_edge)), 4)
    excess = (low - value) if value < low else (value - high)
    return round(min(1.0, 0.25 + (excess / span)), 4)


class InterventionSimulator:
    """
    Structural Causal Model (SCM) What-If Intervention Simulator.
    Applies do(X = x_intervened) by severing incoming structural edges into X and propagating
    downstream effects along the topological order of candidate causal edges.
    """

    def simulate(
        self,
        df: pd.DataFrame,
        causal_edges: List[Dict[str, Any]],
        intervened_sensor: str,
        target_sensor: str,
        delta_percent: float,
        baseline_state: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        if abs(delta_percent) > 50.0:
            return {
                "estimable": False,
                "reason": f"Requested delta {delta_percent:+.1f}% exceeds safe simulation bounds [-50%, +50%].",
            }
        if intervened_sensor == target_sensor:
            return {
                "estimable": False,
                "reason": "Intervened sensor and target sensor must be different variables.",
            }

        # Build candidate causal DAG from surviving candidate_causal edges
        dag = nx.DiGraph()
        for e in causal_edges:
            if e.get("relationship_tier") == "candidate_causal":
                dag.add_edge(e["source"], e["target"], lag=e.get("lag", 1))

        if intervened_sensor not in dag.nodes or target_sensor not in dag.nodes:
            return {
                "estimable": False,
                "reason": (
                    f"Insufficient causal evidence: no candidate causal graph connects "
                    f"'{intervened_sensor}' and '{target_sensor}'. Run Causal Discovery first."
                ),
            }

        if not nx.has_path(dag, intervened_sensor, target_sensor):
            return {
                "estimable": False,
                "reason": (
                    f"No directed candidate causal path found from '{intervened_sensor}' to "
                    f"'{target_sensor}'. Intervention effect cannot be reliably estimated from this DAG."
                ),
            }

        needed_cols = list(dag.nodes)
        work = df[needed_cols].apply(pd.to_numeric, errors="coerce").dropna().reset_index(drop=True)
        if len(work) < 30:
            return {
                "estimable": False,
                "reason": f"Insufficient valid observations ({len(work)} < 30) to fit structural equations.",
            }

        # Current baseline state (latest observation unless explicitly passed)
        latest = work.iloc[-1].to_dict()
        base_vals: Dict[str, float] = {
            c: float((baseline_state or {}).get(c, latest[c])) for c in needed_cols
        }

        # Fit structural equations V = f(Parents(V)) for each node in topological order
        topo = list(nx.topological_sort(dag))
        models: Dict[str, Ridge] = {}
        parents_map: Dict[str, List[str]] = {}
        resid_stds: Dict[str, float] = {}

        for node in topo:
            preds = list(dag.predecessors(node))
            parents_map[node] = preds
            if not preds:
                continue
            X = work[preds].to_numpy(dtype=np.float64)
            y = work[node].to_numpy(dtype=np.float64)
            reg = Ridge(alpha=1.0).fit(X, y)
            resid = y - reg.predict(X)
            models[node] = reg
            resid_stds[node] = float(np.std(resid))

        # Apply do(intervened_sensor = x_base * (1 + delta_percent/100))
        x_base = base_vals[intervened_sensor]
        if abs(x_base) < 1e-6:
            # Handle near-zero baseline (e.g. TP2 near 0) using std-scaled shift
            col_std = max(0.1, float(work[intervened_sensor].std(ddof=0)))
            x_do = x_base + (delta_percent / 100.0) * col_std
        else:
            x_do = x_base * (1.0 + delta_percent / 100.0)

        # Propagate baseline vs do-intervention along topological order
        sim_base = dict(base_vals)
        sim_do = dict(base_vals)
        sim_do[intervened_sensor] = x_do

        affected_downstream: List[Dict[str, Any]] = []
        start_idx = topo.index(intervened_sensor)
        for node in topo[start_idx + 1 :]:
            if node not in models:
                continue
            preds = parents_map[node]
            xb = np.array([[sim_base[p] for p in preds]], dtype=np.float64)
            xd = np.array([[sim_do[p] for p in preds]], dtype=np.float64)
            # Propagate structural delta relative to baseline observation
            delta_node = float(models[node].predict(xd)[0] - models[node].predict(xb)[0])
            sim_do[node] = sim_base[node] + delta_node
            if abs(delta_node) > 1e-6:
                pct = (delta_node / max(1e-6, abs(sim_base[node]))) * 100.0
                affected_downstream.append(
                    {
                        "sensor": node,
                        "baseline_value": round(sim_base[node], 4),
                        "intervention_value": round(sim_do[node], 4),
                        "delta": round(delta_node, 4),
                        "delta_percent": round(pct, 2),
                    }
                )

        y_before = sim_base[target_sensor]
        y_after = sim_do[target_sensor]
        y_delta = y_after - y_before
        y_pct = (y_delta / max(1e-6, abs(y_before))) * 100.0
        risk_before = _risk_proxy(target_sensor, y_before)
        risk_after = _risk_proxy(target_sensor, y_after)
        uncertainty_std = round(resid_stds.get(target_sensor, 0.0), 4)

        return {
            "estimable": True,
            "method": "Topological Structural Causal Model (do-operator propagation)",
            "intervened_sensor": intervened_sensor,
            "target_sensor": target_sensor,
            "delta_percent": round(delta_percent, 2),
            "baseline_value": round(x_base, 4),
            "intervened_value": round(x_do, 4),
            "baseline_outcome": round(y_before, 4),
            "intervention_outcome": round(y_after, 4),
            "outcome_delta": round(y_delta, 4),
            "outcome_change_percent": round(y_pct, 2),
            "failure_risk_before": risk_before,
            "failure_risk_after": risk_after,
            "uncertainty_std": uncertainty_std,
            "confidence_note": (
                f"Model residual σ={uncertainty_std} on {len(work)} observations. "
                "Estimates assume structural linearity and no unmeasured confounders."
            ),
            "affected_downstream": affected_downstream,
            "causal_paths": [list(p) for p in nx.all_simple_paths(dag, intervened_sensor, target_sensor)],
        }
