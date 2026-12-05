from __future__ import annotations

from typing import Any, Dict, List, Optional


# Reference operating bands derived from MetroPT-3 documentation & domain physics
DEFAULT_REFERENCE_RANGES: Dict[str, Dict[str, Any]] = {
    "TP2": {"low": -0.05, "high": 1.5, "unit": "bar", "note": "Compressor pressure (elevates when loaded)"},
    "TP3": {"low": 7.8, "high": 10.2, "unit": "bar", "note": "Pneumatic panel pressure"},
    "H1": {"low": 0.0, "high": 10.2, "unit": "bar", "note": "Cyclonic separator discharge drop"},
    "DV_pressure": {"low": -0.05, "high": 2.5, "unit": "bar", "note": "Air dryer tower pressure drop"},
    "Reservoirs": {"low": 7.8, "high": 10.2, "unit": "bar", "note": "Downstream reservoir pressure"},
    "Oil_temperature": {"low": 40.0, "high": 75.0, "unit": "°C", "note": "Compressor oil temperature"},
    "Motor_current": {"low": 0.0, "high": 9.5, "unit": "A", "note": "Three-phase motor current"},
}


class AnomalyExplainer:
    """Generates evidence-grounded explanations for anomalies without modifying baseline engines."""

    def explain(
        self,
        sensor_values: Dict[str, Any],
        timestamp: str,
        regime: Dict[str, Any],
        detected_anomaly: Optional[Dict[str, Any]] = None,
        reference_stats: Optional[Dict[str, Dict[str, Any]]] = None,
        gap_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        involved_sensors: List[Dict[str, Any]] = []
        missing_sensors: List[str] = []

        for sensor, ref_default in DEFAULT_REFERENCE_RANGES.items():
            val = sensor_values.get(sensor)
            if val is None:
                if sensor in sensor_values:
                    missing_sensors.append(sensor)
                continue
            try:
                obs = float(val)
            except (TypeError, ValueError):
                continue

            ref_stat = (reference_stats or {}).get(sensor) or {}
            ref_mean = ref_stat.get("normal_mean")
            ref_std = ref_stat.get("normal_std")
            low = ref_default["low"]
            high = ref_default["high"]

            deviation_desc = "within expected reference band"
            z_dev: Optional[float] = None
            out_of_band = False

            if ref_mean is not None and ref_std and float(ref_std) > 1e-6:
                z_dev = round((obs - float(ref_mean)) / float(ref_std), 2)
                if abs(z_dev) >= 2.0:
                    out_of_band = True
                    deviation_desc = f"{z_dev:+.2f}σ from baseline mean ({ref_mean})"
            elif obs < low or obs > high:
                out_of_band = True
                deviation_desc = f"outside reference [{low}, {high}] {ref_default['unit']}"

            involved_sensors.append(
                {
                    "sensor": sensor,
                    "observed_value": round(obs, 4),
                    "reference_band": f"[{low}, {high}] {ref_default['unit']}",
                    "reference_mean": ref_mean,
                    "z_deviation": z_dev,
                    "out_of_band": out_of_band,
                    "deviation_summary": deviation_desc,
                }
            )

        out_sensors = [s for s in involved_sensors if s["out_of_band"]]
        anomaly_score = (detected_anomaly or {}).get("anomaly_score")
        regime_label = regime.get("regime_label", "unknown")

        what_happened = (
            f"Unusual telemetry observed across {len(out_sensors)} out-of-band sensor(s): "
            + ", ".join(f"{s['sensor']} ({s['observed_value']})" for s in out_sensors[:4])
            if out_sensors
            else "Multivariate anomaly detected across combined sensor profile without single-sensor bound violation."
        )

        uncertainty_notes = [
            "Statistical anomaly flags do not confirm mechanical failure on their own.",
            f"Active operating regime classified as '{regime_label}' using heuristic thresholds.",
        ]
        if gap_seconds is not None and gap_seconds > 310:
            uncertainty_notes.append(
                f"Preceding timestamp gap of {gap_seconds:.1f}s (>310s) limits temporal continuity certainty."
            )
        if missing_sensors:
            uncertainty_notes.append(
                f"Missing readings for: {', '.join(missing_sensors)}."
            )

        return {
            "what_happened": what_happened,
            "when_it_happened": timestamp,
            "active_regime": regime_label,
            "anomaly_score": anomaly_score,
            "involved_sensors": involved_sensors,
            "out_of_band_sensors": [s["sensor"] for s in out_sensors],
            "missing_or_gap_info": {
                "missing_sensors": missing_sensors,
                "preceding_gap_seconds": gap_seconds,
                "has_large_gap": bool(gap_seconds is not None and gap_seconds > 310),
            },
            "uncertainty": uncertainty_notes,
        }
