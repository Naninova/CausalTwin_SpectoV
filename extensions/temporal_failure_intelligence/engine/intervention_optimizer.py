from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd

from extensions.temporal_failure_intelligence.engine.intervention_simulator import (
    InterventionSimulator,
)


DEFAULT_CONTROLLABLE_CONSTRAINTS: Dict[str, Dict[str, float]] = {
    "Motor_current": {"min_delta": -25.0, "max_delta": 25.0, "cost_weight": 1.0},
    "TP2": {"min_delta": -25.0, "max_delta": 25.0, "cost_weight": 1.2},
    "H1": {"min_delta": -20.0, "max_delta": 20.0, "cost_weight": 1.4},
    "DV_pressure": {"min_delta": -20.0, "max_delta": 20.0, "cost_weight": 1.5},
    "TP3": {"min_delta": -15.0, "max_delta": 15.0, "cost_weight": 1.8},
}


class InterventionOptimizer:
    """
    Minimal Intervention Intelligence:
    Searches feasible candidate interventions to find the smallest effective parameter change
    that achieves the engineer's target improvement under operational constraints.
    """

    def __init__(self) -> None:
        self.simulator = InterventionSimulator()

    def optimize(
        self,
        df: pd.DataFrame,
        causal_edges: List[Dict[str, Any]],
        target_sensor: str,
        target_improvement_percent: float,
        direction: str = "reduce",
        candidate_sensors: Optional[List[str]] = None,
        constraints: Optional[Dict[str, Dict[str, float]]] = None,
        baseline_state: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        if target_improvement_percent <= 0 or target_improvement_percent > 40:
            return {
                "feasible_found": False,
                "reason": "Target improvement percentage must be between 0% and 40%.",
                "candidates": [],
                "advisory_only": True,
            }

        eff_constraints = constraints or DEFAULT_CONTROLLABLE_CONSTRAINTS
        sensors_to_test = [
            s
            for s in (candidate_sensors or list(eff_constraints.keys()))
            if s != target_sensor and s in df.columns
        ]

        delta_grid = [-25, -20, -15, -10, -7, -5, -3, -1, 1, 3, 5, 7, 10, 15, 20, 25]
        evaluated: List[Dict[str, Any]] = []
        feasible: List[Dict[str, Any]] = []

        for sensor in sensors_to_test:
            c_rule = eff_constraints.get(
                sensor, {"min_delta": -25.0, "max_delta": 25.0, "cost_weight": 1.5}
            )
            min_d = c_rule.get("min_delta", -25.0)
            max_d = c_rule.get("max_delta", 25.0)
            cost_w = c_rule.get("cost_weight", 1.0)

            for d in delta_grid:
                if d < min_d or d > max_d:
                    continue
                sim = self.simulator.simulate(
                    df=df,
                    causal_edges=causal_edges,
                    intervened_sensor=sensor,
                    target_sensor=target_sensor,
                    delta_percent=float(d),
                    baseline_state=baseline_state,
                )
                if not sim.get("estimable"):
                    continue

                chg = float(sim["outcome_change_percent"])
                achieved_improvement = -chg if direction == "reduce" else chg
                achieved_rounded = round(achieved_improvement, 2)
                meets_target = achieved_rounded >= float(target_improvement_percent)
                weighted_cost = round(abs(float(d)) * cost_w, 3)

                entry = {
                    "sensor": sensor,
                    "delta_percent": float(d),
                    "achieved_improvement_percent": achieved_rounded,
                    "baseline_outcome": sim["baseline_outcome"],
                    "intervention_outcome": sim["intervention_outcome"],
                    "failure_risk_before": sim["failure_risk_before"],
                    "failure_risk_after": sim["failure_risk_after"],
                    "uncertainty_std": sim["uncertainty_std"],
                    "weighted_cost": weighted_cost,
                    "meets_target": meets_target,
                }
                evaluated.append(entry)
                if meets_target:
                    feasible.append(entry)

        if not feasible:
            best_partial = (
                max(evaluated, key=lambda x: x["achieved_improvement_percent"])
                if evaluated
                else None
            )
            return {
                "feasible_found": False,
                "target_sensor": target_sensor,
                "target_improvement_percent": target_improvement_percent,
                "direction": direction,
                "recommended": None,
                "best_partial_candidate": best_partial,
                "candidates": sorted(
                    evaluated, key=lambda x: x["achieved_improvement_percent"], reverse=True
                )[:12],
                "explanation": (
                    f"No feasible intervention within allowed parameter bounds achieved a "
                    f"{target_improvement_percent:.1f}% {direction} on '{target_sensor}'."
                ),
                "uncertainty_note": (
                    "Evaluates single-sensor interventions within operational bounds; does not guarantee global multi-variable optimality. "
                    "Adheres to structural causal paths and engineering bounds; no artificial target satisfaction."
                ),
                "advisory_only": True,
            }

        # Minimal Intervention: smallest weighted cost, tie-break by smaller |delta_percent|
        feasible.sort(key=lambda x: (x["weighted_cost"], abs(x["delta_percent"])))
        best = feasible[0]

        action_word = "Reducing" if best["delta_percent"] < 0 else "Increasing"
        explanation = (
            f"{action_word} '{best['sensor']}' by {abs(best['delta_percent']):.1f}% is the smallest "
            f"feasible intervention estimated to {direction} '{target_sensor}' by "
            f"{best['achieved_improvement_percent']:.2f}% (target >= {target_improvement_percent:.1f}%, "
            f"weighted operational cost={best['weighted_cost']})."
        )

        # Pick top representative alternatives (best per sensor) for comparison table
        by_sensor: Dict[str, Dict[str, Any]] = {}
        for item in sorted(evaluated, key=lambda x: (not x["meets_target"], x["weighted_cost"])):
            if item["sensor"] not in by_sensor:
                by_sensor[item["sensor"]] = item

        return {
            "feasible_found": True,
            "target_sensor": target_sensor,
            "target_improvement_percent": target_improvement_percent,
            "direction": direction,
            "recommended": best,
            "candidates": list(by_sensor.values()) + [f for f in feasible[1:6]],
            "explanation": explanation,
            "uncertainty_note": (
                f"Estimated residual uncertainty σ={best['uncertainty_std']}. "
                "Evaluates single-sensor interventions within operational bounds; does not guarantee global multi-variable optimality. "
                "Advisory recommendation only — requires engineer approval and never controls physical machinery."
            ),
            "advisory_only": True,
        }
