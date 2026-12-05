from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from backend.core.exceptions import AppError
from backend.database.repositories import SimulationRepository
from backend.services.analysis_service import _clean_float, resolve_dataset_and_columns


def run_predictive_simulation(
    db_path: str,
    dataset_id: str,
    target_sensor: str = "Oil_temperature",
    feature_sensors: Optional[List[str]] = None,
    horizon_rows: int = 30,
    gap_threshold_seconds: int = 310,
    n_estimators: int = 80,
    max_rows: int = 50000,
    scenario_inputs: Optional[Dict[str, float]] = None,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Chronological Random Forest horizon predictor with timestamp-gap filtering."""
    features = list(dict.fromkeys(feature_sensors or ["Motor_current", target_sensor]))
    if target_sensor not in features:
        features.append(target_sensor)

    ds, csv_path, ts_col, resolved = resolve_dataset_and_columns(
        db_path, dataset_id, features, project_id
    )

    usecols = list(dict.fromkeys(([ts_col] if ts_col else []) + resolved))
    df = pd.read_csv(csv_path, usecols=usecols, nrows=max_rows, low_memory=False)
    for col in resolved:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    if ts_col and ts_col in df.columns:
        df["_ts"] = pd.to_datetime(df[ts_col], errors="coerce")
        df = df.dropna(subset=resolved + ["_ts"]).reset_index(drop=True)
    else:
        df = df.dropna(subset=resolved).reset_index(drop=True)

    if len(df) <= horizon_rows + 25:
        raise AppError(
            f"Dataset has {len(df)} valid rows, which is insufficient for a {horizon_rows}-row prediction horizon.",
            status_code=400,
            code="INSUFFICIENT_SIMULATION_DATA",
        )

    # Construct chronological (X[i], y[i + horizon]) pairs while excluding timestamp gaps > threshold
    X_rows: List[List[float]] = []
    y_vals: List[float] = []
    persistence_vals: List[float] = []
    pair_timestamps: List[str] = []
    excluded_gap_pairs = 0

    feature_matrix = df[resolved].to_numpy(dtype=np.float64)
    target_series = df[target_sensor].to_numpy(dtype=np.float64)
    has_ts = "_ts" in df.columns
    ts_values = df["_ts"].to_numpy() if has_ts else None

    max_i = len(df) - horizon_rows
    for i in range(max_i):
        if has_ts and ts_values is not None:
            dt_ns = ts_values[i + horizon_rows] - ts_values[i]
            dt_sec = float(pd.Timedelta(dt_ns).total_seconds())
            if dt_sec < 0 or dt_sec > gap_threshold_seconds:
                excluded_gap_pairs += 1
                continue
            pair_timestamps.append(pd.Timestamp(ts_values[i + horizon_rows]).isoformat())
        else:
            pair_timestamps.append(f"Row {i + horizon_rows}")

        X_rows.append(feature_matrix[i].tolist())
        y_vals.append(float(target_series[i + horizon_rows]))
        persistence_vals.append(float(target_series[i]))

    if len(X_rows) < 25:
        raise AppError(
            f"Only {len(X_rows)} valid pairs remained after excluding {excluded_gap_pairs} gap-violating pairs (>{gap_threshold_seconds}s). Minimum 25 pairs required.",
            status_code=400,
            code="INSUFFICIENT_VALID_PAIRS",
        )

    X_arr = np.asarray(X_rows, dtype=np.float64)
    y_arr = np.asarray(y_vals, dtype=np.float64)
    pers_arr = np.asarray(persistence_vals, dtype=np.float64)

    # Strict chronological 80/20 split (no shuffling, no future leakage)
    split_idx = max(15, int(len(X_arr) * 0.8))
    if split_idx >= len(X_arr) - 5:
        split_idx = len(X_arr) - 5

    X_train, X_test = X_arr[:split_idx], X_arr[split_idx:]
    y_train, y_test = y_arr[:split_idx], y_arr[split_idx:]
    pers_test = pers_arr[split_idx:]
    ts_test = pair_timestamps[split_idx:]

    rf = RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=12,
        random_state=42,
        n_jobs=-1,
    )
    rf.fit(X_train, y_train)
    y_pred = rf.predict(X_test)

    mae = float(mean_absolute_error(y_test, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_test, y_pred)))
    r2 = float(r2_score(y_test, y_pred)) if len(y_test) > 1 else 0.0
    pers_mae = float(mean_absolute_error(y_test, pers_test))
    mae_improvement = (
        ((pers_mae - mae) / pers_mae) * 100.0 if pers_mae > 1e-9 else 0.0
    )

    # Latest observed inputs as baseline scenario
    latest_row = df.iloc[-1]
    baseline_inputs: Dict[str, float] = {
        col: float(round(float(latest_row[col]), 4)) for col in resolved
    }
    effective_scenario: Dict[str, float] = {
        col: float(scenario_inputs[col]) if (scenario_inputs and col in scenario_inputs) else baseline_inputs[col]
        for col in resolved
    }

    x_base = np.array([[baseline_inputs[c] for c in resolved]], dtype=np.float64)
    x_scen = np.array([[effective_scenario[c] for c in resolved]], dtype=np.float64)
    baseline_pred = float(rf.predict(x_base)[0])
    scenario_pred = float(rf.predict(x_scen)[0])
    pred_diff = scenario_pred - baseline_pred

    # Downsampled evaluation series (<= 150 points) for Actual vs Predicted & Error charts
    step = max(1, len(y_test) // 150)
    eval_series: List[Dict[str, Any]] = []
    for k in range(0, len(y_test), step):
        actual = float(y_test[k])
        predicted = float(y_pred[k])
        persistence = float(pers_test[k])
        eval_series.append(
            {
                "index": k,
                "timestamp": ts_test[k],
                "actual": round(actual, 4),
                "predicted": round(predicted, 4),
                "persistence": round(persistence, 4),
                "error": round(predicted - actual, 4),
            }
        )

    # Recent historical tail (last 80 points)
    hist_tail_df = df.tail(80)
    historical_tail = [
        {
            "index": idx,
            "timestamp": row["_ts"].isoformat() if has_ts else f"Row {idx}",
            "value": _clean_float(row[target_sensor]),
        }
        for idx, (_, row) in enumerate(hist_tail_df.iterrows())
    ]

    dataset_total_rows = ds.get("row_count")
    metrics_payload: Dict[str, Any] = {
        "model": "RandomForestRegressor",
        "n_estimators": n_estimators,
        "evaluation_split": "Chronological 80% train / 20% test (no shuffling)",
        "evaluated_pairs": int(len(X_arr)),
        "train_pairs": int(len(X_train)),
        "test_pairs": int(len(X_test)),
        "excluded_gap_pairs": int(excluded_gap_pairs),
        "gap_threshold_seconds": gap_threshold_seconds,
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "persistence_mae": round(pers_mae, 4),
        "mae_improvement_percent": round(mae_improvement, 2),
        "baseline_inputs": baseline_inputs,
        "prediction_difference": round(pred_diff, 4),
        "historical_tail": historical_tail,
        "evaluation_series": eval_series,
        "subset_note": (
            f"Trained and evaluated chronologically on first {len(df):,} valid rows"
            + (f" of {dataset_total_rows:,} total." if dataset_total_rows else ".")
        ),
        "scientific_limitations": [
            "Scenario predictions estimate historical statistical associations and are NOT causal interventions.",
            "Changing an input (e.g., Motor_current) in this simulator is NOT proven to cause the predicted output change.",
            "Point estimates do not represent calibrated probabilistic confidence intervals.",
        ],
    }

    saved = SimulationRepository(db_path).save(
        dataset_id=dataset_id,
        project_id=project_id,
        target_sensor=target_sensor,
        feature_sensors=resolved,
        horizon_rows=horizon_rows,
        scenario_inputs=effective_scenario,
        baseline_prediction=round(baseline_pred, 4),
        scenario_prediction=round(scenario_pred, 4),
        metrics=metrics_payload,
    )
    return saved
