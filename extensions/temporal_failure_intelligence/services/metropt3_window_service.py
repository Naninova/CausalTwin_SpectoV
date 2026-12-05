from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


METROPT3_FAILURE_WINDOWS: List[Dict[str, str]] = [
    {
        "id": "window-1",
        "start": "2020-04-18 00:00:00",
        "end": "2020-04-18 23:59:59",
        "failure": "Air leak (documented maintenance window #1)",
        "severity": "High stress",
    },
    {
        "id": "window-2",
        "start": "2020-05-29 23:30:00",
        "end": "2020-05-30 06:00:00",
        "failure": "Air leak (documented maintenance window #2)",
        "severity": "High stress",
    },
    {
        "id": "window-3",
        "start": "2020-06-05 10:00:00",
        "end": "2020-06-07 14:30:00",
        "failure": "Air leak (documented maintenance window #3)",
        "severity": "High stress",
    },
    {
        "id": "window-4",
        "start": "2020-07-15 14:30:00",
        "end": "2020-07-15 19:00:00",
        "failure": "Air leak (documented maintenance window #4)",
        "severity": "High stress",
    },
]


def extract_metropt3_window_snapshot(
    csv_path: Path,
    window_id: str,
    max_scan_rows: int = 200000,
) -> Dict[str, Any]:
    """Read-only windowed extraction from MetroPT-3 CSV without loading the full 1.5M rows."""
    window = next((w for w in METROPT3_FAILURE_WINDOWS if w["id"] == window_id), None)
    if not window:
        raise ValueError(f"Unknown MetroPT-3 failure window '{window_id}'.")
    if not csv_path.exists():
        raise FileNotFoundError(f"MetroPT-3 dataset not found at {csv_path}")

    cols = [
        "timestamp",
        "TP2",
        "TP3",
        "H1",
        "DV_pressure",
        "Reservoirs",
        "Oil_temperature",
        "Motor_current",
        "COMP",
        "DV_eletric",
        "Caudal_impulses",
    ]
    start_ts = pd.Timestamp(window["start"])
    end_ts = pd.Timestamp(window["end"])

    matched_rows = []
    scanned = 0
    for chunk in pd.read_csv(csv_path, usecols=cols, chunksize=100000, low_memory=False):
        scanned += len(chunk)
        ts = pd.to_datetime(chunk["timestamp"], errors="coerce")
        mask = (ts >= start_ts) & (ts <= end_ts)
        if mask.any():
            sub = chunk[mask].head(30)
            matched_rows.append(sub)
            break
        if scanned >= max_scan_rows and window_id == "window-1":
            break

    if not matched_rows:
        # Fallback: scan remaining chunks until the target window is reached
        for chunk in pd.read_csv(csv_path, usecols=cols, chunksize=150000, low_memory=False):
            ts = pd.to_datetime(chunk["timestamp"], errors="coerce")
            mask = (ts >= start_ts) & (ts <= end_ts)
            if mask.any():
                matched_rows.append(chunk[mask].head(30))
                break

    if not matched_rows:
        raise ValueError(f"No rows found inside MetroPT-3 window '{window_id}'.")

    df_win = pd.concat(matched_rows, ignore_index=True)
    # Pick the row with lowest TP3 (or highest TP2) inside the window slice as representative anomaly event
    df_win["TP3_num"] = pd.to_numeric(df_win["TP3"], errors="coerce")
    rep_idx = int(df_win["TP3_num"].idxmin()) if df_win["TP3_num"].notna().any() else 0
    rep = df_win.iloc[rep_idx]

    sensor_measurements: Dict[str, Any] = {}
    for c in cols:
        if c == "timestamp":
            continue
        val = pd.to_numeric(rep[c], errors="coerce")
        if pd.notna(val):
            sensor_measurements[c] = round(float(val), 4)

    event_sequence = [
        {
            "event_type": "window_observation",
            "timestamp": str(df_win.iloc[0]["timestamp"]),
            "description": f"Entered documented window {window['id']} ({window['failure']}).",
        },
        {
            "event_type": "anomaly_received",
            "timestamp": str(rep["timestamp"]),
            "description": f"Representative telemetry point selected (TP3={sensor_measurements.get('TP3')} bar).",
        },
    ]

    return {
        "window": window,
        "timestamp": str(rep["timestamp"]),
        "sensor_measurements": sensor_measurements,
        "event_sequence": event_sequence,
        "window_sample_rows": int(len(df_win)),
    }
