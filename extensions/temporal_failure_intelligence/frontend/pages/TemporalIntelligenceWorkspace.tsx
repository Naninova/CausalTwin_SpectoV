"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Cpu,
  GitBranch,
  LayoutDashboard,
  Pause,
  Play,
  RefreshCw,
  Sliders,
  Sparkles,
  Square,
  StepForward,
  Target,
  TrendingUp,
} from "lucide-react";
import { TEMPORAL_PALETTE } from "../styles/theme";
import { tfiFetch } from "../hooks/useTemporalApi";
import { BranchNode, BranchTimelineExplorer } from "../components/BranchTimelineExplorer";
import { JarvisAssistantPanel } from "../components/JarvisAssistantPanel";
import { PredictiveSimulatorPanel } from "../components/PredictiveSimulatorPanel";

type SectionId =
  | "dashboard"
  | "branches"
  | "jarvis"
  | "causal"
  | "whatif"
  | "predictive"
  | "optimizer";

export function TemporalIntelligenceWorkspace() {
  const [section, setSection] = useState<SectionId>("dashboard");
  const [projectId, setProjectId] = useState("demo-apu-project");
  const [customProjectInput, setCustomProjectInput] = useState("");
  const [availableProjects, setAvailableProjects] = useState<string[]>([
    "demo-apu-project",
    "unassigned",
  ]);
  const [sourceMode, setSourceMode] = useState<"historical_csv" | "simulated_live">(
    "historical_csv"
  );

  const [dashboardData, setDashboardData] = useState<any | null>(null);
  const [liveStatus, setLiveStatus] = useState<any | null>(null);
  const [streamScenario, setStreamScenario] = useState<"normal" | "air_leak" | "thermal_drift">(
    "normal"
  );

  const [incidents, setIncidents] = useState<any[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [graph, setGraph] = useState<{
    nodes: BranchNode[];
    edges: Array<{ source: string; target: string }>;
    timeline: Array<Record<string, any>>;
  } | null>(null);
  const [selectedBranch, setSelectedBranch] = useState<BranchNode | null>(null);
  const [alerts, setAlerts] = useState<any[]>([]);

  // Causal Discovery state
  const [regimeFilter, setRegimeFilter] = useState("all");
  const [maxLag, setMaxLag] = useState(3);
  const [causalAlpha, setCausalAlpha] = useState(0.05);
  const [causalRun, setCausalRun] = useState<any | null>(null);

  // What-If Simulator state
  const [intervenedSensor, setIntervenedSensor] = useState("Motor_current");
  const [targetSensor, setTargetSensor] = useState("Oil_temperature");
  const [deltaPercent, setDeltaPercent] = useState(-7);
  const [simResult, setSimResult] = useState<any | null>(null);
  const [simHistory, setSimHistory] = useState<any[]>([]);

  // Minimal Intervention Optimizer state
  const [optTarget, setOptTarget] = useState("Oil_temperature");
  const [optImprovement, setOptImprovement] = useState(2.0);
  const [optDirection, setOptDirection] = useState<"reduce" | "increase">("reduce");
  const [optResult, setOptResult] = useState<any | null>(null);

  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setErrorMsg(null);
    try {
      const [bProj, dash, incs, als, live] = await Promise.all([
        tfiFetch<any[]>("/baseline/projects"),
        tfiFetch<any>(`/dashboard?project_id=${encodeURIComponent(projectId)}`),
        tfiFetch<any[]>(`/incidents?project_id=${encodeURIComponent(projectId)}`),
        tfiFetch<any[]>(`/alerts?project_id=${encodeURIComponent(projectId)}`),
        tfiFetch<any>("/live-stream/status"),
      ]);
      setDashboardData(dash);
      setIncidents(incs);
      setAlerts(als);
      setLiveStatus(live);
      if (dash.latest_causal_run) setCausalRun(dash.latest_causal_run);
      if (dash.latest_optimization) setOptResult(dash.latest_optimization);
      if (dash.latest_simulations) setSimHistory(dash.latest_simulations);

      if (bProj.length > 0) {
        setAvailableProjects((prev) =>
          Array.from(new Set([...prev, ...bProj.map((p: any) => p.id)]))
        );
      }

      const targetId =
        selectedIncidentId && incs.some((i) => i.id === selectedIncidentId)
          ? selectedIncidentId
          : incs[0]?.id || null;
      setSelectedIncidentId(targetId);

      if (targetId) {
        const g = await tfiFetch<any>(
          `/incidents/${targetId}/graph?project_id=${encodeURIComponent(projectId)}`
        );
        setGraph(g);
      } else {
        setGraph(null);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to connect to TFI backend.");
    }
  }, [projectId, selectedIncidentId]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  // Poll live simulated stream status every 2s when running
  useEffect(() => {
    if (liveStatus?.state !== "running") return;
    const timer = setInterval(async () => {
      try {
        const st = await tfiFetch<any>("/live-stream/status");
        setLiveStatus(st);
      } catch {
        // Ignore transient poll error
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [liveStatus?.state]);

  const handleLaunchMetroWindow = async (windowId: string) => {
    setBusyAction(windowId);
    setErrorMsg(null);
    try {
      await tfiFetch("/incidents/from-metropt3-window", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          window_id: windowId,
          machine_id: "MetroPT-3 APU",
        }),
      });
      await loadWorkspace();
      setSection("branches");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to extract MetroPT-3 window.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunCausalDiscovery = async () => {
    setBusyAction("causal");
    setErrorMsg(null);
    try {
      const res = await tfiFetch<any>("/causal-discovery/run", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          source_mode: sourceMode,
          regime_filter: regimeFilter,
          max_lag: maxLag,
          alpha: causalAlpha,
          max_rows: 3000,
        }),
      });
      setCausalRun(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Causal discovery failed.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunWhatIf = async () => {
    setBusyAction("whatif");
    setErrorMsg(null);
    try {
      const res = await tfiFetch<any>("/what-if/simulate", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          source_mode: sourceMode,
          intervened_sensor: intervenedSensor,
          target_sensor: targetSensor,
          delta_percent: deltaPercent,
          max_rows: 3000,
        }),
      });
      setSimResult(res);
      await loadWorkspace();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "What-if simulation failed.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunOptimizer = async () => {
    setBusyAction("optimize");
    setErrorMsg(null);
    try {
      const res = await tfiFetch<any>("/optimization/minimal-intervention", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          source_mode: sourceMode,
          target_sensor: optTarget,
          target_improvement_percent: optImprovement,
          direction: optDirection,
          max_rows: 3000,
        }),
      });
      setOptResult(res);
      await loadWorkspace();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Optimization failed.");
    } finally {
      setBusyAction(null);
    }
  };

  const handleStreamAction = async (
    action: "start" | "pause" | "resume" | "stop" | "step"
  ) => {
    setBusyAction(`stream-${action}`);
    try {
      const body =
        action === "start"
          ? JSON.stringify({ scenario: streamScenario, interval_seconds: 1.0 })
          : action === "step"
          ? JSON.stringify({ scenario: streamScenario })
          : undefined;
      const res = await tfiFetch<any>(`/live-stream/${action}`, {
        method: "POST",
        body,
      });
      setLiveStatus(res.status ? res.status : res);
      if (action === "start") setSourceMode("simulated_live");
    } finally {
      setBusyAction(null);
    }
  };

  const openAlertsCount = alerts.filter((a) => !a.acknowledged).length;
  const sensorsList = [
    "TP2",
    "TP3",
    "H1",
    "DV_pressure",
    "Reservoirs",
    "Oil_temperature",
    "Motor_current",
  ];

  return (
    <div
      className="min-h-screen text-slate-100 p-4 sm:p-6 space-y-6"
      style={{ backgroundColor: TEMPORAL_PALETTE.background }}
    >
      {/* Header */}
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href="http://localhost:3000"
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20 transition-colors"
            >
              ← Back to Main CausalTwin Dashboard
            </a>
            <span
              className="rounded px-2 py-0.5 text-[11px] font-mono font-semibold"
              style={{ backgroundColor: "rgba(34,211,238,0.15)", color: TEMPORAL_PALETTE.cyan }}
            >
              CAUSALTWIN 2.0 • CAUSAL AI DIGITAL TWIN
            </span>
            <span
              className="rounded px-2 py-0.5 text-[11px] font-mono"
              style={{ backgroundColor: "rgba(234,179,8,0.15)", color: TEMPORAL_PALETTE.gold }}
            >
              MINIMAL INTERVENTION INTELLIGENCE
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-semibold">
            CausalTwin — Temporal Failure &amp; Intervention Workspace
          </h1>
          <p className="text-xs text-slate-400">
            Discover candidate causes, simulate what-if interventions, and identify the smallest effective action.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={sourceMode}
            onChange={(e) => setSourceMode(e.target.value as any)}
            aria-label="Data source mode"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-amber-300"
          >
            <option value="historical_csv">Mode: Historical MetroPT-3 CSV</option>
            <option value="simulated_live">Mode: SIMULATED LIVE DATA</option>
          </select>

          <select
            value={projectId}
            onChange={(e) => {
              setSelectedIncidentId(null);
              setProjectId(e.target.value);
            }}
            aria-label="Project memory scope"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-cyan-200"
          >
            {availableProjects.map((p) => (
              <option key={p} value={p}>
                Project: {p}
              </option>
            ))}
          </select>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              const clean = customProjectInput.trim();
              if (!clean) return;
              setAvailableProjects((prev) => Array.from(new Set([...prev, clean])));
              setSelectedIncidentId(null);
              setProjectId(clean);
              setCustomProjectInput("");
            }}
            className="flex gap-1"
          >
            <input
              type="text"
              value={customProjectInput}
              onChange={(e) => setCustomProjectInput(e.target.value)}
              placeholder="New project..."
              className="w-28 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
            />
            <button
              type="submit"
              className="rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-cyan-300"
            >
              Add
            </button>
          </form>

          <button
            type="button"
            onClick={loadWorkspace}
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-200 flex items-center gap-1"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </header>

      {/* Exactly 6 Main Navigation Sections */}
      <nav className="flex flex-wrap gap-2">
        {(
          [
            ["dashboard", "Dashboard", LayoutDashboard],
            ["branches", "Failure Branch Explorer", GitBranch],
            ["jarvis", "JARVIS Assistant", Cpu],
            ["causal", "Causal Discovery Engine", Activity],
            ["whatif", "What-if Intervention Simulator", Sliders],
            ["predictive", "Predictive Sensor Simulator", TrendingUp],
            ["optimizer", "Intervention Optimization Engine", Target],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setSection(id)}
            className={`flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-medium transition-colors ${
              section === id
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/10"
                : "border-slate-800 text-slate-300 hover:border-slate-700"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </nav>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      {/* 1. DASHBOARD */}
      {section === "dashboard" && dashboardData && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            {[
              [
                "Data Source Mode",
                sourceMode === "simulated_live" ? "SIMULATED LIVE" : "Historical MetroPT-3",
                TEMPORAL_PALETTE.cyan,
              ],
              ["Active Investigations", dashboardData.metrics.unresolved_incidents, TEMPORAL_PALETTE.gold],
              [
                "Candidate Causal Edges",
                causalRun?.edges?.filter((e: any) => e.relationship_tier === "candidate_causal").length ?? 0,
                TEMPORAL_PALETTE.green,
              ],
              [
                "Stream Anomalies",
                liveStatus?.anomaly_count ?? 0,
                TEMPORAL_PALETTE.amber,
              ],
              [
                "Minimal Intervention",
                optResult?.recommended
                  ? `${optResult.recommended.sensor} ${optResult.recommended.delta_percent > 0 ? "+" : ""}${optResult.recommended.delta_percent}%`
                  : "Not Run",
                TEMPORAL_PALETTE.cyan,
              ],
            ].map(([lbl, val, col]) => (
              <div
                key={String(lbl)}
                className="rounded-xl border p-4"
                style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
              >
                <p className="text-xs text-slate-400">{lbl}</p>
                <p className="mt-1 text-lg font-mono font-semibold truncate" style={{ color: String(col) }}>
                  {val}
                </p>
              </div>
            ))}
          </div>

          {/* Software-Based Simulated Live Data Controls */}
          <div
            className="rounded-xl border p-5 space-y-4"
            style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span
                    className={`h-2.5 w-2.5 rounded-full ${
                      liveStatus?.state === "running"
                        ? "bg-emerald-400 animate-pulse"
                        : liveStatus?.state === "paused"
                        ? "bg-amber-400"
                        : "bg-slate-500"
                    }`}
                  />
                  <h2 className="text-sm font-semibold text-slate-100">
                    Software-Based Live Telemetry Stream —{" "}
                    <span className="font-mono text-amber-300">SIMULATED LIVE DATA (No Hardware)</span>
                  </h2>
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  State: <strong className="uppercase">{liveStatus?.state || "stopped"}</strong> • Readings:{" "}
                  {liveStatus?.total_readings ?? 0} • Last causal update:{" "}
                  {liveStatus?.last_causal_update_at || "not yet refreshed"}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={streamScenario}
                  onChange={(e) => setStreamScenario(e.target.value as any)}
                  className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
                >
                  <option value="normal">Scenario: Normal Operation</option>
                  <option value="air_leak">Scenario: Simulated Air Leak</option>
                  <option value="thermal_drift">Scenario: Simulated Thermal Drift</option>
                </select>
                <button
                  type="button"
                  onClick={() => handleStreamAction("start")}
                  className="rounded px-2.5 py-1.5 text-xs font-semibold text-slate-950 flex items-center gap-1"
                  style={{ backgroundColor: TEMPORAL_PALETTE.green }}
                >
                  <Play className="h-3.5 w-3.5" /> Start
                </button>
                <button
                  type="button"
                  onClick={() => handleStreamAction("pause")}
                  className="rounded border border-amber-500/40 px-2.5 py-1.5 text-xs text-amber-300 flex items-center gap-1"
                >
                  <Pause className="h-3.5 w-3.5" /> Pause
                </button>
                <button
                  type="button"
                  onClick={() => handleStreamAction("resume")}
                  className="rounded border border-cyan-500/40 px-2.5 py-1.5 text-xs text-cyan-300"
                >
                  Resume
                </button>
                <button
                  type="button"
                  onClick={() => handleStreamAction("step")}
                  className="rounded border border-slate-600 px-2.5 py-1.5 text-xs text-slate-200 flex items-center gap-1"
                >
                  <StepForward className="h-3.5 w-3.5" /> Step
                </button>
                <button
                  type="button"
                  onClick={() => handleStreamAction("stop")}
                  className="rounded border border-rose-500/40 px-2.5 py-1.5 text-xs text-rose-300 flex items-center gap-1"
                >
                  <Square className="h-3.5 w-3.5" /> Stop
                </button>
              </div>
            </div>

            {liveStatus?.latest_reading && (
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 text-xs">
                {sensorsList.map((s) => (
                  <div key={s} className="rounded border border-slate-800 bg-slate-950/70 p-2.5">
                    <span className="text-[11px] font-mono text-slate-400 block">{s}</span>
                    <span className="font-mono font-semibold text-cyan-300">
                      {liveStatus.latest_reading[s]}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* MetroPT-3 Historical Windows */}
          <div
            className="rounded-xl border p-5 space-y-3"
            style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-100">
                MetroPT-3 Historical Failure Windows (Read-Only Telemetry)
              </h2>
              <span className="text-[11px] text-slate-400">{dashboardData.metropt3.note}</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {(dashboardData.metropt3.failure_windows || []).map((w: any) => (
                <div
                  key={w.id}
                  className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 flex items-center justify-between gap-3 text-xs"
                >
                  <div>
                    <p className="font-semibold text-slate-100">{w.failure}</p>
                    <p className="font-mono text-[11px] text-slate-400">
                      {w.start} → {w.end}
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={busyAction === w.id}
                    onClick={() => handleLaunchMetroWindow(w.id)}
                    className="rounded px-3 py-1.5 text-xs font-semibold text-slate-950"
                    style={{ backgroundColor: TEMPORAL_PALETTE.cyan }}
                  >
                    {busyAction === w.id ? "Loading..." : "Investigate"}
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 2. FAILURE BRANCH EXPLORER */}
      {section === "branches" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <select
                value={selectedIncidentId || ""}
                onChange={(e) => setSelectedIncidentId(e.target.value || null)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
              >
                {incidents.length === 0 && <option value="">No incidents in project</option>}
                {incidents.map((inc) => (
                  <option key={inc.id} value={inc.id}>
                    {inc.title} ({inc.timestamp})
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={() => setSection("whatif")}
              className="rounded border border-cyan-500/40 bg-cyan-500/10 px-3 py-1.5 text-xs text-cyan-300 flex items-center gap-1.5"
            >
              <Sliders className="h-3.5 w-3.5" />
              Test What-If Intervention on Selected Hypothesis
            </button>
          </div>

          {graph && selectedIncidentId ? (
            <BranchTimelineExplorer
              incidentId={selectedIncidentId}
              projectId={projectId}
              nodes={graph.nodes}
              edges={graph.edges}
              timeline={graph.timeline}
              selectedBranchId={selectedBranch?.id || null}
              onSelectBranch={setSelectedBranch}
              onUpdated={loadWorkspace}
            />
          ) : (
            <div
              className="rounded-xl border p-8 text-center text-xs text-slate-400"
              style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
            >
              No investigation branches in project <strong>{projectId}</strong> yet. Select a
              MetroPT-3 failure window on the <strong>Dashboard</strong> to generate competing branches.
            </div>
          )}
        </div>
      )}

      {/* 3. JARVIS ASSISTANT */}
      {section === "jarvis" && (
        <JarvisAssistantPanel
          incidentId={selectedIncidentId}
          projectId={projectId}
          openAlertsCount={openAlertsCount}
        />
      )}

      {/* 4. CAUSAL DISCOVERY ENGINE */}
      {section === "causal" && (
        <div className="space-y-6">
          <div
            className="rounded-xl border p-5 space-y-4"
            style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
          >
            <div className="flex flex-wrap items-end gap-4 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Operating Regime Filter</label>
                <select
                  value={regimeFilter}
                  onChange={(e) => setRegimeFilter(e.target.value)}
                  className="rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                >
                  <option value="all">All Regimes</option>
                  <option value="idle">Idle</option>
                  <option value="normal_operation">Normal Operation</option>
                  <option value="high_load">High Load</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Max Time Lag</label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={maxLag}
                  onChange={(e) => setMaxLag(Number(e.target.value) || 3)}
                  className="w-24 rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Significance α</label>
                <input
                  type="number"
                  step="0.01"
                  min={0.001}
                  max={0.2}
                  value={causalAlpha}
                  onChange={(e) => setCausalAlpha(Number(e.target.value) || 0.05)}
                  className="w-24 rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </div>
              <button
                type="button"
                disabled={busyAction === "causal"}
                onClick={handleRunCausalDiscovery}
                className="rounded px-4 py-2 font-semibold text-slate-950"
                style={{ backgroundColor: TEMPORAL_PALETTE.cyan }}
              >
                {busyAction === "causal" ? "Discovering..." : "Run Causal Discovery"}
              </button>
            </div>
          </div>

          {causalRun && (
            <div className="space-y-4">
              <div
                className="rounded-xl border p-4"
                style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
              >
                <h3 className="text-sm font-semibold text-slate-100 mb-2">
                  Discovered Candidate Causal Graph ({causalRun.source_mode} • n={causalRun.sample_count})
                </h3>
                <div
                  className="rounded-lg border border-slate-800 overflow-hidden"
                  style={{ backgroundColor: TEMPORAL_PALETTE.background }}
                >
                  <svg viewBox="0 0 920 520" className="w-full h-[360px]">
                    <defs>
                      <marker id="arrow" markerWidth="8" markerHeight="8" refX="18" refY="3" orient="auto">
                        <path d="M0,0 L0,6 L8,3 z" fill="#22D3EE" />
                      </marker>
                    </defs>
                    {(causalRun.edges || []).map((e: any, idx: number) => {
                      const s = (causalRun.nodes || []).find((n: any) => n.id === e.source);
                      const t = (causalRun.nodes || []).find((n: any) => n.id === e.target);
                      if (!s || !t) return null;
                      const isCausal = e.relationship_tier === "candidate_causal";
                      return (
                        <g key={idx}>
                          <line
                            x1={s.x}
                            y1={s.y}
                            x2={t.x}
                            y2={t.y}
                            stroke={isCausal ? TEMPORAL_PALETTE.cyan : TEMPORAL_PALETTE.amber}
                            strokeWidth={isCausal ? 2.4 : 1.4}
                            strokeDasharray={isCausal ? undefined : "4 4"}
                            markerEnd="url(#arrow)"
                          />
                        </g>
                      );
                    })}
                    {(causalRun.nodes || []).map((n: any) => (
                      <g key={n.id}>
                        <circle
                          cx={n.x}
                          cy={n.y}
                          r={24}
                          fill={TEMPORAL_PALETTE.panel}
                          stroke={TEMPORAL_PALETTE.gold}
                          strokeWidth={2}
                        />
                        <text
                          x={n.x}
                          y={n.y + 4}
                          textAnchor="middle"
                          fill="#F8FAFC"
                          fontSize="10"
                          fontFamily="monospace"
                        >
                          {n.label}
                        </text>
                      </g>
                    ))}
                  </svg>
                </div>
              </div>

              <div
                className="rounded-xl border p-4 overflow-x-auto text-xs"
                style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
              >
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400">
                      <th className="py-2 pr-4">Direction</th>
                      <th className="py-2 pr-4">Lag</th>
                      <th className="py-2 pr-4">Tier</th>
                      <th className="py-2 pr-4">Partial r</th>
                      <th className="py-2 pr-4">p-value</th>
                      <th className="py-2">Evidence</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {(causalRun.edges || []).map((e: any, i: number) => (
                      <tr key={i}>
                        <td className="py-2 pr-4 font-mono text-cyan-300">
                          {e.source} → {e.target}
                        </td>
                        <td className="py-2 pr-4 font-mono">t-{e.lag}</td>
                        <td className="py-2 pr-4 font-mono text-amber-300">{e.relationship_tier}</td>
                        <td className="py-2 pr-4 font-mono">{e.partial_r}</td>
                        <td className="py-2 pr-4 font-mono">{e.p_value}</td>
                        <td className="py-2 text-slate-300">{e.supporting_evidence}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 5. WHAT-IF INTERVENTION SIMULATOR */}
      {section === "whatif" && (
        <div className="space-y-6">
          <div
            className="rounded-xl border p-5 space-y-4 text-xs"
            style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
          >
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
              <div>
                <label className="block text-slate-400 mb-1">Intervened Parameter do(X)</label>
                <select
                  value={intervenedSensor}
                  onChange={(e) => setIntervenedSensor(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                >
                  {sensorsList.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Target Outcome Sensor</label>
                <select
                  value={targetSensor}
                  onChange={(e) => setTargetSensor(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                >
                  {sensorsList.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">
                  Proposed Change: <strong className="text-cyan-300">{deltaPercent > 0 ? "+" : ""}{deltaPercent}%</strong>
                </label>
                <input
                  type="range"
                  min={-30}
                  max={30}
                  step={1}
                  value={deltaPercent}
                  onChange={(e) => setDeltaPercent(Number(e.target.value))}
                  className="w-full accent-cyan-400"
                />
              </div>
              <button
                type="button"
                disabled={busyAction === "whatif"}
                onClick={handleRunWhatIf}
                className="rounded px-4 py-2 font-semibold text-slate-950"
                style={{ backgroundColor: TEMPORAL_PALETTE.cyan }}
              >
                {busyAction === "whatif" ? "Simulating..." : "Run What-If Intervention"}
              </button>
            </div>
          </div>

          {simResult && (
            <div
              className="rounded-xl border p-5 space-y-4 text-xs"
              style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
            >
              {!simResult.estimable ? (
                <div className="rounded border border-amber-500/40 bg-amber-500/10 p-4 text-amber-200">
                  <strong>Intervention Not Reliably Estimable:</strong> {simResult.reason}
                </div>
              ) : (
                <>
                  <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                    <div className="rounded border border-slate-800 bg-slate-950/70 p-3">
                      <span className="text-slate-400 block">Intervened Input</span>
                      <span className="font-mono text-sm text-cyan-300">
                        {simResult.baseline_value} → {simResult.intervened_value} ({simResult.delta_percent}%)
                      </span>
                    </div>
                    <div className="rounded border border-slate-800 bg-slate-950/70 p-3">
                      <span className="text-slate-400 block">Target Outcome ({simResult.target_sensor})</span>
                      <span className="font-mono text-sm text-slate-100">
                        {simResult.baseline_outcome} → {simResult.intervention_outcome} ({simResult.outcome_change_percent}%)
                      </span>
                    </div>
                    <div className="rounded border border-slate-800 bg-slate-950/70 p-3">
                      <span className="text-slate-400 block">Failure Risk Proxy</span>
                      <span className="font-mono text-sm text-emerald-300">
                        {simResult.failure_risk_before} → {simResult.failure_risk_after}
                      </span>
                    </div>
                    <div className="rounded border border-slate-800 bg-slate-950/70 p-3">
                      <span className="text-slate-400 block">Residual Uncertainty</span>
                      <span className="font-mono text-sm text-amber-300">σ = {simResult.uncertainty_std}</span>
                    </div>
                  </div>
                  <p className="text-slate-300">{simResult.confidence_note}</p>
                </>
              )}
            </div>
          )}

          {simHistory.length > 0 && (
            <div
              className="rounded-xl border p-4 text-xs space-y-2"
              style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
            >
              <h4 className="font-semibold text-slate-200">Scenario Comparison History</h4>
              {simHistory.map((s) => (
                <div key={s.id} className="flex justify-between border-b border-slate-800 pb-1.5 font-mono">
                  <span>
                    do({s.intervened_sensor} {s.delta_percent > 0 ? "+" : ""}{s.delta_percent}%) → {s.target_sensor}
                  </span>
                  <span className="text-cyan-300">
                    {s.baseline_outcome} → {s.intervention_outcome} ({s.outcome_change_percent}%)
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 6. PREDICTIVE SENSOR SIMULATOR (STATISTICAL RANDOM FOREST FORECASTING) */}
      {section === "predictive" && (
        <PredictiveSimulatorPanel
          projectId={projectId}
          onNavigateWhatIf={() => setSection("whatif")}
        />
      )}

      {/* 7. INTERVENTION OPTIMIZATION ENGINE (MINIMAL INTERVENTION INTELLIGENCE) */}
      {section === "optimizer" && (
        <div className="space-y-6">
          <div
            className="rounded-xl border p-5 space-y-4 text-xs"
            style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
          >
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
              <div>
                <label className="block text-slate-400 mb-1">Target Outcome Sensor</label>
                <select
                  value={optTarget}
                  onChange={(e) => setOptTarget(e.target.value)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                >
                  {sensorsList.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Objective Direction</label>
                <select
                  value={optDirection}
                  onChange={(e) => setOptDirection(e.target.value as any)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                >
                  <option value="reduce">Reduce Target</option>
                  <option value="increase">Increase Target</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Target Improvement (%)</label>
                <input
                  type="number"
                  step="0.5"
                  min={0.5}
                  max={35}
                  value={optImprovement}
                  onChange={(e) => setOptImprovement(Number(e.target.value) || 2.0)}
                  className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </div>
              <button
                type="button"
                disabled={busyAction === "optimize"}
                onClick={handleRunOptimizer}
                className="rounded px-4 py-2 font-semibold text-slate-950 flex items-center justify-center gap-1.5"
                style={{ backgroundColor: TEMPORAL_PALETTE.gold }}
              >
                <Sparkles className="h-3.5 w-3.5" />
                {busyAction === "optimize" ? "Optimizing..." : "Find Minimal Intervention"}
              </button>
            </div>
          </div>

          {optResult && (
            <div className="space-y-4">
              <div
                className="rounded-xl border p-5 space-y-2 text-xs"
                style={{
                  backgroundColor: TEMPORAL_PALETTE.panel,
                  borderColor: optResult.feasible_found ? TEMPORAL_PALETTE.green : TEMPORAL_PALETTE.amber,
                }}
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-100">
                    {optResult.feasible_found
                      ? "Smallest Effective Intervention Found (Advisory)"
                      : "No Feasible Intervention Met Target"}
                  </h3>
                  <span className="font-mono text-amber-300">Advisory Only • Human Approval Required</span>
                </div>
                <p className="text-slate-200 text-sm">{optResult.explanation}</p>
                <p className="text-slate-400">{optResult.uncertainty_note}</p>
              </div>

              {(optResult.candidates || []).length > 0 && (
                <div
                  className="rounded-xl border p-4 overflow-x-auto text-xs"
                  style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
                >
                  <h4 className="font-semibold text-slate-200 mb-3">
                    Evaluated Candidate Interventions Comparison
                  </h4>
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400">
                        <th className="py-2 pr-4">Parameter</th>
                        <th className="py-2 pr-4">Delta</th>
                        <th className="py-2 pr-4">Achieved Improvement</th>
                        <th className="py-2 pr-4">Weighted Cost</th>
                        <th className="py-2 pr-4">Meets Target</th>
                        <th className="py-2">Uncertainty</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 font-mono">
                      {optResult.candidates.map((c: any, idx: number) => (
                        <tr key={idx}>
                          <td className="py-2 pr-4 text-cyan-300">{c.sensor}</td>
                          <td className="py-2 pr-4">{c.delta_percent > 0 ? "+" : ""}{c.delta_percent}%</td>
                          <td className="py-2 pr-4">{c.achieved_improvement_percent}%</td>
                          <td className="py-2 pr-4">{c.weighted_cost}</td>
                          <td className="py-2 pr-4">
                            <span className={c.meets_target ? "text-emerald-400" : "text-slate-500"}>
                              {c.meets_target ? "YES" : "NO"}
                            </span>
                          </td>
                          <td className="py-2">σ={c.uncertainty_std}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default TemporalIntelligenceWorkspace;
