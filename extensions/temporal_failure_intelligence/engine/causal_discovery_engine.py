from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import networkx as nx
import numpy as np
import pandas as pd
from scipy import stats


CORE_SENSORS = [
    "TP2",
    "TP3",
    "H1",
    "DV_pressure",
    "Reservoirs",
    "Oil_temperature",
    "Motor_current",
]


class CausalDiscoveryEngine:
    """
    Time-lagged conditional independence + VAR/Granger-style causal discovery engine.
    Distinguishes contemporaneous correlation, predictive dependency, and candidate causal evidence.
    """

    def discover(
        self,
        df: pd.DataFrame,
        sensors: Optional[List[str]] = None,
        max_lag: int = 3,
        alpha: float = 0.05,
        min_partial_r: float = 0.08,
        regime_filter: str = "all",
    ) -> Dict[str, Any]:
        selected = [
            s
            for s in (sensors or CORE_SENSORS)
            if s in df.columns and pd.api.types.is_numeric_dtype(df[s])
        ]
        if len(selected) < 2:
            selected = [
                c
                for c in df.select_dtypes(include=[np.number]).columns
                if not str(c).lower().startswith("unnamed")
            ][:7]

        if len(selected) < 2:
            return {
                "status": "insufficient_data",
                "reason": "At least 2 numeric sensor columns are required for causal discovery.",
                "nodes": [],
                "edges": [],
                "sample_count": int(len(df)),
            }

        work = df[selected].apply(pd.to_numeric, errors="coerce").dropna().reset_index(drop=True)

        # Optional operating-regime filtering based on Motor_current thresholds
        if regime_filter != "all" and "Motor_current" in work.columns:
            if regime_filter == "idle":
                work = work[work["Motor_current"] < 1.5].reset_index(drop=True)
            elif regime_filter == "normal_operation":
                work = work[(work["Motor_current"] >= 1.5) & (work["Motor_current"] < 6.0)].reset_index(drop=True)
            elif regime_filter == "high_load":
                work = work[work["Motor_current"] >= 6.0].reset_index(drop=True)

        n_obs = len(work)
        if n_obs < max_lag + 25:
            return {
                "status": "insufficient_data",
                "reason": (
                    f"Only {n_obs} valid observations available (regime='{regime_filter}'); "
                    f"at least {max_lag + 25} sequential observations are required."
                ),
                "nodes": [{"id": s, "label": s} for s in selected],
                "edges": [],
                "sample_count": int(n_obs),
                "regime_filter": regime_filter,
            }

        # Filter out near-constant columns that cause singular matrices
        active_sensors = [s for s in selected if float(work[s].std(ddof=0)) > 1e-7]
        if len(active_sensors) < 2:
            return {
                "status": "insufficient_data",
                "reason": "Fewer than 2 sensors exhibit non-zero variance in the selected window.",
                "nodes": [{"id": s, "label": s} for s in selected],
                "edges": [],
                "sample_count": int(n_obs),
                "regime_filter": regime_filter,
            }

        # Standardize for numerically stable lagged regression & partial correlation
        scaled = (work[active_sensors] - work[active_sensors].mean()) / work[active_sensors].std(ddof=0)
        corr_mat = scaled.corr(method="pearson")

        edges: List[Dict[str, Any]] = []
        dag_check = nx.DiGraph()
        for s in active_sensors:
            dag_check.add_node(s)

        # Evaluate time-lagged conditional independence (PCMCI-inspired conditioning + Granger OLS t-test)
        for target in active_sensors:
            y = scaled[target].iloc[max_lag:].to_numpy(dtype=np.float64)
            # Own lags of target (autoregressive baseline)
            own_lags = [
                scaled[target].iloc[max_lag - k : n_obs - k].to_numpy(dtype=np.float64)
                for k in range(1, max_lag + 1)
            ]

            for source in active_sensors:
                if source == target:
                    continue

                # Confounders: lag-1 of other sensors (excluding source & target) to control indirect paths
                confounders = [
                    scaled[c].iloc[max_lag - 1 : n_obs - 1].to_numpy(dtype=np.float64)
                    for c in active_sensors
                    if c not in (source, target)
                ]

                best_edge: Optional[Dict[str, Any]] = None
                for lag in range(1, max_lag + 1):
                    x_lag = scaled[source].iloc[max_lag - lag : n_obs - lag].to_numpy(dtype=np.float64)
                    design_cols = own_lags + confounders + [x_lag]
                    X = np.column_stack([np.ones(len(y))] + design_cols)

                    # OLS fit & residual standard error for x_lag coefficient
                    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
                    resid = y - X @ beta
                    dof = max(1, len(y) - X.shape[1])
                    mse = float(np.sum(resid ** 2)) / dof
                    try:
                        cov = mse * np.linalg.pinv(X.T @ X)
                        se = math.sqrt(max(1e-12, float(cov[-1, -1])))
                    except Exception:
                        se = 1.0

                    t_stat = float(beta[-1]) / se
                    p_val = float(2.0 * stats.t.sf(abs(t_stat), df=dof))
                    p_display = "< 1e-6" if p_val < 1e-6 else f"{p_val:.6f}"

                    # Partial correlation r(x_lag, y | Z) where Z = own_lags + confounders
                    Z = np.column_stack([np.ones(len(y))] + own_lags + confounders)
                    bz_y, _, _, _ = np.linalg.lstsq(Z, y, rcond=None)
                    bz_x, _, _, _ = np.linalg.lstsq(Z, x_lag, rcond=None)
                    ry = y - Z @ bz_y
                    rx = x_lag - Z @ bz_x
                    denom = math.sqrt(float(np.sum(ry ** 2) * np.sum(rx ** 2)))
                    partial_r = float(np.sum(ry * rx) / denom) if denom > 1e-12 else 0.0

                    if p_val < alpha and abs(partial_r) >= min_partial_r:
                        cand = {
                            "source": source,
                            "target": target,
                            "lag": lag,
                            "effect_size": round(float(beta[-1]), 4),
                            "partial_r": round(partial_r, 4),
                            "p_value": float(f"{p_val:.4e}"),
                            "p_value_display": p_display,
                            "contemporaneous_r": round(float(corr_mat.loc[source, target]), 4),
                            "relationship_tier": "candidate_causal",
                            "confidence_label": (
                                "high" if p_val < 0.001 and abs(partial_r) >= 0.20 else "moderate"
                            ),
                            "supporting_evidence": (
                                f"Lagged {source}(t-{lag}) → {target}(t) survived conditioning on "
                                f"target lags and {len(confounders)} confounder(s): "
                                f"partial_r={partial_r:+.3f}, p={p_val:.2e}."
                            ),
                        }
                        if best_edge is None or abs(cand["partial_r"]) > abs(best_edge["partial_r"]):
                            best_edge = cand

                if best_edge:
                    # Keep DAG acyclic if reverse edge already stronger
                    if dag_check.has_edge(target, source):
                        rev = next(
                            (e for e in edges if e["source"] == target and e["target"] == source),
                            None,
                        )
                        if rev and abs(rev["partial_r"]) >= abs(best_edge["partial_r"]):
                            best_edge["relationship_tier"] = "predictive_dependency"
                            edges.append(best_edge)
                            continue
                    dag_check.add_edge(source, target)
                    if not nx.is_directed_acyclic_graph(dag_check):
                        dag_check.remove_edge(source, target)
                        best_edge["relationship_tier"] = "predictive_dependency"
                    edges.append(best_edge)

        edges.sort(key=lambda e: abs(e["partial_r"]), reverse=True)

        # Circular deterministic layout for UI rendering
        n_nodes = len(active_sensors)
        nodes = []
        for idx, s in enumerate(active_sensors):
            angle = (2.0 * math.pi * idx) / max(1, n_nodes) - (math.pi / 2.0)
            nodes.append(
                {
                    "id": s,
                    "label": s,
                    "x": round(460.0 + 300.0 * math.cos(angle), 2),
                    "y": round(260.0 + 180.0 * math.sin(angle), 2),
                    "mean": round(float(work[s].mean()), 4),
                    "std": round(float(work[s].std(ddof=0)), 4),
                }
            )

        return {
            "status": "completed",
            "method": "Lagged Conditional Independence + VAR/Granger Conditioning",
            "regime_filter": regime_filter,
            "max_lag": max_lag,
            "alpha": alpha,
            "sample_count": int(n_obs),
            "nodes": nodes,
            "edges": edges,
            "candidate_causal_count": sum(1 for e in edges if e["relationship_tier"] == "candidate_causal"),
            "assumptions": [
                "Causal sufficiency: assumes no unmeasured external confounder drives both sensors simultaneously.",
                "Temporal ordering: cause precedes effect by 1 to max_lag observation steps.",
                "Linearity & stationarity within the selected operating regime.",
            ],
            "limitations": [
                "Discovered edges are candidate causal hypotheses from observational telemetry, not proven physical causality.",
                "Collinear sensors (e.g., TP3 and Reservoirs) can mask individual direct effects.",
                "Irregular timestamp gaps may distort fixed-row lag interpretations.",
            ],
        }
