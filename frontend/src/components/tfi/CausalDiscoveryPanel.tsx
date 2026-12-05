"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Activity, ShieldAlert } from "lucide-react";
import { tfiFetch } from "@/lib/tfiApi";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

export function CausalDiscoveryPanel({ projectId }: { projectId: string }) {
  const [sourceMode, setSourceMode] = useState<"historical_csv" | "simulated_live">(
    "historical_csv"
  );
  const [regimeFilter, setRegimeFilter] = useState("all");
  const [maxLag, setMaxLag] = useState(3);
  const [alpha, setAlpha] = useState(0.05);
  const [causalRun, setCausalRun] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadLatest = useCallback(async () => {
    try {
      const latest = await tfiFetch<any | null>(
        `/causal-discovery/latest?project_id=${encodeURIComponent(projectId)}`
      );
      if (latest) setCausalRun(latest);
    } catch {
      // Ignore if none yet
    }
  }, [projectId]);

  useEffect(() => {
    loadLatest();
  }, [loadLatest]);

  const handleRun = async () => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await tfiFetch<any>("/causal-discovery/run", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          source_mode: sourceMode,
          regime_filter: regimeFilter,
          max_lag: maxLag,
          alpha,
          max_rows: 3000,
        }),
      });
      setCausalRun(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Causal discovery failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          <strong>Lagged Conditional Independence Discovery:</strong> Estimates directed candidate
          causal links using partial correlations controlling for target history and confounders.
          Assumes causal sufficiency; edges are candidate hypotheses, not proven physical causation.
        </span>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      <Card>
        <CardContent className="p-4 grid grid-cols-1 md:grid-cols-5 gap-4 items-end text-xs">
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
            <label className="block text-slate-300 mb-1.5">Operating Regime Filter</label>
            <select
              value={regimeFilter}
              onChange={(e) => setRegimeFilter(e.target.value)}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            >
              <option value="all">All Regimes</option>
              <option value="idle">Idle</option>
              <option value="normal_operation">Normal Operation</option>
              <option value="high_load">High Load</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-300 mb-1.5">Max Time Lag</label>
            <input
              type="number"
              min={1}
              max={5}
              value={maxLag}
              onChange={(e) => setMaxLag(Math.max(1, Math.min(5, Number(e.target.value))))}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            />
          </div>
          <div>
            <label className="block text-slate-300 mb-1.5">Significance α</label>
            <input
              type="number"
              step="0.01"
              min={0.001}
              max={0.2}
              value={alpha}
              onChange={(e) => setAlpha(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-slate-100"
            />
          </div>
          <Button disabled={busy} onClick={handleRun} className="w-full">
            <Activity className="h-4 w-4" />
            {busy ? "Discovering..." : "Run Causal Discovery"}
          </Button>
        </CardContent>
      </Card>

      {causalRun && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card className="lg:col-span-6">
            <CardHeader
              title="Discovered Candidate Causal DAG"
              subtitle={`${causalRun.sample_count ?? 0} samples • ${
                causalRun.candidate_causal_count ?? 0
              } candidate causal edge(s)`}
              action={<Badge tone="info">Directed Lagged DAG</Badge>}
            />
            <CardContent>
              <svg
                viewBox="0 0 920 520"
                className="w-full h-[380px] rounded-lg border border-slate-800 bg-navy-950/90"
              >
                <defs>
                  <marker
                    id="tfi-arrow"
                    markerWidth="8"
                    markerHeight="8"
                    refX="20"
                    refY="4"
                    orient="auto"
                  >
                    <path d="M0,0 L8,4 L0,8 Z" fill="#22D3EE" />
                  </marker>
                </defs>
                {(causalRun.edges || []).map((e: any, idx: number) => {
                  const s = (causalRun.nodes || []).find((n: any) => n.id === e.source);
                  const t = (causalRun.nodes || []).find((n: any) => n.id === e.target);
                  if (!s || !t) return null;
                  const isCandidate = e.relationship_tier === "candidate_causal";
                  return (
                    <line
                      key={`${e.source}-${e.target}-${idx}`}
                      x1={s.x}
                      y1={s.y}
                      x2={t.x}
                      y2={t.y}
                      stroke={isCandidate ? "#22D3EE" : "#A78BFA"}
                      strokeWidth={isCandidate ? 2.4 : 1.4}
                      strokeDasharray={isCandidate ? undefined : "4 3"}
                      strokeOpacity={0.78}
                      markerEnd="url(#tfi-arrow)"
                    />
                  );
                })}
                {(causalRun.nodes || []).map((n: any) => (
                  <g key={n.id}>
                    <circle
                      cx={n.x}
                      cy={n.y}
                      r={24}
                      fill="#0F172A"
                      stroke="#3B82F6"
                      strokeWidth={2}
                    />
                    <text
                      x={n.x}
                      y={n.y + 38}
                      textAnchor="middle"
                      fontSize={12}
                      fill="#E2E8F0"
                    >
                      {n.label}
                    </text>
                  </g>
                ))}
              </svg>
            </CardContent>
          </Card>

          <Card className="lg:col-span-6">
            <CardHeader
              title="Discovered Causal Edges"
              subtitle="Sorted by partial correlation magnitude and statistical significance"
            />
            <CardContent>
              <div className="overflow-x-auto max-h-[380px] overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400">
                    <tr>
                      <th className="py-2 pr-2">Direction</th>
                      <th className="py-2 pr-2">Lag</th>
                      <th className="py-2 pr-2">Tier</th>
                      <th className="py-2 pr-2">Partial r</th>
                      <th className="py-2">p-value</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {(causalRun.edges || []).map((e: any, i: number) => (
                      <tr key={i}>
                        <td className="py-2 pr-2 font-mono text-cyan-300">
                          {e.source} → {e.target}
                        </td>
                        <td className="py-2 pr-2 text-slate-300">t-{e.lag}</td>
                        <td className="py-2 pr-2">
                          <Badge
                            tone={
                              e.relationship_tier === "candidate_causal" ? "info" : "purple"
                            }
                          >
                            {e.relationship_tier}
                          </Badge>
                        </td>
                        <td className="py-2 pr-2 font-mono text-slate-200">{e.partial_r}</td>
                        <td className="py-2 font-mono text-slate-400">
                          {e.p_value_display || e.p_value}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
