"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, FileText, History, Search } from "lucide-react";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber } from "@/lib/format";
import { useToast } from "@/hooks/useToast";
import { useActiveProject } from "@/hooks/useActiveProject";
import type { HistoryDetailResponse, HistoryResponse } from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/Table";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";

export default function HistoryPage() {
  const { pushToast } = useToast();
  const { activeProjectId } = useActiveProject();

  const [history, setHistory] = useState<HistoryResponse | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<HistoryDetailResponse | null>(null);

  const [search, setSearch] = useState("");
  const [analysisType, setAnalysisType] = useState("all");
  const [sortOrder, setSortOrder] = useState<"desc" | "asc">("desc");
  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getHistory({
        project_id: activeProjectId || undefined,
        analysis_type: analysisType,
        search: search.trim() || undefined,
        sort: sortOrder,
      });
      setHistory(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load investigation history.");
    } finally {
      setLoading(false);
    }
  }, [activeProjectId, analysisType, search, sortOrder]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const inspectRun = async (runId: string) => {
    setLoadingDetail(true);
    try {
      const detail = await api.getHistoryDetail(runId);
      setSelectedDetail(detail);
    } catch (err) {
      pushToast({
        title: "Unable to load report details",
        description: err instanceof Error ? err.message : "Failed to fetch run detail.",
        variant: "error",
      });
    } finally {
      setLoadingDetail(false);
    }
  };

  if (loading && !history) return <LoadingState message="Loading investigation history..." />;
  if (error) return <ErrorState message={error} onRetry={loadHistory} />;

  const runs = history?.analysis_runs || [];
  const sims = history?.simulation_runs || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="neutral">ARCHIVE</Badge>
            <Badge tone="info">SQLite Persisted Audit Trail</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
            Investigation History & Report Exports
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Review past analysis runs, linked recommendations, predictive simulations, and export structured reports.
          </p>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4 flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between">
          <div className="relative flex-1 max-w-md">
            <Search className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by model, dataset, project, or analysis type..."
              className="w-full rounded-lg border border-slate-700/80 bg-navy-950 pl-9 pr-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-500/70 focus:outline-none"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {[
              { id: "all", label: "All Types" },
              { id: "anomaly_detection", label: "Anomaly Detection" },
              { id: "sensor_correlation", label: "Correlations" },
            ].map((t) => (
              <Button
                key={t.id}
                size="sm"
                variant={analysisType === t.id ? "primary" : "secondary"}
                onClick={() => setAnalysisType(t.id)}
              >
                {t.label}
              </Button>
            ))}
            <select
              value={sortOrder}
              onChange={(e) => setSortOrder(e.target.value as "asc" | "desc")}
              className="rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-200"
            >
              <option value="desc">Newest First</option>
              <option value="asc">Oldest First</option>
            </select>
          </div>
        </CardContent>
      </Card>

      {runs.length === 0 && sims.length === 0 ? (
        <EmptyState
          title="No Investigation Runs Recorded Yet"
          description="Execute anomaly detection, correlation analysis, or predictive simulations to build your investigation archive."
          actionLabel="Go to Analysis"
          actionHref="/analysis"
        />
      ) : (
        <>
          {/* Analysis Runs Table */}
          <Card>
            <CardHeader
              title={`Analysis Run History (${runs.length})`}
              subtitle="Click Inspect Report to view full details and export JSON / CSV / Markdown"
              action={<History className="h-4 w-4 text-cyan-400" />}
            />
            <DataTable
              headers={[
                "Timestamp",
                "Project",
                "Dataset",
                "Type / Model",
                "Result Summary",
                "Recommendations",
                "Actions",
              ]}
            >
              {runs.map((run) => (
                <tr key={run.id} className="hover:bg-navy-850/40">
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-300 whitespace-nowrap">
                    {formatDateTime(run.created_at)}
                  </td>
                  <td className="px-4 py-3 text-slate-200">{run.project_name || "Unassigned"}</td>
                  <td className="px-4 py-3 text-cyan-300">{run.dataset_name || run.dataset_id}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-100">{run.analysis_type}</div>
                    <div className="text-[11px] text-slate-400 font-mono">{run.model_name}</div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px]">
                    {run.analysis_type === "anomaly_detection"
                      ? `${formatNumber(run.detected_anomalies_count)} / ${formatNumber(
                          run.total_records_analyzed
                        )} (${run.anomaly_rate.toFixed(2)}%)`
                      : `${run.detected_anomalies_count} pairs (${formatNumber(
                          run.total_records_analyzed
                        )} rows)`}
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={run.recommendations.length > 0 ? "success" : "neutral"}>
                      {run.recommendations.length} linked
                    </Badge>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <Button size="sm" variant="secondary" onClick={() => inspectRun(run.id)}>
                        <FileText className="h-3.5 w-3.5" />
                        Inspect
                      </Button>
                      <a
                        href={api.exportHistoryUrl(run.id, "md")}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <Button size="sm" variant="ghost">
                          <Download className="h-3.5 w-3.5" />
                          MD
                        </Button>
                      </a>
                    </div>
                  </td>
                </tr>
              ))}
            </DataTable>
          </Card>

          {/* Report Detail & Multi-Format Export Panel */}
          {(loadingDetail || selectedDetail) && (
            <Card className="border-cyan-500/40">
              <CardHeader
                title={
                  selectedDetail
                    ? `Investigation Report — ${selectedDetail.run.id.slice(0, 8)}`
                    : "Loading Report..."
                }
                subtitle={
                  selectedDetail
                    ? `${selectedDetail.run.model_name} • ${selectedDetail.run.dataset_name || ""}`
                    : undefined
                }
                action={
                  selectedDetail && (
                    <div className="flex flex-wrap gap-2">
                      <a
                        href={api.exportHistoryUrl(selectedDetail.run.id, "json")}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <Button size="sm" variant="secondary">
                          <Download className="h-3.5 w-3.5" />
                          Export JSON
                        </Button>
                      </a>
                      <a
                        href={api.exportHistoryUrl(selectedDetail.run.id, "csv")}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <Button size="sm" variant="secondary">
                          <Download className="h-3.5 w-3.5" />
                          Export CSV
                        </Button>
                      </a>
                      <a
                        href={api.exportHistoryUrl(selectedDetail.run.id, "md")}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <Button size="sm">
                          <Download className="h-3.5 w-3.5" />
                          Export Markdown
                        </Button>
                      </a>
                    </div>
                  )
                }
              />
              <CardContent className="space-y-4 text-xs">
                {loadingDetail ? (
                  <LoadingState message="Assembling investigation report..." />
                ) : (
                  selectedDetail && (
                    <>
                      <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-4 space-y-2">
                        <p className="font-semibold text-slate-200">Parameters & Scope</p>
                        <pre className="overflow-x-auto font-mono text-[11px] text-cyan-200">
                          {JSON.stringify(selectedDetail.run.parameters, null, 2)}
                        </pre>
                        {selectedDetail.run.summary?.subset_note && (
                          <p className="text-slate-400">
                            {selectedDetail.run.summary.subset_note}
                          </p>
                        )}
                      </div>

                      {selectedDetail.recommendations.length > 0 && (
                        <div className="space-y-2">
                          <p className="font-semibold text-slate-200">
                            Linked Recommendations ({selectedDetail.recommendations.length})
                          </p>
                          {selectedDetail.recommendations.map((rec) => (
                            <div
                              key={rec.id}
                              className="rounded-lg border border-slate-800 bg-navy-950/60 p-3 flex items-start justify-between gap-3"
                            >
                              <div>
                                <p className="font-semibold text-slate-100">{rec.title}</p>
                                <p className="text-slate-400 mt-0.5">{rec.rationale}</p>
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
                          ))}
                        </div>
                      )}
                    </>
                  )
                )}
              </CardContent>
            </Card>
          )}

          {/* Stored Predictive Simulations */}
          {sims.length > 0 && (
            <Card>
              <CardHeader
                title={`Stored Predictive Simulations (${sims.length})`}
                subtitle="Chronological Random Forest horizon evaluations"
              />
              <DataTable
                headers={[
                  "Timestamp",
                  "Dataset",
                  "Target (Horizon)",
                  "MAE / RMSE / R²",
                  "Persistence MAE",
                  "Baseline → Scenario",
                ]}
              >
                {sims.map((s) => (
                  <tr key={s.id} className="hover:bg-navy-850/40">
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-300">
                      {formatDateTime(s.created_at)}
                    </td>
                    <td className="px-4 py-2.5 text-cyan-300">{s.dataset_name || s.dataset_id}</td>
                    <td className="px-4 py-2.5 font-mono">
                      {s.target_sensor} (+{s.horizon_rows})
                    </td>
                    <td className="px-4 py-2.5 font-mono">
                      {s.metrics.mae} / {s.metrics.rmse} / {s.metrics.r2}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-emerald-300">
                      {s.metrics.persistence_mae} ({s.metrics.mae_improvement_percent}%)
                    </td>
                    <td className="px-4 py-2.5 font-mono">
                      {s.baseline_prediction.toFixed(2)} → {s.scenario_prediction.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </DataTable>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
