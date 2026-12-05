"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Database,
  FileSpreadsheet,
  FolderKanban,
  History,
  Info,
  ShieldAlert,
  Sparkles,
  Upload,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber } from "@/lib/format";
import { useActiveProject } from "@/hooks/useActiveProject";
import type { DashboardOverview } from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { SensorActivityChart } from "@/components/charts/SensorActivityChart";
import { SensorHealthChart } from "@/components/charts/SensorHealthChart";
import { BenchmarkAnomalyChart } from "@/components/charts/BenchmarkAnomalyChart";
import { UnifiedIntelligenceSummary } from "@/components/UnifiedIntelligenceSummary";

export default function DashboardPage() {
  const { projects, activeProjectId, setActiveProjectId } = useActiveProject();
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.dashboardOverview(activeProjectId);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard overview.");
    } finally {
      setLoading(false);
    }
  }, [activeProjectId]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading && !data) {
    return <LoadingState message="Loading CausalTwin investigation overview..." />;
  }

  if (error) {
    return <ErrorState title="Dashboard Unavailable" message={error} onRetry={loadDashboard} />;
  }

  if (!data) return null;

  const {
    summary,
    selected_project,
    dataset_info,
    live_metrics,
    sensor_series,
    sensor_health_overview,
    recent_runs,
    recent_recommendations,
    recent_jobs,
    historical_benchmark,
  } = data;

  const activeProjects = projects.filter((p) => p.status === "active");
  const hasUserWorkspaceData = Boolean(selected_project || summary.uploaded_datasets > 0);

  return (
    <div className="space-y-6">
      {/* Welcome Header & Project Selector */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="info">DETECT → UNDERSTAND → EXPERIMENT → ACT</Badge>
            <Badge tone="neutral">SQLite Persistence</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-100">
            Industrial Telemetry Investigation Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Monitor machine sensor readiness, dataset validation, and evidence-based failure investigation status.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="min-w-[220px]">
            <label className="block text-[11px] font-medium text-slate-400 mb-1">
              Current Investigation Project
            </label>
            <select
              value={activeProjectId || ""}
              onChange={(e) => setActiveProjectId(e.target.value || null)}
              className="w-full rounded-lg border border-slate-700/80 bg-navy-900 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500/70 focus:outline-none"
            >
              <option value="">All / No project selected</option>
              {activeProjects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.equipment_name || "Equipment"})
                </option>
              ))}
            </select>
          </div>
          <Link href="/datasets" className="self-end">
            <Button size="md">
              <Upload className="h-4 w-4" />
              Upload Dataset
            </Button>
          </Link>
          <Link href="/optimization" className="self-end">
            <Button variant="secondary" size="md">
              <Sparkles className="h-4 w-4 text-violet-400" />
              Minimal Intervention
            </Button>
          </Link>
        </div>
      </div>

      {/* Empty State Banner if no project or uploaded dataset exists yet */}
      {!hasUserWorkspaceData && (
        <EmptyState
          title="No Active Investigation Project Yet"
          description="Create a monitoring project or upload an industrial CSV dataset (or select the read-only MetroPT-3 sample) to inspect telemetry and start investigating."
          actionLabel="Upload or Select Dataset"
          actionHref="/datasets"
        />
      )}

      {/* Primary KPI Strip (Live Backend Values Only — Never Fabricated) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Dataset Status</span>
              <Database className="h-4 w-4 text-cyan-400" />
            </div>
            <div className="mt-2 flex items-center gap-2">
              <span className="text-base font-semibold text-slate-100 truncate">
                {dataset_info ? dataset_info.name : "No dataset linked"}
              </span>
            </div>
            <div className="mt-2 flex items-center gap-2">
              <Badge
                tone={
                  dataset_info?.validation_status === "valid"
                    ? "success"
                    : dataset_info?.validation_status === "warning"
                    ? "warning"
                    : dataset_info?.validation_status === "invalid"
                    ? "danger"
                    : "neutral"
                }
              >
                {dataset_info ? dataset_info.validation_status.toUpperCase() : "UNASSIGNED"}
              </Badge>
              {dataset_info?.is_readonly && <Badge tone="info">Read-Only Sample</Badge>}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Total Records Analysed</span>
              <FileSpreadsheet className="h-4 w-4 text-blue-400" />
            </div>
            <p className="mt-2 text-2xl font-semibold font-mono text-slate-100">
              {live_metrics.has_live_analysis
                ? formatNumber(live_metrics.total_records_analyzed)
                : "Not yet run"}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              {dataset_info?.row_count
                ? `${formatNumber(dataset_info.row_count)} rows in linked dataset`
                : "No live anomaly run executed"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Detected Anomalies</span>
              <AlertCircle className="h-4 w-4 text-amber-400" />
            </div>
            <p className="mt-2 text-2xl font-semibold font-mono text-slate-100">
              {live_metrics.has_live_analysis
                ? formatNumber(live_metrics.detected_anomalies)
                : "—"}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              {live_metrics.has_live_analysis
                ? "Unusual points flagged (not confirmed failures)"
                : "Run Milestone 5 anomaly detection to populate"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Anomaly Percentage</span>
              <Activity className="h-4 w-4 text-cyan-400" />
            </div>
            <p className="mt-2 text-2xl font-semibold font-mono text-slate-100">
              {live_metrics.has_live_analysis && live_metrics.anomaly_percentage != null
                ? `${live_metrics.anomaly_percentage.toFixed(2)}%`
                : "—"}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              {live_metrics.latest_model_name || "Awaiting live model execution"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Latest Analysis Status</span>
              <FolderKanban className="h-4 w-4 text-violet-400" />
            </div>
            <div className="mt-2 flex items-center gap-2">
              <Badge
                tone={
                  live_metrics.latest_analysis_status === "completed"
                    ? "success"
                    : live_metrics.latest_analysis_status === "failed"
                    ? "danger"
                    : "neutral"
                }
              >
                {live_metrics.latest_analysis_status.replace("_", " ").toUpperCase()}
              </Badge>
            </div>
            <p className="mt-2 text-[11px] text-slate-400">
              {summary.active_projects} active project(s) • {summary.total_datasets} dataset(s)
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Charts Row */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card className="xl:col-span-2">
          <CardHeader
            title="Sensor Activity Over Time"
            subtitle={
              dataset_info
                ? `Real telemetry preview slice from "${dataset_info.name}" (first 120 rows downsampled)`
                : "Link a dataset to your project to inspect live telemetry series"
            }
            action={
              <Link href="/datasets">
                <Button variant="ghost" size="sm">
                  Inspect Dataset
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            }
          />
          <CardContent>
            <SensorActivityChart data={sensor_series} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Sensor Health Overview"
            subtitle="Observed operating mean & spread from linked dataset"
          />
          <CardContent>
            <SensorHealthChart sensors={sensor_health_overview} />
          </CardContent>
        </Card>
      </div>

      {/* Activity Timeline + Recommendations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            title="Investigation Activity Timeline"
            subtitle="Recent validation jobs and analysis runs stored in SQLite"
            action={<History className="h-4 w-4 text-slate-500" />}
          />
          <CardContent>
            {recent_runs.length === 0 && recent_jobs.length === 0 ? (
              <p className="text-xs text-slate-500 py-6 text-center">
                No background validation jobs or analysis runs recorded yet. Upload or validate a
                dataset to record activity.
              </p>
            ) : (
              <div className="space-y-3">
                {recent_runs.map((run) => (
                  <div
                    key={run.id}
                    className="flex items-start justify-between gap-3 rounded-lg border border-slate-800/80 bg-navy-950/60 p-3"
                  >
                    <div>
                      <p className="text-xs font-medium text-slate-200">
                        {run.analysis_type} ({run.model_name})
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {run.dataset_name || "Dataset"} • {formatDateTime(run.created_at)}
                      </p>
                    </div>
                    <Badge tone={run.status === "completed" ? "success" : "info"}>
                      {run.status}
                    </Badge>
                  </div>
                ))}
                {recent_jobs.map((job) => (
                  <div
                    key={job.id}
                    className="flex items-start justify-between gap-3 rounded-lg border border-slate-800/80 bg-navy-950/60 p-3"
                  >
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-slate-200 truncate">
                        Job: {job.job_type.replace("_", " ")}
                        {job.dataset_name ? ` — ${job.dataset_name}` : ""}
                      </p>
                      <p className="text-[11px] text-slate-400 truncate">
                        {job.message} • {formatDateTime(job.updated_at)}
                      </p>
                    </div>
                    <Badge
                      tone={
                        job.status === "completed"
                          ? "success"
                          : job.status === "failed"
                          ? "danger"
                          : "info"
                      }
                    >
                      {job.status} ({job.progress}%)
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader
            title="Recent Recommendations"
            subtitle="Evidence-linked investigation prompts (not confirmed machine diagnoses)"
          />
          <CardContent>
            {recent_recommendations.length === 0 ? (
              <div className="rounded-lg border border-slate-800/80 bg-navy-950/60 p-4 space-y-2">
                <p className="text-xs font-medium text-slate-300">
                  No live recommendations generated yet for this project.
                </p>
                <p className="text-xs text-slate-400 leading-relaxed">
                  Recommendations are generated strictly from completed anomaly detection and
                  sensor relationship analyses so every prompt remains traceable to evidence.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {recent_recommendations.map((rec) => (
                  <div
                    key={rec.id}
                    className="rounded-lg border border-slate-800 bg-navy-950/60 p-3 space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-200">{rec.title}</span>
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
                    <p className="text-xs text-slate-400">{rec.rationale}</p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Historical Benchmark Evidence Section (Clearly Separated & Labelled) */}
      <Card className="border-violet-500/25">
        <CardHeader
          title={historical_benchmark.label}
          subtitle={historical_benchmark.disclaimer}
          action={<Badge tone="purple">Historical Benchmark Only</Badge>}
        />
        <CardContent className="space-y-5">
          <div className="flex items-start gap-2.5 rounded-lg border border-violet-500/20 bg-violet-500/5 px-4 py-3 text-xs text-violet-200">
            <Info className="h-4 w-4 text-violet-400 shrink-0 mt-0.5" />
            <span>
              Scientific notice: These MetroPT-3 figures belong to a specific pre-recorded evaluation
              segment (first 250,000 records / 30-row simulator window). They are NOT outputs from
              a new analysis run on your uploaded data.
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-4">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-slate-200">
                  Benchmark Anomaly Distribution
                </p>
                <Badge tone="neutral">250k segment</Badge>
              </div>
              <BenchmarkAnomalyChart
                anomalies={historical_benchmark.anomaly_detection.anomalies_detected}
                total={historical_benchmark.anomaly_detection.evaluated_records}
              />
              <div className="mt-1 grid grid-cols-2 gap-2 text-[11px] text-slate-400">
                <div>
                  Model:{" "}
                  <span className="text-slate-200 font-mono">
                    {historical_benchmark.anomaly_detection.model}
                  </span>
                </div>
                <div>
                  Flagged:{" "}
                  <span className="text-cyan-300 font-mono">
                    {formatNumber(historical_benchmark.anomaly_detection.anomalies_detected)} (
                    {historical_benchmark.anomaly_detection.anomaly_rate_percent.toFixed(2)}%)
                  </span>
                </div>
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-slate-200">
                  Benchmark Sensor Correlations (|r| ≥ 0.40)
                </p>
                <Badge tone="neutral">Statistical</Badge>
              </div>
              <p className="text-[11px] text-slate-400">
                {historical_benchmark.sensor_relationships.note}
              </p>
              <div className="space-y-1.5">
                {historical_benchmark.sensor_relationships.pairs.map((pair) => (
                  <div
                    key={`${pair.source}-${pair.target}`}
                    className="flex items-center justify-between rounded bg-navy-900/90 px-2.5 py-1.5 text-xs"
                  >
                    <span className="font-mono text-slate-300">
                      {pair.source} ↔ {pair.target}
                    </span>
                    <span
                      className={`font-mono font-semibold ${
                        pair.pearson_r >= 0 ? "text-cyan-300" : "text-amber-300"
                      }`}
                    >
                      {pair.pearson_r >= 0 ? "+" : ""}
                      {pair.pearson_r.toFixed(4)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-slate-200">
                  Benchmark Predictive Simulator
                </p>
                <Sparkles className="h-4 w-4 text-violet-400" />
              </div>
              <p className="text-[11px] text-slate-400">
                Target: <span className="font-mono text-slate-200">Oil_temperature</span> (~5 min /
                30 rows ahead) using Motor_current & Oil_temperature.
              </p>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="rounded bg-navy-900/90 p-2.5">
                  <p className="text-[10px] text-slate-400">RF MAE</p>
                  <p className="font-mono font-semibold text-cyan-300">
                    {historical_benchmark.predictive_simulator.random_forest_mae_c}°C
                  </p>
                </div>
                <div className="rounded bg-navy-900/90 p-2.5">
                  <p className="text-[10px] text-slate-400">RF RMSE / R²</p>
                  <p className="font-mono font-semibold text-slate-200">
                    {historical_benchmark.predictive_simulator.random_forest_rmse_c}°C /{" "}
                    {historical_benchmark.predictive_simulator.random_forest_r2}
                  </p>
                </div>
                <div className="rounded bg-navy-900/90 p-2.5">
                  <p className="text-[10px] text-slate-400">Persistence MAE</p>
                  <p className="font-mono font-semibold text-slate-300">
                    {historical_benchmark.predictive_simulator.persistence_baseline_mae_c}°C
                  </p>
                </div>
                <div className="rounded bg-navy-900/90 p-2.5">
                  <p className="text-[10px] text-slate-400">MAE Improvement</p>
                  <p className="font-mono font-semibold text-emerald-300">
                    +{historical_benchmark.predictive_simulator.mae_improvement_percent}%
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2 text-[11px] text-amber-200/80">
                <ShieldAlert className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-400" />
                <span>
                  Benchmark recommendation ({historical_benchmark.recommendation_example.priority}
                  ): {historical_benchmark.recommendation_example.recommendation}
                </span>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Unified Causal Discovery, Failure Branches, Live Telemetry & Minimal Intervention */}
      <UnifiedIntelligenceSummary activeProjectId={activeProjectId} />
    </div>
  );
}
