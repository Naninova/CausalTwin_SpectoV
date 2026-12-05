from __future__ import annotations

import math
import random
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from extensions.temporal_failure_intelligence.engine.causal_discovery_engine import (
    CausalDiscoveryEngine,
)


class SimulatedLiveStreamService:
    """
    Software-based simulated live telemetry stream (no physical hardware).
    Supports start, pause, resume, stop, fault injection, anomaly detection,
    and throttled causal-graph refresh when sufficient new observations accumulate.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = "stopped"  # stopped | running | paused
        self._scenario = "normal"  # normal | air_leak | thermal_drift
        self._interval_seconds = 1.0
        self._step_index = 0
        self._buffer: List[Dict[str, Any]] = []
        self._anomalies: List[Dict[str, Any]] = []
        self._new_obs_since_causal = 0
        self._causal_refresh_every = 30
        self._latest_causal: Optional[Dict[str, Any]] = None
        self._last_causal_update_at: Optional[str] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = False
        self._rng = random.Random(42)
        self._causal_engine = CausalDiscoveryEngine()

    def start(
        self,
        scenario: str = "normal",
        interval_seconds: float = 1.0,
        seed_initial_rows: int = 35,
    ) -> Dict[str, Any]:
        with self._lock:
            self._scenario = scenario
            self._interval_seconds = max(0.2, min(10.0, interval_seconds))
            self._stop_flag = False
            if self._state == "stopped":
                self._buffer = []
                self._anomalies = []
                self._step_index = 0
                self._new_obs_since_causal = 0
                for _ in range(seed_initial_rows):
                    self._emit_one_locked()
                self._refresh_causal_locked()
            self._state = "running"
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run_loop, daemon=True)
                self._thread.start()
        return self.status()

    def pause(self) -> Dict[str, Any]:
        with self._lock:
            if self._state == "running":
                self._state = "paused"
        return self.status()

    def resume(self) -> Dict[str, Any]:
        with self._lock:
            if self._state == "paused":
                self._state = "running"
        return self.status()

    def stop(self) -> Dict[str, Any]:
        with self._lock:
            self._state = "stopped"
            self._stop_flag = True
        return self.status()

    def step_once(self, scenario: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if scenario:
                self._scenario = scenario
            reading = self._emit_one_locked()
            if self._new_obs_since_causal >= self._causal_refresh_every:
                self._refresh_causal_locked()
        return {"reading": reading, "status": self.status()}

    def _run_loop(self) -> None:
        while True:
            time.sleep(self._interval_seconds)
            with self._lock:
                if self._stop_flag or self._state == "stopped":
                    break
                if self._state != "running":
                    continue
                self._emit_one_locked()
                if self._new_obs_since_causal >= self._causal_refresh_every:
                    self._refresh_causal_locked()

    def _emit_one_locked(self) -> Dict[str, Any]:
        i = self._step_index
        self._step_index += 1
        ts = datetime.now(timezone.utc).isoformat()

        # Realistic coupled compressor dynamics (strictly SIMULATED LIVE DATA)
        cycle = 0.5 + 0.5 * math.sin(i * 0.25)
        motor = 4.0 + 3.2 * cycle + self._rng.gauss(0, 0.12)
        tp2 = (0.02 if cycle < 0.5 else 6.8 + 0.4 * cycle) + self._rng.gauss(0, 0.08)
        tp3 = 9.2 + 0.25 * cycle + self._rng.gauss(0, 0.05)
        h1 = (9.1 - tp2) + self._rng.gauss(0, 0.06)
        dv_pressure = -0.02 + self._rng.gauss(0, 0.01)
        oil_temp = 54.0 + 1.45 * motor + 0.35 * tp2 + self._rng.gauss(0, 0.25)

        is_anomaly = False
        anomaly_reasons: List[str] = []

        if self._scenario == "air_leak":
            tp3 -= 1.65 + self._rng.uniform(0.0, 0.35)
            motor += 1.45
            oil_temp += 2.2 * (motor / 7.0)
            if tp3 < 8.0:
                is_anomaly = True
                anomaly_reasons.append(f"TP3 dropped to {tp3:.2f} bar (< 8.0 bar) under load")
        elif self._scenario == "thermal_drift":
            oil_temp += min(16.0, 0.35 * (i % 60))
            if oil_temp > 72.0:
                is_anomaly = True
                anomaly_reasons.append(f"Oil_temperature elevated to {oil_temp:.2f} °C (> 72 °C)")
        elif motor > 8.5:
            is_anomaly = True
            anomaly_reasons.append(f"Motor_current spike {motor:.2f} A (> 8.5 A)")

        reservoirs = tp3 + self._rng.gauss(0, 0.01)
        reading = {
            "index": i,
            "timestamp": ts,
            "data_source": "SIMULATED_LIVE_DATA",
            "is_hardware": False,
            "scenario": self._scenario,
            "TP2": round(tp2, 4),
            "TP3": round(tp3, 4),
            "H1": round(h1, 4),
            "DV_pressure": round(dv_pressure, 4),
            "Reservoirs": round(reservoirs, 4),
            "Oil_temperature": round(oil_temp, 4),
            "Motor_current": round(motor, 4),
            "is_anomaly": is_anomaly,
            "anomaly_reasons": anomaly_reasons,
        }
        self._buffer.append(reading)
        if len(self._buffer) > 400:
            self._buffer = self._buffer[-400:]
        if is_anomaly:
            self._anomalies.append(reading)
            if len(self._anomalies) > 100:
                self._anomalies = self._anomalies[-100:]
        self._new_obs_since_causal += 1
        return reading

    def _refresh_causal_locked(self) -> None:
        if len(self._buffer) < 30:
            return
        df = pd.DataFrame(self._buffer)
        self._latest_causal = self._causal_engine.discover(
            df=df,
            sensors=["TP2", "TP3", "H1", "Oil_temperature", "Motor_current"],
            max_lag=2,
            alpha=0.05,
        )
        self._last_causal_update_at = datetime.now(timezone.utc).isoformat()
        self._new_obs_since_causal = 0

    def get_dataframe(self) -> pd.DataFrame:
        with self._lock:
            return pd.DataFrame(self._buffer)

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "state": self._state,
                "data_source": "SIMULATED_LIVE_DATA",
                "is_hardware": False,
                "scenario": self._scenario,
                "interval_seconds": self._interval_seconds,
                "total_readings": self._step_index,
                "buffer_size": len(self._buffer),
                "anomaly_count": len(self._anomalies),
                "new_obs_since_causal": self._new_obs_since_causal,
                "causal_refresh_every": self._causal_refresh_every,
                "last_causal_update_at": self._last_causal_update_at,
                "latest_reading": self._buffer[-1] if self._buffer else None,
                "recent_readings": self._buffer[-40:],
                "recent_anomalies": self._anomalies[-15:],
                "latest_causal_summary": {
                    "status": self._latest_causal.get("status") if self._latest_causal else "not_run",
                    "candidate_causal_count": (
                        self._latest_causal.get("candidate_causal_count", 0)
                        if self._latest_causal
                        else 0
                    ),
                },
            }
