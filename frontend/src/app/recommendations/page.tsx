"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckSquare,
  Lightbulb,
  PlusCircle,
  ShieldAlert,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber } from "@/lib/format";
import { useToast } from "@/hooks/useToast";
import { useActiveProject } from "@/hooks/useActiveProject";
import type { AnalysisRun, RecommendationItem } from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";

export default function RecommendationsPage() {
  const { pushToast } = useToast();
  const { activeProjectId } = useActiveProject();

  const [recs, setRecs] = useState<RecommendationItem[]>([]);
  const [runs, setRuns] = useState<AnalysisRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState("");
  const [priorityFilter, setPriorityFilter] = useState<string>("all");
  const [dateFrom, setDateFrom] = useState<string>("");
  const [selectedRec, setSelectedRec] = useState<RecommendationItem | null>(null);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [recList, runList] = await Promise.all([
        api.listRecommendations({
          project_id: activeProjectId || undefined,
          priority: priorityFilter,
          date_from: dateFrom || undefined,
        }),
        api.listAnalysisRuns({
          project_id: activeProjectId || undefined,
          analysis_type: "anomaly_detection",
        }),
      ]);
      setRecs(recList);
      setRuns(runList);
      if (!selectedRunId && runList[0]) {
        setSelectedRunId(runList[0].id);
      }
      if (recList[0]) {
        setSelectedRec((prev) =>
          prev && recList.some((r) => r.id === prev.id) ? prev : recList[0]
        );
      } else {
        setSelectedRec(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load recommendations.");
    } finally {
      setLoading(false);
    }
  }, [activeProjectId, priorityFilter, dateFrom, selectedRunId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleGenerate = async () => {
    if (!selectedRunId) {
      pushToast({
        title: "No anomaly run selected",
        description: "Run Isolation Forest on the Analysis page first.",
        variant: "warning",
      });
      return;
    }
    setGenerating(true);
    try {
      const created = await api.generateRecommendations({
        analysis_run_id: selectedRunId,
        project_id: activeProjectId,
      });
      pushToast({
        title: "Investigation guidance generated",
        description: `Created ${created.length} traceable recommendation(s).`,
        variant: "success",
      });
      await loadData();
      if (created[0]) setSelectedRec(created[0]);
    } catch (err) {
      pushToast({
        title: "Generation failed",
        description: err instanceof Error ? err.message : "Unable to generate recommendations.",
        variant: "error",
      });
    } finally {
      setGenerating(false);
    }
  };

  if (loading && recs.length === 0 && runs.length === 0) {
    return <LoadingState message="Loading evidence-based recommendations..." />;
  }
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  const highCount = recs.filter((r) => r.priority === "high").length;
  const medCount = recs.filter((r) => r.priority === "medium").length;
  const lowCount = recs.filter((r) => r.priority === "low").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="info">ACT</Badge>
            <Badge tone="neutral">Traceable Investigation Guidance</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
            Evidence-Based Investigation Recommendations
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Rule-based investigation priorities linked directly to completed anomaly runs and sensor statistics.
          </p>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          <strong>Investigation Guidance Only:</strong> Recommendations are prioritized prompts for
          reliability engineers (High ≥ 5%, Medium 2%–5%, Low &lt; 2% anomaly rate). They are{" "}
          <strong>not</strong> confirmed mechanical fault diagnoses.
        </span>
      </div>

      {/* Generate from Stored Run + Filters */}
      <Card>
        <CardContent className="p-4 grid grid-cols-1 lg:grid-cols-12 gap-4 items-end">
          <div className="lg:col-span-5">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Source Anomaly Detection Run
            </label>
            <select
              value={selectedRunId}
              onChange={(e) => setSelectedRunId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
            >
              <option value="">
                {runs.length === 0 ? "No completed anomaly runs yet" : "-- Select Run --"}
              </option>
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.dataset_name || r.dataset_id} • {r.anomaly_rate.toFixed(2)}% ({formatDateTime(r.created_at)})
                </option>
              ))}
            </select>
          </div>

          <div className="lg:col-span-2">
            <Button
              onClick={handleGenerate}
              loading={generating}
              disabled={!selectedRunId}
              className="w-full"
            >
              <PlusCircle className="h-3.5 w-3.5" />
              Generate
            </Button>
          </div>

          <div className="lg:col-span-3">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Priority Filter</label>
            <div className="flex gap-1.5">
              {["all", "high", "medium", "low"].map((p) => (
                <Button
                  key={p}
                  size="sm"
                  variant={priorityFilter === p ? "primary" : "secondary"}
                  onClick={() => setPriorityFilter(p)}
                >
                  {p.toUpperCase()}
                </Button>
              ))}
            </div>
          </div>

          <div className="lg:col-span-2">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">From Date</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
        </CardContent>
      </Card>

      {/* Priority Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="border-rose-500/25">
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">High Priority (≥ 5%)</p>
              <p className="mt-1 text-2xl font-mono font-semibold text-rose-300">{highCount}</p>
            </div>
            <Badge tone="danger">HIGH</Badge>
          </CardContent>
        </Card>
        <Card className="border-amber-500/25">
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Medium Priority (2% – 5%)</p>
              <p className="mt-1 text-2xl font-mono font-semibold text-amber-300">{medCount}</p>
            </div>
            <Badge tone="warning">MEDIUM</Badge>
          </CardContent>
        </Card>
        <Card className="border-cyan-500/25">
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Low Priority (&lt; 2%)</p>
              <p className="mt-1 text-2xl font-mono font-semibold text-cyan-300">{lowCount}</p>
            </div>
            <Badge tone="info">LOW</Badge>
          </CardContent>
        </Card>
      </div>

      {recs.length === 0 ? (
        <EmptyState
          title="No Recommendations Generated Yet"
          description="Run Isolation Forest anomaly detection on the Analysis page, then generate traceable investigation recommendations from the completed run."
          actionLabel="Go to Analysis"
          actionHref="/analysis"
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          {/* Recommendation Cards List */}
          <div className="xl:col-span-6 space-y-3">
            {recs.map((rec) => {
              const active = selectedRec?.id === rec.id;
              return (
                <Card
                  key={rec.id}
                  className={`cursor-pointer transition-colors ${
                    active ? "border-cyan-500/60 bg-cyan-500/5" : "hover:border-slate-700"
                  }`}
                >
                  <div onClick={() => setSelectedRec(rec)} className="p-4 space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Lightbulb className="h-4 w-4 text-cyan-400 shrink-0" />
                        <h3 className="text-sm font-semibold text-slate-100">{rec.title}</h3>
                      </div>
                      <Badge
                        tone={
                          rec.priority === "high"
                            ? "danger"
                            : rec.priority === "medium"
                            ? "warning"
                            : "info"
                        }
                      >
                        {rec.priority.toUpperCase()}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-300 leading-relaxed">{rec.rationale}</p>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                      <span>Evidence: {rec.evidence_strength}</span>
                      <span>•</span>
                      <span className="font-mono">
                        Run: {rec.analysis_run_id ? rec.analysis_run_id.slice(0, 8) : "—"}
                      </span>
                      <span>•</span>
                      <span>{formatDateTime(rec.created_at)}</span>
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>

          {/* Traceable Evidence Panel */}
          {selectedRec && (
            <Card className="xl:col-span-6">
              <CardHeader
                title="Supporting Evidence & Investigation Actions"
                subtitle={`Dataset: ${selectedRec.dataset_name || selectedRec.dataset_id || "—"}`}
                action={
                  <Link href="/history">
                    <Button size="sm" variant="secondary">
                      View in History
                    </Button>
                  </Link>
                }
              />
              <CardContent className="space-y-5 text-xs">
                <div className="grid grid-cols-3 gap-3">
                  <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3">
                    <span className="text-slate-400 block">Records Evaluated</span>
                    <span className="mt-1 font-mono text-sm font-semibold text-slate-100 block">
                      {formatNumber(selectedRec.supporting_evidence.total_records_analyzed)}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3">
                    <span className="text-slate-400 block">Flagged Unusual</span>
                    <span className="mt-1 font-mono text-sm font-semibold text-amber-300 block">
                      {formatNumber(selectedRec.supporting_evidence.detected_anomalies_count)}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3">
                    <span className="text-slate-400 block">Anomaly Rate</span>
                    <span className="mt-1 font-mono text-sm font-semibold text-cyan-300 block">
                      {Number(selectedRec.supporting_evidence.anomaly_rate_percent ?? 0).toFixed(2)}%
                    </span>
                  </div>
                </div>

                {/* Top Deviating Sensors */}
                {(selectedRec.supporting_evidence.top_deviating_sensors || []).length > 0 && (
                  <div>
                    <h4 className="font-semibold text-slate-200 mb-2">
                      Top Deviating Sensors (Normal vs Flagged Mean)
                    </h4>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {selectedRec.supporting_evidence.top_deviating_sensors.map((s: any) => (
                        <div
                          key={s.sensor}
                          className="rounded border border-slate-800 bg-navy-950/60 p-2.5 flex justify-between"
                        >
                          <span className="font-mono text-slate-200">{s.sensor}</span>
                          <span className="font-mono text-cyan-300">
                            z={s.mean_z_shift ?? "—"} ({s.normal_mean} → {s.anomaly_mean})
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Related Correlations */}
                {(selectedRec.supporting_evidence.related_correlations || []).length > 0 && (
                  <div>
                    <h4 className="font-semibold text-slate-200 mb-2">
                      Related Statistical Correlations (Non-Causal)
                    </h4>
                    <div className="flex flex-wrap gap-2">
                      {selectedRec.supporting_evidence.related_correlations.map(
                        (c: any, idx: number) => (
                          <Badge key={idx} tone="neutral">
                            {c.source} ↔ {c.target} (r={Number(c.correlation).toFixed(2)})
                          </Badge>
                        )
                      )}
                    </div>
                  </div>
                )}

                {/* Suggested Actions */}
                <div>
                  <h4 className="font-semibold text-slate-200 mb-2">
                    Suggested Engineering Investigation Actions
                  </h4>
                  <ul className="space-y-2">
                    {selectedRec.suggested_actions.map((act, i) => (
                      <li
                        key={i}
                        className="flex items-start gap-2 rounded-lg border border-slate-800/80 bg-navy-950/60 p-2.5 text-slate-300"
                      >
                        <CheckSquare className="h-4 w-4 text-cyan-400 shrink-0 mt-0.5" />
                        <span>{act}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Uncertainty Note */}
                <div className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-amber-200/90">
                  <strong>Uncertainty & Limitations: </strong>
                  {selectedRec.uncertainty_note}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
