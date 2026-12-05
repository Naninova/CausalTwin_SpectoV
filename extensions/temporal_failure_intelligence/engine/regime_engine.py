from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


class RegimeEngine:
    """Adaptive operating-regime classification with uncertainty and data-quality reporting."""

    def classify_snapshot(
        self,
        sensor_values: Dict[str, Any],
        timestamp: str,
        previous_values: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        motor = self._to_float(sensor_values.get("Motor_current"))
        tp2 = self._to_float(sensor_values.get("TP2"))
        tp3 = self._to_float(sensor_values.get("TP3"))
        comp = self._to_float(sensor_values.get("COMP"))
        oil_temp = self._to_float(sensor_values.get("Oil_temperature"))

        missing = [
            k
            for k in ["Motor_current", "TP2", "TP3", "Oil_temperature"]
            if self._to_float(sensor_values.get(k)) is None
        ]

        evidence: List[str] = []
        regime_label = "unknown"
        confidence_note = "Statistical classification from available telemetry; not a verified physical machine state."

        if motor is None and tp2 is None and tp3 is None:
            regime_label = "unknown"
            evidence.append("Core electrical and pressure signals are missing.")
        else:
            prev_motor = self._to_float((previous_values or {}).get("Motor_current"))
            motor_delta = abs(motor - prev_motor) if (motor is not None and prev_motor is not None) else 0.0

            if motor_delta >= 2.2:
                regime_label = "transition_state"
                evidence.append(f"Motor_current shifted rapidly by {motor_delta:.2f} A between observations.")
            elif motor is not None and motor < 1.5 and (comp is None or comp >= 0.5):
                regime_label = "idle"
                evidence.append(f"Motor_current={motor:.2f} A (< 1.5 A) indicates off/idle compressor state.")
            elif motor is not None and motor >= 6.0:
                regime_label = "high_load"
                evidence.append(f"Motor_current={motor:.2f} A (>= 6.0 A) indicates compressor operating under load.")
            elif motor is not None and 1.5 <= motor < 6.0:
                regime_label = "normal_operation"
                evidence.append(f"Motor_current={motor:.2f} A (1.5–6.0 A) aligns with offloaded/steady operation.")
            elif tp3 is not None and tp3 >= 8.0:
                regime_label = "normal_operation"
                evidence.append(f"TP3={tp3:.2f} bar indicates pressurized pneumatic panel.")

        if tp2 is not None:
            evidence.append(f"Observed TP2={tp2:.3f} bar.")
        if oil_temp is not None:
            evidence.append(f"Observed Oil_temperature={oil_temp:.2f} °C.")

        return {
            "regime_label": regime_label,
            "start_timestamp": timestamp,
            "end_timestamp": timestamp,
            "sensor_summary": {
                k: sensor_values.get(k)
                for k in ["Motor_current", "TP2", "TP3", "Oil_temperature", "COMP"]
                if k in sensor_values
            },
            "classification_method": "domain_threshold_and_delta_heuristic",
            "supporting_evidence": evidence,
            "confidence_note": confidence_note,
            "data_quality": {
                "missing_core_sensors": missing,
                "completeness_ratio": round((4 - len(missing)) / 4.0, 2),
            },
        }

    def detect_regimes_in_dataframe(
        self,
        df: pd.DataFrame,
        dataset_ref: str,
        timestamp_col: Optional[str] = "timestamp",
        max_segments: int = 12,
    ) -> List[Dict[str, Any]]:
        if df.empty:
            return []

        work = df.copy()
        labels: List[str] = []
        prev_row: Optional[Dict[str, Any]] = None
        for _, row in work.iterrows():
            snap = row.to_dict()
            res = self.classify_snapshot(
                snap,
                timestamp=str(snap.get(timestamp_col)) if timestamp_col and timestamp_col in snap else "unknown",
                previous_values=prev_row,
            )
            labels.append(res["regime_label"])
            prev_row = snap

        work["_regime"] = labels
        segments: List[Dict[str, Any]] = []
        cur_label = labels[0]
        start_idx = 0

        for idx in range(1, len(labels) + 1):
            if idx == len(labels) or labels[idx] != cur_label:
                seg_df = work.iloc[start_idx:idx]
                ts_start = (
                    str(seg_df.iloc[0][timestamp_col])
                    if timestamp_col and timestamp_col in seg_df.columns
                    else f"Row {start_idx}"
                )
                ts_end = (
                    str(seg_df.iloc[-1][timestamp_col])
                    if timestamp_col and timestamp_col in seg_df.columns
                    else f"Row {idx - 1}"
                )
                num_cols = [
                    c for c in ["TP2", "TP3", "H1", "Reservoirs", "Oil_temperature", "Motor_current"]
                    if c in seg_df.columns
                ]
                sensor_summary = {}
                for c in num_cols:
                    vals = pd.to_numeric(seg_df[c], errors="coerce").dropna()
                    if not vals.empty:
                        sensor_summary[c] = {
                            "mean": round(float(vals.mean()), 4),
                            "min": round(float(vals.min()), 4),
                            "max": round(float(vals.max()), 4),
                        }
                segments.append(
                    {
                        "dataset_ref": dataset_ref,
                        "regime_label": cur_label,
                        "start_timestamp": ts_start,
                        "end_timestamp": ts_end,
                        "sensor_summary": sensor_summary,
                        "classification_method": "domain_threshold_and_delta_heuristic",
                        "supporting_evidence": [
                            f"Segment covers {len(seg_df)} sequential observations classified as '{cur_label}'."
                        ],
                        "confidence_note": "Statistical/rule-based regime segmentation; requires domain validation.",
                        "data_quality": {
                            "row_count": int(len(seg_df)),
                            "missing_cells": int(seg_df[num_cols].isna().sum().sum()) if num_cols else 0,
                        },
                    }
                )
                if idx < len(labels):
                    cur_label = labels[idx]
                    start_idx = idx

        return segments[:max_segments]

    @staticmethod
    def _to_float(val: Any) -> Optional[float]:
        if val is None:
            return None
        try:
            f = float(val)
            return None if np.isnan(f) or np.isinf(f) else f
        except (TypeError, ValueError):
            return None
