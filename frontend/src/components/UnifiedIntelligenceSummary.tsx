"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  GitBranch,
  Pause,
  Play,
  Radio,
  Sliders,
  Sparkles,
  Square,
  StepForward,
  Target,
  TrendingUp,
} from "lucide-react";
import { tfiFetch } from "@/lib/tfiApi";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

export function UnifiedIntelligenceSummary({
  activeProjectId,
}: {
  activeProjectId: string | null;
}) {
  const router = useRouter();
  const projectScope = activeProjectId || "demo-apu-project";
  const [tfiDash, setTfiDash] = useState<any | null>(null);
  const [liveStatus, setLiveStatus] = useState<any | null>(null);
  const [predHistory, setPredHistory] = useState<any[]>([]);
  const [scenario, setScenario] = useState<"normal" | "air_leak" | "thermal_drift">("normal");
  const [busy, setBusy] = useState<string | null>(null);
  const [tfiError, setTfiError] = useState<string | null>(null);

  const loadTfi = useCallback(async () => {
    try {
      const [dash, live, pred] = await Promise.all([
        tfiFetch<any>(`/dashboard?project_id=${encodeURIComponent(projectScope)}`),
        tfiFetch<any>("/live-stream/status"),
        tfiFetch<any[]>("/predictive-simulator/history"),
      ]);
      setTfiDash(dash);
      setLiveStatus(live);
      setPredHistory(pred);
      setTfiError(null);
    } catch (err) {
      setTfiError(err instanceof Error ? err.message : "Temporal Intelligence backend offline.");
    }
  }, [projectScope]);

  useEffect(() => {
    loadTfi();
  }, [loadTfi]);

  useEffect(() => {
    if (liveStatus?.state !== "running") return;
    const timer = setInterval(async () => {
      try {
        const st = await tfiFetch<any>("/live-stream/status");
        setLiveStatus(st);
      } catch {
        // Ignore transient poll errors
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [liveStatus?.state]);

  const handleStream = async (action: "start" | "pause" | "resume" | "stop" | "step") => {
    setBusy(action);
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
      setTfiError(err instanceof Error ? err.message : "Live stream control failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleInvestigateWindow = async (windowId: string) => {
    setBusy(windowId);
    try {
      await tfiFetch("/incidents/from-metropt3-window", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectScope,
          window_id: windowId,
          machine_id: "MetroPT-3 APU",
        }),
      });
      router.push("/failure-branches");
    } catch (err) {
      setTfiError(err instanceof Error ? err.message : "Failed to open failure window.");
    } finally {
      setBusy(null);
    }
  };

  if (tfiError && !tfiDash) {
    return (
      <Card>
        <CardContent className="p-4 text-xs text-amber-300 flex items-center justify-between">
          <span>Causal &amp; Temporal Intelligence engine (port 8001): {tfiError}</span>
          <Button size="sm" variant="secondary" onClick={loadTfi}>
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  const latestPred = predHistory[0] || null;
  const latestWhatIf = tfiDash?.latest_simulations?.[0] || null;
  const latestOpt = tfiDash?.latest_optimization || null;
  const latestCausal = tfiDash?.latest_causal_run || null;

  return (
    <div className="space-y-6">
      {/* Causal, Failure Branch, Predictive & Optimization Summary Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Candidate Causal Links</span>
              <GitBranch className="h-4 w-4 text-cyan-400" />
            </div>
            <p className="mt-2 text-2xl font-semibold font-mono text-slate-100">
              {latestCausal?.candidate_causal_count ?? 0}
            </p>
            <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
              <span>{latestCausal ? `Lag 1..${latestCausal.max_lag}` : "Not discovered yet"}</span>
              <Link href="/causal-graph" className="text-cyan-300 hover:underline">
                Discover →
              </Link>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Active Investigations</span>
              <Activity className="h-4 w-4 text-violet-400" />
            </div>
            <p className="mt-2 text-2xl font-semibold font-mono text-slate-100">
              {tfiDash?.metrics?.unresolved_incidents ?? 0}
            </p>
            <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
              <span>{tfiDash?.metrics?.open_alerts ?? 0} open alert(s)</span>
              <Link href="/failure-branches" className="text-cyan-300 hover:underline">
                Branches →
              </Link>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Latest Predictive &amp; What-If</span>
              <TrendingUp className="h-4 w-4 text-azure-400" />
            </div>
            <p className="mt-2 text-sm font-semibold font-mono text-slate-100 truncate">
              {latestPred
                ? `RF ${latestPred.target_sensor}: ${latestPred.scenario_prediction}`
                : "No RF forecast yet"}
            </p>
            <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
              <span className="truncate">
                {latestWhatIf
                  ? `do(${latestWhatIf.intervened_sensor}) → ${latestWhatIf.outcome_change_percent}%`
                  : "No what-if run"}
              </span>
              <Link href="/what-if" className="text-cyan-300 hover:underline shrink-0">
                What-if →
              </Link>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Minimal Intervention</span>
              <Target className="h-4 w-4 text-emerald-400" />
            </div>
            <p className="mt-2 text-base font-semibold font-mono text-emerald-300 truncate">
              {latestOpt?.recommended
                ? `${latestOpt.recommended.sensor} ${
                    latestOpt.recommended.delta_percent > 0 ? "+" : ""
                  }${latestOpt.recommended.delta_percent}%`
                : "Not optimized yet"}
            </p>
            <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
              <span>Advisory Only</span>
              <Link href="/optimization" className="text-cyan-300 hover:underline">
                Optimize →
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Simulated Live Telemetry + MetroPT-3 Failure Windows */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            title="Simulated Live Telemetry Stream"
            subtitle="Software-generated compressor stream (explicitly simulated, no hardware)"
            action={
              <Badge tone={liveStatus?.state === "running" ? "success" : "warning"}>
                {liveStatus?.data_source || "SIMULATED_LIVE_DATA"} •{" "}
                {(liveStatus?.state || "stopped").toUpperCase()}
              </Badge>
            }
          />
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={scenario}
                onChange={(e) => setScenario(e.target.value as any)}
                className="rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100"
              >
                <option value="normal">Scenario: Normal Operation</option>
                <option value="air_leak">Scenario: Simulated Air Leak</option>
                <option value="thermal_drift">Scenario: Simulated Thermal Drift</option>
              </select>
              <Button size="sm" disabled={busy !== null} onClick={() => handleStream("start")}>
                <Play className="h-3.5 w-3.5" /> Start
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={busy !== null}
                onClick={() => handleStream("pause")}
              >
                <Pause className="h-3.5 w-3.5" /> Pause
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={busy !== null}
                onClick={() => handleStream("resume")}
              >
                <Radio className="h-3.5 w-3.5" /> Resume
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={busy !== null}
                onClick={() => handleStream("step")}
              >
                <StepForward className="h-3.5 w-3.5" /> Step
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={busy !== null}
                onClick={() => handleStream("stop")}
              >
                <Square className="h-3.5 w-3.5" /> Stop
              </Button>
            </div>

            <div className="flex flex-wrap gap-4 text-xs text-slate-400">
              <span>
                Observations:{" "}
                <strong className="text-slate-100 font-mono">
                  {liveStatus?.total_readings ?? 0}
                </strong>
              </span>
              <span>
                Stream Anomalies:{" "}
                <strong className="text-amber-300 font-mono">
                  {liveStatus?.anomaly_count ?? 0}
                </strong>
              </span>
            </div>

            {liveStatus?.latest_reading && (
              <div className="grid grid-cols-3 sm:grid-cols-4 gap-2">
                {["TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current"].map(
                  (s) => (
                    <div
                      key={s}
                      className="rounded-lg border border-slate-800 bg-navy-950/70 px-2.5 py-2"
                    >
                      <div className="text-[10px] text-slate-400">{s}</div>
                      <div className="text-xs font-mono font-semibold text-cyan-300">
                        {liveStatus.latest_reading[s] ?? "—"}
                      </div>
                    </div>
                  )
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="MetroPT-3 Historical Failure Windows"
            subtitle="Read-only documented compressor failure windows for Temporal Branch Investigation"
            action={
              <Link href="/jarvis">
                <Button size="sm" variant="secondary">
                  <Sparkles className="h-3.5 w-3.5 text-violet-400" />
                  Ask JARVIS
                </Button>
              </Link>
            }
          />
          <CardContent className="space-y-2.5">
            {(tfiDash?.metropt3?.failure_windows || []).map((w: any) => (
              <div
                key={w.id}
                className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-navy-950/70 px-3 py-2.5"
              >
                <div className="min-w-0">
                  <p className="text-xs font-medium text-slate-100 truncate">{w.label}</p>
                  <p className="text-[11px] font-mono text-slate-400">
                    {w.start} → {w.end}
                  </p>
                </div>
                <Button
                  size="sm"
                  disabled={busy === w.id}
                  onClick={() => handleInvestigateWindow(w.id)}
                >
                  {busy === w.id ? "Loading..." : "Investigate"}
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
