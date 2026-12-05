"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ShieldAlert, Target } from "lucide-react";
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

export default function OptimizationPage() {
  const { activeProjectId } = useActiveProject();
  const projectScope = activeProjectId || "demo-apu-project";

  const [sourceMode, setSourceMode] = useState<"historical_csv" | "simulated_live">(
    "historical_csv"
  );
  const [targetSensor, setTargetSensor] = useState("Oil_temperature");
  const [direction, setDirection] = useState<"reduce" | "increase">("reduce");
  const [improvement, setImprovement] = useState(2.0);
  const [optResult, setOptResult] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadLatest = useCallback(async () => {
    try {
      const latest = await tfiFetch<any | null>(
        `/optimization/latest?project_id=${encodeURIComponent(projectScope)}`
      );
      if (latest) setOptResult(latest);
    } catch {
      // Ignore if none yet
    }
  }, [projectScope]);

  useEffect(() => {
    loadLatest();
  }, [loadLatest]);

  const handleOptimize = async () => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await tfiFetch<any>("/optimization/minimal-intervention", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectScope,
          source_mode: sourceMode,
          target_sensor: targetSensor,
          target_improvement_percent: improvement,
          direction,
          max_rows: 3000,
        }),
      });
      setOptResult(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Optimization failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <Badge tone="purple">MINIMAL INTERVENTION INTELLIGENCE</Badge>
          <Badge tone="info">Advisory Only • Human Approval Required</Badge>
        </div>
        <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
          Intervention Optimization Engine
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Compares feasible candidate interventions under operational bounds and cost weights to identify the smallest effective intervention achieving your improvement target.
        </p>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          <strong>Strictly Advisory:</strong> Recommendations are ranked by minimal weighted
          intervention cost along the candidate causal DAG. Engineer review and approval are
          required before any physical machine adjustment.
        </span>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      <Card>
        <CardHeader title="Optimization Objective" subtitle={`Project scope: ${projectScope}`} />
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
            <label className="block text-slate-300 mb-1.5">Objective Direction</label>
            <select
              value={direction}
              onChange={(e) => setDirection(e.target.value as any)}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            >
              <option value="reduce">Reduce Target</option>
              <option value="increase">Increase Target</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-300 mb-1.5">Target Improvement (%)</label>
            <input
              type="number"
              step="0.5"
              min={0.5}
              max={35}
              value={improvement}
              onChange={(e) => setImprovement(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            />
          </div>
          <Button disabled={busy} onClick={handleOptimize} className="w-full">
            <Target className="h-4 w-4" />
            {busy ? "Optimizing..." : "Find Minimal Intervention"}
          </Button>
        </CardContent>
      </Card>

      {optResult && (
        <Card>
          <CardHeader
            title={
              optResult.feasible_found
                ? `Smallest Effective Intervention Found (Target >= ${optResult.target_improvement_percent}%)`
                : `No Feasible Intervention Met Target (>= ${optResult.target_improvement_percent}%)`
            }
            subtitle={optResult.uncertainty_note}
            action={
              <Badge tone={optResult.feasible_found ? "success" : "warning"}>
                Advisory Only • Human Approval Required
              </Badge>
            }
          />
          <CardContent className="space-y-4">
            {Number(optResult.target_improvement_percent) !== Number(improvement) && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                Displayed results are for a previous target of{" "}
                <strong>{optResult.target_improvement_percent}%</strong>. Click{" "}
                <strong>Find Minimal Intervention</strong> to evaluate your current{" "}
                <strong>{improvement}%</strong> target.
              </div>
            )}
            <p className="text-sm text-slate-200">{optResult.explanation}</p>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Parameter</th>
                    <th className="py-2 pr-3">Delta</th>
                    <th className="py-2 pr-3">Achieved Improvement</th>
                    <th className="py-2 pr-3">Weighted Cost</th>
                    <th className="py-2 pr-3">Meets Target</th>
                    <th className="py-2">Uncertainty</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {(optResult.candidates || []).map((c: any, idx: number) => (
                    <tr key={idx}>
                      <td className="py-2 pr-3 font-mono text-cyan-300">{c.sensor}</td>
                      <td className="py-2 pr-3 font-mono text-slate-200">
                        {c.delta_percent > 0 ? `+${c.delta_percent}%` : `${c.delta_percent}%`}
                      </td>
                      <td className="py-2 pr-3 font-mono text-slate-200">
                        {c.achieved_improvement_percent}%
                      </td>
                      <td className="py-2 pr-3 font-mono text-slate-300">{c.weighted_cost}</td>
                      <td className="py-2 pr-3">
                        <Badge tone={c.meets_target ? "success" : "warning"}>
                          {c.meets_target ? "YES" : "NO"}
                        </Badge>
                      </td>
                      <td className="py-2 font-mono text-slate-400">σ={c.uncertainty_std}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
