from __future__ import annotations

from typing import Any, Dict, List, Optional


class HypothesisEngine:
    """Generates competing, deterministically scored failure hypotheses without double-counting."""

    def generate(
        self,
        sensor_values: Dict[str, Any],
        regime: Dict[str, Any],
        explanation: Dict[str, Any],
        similar_incidents: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        tp2 = self._num(sensor_values.get("TP2"))
        tp3 = self._num(sensor_values.get("TP3"))
        h1 = self._num(sensor_values.get("H1"))
        reservoirs = self._num(sensor_values.get("Reservoirs"))
        oil_temp = self._num(sensor_values.get("Oil_temperature"))
        motor = self._num(sensor_values.get("Motor_current"))

        # Deduplicate TP3 and Reservoirs (known r ~= +1.0000 collinear pair) into a single pressure-panel group
        panel_pressure = tp3 if tp3 is not None else reservoirs
        sim_score = max(
            [float(i.get("overall_similarity", 0.0)) for i in (similar_incidents or [])],
            default=0.0,
        )
        regime_label = regime.get("regime_label", "unknown")
        has_gap = bool((explanation.get("missing_or_gap_info") or {}).get("has_large_gap"))
        completeness = float((regime.get("data_quality") or {}).get("completeness_ratio", 1.0))

        hypotheses: List[Dict[str, Any]] = []

        # 1. Air leakage hypothesis
        if panel_pressure is not None or tp2 is not None:
            sup, con, miss = [], [], []
            if panel_pressure is not None and panel_pressure < 8.2:
                sup.append(f"Downstream/panel pressure dropped to {panel_pressure:.2f} bar (< 8.2 bar).")
            else:
                con.append(
                    f"Panel/reservoir pressure ({panel_pressure:.2f} bar) remains >= 8.2 bar."
                    if panel_pressure is not None
                    else "Panel pressure unavailable."
                )
            if tp2 is not None and tp2 > 1.5 and motor is not None and motor >= 5.5:
                sup.append(f"Compressor loaded (TP2={tp2:.2f} bar, Motor_current={motor:.2f} A) without proportional pressure retention.")
            elif tp2 is not None and tp2 < 0.5:
                con.append(f"TP2={tp2:.2f} bar indicates compressor is not actively building load pressure.")
            if not sensor_values.get("Caudal_impulses"):
                miss.append("Airflow pulse signal (Caudal_impulses) not confirmed in snapshot.")

            hypotheses.append(
                self._score_hypothesis(
                    category="air_leakage",
                    title="Possible Air Leakage in Pneumatic Circuit",
                    description="Candidate explanation where downstream pressure drops or fails to recover despite compressor activity.",
                    expected={"TP3/Reservoirs": "< 8.2 bar or slow recovery", "Motor_current": "elevated duty cycle"},
                    observed={"TP3/Reservoirs": panel_pressure, "TP2": tp2, "Motor_current": motor},
                    supporting=sup,
                    contradicting=con,
                    missing=miss,
                    historical_similarity=sim_score,
                    completeness=completeness,
                    has_gap=has_gap,
                    verification="Inspect air-dryer towers, pneumatic couplings, and pressure retention during offloaded hold.",
                )
            )

        # 2. Pressure-system abnormality (e.g. abnormal TP2/H1 differential)
        if tp2 is not None or h1 is not None:
            sup, con, miss = [], [], []
            if tp2 is not None and tp2 > 2.0:
                sup.append(f"TP2 compressor pressure elevated at {tp2:.2f} bar.")
            if h1 is not None and h1 < 2.0 and (panel_pressure or 0) > 7.5:
                sup.append(f"H1 separator pressure low ({h1:.2f} bar) relative to panel pressure.")
            if not sup:
                con.append("TP2 and H1 readings do not show severe differential divergence.")
            miss.append("Physical valve position confirmation (DV_eletric / COMP visual check).")
            hypotheses.append(
                self._score_hypothesis(
                    category="pressure_system_abnormality",
                    title="Pressure-System Regulation Abnormality",
                    description="Candidate explanation involving abnormal pressure distribution across compressor, separator (H1), and panel.",
                    expected={"TP2": "elevated or oscillating", "H1": "inverse response to TP2"},
                    observed={"TP2": tp2, "H1": h1, "TP3": tp3},
                    supporting=sup,
                    contradicting=con,
                    missing=miss,
                    historical_similarity=sim_score * 0.85,
                    completeness=completeness,
                    has_gap=has_gap,
                    verification="Inspect cyclonic separator filter discharge and outlet valve actuation.",
                )
            )

        # 3. Sensor malfunction hypothesis
        sup, con, miss = [], [], []
        if tp3 is not None and reservoirs is not None and abs(tp3 - reservoirs) > 0.35:
            sup.append(f"TP3 ({tp3:.2f}) and Reservoirs ({reservoirs:.2f}) diverged by {abs(tp3 - reservoirs):.2f} bar despite normal collinearity.")
        else:
            con.append("Redundant pressure channels (TP3 & Reservoirs) remain consistent.")
        out_count = len(explanation.get("out_of_band_sensors") or [])
        if out_count == 1:
            sup.append("Single isolated sensor shifted without corroborating physical shift in related channels.")
        elif out_count >= 2:
            con.append(f"Multiple correlated sensors ({out_count}) shifted together, reducing single-sensor fault likelihood.")
        miss.append("Calibration log and zero-point bench test for suspected transducer.")
        hypotheses.append(
            self._score_hypothesis(
                category="sensor_malfunction",
                title="Sensor Drift or Transducer Malfunction",
                description="Candidate explanation where an individual sensor exhibits drift, spike, or stuck-value behaviour.",
                expected={"Redundant channels": "divergent single-channel jump"},
                observed={"out_of_band_count": out_count, "TP3": tp3, "Reservoirs": reservoirs},
                supporting=sup,
                contradicting=con,
                missing=miss,
                historical_similarity=sim_score * 0.5,
                completeness=completeness,
                has_gap=has_gap,
                verification="Verify transducer wiring, zero-offset calibration, and compare against redundant gauges.",
            )
        )

        # 4. Electrical / motor behaviour abnormality
        if motor is not None:
            sup, con, miss = [], [], []
            if motor > 8.5:
                sup.append(f"Motor_current spike observed at {motor:.2f} A (> 8.5 A).")
            elif motor < 0.2 and (tp2 or 0) > 1.0:
                sup.append("Motor_current near zero while compressor pressure remains elevated.")
            else:
                con.append(f"Motor_current ({motor:.2f} A) is within standard 0–8.5 A operating envelope.")
            miss.append("Three-phase balance and voltage ripple measurements (not in MetroPT-3 telemetry).")
            hypotheses.append(
                self._score_hypothesis(
                    category="electrical_behaviour_abnormality",
                    title="Electrical / Motor Load Abnormality",
                    description="Candidate explanation involving abnormal motor current draw, start-up surge, or phase load shift.",
                    expected={"Motor_current": "> 8.5 A or mismatched with load state"},
                    observed={"Motor_current": motor, "regime": regime_label},
                    supporting=sup,
                    contradicting=con,
                    missing=miss,
                    historical_similarity=sim_score * 0.7,
                    completeness=completeness,
                    has_gap=has_gap,
                    verification="Inspect motor contactor, starter relay, and three-phase current draw under load.",
                )
            )

        # 5. Temperature-related abnormality
        if oil_temp is not None:
            sup, con, miss = [], [], []
            if oil_temp > 72.0:
                sup.append(f"Oil_temperature elevated at {oil_temp:.2f} °C (> 72 °C).")
            elif oil_temp < 38.0:
                sup.append(f"Oil_temperature unusually low at {oil_temp:.2f} °C.")
            else:
                con.append(f"Oil_temperature ({oil_temp:.2f} °C) is within normal 40–72 °C thermal band.")
            miss.append("Ambient temperature and cooling fan airflow rate.")
            hypotheses.append(
                self._score_hypothesis(
                    category="temperature_related_abnormality",
                    title="Thermal / Oil Cooling Abnormality",
                    description="Candidate explanation involving elevated oil temperature from sustained load, lubrication issue, or cooling restriction.",
                    expected={"Oil_temperature": "> 72 °C"},
                    observed={"Oil_temperature": oil_temp, "Motor_current": motor},
                    supporting=sup,
                    contradicting=con,
                    missing=miss,
                    historical_similarity=sim_score * 0.75,
                    completeness=completeness,
                    has_gap=has_gap,
                    verification="Check Oil_level signal, oil cooler fins, and thermal bypass valve.",
                )
            )

        # 6. Operating-regime change
        sup, con, miss = [], [], []
        if regime_label in ("transition_state", "high_load", "idle"):
            sup.append(f"Active regime '{regime_label}' can shift baseline sensor distributions without hardware fault.")
        else:
            con.append(f"Regime classified as '{regime_label}', not a rapid transition.")
        miss.append("Train operational schedule / external demand context.")
        hypotheses.append(
            self._score_hypothesis(
                category="operating_regime_change",
                title="Normal Operating-Regime Transition",
                description="Candidate explanation where apparent anomaly reflects a legitimate load/offload state transition.",
                expected={"Regime": "transition_state or load shift"},
                observed={"regime_label": regime_label, "Motor_current": motor},
                supporting=sup,
                contradicting=con,
                missing=miss,
                historical_similarity=sim_score * 0.6,
                completeness=completeness,
                has_gap=has_gap,
                verification="Compare timestamp against compressor start/stop duty cycle.",
            )
        )

        hypotheses.sort(key=lambda h: h["heuristic_score"], reverse=True)
        return hypotheses

    def _score_hypothesis(
        self,
        category: str,
        title: str,
        description: str,
        expected: Dict[str, Any],
        observed: Dict[str, Any],
        supporting: List[str],
        contradicting: List[str],
        missing: List[str],
        historical_similarity: float,
        completeness: float,
        has_gap: bool,
        verification: str,
    ) -> Dict[str, Any]:
        sup_score = min(0.65, 0.25 * len(supporting))
        con_penalty = min(0.45, 0.18 * len(contradicting))
        temporal_consistency = 0.65 if has_gap else 0.90
        evidence_quality = round(max(0.2, completeness * (0.85 if has_gap else 1.0)), 3)

        raw = sup_score - con_penalty + (0.20 * historical_similarity) + (0.15 * evidence_quality)
        heuristic = round(max(0.05, min(0.95, raw)), 3)

        explanation = (
            f"Deterministic heuristic score {heuristic:.3f} (NOT a calibrated probability): "
            f"{len(supporting)} supporting, {len(contradicting)} contradicting, {len(missing)} missing item(s); "
            f"temporal_consistency={temporal_consistency:.2f}, historical_sim={historical_similarity:.2f}."
        )
        return {
            "category": category,
            "title": title,
            "description": description,
            "expected_behaviour": expected,
            "observed_behaviour": observed,
            "supporting_evidence": supporting,
            "contradicting_evidence": contradicting,
            "missing_evidence": missing,
            "temporal_consistency": temporal_consistency,
            "historical_similarity": round(historical_similarity, 3),
            "evidence_quality": evidence_quality,
            "heuristic_score": heuristic,
            "score_explanation": explanation,
            "suggested_verification": verification,
        }

    @staticmethod
    def _num(val: Any) -> Optional[float]:
        if val is None:
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            return None
