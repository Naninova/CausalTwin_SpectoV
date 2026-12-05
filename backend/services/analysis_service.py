from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from backend.core.exceptions import AppError
from backend.database.repositories import (
    AnalysisRepository,
    ColumnMappingRepository,
    DatasetRepository,
    ProjectRepository,
)


def _clean_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 6)
    except (TypeError, ValueError):
        return None


def resolve_dataset_and_columns(
    db_path: str,
    dataset_id: str,
    requested_sensors: List[str],
    project_id: Optional[str] = None,
) -> Tuple[Dict[str, Any], Path, Optional[str], List[str]]:
    ds = DatasetRepository(db_path).get(dataset_id)
    if not ds:
        raise AppError("Dataset not found.", status_code=404, code="DATASET_NOT_FOUND")
    if project_id:
        proj = ProjectRepository(db_path).get(project_id)
        if not proj:
            raise AppError("Project not found.", status_code=404, code="PROJECT_NOT_FOUND")

    csv_path = Path(ds["stored_path"])
    if not csv_path.exists():
        raise AppError("Dataset file missing on disk.", status_code=404, code="SOURCE_FILE_MISSING")

    mapping = ColumnMappingRepository(db_path).get_by_dataset(dataset_id)
    header_df = pd.read_csv(csv_path, nrows=5)
    available_cols = [str(c) for c in header_df.columns]

    ts_col: Optional[str] = None
    if mapping and mapping.get("timestamp_column") in available_cols:
        ts_col = mapping["timestamp_column"]
    elif "timestamp" in available_cols:
        ts_col = "timestamp"

    if requested_sensors:
        missing = [s for s in requested_sensors if s not in available_cols]
        if missing:
            raise AppError(
                f"Requested sensor column(s) not found in dataset: {', '.join(missing)}.",
                status_code=400,
                code="INVALID_SENSOR_SELECTION",
            )
        sensors = requested_sensors
    else:
        mapped_sensors = [
            v for v in (mapping or {}).get("sensor_mappings", {}).values()
            if v in available_cols
        ]
        if mapped_sensors:
            sensors = list(dict.fromkeys(mapped_sensors))
        else:
            sensors = [
                c
                for c in available_cols
                if c != ts_col
                and not c.lower().startswith("unnamed")
                and pd.api.types.is_numeric_dtype(header_df[c])
            ]

    if not sensors:
        raise AppError(
            "No numeric sensor columns could be resolved for analysis.",
            status_code=400,
            code="NO_NUMERIC_SENSORS",
        )

    return ds, csv_path, ts_col, sensors


