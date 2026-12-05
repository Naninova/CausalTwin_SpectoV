"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  Pause,
  Play,
  Radio,
  ShieldAlert,
  Square,
  StepForward,
} from "lucide-react";
import { tfiFetch } from "@/lib/tfiApi";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";

const SENSORS = [
  "TP2",
  "TP3",
  "H1",
  "DV_pressure",
  "Reservoirs",
  "Oil_temperature",
  "Motor_current",
];

export default function SimulatorPage() {
  const [liveStatus, setLiveStatus] = useState<any | null>(null);
  const [scenario, setScenario] = useState<"normal" | "air_leak" | "thermal_drift">("normal");
  const [busy, setBusy] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    try {
      const st = await tfiFetch<any>("/live-stream/status");
      setLiveStatus(st);
      if (st?.scenario) setScenario(st.scenario);
      setErrorMsg(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Live telemetry service unavailable.");
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    if (liveStatus?.state !== "running") return;
    const timer = setInterval(async () => {
      try {
        const st = await tfiFetch<any>("/live-stream/status");
        setLiveStatus(st);
      } catch {
        // Ignore transient poll errors
      }
    }, 1500);
    return () => clearInterval(timer);
  }, [liveStatus?.state]);

  const handleAction = async (action: "start" | "pause" | "resume" | "stop" | "step") => {
    setBusy(action);
    setErrorMsg(null);
    try {
      if (action === "start") {
        const res = await tfiFetch<any>("/live-stream/start", {
          method: "POST",
          body: JSON.stringify({ scenario, interval_seconds: 1.0, seed_initial_rows: 35 }),
        });
        setLiveStatus(res);
      } else if (action === "step") {
        const res = await tfiFetch<any>("/live-stream/step", {
          method: "POST",
          body: JSON.stringify({ scenario }),
        });
        setLiveStatus(res.status);
      } else {
        const res = await tfiFetch<any>(`/live-stream/${action}`, { method: "POST" });
        setLiveStatus(res);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Stream control failed.");
    } finally {
      setBusy(null);
    }
  };

  const recent: any[] = liveStatus?.recent_readings || [];
  const anomalies: any[] = liveStatus?.recent_anomalies || [];
  const latest = liveStatus?.latest_reading || null;
  const state = liveStatus?.state || "stopped";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="warning">SOFTWARE-SIMULATED</Badge>
            <Badge tone="info">No Physical Hardware</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
            Simulated Live Telemetry &amp; Operating Scenarios
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Generate software-simulated compressor telemetry across normal, air-leak, and
            thermal-drift operating scenarios. Separate from historical Random Forest forecasting
            and causal what-if interventions.
          </p>
        </div>

        <div className="flex gap-2">
          <Link href="/predictive-simulator">
            <Button size="sm" variant="secondary">
              Predictive Sensor Simulator →
            </Button>
          </Link>
          <Link href="/what-if">
            <Button size="sm" variant="secondary">
              What-if Causal Simulator →
            </Button>
          </Link>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          <strong>SOFTWARE-SIMULATED TELEMETRY:</strong> Readings below are synthetically generated
          in memory to demonstrate anomaly detection and operating scenarios. They do not connect
          to physical compressor hardware or live industrial sensors.
        </span>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      {/* Controls & Status */}
      <Card>
        <CardHeader
          title="Simulation Stream Controls"
          subtitle="Start, pause, resume, step, or stop the software-simulated stream"
          action={
            <Badge
              tone={
                state === "running" ? "success" : state === "paused" ? "warning" : "neutral"
              }
            >
              {liveStatus?.data_source || "SIMULATED_LIVE_DATA"} • {state.toUpperCase()}
            </Badge>
          }
        />
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={scenario}
              onChange={(e) => setScenario(e.target.value as any)}
              aria-label="Simulated operating scenario"
              className="rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-xs text-slate-100"
            >
              <option value="normal">Normal Operating Scenario</option>
              <option value="air_leak">Air-Leak Scenario (TP3 drop + load spike)</option>
              <option value="thermal_drift">Thermal-Drift Scenario (Oil temp climb)</option>
            </select>

            <Button size="sm" disabled={busy !== null} onClick={() => handleAction("start")}>
              <Play className="h-3.5 w-3.5" /> Start
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy !== null || state !== "running"}
              onClick={() => handleAction("pause")}
            >
              <Pause className="h-3.5 w-3.5" /> Pause
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy !== null || state !== "paused"}
              onClick={() => handleAction("resume")}
            >
              <Radio className="h-3.5 w-3.5" /> Resume
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy !== null}
              onClick={() => handleAction("step")}
            >
              <StepForward className="h-3.5 w-3.5" /> Step
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy !== null || state === "stopped"}
              onClick={() => handleAction("stop")}
            >
              <Square className="h-3.5 w-3.5" /> Stop
            </Button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-3">
              <div className="text-slate-400">Stream Status</div>
              <div className="mt-1 font-mono text-base font-semibold text-cyan-300">
                {state.toUpperCase()}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-3">
              <div className="text-slate-400">Generated Readings</div>
              <div className="mt-1 font-mono text-base font-semibold text-slate-100">
                {liveStatus?.total_readings ?? 0}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-3">
              <div className="text-slate-400">Flagged Anomaly Events</div>
              <div className="mt-1 font-mono text-base font-semibold text-amber-300">
                {liveStatus?.anomaly_count ?? 0}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-3">
              <div className="text-slate-400">Latest Reading Status</div>
              <div className="mt-1 font-mono text-base font-semibold">
                {latest ? (
                  latest.is_anomaly ? (
                    <span className="text-rose-300">ANOMALY</span>
                  ) : (
                    <span className="text-emerald-300">NORMAL</span>
                  )
                ) : (
                  <span className="text-slate-500">IDLE</span>
                )}
              </div>
            </div>
          </div>

          {latest && (
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
              {SENSORS.map((s) => (
                <div
                  key={s}
                  className="rounded-lg border border-slate-800 bg-navy-950/80 px-3 py-2.5"
                >
                  <div className="text-[11px] text-slate-400">{s}</div>
                  <div className="mt-1 text-sm font-mono font-semibold text-cyan-300">
                    {latest[s] ?? "—"}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Live Telemetry Visualization + Anomaly Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-7">
          <CardHeader
            title="Live Simulated Telemetry Waveform"
            subtitle="Oil_temperature (°C), Motor_current (A), and TP3 (bar) across recent observations"
            action={<Activity className="h-4 w-4 text-cyan-400" />}
          />
          <CardContent>
            <LiveTelemetryChart readings={recent} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader
            title="Detected Anomaly Events"
            subtitle="Threshold-triggered events distinct from normal generated readings"
            action={<AlertTriangle className="h-4 w-4 text-amber-400" />}
          />
          <CardContent className="max-h-72 overflow-y-auto space-y-2 text-xs">
            {anomalies.length === 0 ? (
              <p className="text-slate-400">
                No anomalies flagged yet. Switch to Air-Leak or Thermal-Drift scenario and click
                Start or Step to observe fault signatures.
              </p>
            ) : (
              anomalies
                .slice()
                .reverse()
                .map((a, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-rose-500/25 bg-rose-500/5 px-3 py-2 space-y-1"
                  >
                    <div className="flex justify-between font-mono text-[11px] text-rose-300">
                      <span>Reading #{a.index} ({a.scenario})</span>
                      <span>TP3={a.TP3} | Oil={a.Oil_temperature}</span>
                    </div>
                    <div className="text-slate-200">
                      {(a.anomaly_reasons || []).join("; ")}
                    </div>
                  </div>
                ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function LiveTelemetryChart({ readings }: { readings: any[] }) {
  if (readings.length === 0) {
    return (
      <div className="h-56 flex items-center justify-center rounded-lg border border-slate-800 bg-navy-950/70 text-xs text-slate-400">
        Click Start or Step to generate software-simulated telemetry.
      </div>
    );
  }

  const W = 580;
  const H = 220;
  const padL = 44;
  const padR = 16;
  const padT = 16;
  const padB = 28;

  const oils = readings.map((r) => Number(r.Oil_temperature));
  const minY = Math.min(...oils) - 1;
  const maxY = Math.max(...oils) + 1;
  const spanY = maxY - minY || 1;
  const xPos = (i: number) =>
    padL + (i / Math.max(1, readings.length - 1)) * (W - padL - padR);
  const yPos = (v: number) =>
    padT + (1 - (v - minY) / spanY) * (H - padT - padB);
  const path = readings
    .map((r, i) => `${i === 0 ? "M" : "L"}${xPos(i).toFixed(1)},${yPos(Number(r.Oil_temperature)).toFixed(1)}`)
    .join(" ");

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-56 rounded-lg border border-slate-800 bg-navy-950/80">
      {[minY, (minY + maxY) / 2, maxY].map((val, idx) => (
        <text key={idx} x={padL - 6} y={yPos(val) + 3} textAnchor="end" fontSize="9" fill="#94A3B8">
          {val.toFixed(1)}
        </text>
      ))}
      <path d={path} fill="none" stroke="#22D3EE" strokeWidth="2" />
      {readings.map((r, i) =>
        r.is_anomaly ? (
          <circle
            key={i}
            cx={xPos(i)}
            cy={yPos(Number(r.Oil_temperature))}
            r={4}
            fill="#FB7185"
            stroke="#F8FAFC"
            strokeWidth="1"
          />
        ) : null
      )}
      <text x={W / 2} y={H - 6} textAnchor="middle" fontSize="9" fill="#94A3B8">
        Oil_temperature (°C) — Red markers indicate flagged anomalies (SOFTWARE-SIMULATED)
      </text>
    </svg>
  );
}
