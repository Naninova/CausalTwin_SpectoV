"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ShieldAlert, Sliders } from "lucide-react";
import { useActiveProject } from "@/hooks/useActiveProject";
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

export default function WhatIfPage() {
  const { activeProjectId } = useActiveProject();
  const projectScope = activeProjectId || "demo-apu-project";

  const [sourceMode, setSourceMode] = useState<"historical_csv" | "simulated_live">(
    "historical_csv"
  );
  const [intervenedSensor, setIntervenedSensor] = useState("Motor_current");
  const [targetSensor, setTargetSensor] = useState("Oil_temperature");
  const [deltaPercent, setDeltaPercent] = useState(-7);
  const [simResult, setSimResult] = useState<any | null>(null);
  const [simHistory, setSimHistory] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    try {
      const hist = await tfiFetch<any[]>(
        `/what-if/history?project_id=${encodeURIComponent(projectScope)}`
      );
      setSimHistory(hist);
      if (hist.length > 0 && !simResult) {
        setSimResult(hist[0]);
      }
    } catch {
      // Ignore if backend unavailable initially
    }
  }, [projectScope, simResult]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleSimulate = async () => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await tfiFetch<any>("/what-if/simulate", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectScope,
          source_mode: sourceMode,
          intervened_sensor: intervenedSensor,
          target_sensor: targetSensor,
          delta_percent: deltaPercent,
          max_rows: 3000,
        }),
      });
      setSimResult(res);
      await loadHistory();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "What-if simulation failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <Badge tone="purple">CAUSAL INTERVENTION ENGINE</Badge>
          <Badge tone="info">do(X) Structural Propagation</Badge>
        </div>
        <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
          What-if Intervention Simulator
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Estimate hypothetical downstream effects using the discovered candidate causal DAG (distinct from the statistical Random Forest Predictive Sensor Simulator).
        </p>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          <strong>Causal Model Scope:</strong> Estimates downstream shifts via{" "}
          <code>do(X)</code> propagation along discovered candidate causal edges. If no causal
          path exists between the selected sensors, the simulator reports{" "}
          <code>estimable = false</code> rather than fabricating a causal effect.
        </span>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      <Card>
        <CardHeader title="Intervention Parameters" subtitle={`Project scope: ${projectScope}`} />
        <CardContent className="grid grid-cols-1 md:grid-cols-5 gap-4 items-end text-xs">
          <div>
            <label className="block text-slate-300 mb-1.5">Data Source</label>
            <select
              value={sourceMode}
              onChange={(e) => setSourceMode(e.target.value as any)}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            >
              <option value="historical_csv">Historical MetroPT-3 CSV</option>
              <option value="simulated_live">SIMULATED LIVE DATA</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-300 mb-1.5">Intervened Parameter do(X)</label>
            <select
              value={intervenedSensor}
              onChange={(e) => setIntervenedSensor(e.target.value)}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            >
              {SENSORS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-slate-300 mb-1.5">Target Outcome Sensor</label>
            <select
              value={targetSensor}
              onChange={(e) => setTargetSensor(e.target.value)}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            >
              {SENSORS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-slate-300 mb-1.5">
              Proposed Change:{" "}
              <span className="font-mono text-cyan-300">
                {deltaPercent > 0 ? `+${deltaPercent}%` : `${deltaPercent}%`}
              </span>
            </label>
            <input
              type="range"
              min={-50}
              max={50}
              step={1}
              value={deltaPercent}
              onChange={(e) => setDeltaPercent(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>
          <Button disabled={busy} onClick={handleSimulate} className="w-full">
            <Sliders className="h-4 w-4" />
            {busy ? "Simulating..." : "Run What-If Intervention"}
          </Button>
        </CardContent>
      </Card>

      {simResult && (
        <Card>
          <CardHeader
            title="Causal Intervention Estimate"
            subtitle={simResult.confidence_note || simResult.reason || ""}
            action={
              <Badge tone={simResult.estimable ? "success" : "warning"}>
                {simResult.estimable ? "ESTIMABLE" : "NOT ESTIMABLE"}
              </Badge>
            }
          />
          <CardContent className="space-y-4">
            {!simResult.estimable ? (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
                Intervention Not Reliably Estimable: {simResult.reason}
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-4">
                  <div className="text-xs text-slate-400">Intervened Input</div>
                  <div className="mt-1 text-base font-mono font-semibold text-cyan-300">
                    {simResult.intervened_sensor}: {simResult.baseline_value} →{" "}
                    {simResult.intervened_value}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-4">
                  <div className="text-xs text-slate-400">
                    Target Outcome ({simResult.target_sensor})
                  </div>
                  <div className="mt-1 text-base font-mono font-semibold text-slate-100">
                    {simResult.baseline_outcome} → {simResult.intervention_outcome} (
                    {simResult.outcome_change_percent}%)
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-4">
                  <div className="text-xs text-slate-400">Failure Risk Proxy</div>
                  <div className="mt-1 text-base font-mono font-semibold text-emerald-300">
                    {(simResult.failure_risk_before * 100).toFixed(1)}% →{" "}
                    {(simResult.failure_risk_after * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-navy-950/75 p-4">
                  <div className="text-xs text-slate-400">Residual Uncertainty</div>
                  <div className="mt-1 text-base font-mono font-semibold text-violet-300">
                    ±{simResult.uncertainty_std}
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {simHistory.length > 0 && (
        <Card>
          <CardHeader title="Scenario Comparison History" subtitle="Persisted causal what-if evaluations" />
          <CardContent className="space-y-2 text-xs">
            {simHistory.map((s) => (
              <div
                key={s.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-navy-950/70 px-3 py-2"
              >
                <span className="font-mono text-slate-200">
                  do({s.intervened_sensor} {s.delta_percent > 0 ? `+${s.delta_percent}` : s.delta_percent}
                  %) → {s.target_sensor}
                </span>
                <span className="font-mono text-cyan-300">
                  {s.baseline_outcome} → {s.intervention_outcome} ({s.outcome_change_percent}%)
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