def run_anomaly_detection(
    db_path: str,
    dataset_id: str,
    sensors: List[str],
    contamination: float = 0.02,
    n_estimators: int = 100,
    random_state: int = 42,
    max_rows: int = 50000,
    project_id: Optional[str] = None,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> Dict[str, Any]:
    ds, csv_path, ts_col, selected_sensors = resolve_dataset_and_columns(
        db_path, dataset_id, sensors, project_id
    )

    analysis_repo = AnalysisRepository(db_path)
    run = analysis_repo.create_run(
        dataset_id=dataset_id,
        project_id=project_id,
        analysis_type="anomaly_detection",
        model_name="IsolationForest",
        parameters={
            "sensors": selected_sensors,
            "contamination": contamination,
            "n_estimators": n_estimators,
            "random_state": random_state,
            "max_rows": max_rows,
        },
    )

    try:
        if progress_cb:
            progress_cb(15, f"Reading up to {max_rows:,} rows for selected sensors")

        usecols = list(dict.fromkeys(([ts_col] if ts_col else []) + selected_sensors))
        df = pd.read_csv(csv_path, usecols=usecols, nrows=max_rows, low_memory=False)
        df["_orig_row_index"] = df.index.astype(int)

        for col in selected_sensors:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        clean_df = df.dropna(subset=selected_sensors).copy()
        if len(clean_df) < 10:
            raise AppError(
                f"Insufficient valid numeric rows ({len(clean_df)}) for Isolation Forest (minimum 10 required).",
                status_code=400,
                code="INSUFFICIENT_DATA",
            )

        if progress_cb:
            progress_cb(45, f"Fitting Isolation Forest ({n_estimators} estimators) on {len(clean_df):,} rows")

        X = clean_df[selected_sensors].to_numpy(dtype=np.float64)
        model = IsolationForest(
            n_estimators=n_estimators,
            contamination=contamination,
            random_state=random_state,
            n_jobs=-1,
        )
        preds = model.fit_predict(X)
        scores = model.decision_function(X)

        clean_df["_is_anomaly"] = preds == -1
        clean_df["_score"] = scores

        total_analyzed = int(len(clean_df))
        anomalies_df = clean_df[clean_df["_is_anomaly"]].copy()
        normal_df = clean_df[~clean_df["_is_anomaly"]].copy()
        anomaly_count = int(len(anomalies_df))
        normal_count = int(total_analyzed - anomaly_count)
        anomaly_rate = round((anomaly_count / total_analyzed) * 100.0, 4) if total_analyzed else 0.0

        if progress_cb:
            progress_cb(75, "Summarizing anomaly statistics and visual series")

        # Severity classification among flagged anomalies by score quantiles
        if anomaly_count > 0:
            q33 = float(np.quantile(anomalies_df["_score"], 0.33))
            q66 = float(np.quantile(anomalies_df["_score"], 0.66))
        else:
            q33 = 0.0
            q66 = 0.0

        def classify_severity(sc: float) -> str:
            if sc <= q33:
                return "high"
            if sc <= q66:
                return "medium"
            return "low"

        # Store top 300 most anomalous records (lowest decision_function score)
        top_anomalies = anomalies_df.sort_values("_score", ascending=True).head(300)
        anomaly_rows_to_store: List[Dict[str, Any]] = []
        for _, row in top_anomalies.iterrows():
            sensor_vals = {s: _clean_float(row[s]) for s in selected_sensors}
            sc_val = float(row["_score"])
            anomaly_rows_to_store.append(
                {
                    "row_index": int(row["_orig_row_index"]),
                    "timestamp_value": str(row[ts_col]) if ts_col and ts_col in row else None,
                    "anomaly_score": round(sc_val, 6),
                    "severity": classify_severity(sc_val),
                    "sensor_values": sensor_vals,
                    "notes": "Flagged as statistically unusual by Isolation Forest (not a confirmed failure).",
                }
            )

        # Build chart time series (preserve anomalies + evenly spaced normal points up to ~350 points)
        chart_indices = set(
            anomalies_df.sort_values("_score", ascending=True).head(120).index.tolist()
        )
        step = max(1, total_analyzed // 220)
        for idx in clean_df.index[::step]:
            chart_indices.add(idx)

        chart_df = clean_df.loc[sorted(chart_indices)]
        chart_sensors = selected_sensors[:4]
        time_series: List[Dict[str, Any]] = []
        for _, row in chart_df.iterrows():
            pt: Dict[str, Any] = {
                "row_index": int(row["_orig_row_index"]),
                "timestamp": str(row[ts_col]) if ts_col and ts_col in row else f"Row {int(row['_orig_row_index'])}",
                "is_anomaly": bool(row["_is_anomaly"]),
                "anomaly_score": round(float(row["_score"]), 5),
            }
            for s in chart_sensors:
                pt[s] = _clean_float(row[s])
            time_series.append(pt)

        # Score distribution histogram (10 bins)
        counts, bin_edges = np.histogram(scores, bins=10)
        score_distribution = [
            {
                "bin": f"{bin_edges[i]:.3f}..{bin_edges[i + 1]:.3f}",
                "count": int(counts[i]),
                "is_negative_region": bool(bin_edges[i + 1] <= 0.0),
            }
            for i in range(len(counts))
        ]

        # Per-sensor comparison (normal vs anomaly means & z-shift)
        sensor_comparison: List[Dict[str, Any]] = []
        for s in selected_sensors:
            norm_mean = _clean_float(normal_df[s].mean()) if not normal_df.empty else None
            norm_std = _clean_float(normal_df[s].std(ddof=0)) if len(normal_df) > 1 else 0.0
            anom_mean = _clean_float(anomalies_df[s].mean()) if not anomalies_df.empty else None
            z_shift = None
            if norm_mean is not None and anom_mean is not None and norm_std and norm_std > 1e-9:
                z_shift = round(abs(anom_mean - norm_mean) / norm_std, 3)
            sensor_comparison.append(
                {
                    "sensor": s,
                    "normal_mean": norm_mean,
                    "normal_std": norm_std,
                    "anomaly_mean": anom_mean,
                    "mean_z_shift": z_shift,
                }
            )
        sensor_comparison.sort(
            key=lambda x: x["mean_z_shift"] if x["mean_z_shift"] is not None else -1.0,
            reverse=True,
        )

        dataset_total_rows = ds.get("row_count")
        subset_note = (
            f"Evaluated first {total_analyzed:,} valid rows of {dataset_total_rows:,} total dataset rows."
            if dataset_total_rows and dataset_total_rows > total_analyzed
            else f"Evaluated all {total_analyzed:,} valid rows."
        )

        summary = {
            "sensors": selected_sensors,
            "chart_sensors": chart_sensors,
            "normal_count": normal_count,
            "anomaly_count": anomaly_count,
            "anomaly_rate_percent": anomaly_rate,
            "dataset_total_rows": dataset_total_rows,
            "subset_note": subset_note,
            "scientific_note": (
                "Isolation Forest identifies statistically unusual multivariate observations. "
                "Flagged anomalies do not automatically confirm a mechanical failure."
            ),
            "time_series": time_series,
            "score_distribution": score_distribution,
            "sensor_comparison": sensor_comparison,
        }

        completed_run = analysis_repo.complete_run(
            run_id=run["id"],
            total_records_analyzed=total_analyzed,
            detected_anomalies_count=anomaly_count,
            anomaly_rate=anomaly_rate,
            summary=summary,
            anomaly_rows=anomaly_rows_to_store,
        )
        records = analysis_repo.get_anomaly_records(run["id"], limit=200)

        if progress_cb:
            progress_cb(100, "Anomaly detection complete")

        return {
            "run": completed_run,
            "anomaly_records": records,
        }
    except AppError as exc:
        analysis_repo.fail_run(run["id"], exc.message)
        raise
    except Exception as exc:
        analysis_repo.fail_run(run["id"], str(exc))
        raise AppError(
            f"Anomaly detection failed: {exc}",
            status_code=500,
            code="ANOMALY_ANALYSIS_FAILED",
        ) from exc


def run_correlation_analysis(
    db_path: str,
    dataset_id: str,
    sensors: List[str],
    threshold: float = 0.40,
    max_rows: int = 100000,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    ds, csv_path, _, selected_sensors = resolve_dataset_and_columns(
        db_path, dataset_id, sensors, project_id
    )
    if len(selected_sensors) < 2:
        raise AppError(
            "Select at least 2 numeric sensor columns for relationship analysis.",
            status_code=400,
            code="INSUFFICIENT_SENSORS",
        )

    analysis_repo = AnalysisRepository(db_path)
    run = analysis_repo.create_run(
        dataset_id=dataset_id,
        project_id=project_id,
        analysis_type="sensor_correlation",
        model_name="Pearson & Spearman Correlation",
        parameters={
            "sensors": selected_sensors,
            "threshold": threshold,
            "max_rows": max_rows,
        },
    )

    try:
        df = pd.read_csv(csv_path, usecols=selected_sensors, nrows=max_rows, low_memory=False)
        for col in selected_sensors:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        clean_df = df.dropna(subset=selected_sensors)

        if len(clean_df) < 5:
            raise AppError(
                "Insufficient valid numeric rows for correlation analysis.",
                status_code=400,
                code="INSUFFICIENT_DATA",
            )

        pearson_df = clean_df[selected_sensors].corr(method="pearson")
        spearman_df = clean_df[selected_sensors].corr(method="spearman")

        def matrix_to_dict(mat: pd.DataFrame) -> Dict[str, Dict[str, Optional[float]]]:
            out: Dict[str, Dict[str, Optional[float]]] = {}
            for r in selected_sensors:
                out[r] = {c: _clean_float(mat.loc[r, c]) for c in selected_sensors}
            return out

        pairs: List[Dict[str, Any]] = []
        for i, s1 in enumerate(selected_sensors):
            for j in range(i + 1, len(selected_sensors)):
                s2 = selected_sensors[j]
                pr = _clean_float(pearson_df.loc[s1, s2])
                sr = _clean_float(spearman_df.loc[s1, s2])
                if pr is None:
                    continue
                abs_pr = abs(pr)
                if abs_pr >= 0.8:
                    strength = "very_strong"
                elif abs_pr >= 0.6:
                    strength = "strong"
                elif abs_pr >= 0.4:
                    strength = "moderate"
                else:
                    strength = "weak"

                pairs.append(
                    {
                        "source": s1,
                        "target": s2,
                        "pearson_r": pr,
                        "spearman_r": sr,
                        "abs_pearson": round(abs_pr, 6),
                        "direction": "positive" if pr >= 0 else "negative",
                        "strength": strength,
                        "meets_threshold": abs_pr >= threshold,
                    }
                )

        pairs.sort(key=lambda x: x["abs_pearson"], reverse=True)
        filtered_pairs = [p for p in pairs if p["meets_threshold"]]

        dataset_total_rows = ds.get("row_count")
        subset_note = (
            f"Computed on first {len(clean_df):,} valid rows of {dataset_total_rows:,} total dataset rows."
            if dataset_total_rows and dataset_total_rows > len(clean_df)
            else f"Computed on {len(clean_df):,} valid rows."
        )

        summary = {
            "sensors": selected_sensors,
            "threshold": threshold,
            "rows_evaluated": int(len(clean_df)),
            "subset_note": subset_note,
            "pearson_matrix": matrix_to_dict(pearson_df),
            "spearman_matrix": matrix_to_dict(spearman_df),
            "pairs_above_threshold": filtered_pairs,
            "all_pairs": pairs,
            "scientific_note": (
                "Pearson and Spearman coefficients measure statistical co-variation only. "
                "Correlation does not prove causation."
            ),
        }

        completed_run = analysis_repo.complete_run(
            run_id=run["id"],
            total_records_analyzed=int(len(clean_df)),
            detected_anomalies_count=len(filtered_pairs),
            anomaly_rate=0.0,
            summary=summary,
        )
        return {"run": completed_run}
    except AppError as exc:
        analysis_repo.fail_run(run["id"], exc.message)
        raise
    except Exception as exc:
        analysis_repo.fail_run(run["id"], str(exc))
        raise AppError(
            f"Correlation analysis failed: {exc}",
            status_code=500,
            code="CORRELATION_FAILED",
        ) from exc
