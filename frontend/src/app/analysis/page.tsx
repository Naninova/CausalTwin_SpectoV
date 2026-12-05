"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Lightbulb,
  Play,
  ShieldAlert,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber } from "@/lib/format";
import { useToast } from "@/hooks/useToast";
import { useActiveProject } from "@/hooks/useActiveProject";
import type {
  AnalysisRun,
  AnomalyRecord,
  Dataset,
  JobStatus,
} from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/Table";
import { ErrorState, LoadingState } from "@/components/ui/States";

const DEFAULT_CORE_SENSORS = [
  "TP2",
  "TP3",
  "H1",
  "DV_pressure",
  "Reservoirs",
  "Oil_temperature",
  "Motor_current",
];

export default function AnalysisPage() {
  const router = useRouter();
  const { pushToast } = useToast();
  const { projects, activeProjectId } = useActiveProject();
  const activeProject = projects.find((p) => p.id === activeProjectId) || null;

  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>("");
  const [selectedSensors, setSelectedSensors] = useState<string[]>(DEFAULT_CORE_SENSORS);

  // Isolation Forest parameters
  const [contamination, setContamination] = useState(0.02);
  const [nEstimators, setNEstimators] = useState(100);
  const [randomState, setRandomState] = useState(42);
  const [maxRows, setMaxRows] = useState(50000);

  // Correlation parameters
  const [corrThreshold, setCorrThreshold] = useState(0.4);
  const [corrMetric, setCorrMetric] = useState<"pearson" | "spearman">("pearson");

  const [loadingInit, setLoadingInit] = useState(true);
  const [initError, setInitError] = useState<string | null>(null);
  const [runningAnomaly, setRunningAnomaly] = useState(false);
  const [runningCorr, setRunningCorr] = useState(false);
  const [activeJob, setActiveJob] = useState<JobStatus | null>(null);

  const [recentRuns, setRecentRuns] = useState<AnalysisRun[]>([]);
  const [currentRun, setCurrentRun] = useState<AnalysisRun | null>(null);
  const [anomalyRecords, setAnomalyRecords] = useState<AnomalyRecord[]>([]);
  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [inspectedRecord, setInspectedRecord] = useState<AnomalyRecord | null>(null);

  const [corrRun, setCorrRun] = useState<AnalysisRun | null>(null);
  const [activeTab, setActiveTab] = useState<"anomaly" | "correlation">("anomaly");
  const [generatingRec, setGeneratingRec] = useState(false);

  const loadInitial = useCallback(async () => {
    setLoadingInit(true);
    setInitError(null);
    try {
      const [dsList, runs] = await Promise.all([
        api.listDatasets(),
        api.listAnalysisRuns({ project_id: activeProjectId || undefined }),
      ]);
      setDatasets(dsList);
      setRecentRuns(runs);

      const preferredDsId =
        activeProject?.dataset_id || dsList[0]?.id || "";
      setSelectedDatasetId((prev) => prev || preferredDsId);

      const latestAnom = runs.find((r) => r.analysis_type === "anomaly_detection");
      if (latestAnom) {
        const detail = await api.getAnalysisRun(latestAnom.id);
        setCurrentRun(detail.run);
        setAnomalyRecords(detail.anomaly_records);
      }
      const latestCorr = runs.find((r) => r.analysis_type === "sensor_correlation");
      if (latestCorr) {
        setCorrRun(latestCorr);
      }
    } catch (err) {
      setInitError(err instanceof Error ? err.message : "Failed to load analysis workspace.");
    } finally {
      setLoadingInit(false);
    }
  }, [activeProjectId, activeProject?.dataset_id]);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  const selectedDataset = datasets.find((d) => d.id === selectedDatasetId) || null;
  const availableSensors = (selectedDataset?.columns || []).filter(
    (c) => !c.toLowerCase().startsWith("unnamed") && c.toLowerCase() !== "timestamp"
  );

  useEffect(() => {
    if (!selectedDataset) return;
    const defaults = DEFAULT_CORE_SENSORS.filter((s) => availableSensors.includes(s));
    setSelectedSensors(defaults.length > 0 ? defaults : availableSensors.slice(0, 7));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDatasetId]);

  // Background job polling if async anomaly detection is running
  useEffect(() => {
    if (!activeJob || activeJob.status === "completed" || activeJob.status === "failed") return;
    const timer = setInterval(async () => {
      try {
        const job = await api.getJob(activeJob.id);
        setActiveJob(job);
        if (job.status === "completed" && job.result) {
          const res = job.result as { run: AnalysisRun; anomaly_records: AnomalyRecord[] };
          setCurrentRun(res.run);
          setAnomalyRecords(res.anomaly_records || []);
          setRunningAnomaly(false);
          pushToast({
            title: "Anomaly detection completed",
            description: `Flagged ${res.run.detected_anomalies_count.toLocaleString()} unusual records (${res.run.anomaly_rate.toFixed(2)}%).`,
            variant: "success",
          });
          const runs = await api.listAnalysisRuns({ project_id: activeProjectId || undefined });
          setRecentRuns(runs);
        } else if (job.status === "failed") {
          setRunningAnomaly(false);
          pushToast({
            title: "Anomaly detection failed",
            description: job.error_message || "Analysis job failed.",
            variant: "error",
          });
        }
      } catch {
        // Retry next tick
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [activeJob, activeProjectId, pushToast]);

  const toggleSensor = (sensor: string) => {
    setSelectedSensors((prev) =>
      prev.includes(sensor) ? prev.filter((s) => s !== sensor) : [...prev, sensor]
    );
  };

  const handleRunAnomaly = async () => {
    if (!selectedDatasetId || selectedSensors.length === 0) {
      pushToast({
        title: "Select dataset & sensors",
        description: "Choose at least one numeric sensor column before running Isolation Forest.",
        variant: "warning",
      });
      return;
    }
    setRunningAnomaly(true);
    setActiveJob(null);
    try {
      const useAsync = maxRows > 80000 || (selectedDataset?.row_count || 0) > 100000;
      const res = await api.runAnomalyAnalysis({
        dataset_id: selectedDatasetId,
        project_id: activeProjectId,
        sensors: selectedSensors,
        contamination,
        n_estimators: nEstimators,
        random_state: randomState,
        max_rows: maxRows,
        async_mode: useAsync,
      });
      if (res.mode === "async" && res.job) {
        setActiveJob(res.job);
      } else if (res.run) {
        setCurrentRun(res.run);
        setAnomalyRecords(res.anomaly_records || []);
        setRunningAnomaly(false);
        pushToast({
          title: "Anomaly detection completed",
          description: `Flagged ${res.run.detected_anomalies_count.toLocaleString()} unusual records (${res.run.anomaly_rate.toFixed(2)}%).`,
          variant: "success",
        });
        const runs = await api.listAnalysisRuns({ project_id: activeProjectId || undefined });
        setRecentRuns(runs);
      }
    } catch (err) {
      setRunningAnomaly(false);
      pushToast({
        title: "Analysis failed",
        description: err instanceof Error ? err.message : "Isolation Forest execution failed.",
        variant: "error",
      });
    }
  };

  const handleRunCorrelation = async () => {
    if (!selectedDatasetId || selectedSensors.length < 2) {
      pushToast({
        title: "Select at least 2 sensors",
        description: "Correlation analysis requires 2 or more numeric sensors.",
        variant: "warning",
      });
      return;
    }
    setRunningCorr(true);
    try {
      const res = await api.runCorrelationAnalysis({
        dataset_id: selectedDatasetId,
        project_id: activeProjectId,
        sensors: selectedSensors,
        threshold: corrThreshold,
        max_rows: maxRows,
      });
      setCorrRun(res.run);
      pushToast({
        title: "Correlation matrix computed",
        description: `Found ${res.run.summary.pairs_above_threshold?.length ?? 0} pairs with |r| >= ${corrThreshold}.`,
        variant: "success",
      });
      const runs = await api.listAnalysisRuns({ project_id: activeProjectId || undefined });
      setRecentRuns(runs);
    } catch (err) {
      pushToast({
        title: "Correlation failed",
        description: err instanceof Error ? err.message : "Could not compute correlation matrix.",
        variant: "error",
      });
    } finally {
      setRunningCorr(false);
    }
  };

  const handleGenerateRecommendations = async () => {
    if (!currentRun) return;
    setGeneratingRec(true);
    try {
      await api.generateRecommendations({
        analysis_run_id: currentRun.id,
        project_id: activeProjectId,
      });
      pushToast({
        title: "Recommendations generated",
        description: "Evidence-linked investigation guidance saved to Recommendations.",
        variant: "success",
      });
      router.push("/recommendations");
    } catch (err) {
      pushToast({
        title: "Generation failed",
        description: err instanceof Error ? err.message : "Could not generate recommendations.",
        variant: "error",
      });
    } finally {
      setGeneratingRec(false);
    }
  };

  const handleLoadPreviousRun = async (runId: string) => {
    try {
      const detail = await api.getAnalysisRun(runId);
      if (detail.run.analysis_type === "anomaly_detection") {
        setCurrentRun(detail.run);
        setAnomalyRecords(detail.anomaly_records);
        setActiveTab("anomaly");
      } else {
        setCorrRun(detail.run);
        setActiveTab("correlation");
      }
    } catch (err) {
      pushToast({
        title: "Unable to load run",
        description: err instanceof Error ? err.message : "Error loading run.",
        variant: "error",
      });
    }
  };

  if (loadingInit) return <LoadingState message="Loading anomaly and correlation studio..." />;
  if (initError) return <ErrorState message={initError} onRetry={loadInitial} />;

  const filteredRecords =
    severityFilter === "all"
      ? anomalyRecords
      : anomalyRecords.filter((r) => r.severity === severityFilter);

  const summary = currentRun?.summary || {};
  const chartSensors: string[] = summary.chart_sensors || [];
  const primaryChartSensor = chartSensors[0] || "";
  const timeSeries = (summary.time_series || []).map((pt: Record<string, any>) => ({
    ...pt,
    anomaly_marker: pt.is_anomaly && primaryChartSensor ? pt[primaryChartSensor] : null,
  }));

  const corrSummary = corrRun?.summary || {};
  const corrMatrix: Record<string, Record<string, number | null>> =
    corrMetric === "spearman"
      ? corrSummary.spearman_matrix || {}
      : corrSummary.pearson_matrix || {};
  const corrSensors: string[] = corrSummary.sensors || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="info">DETECT</Badge>
            <Badge tone="neutral">Scikit-learn Isolation Forest & Correlation</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
            Anomaly Detection & Sensor Relationship Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Detect unusual multivariate sensor patterns and measure statistical relationships on real datasets.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant={activeTab === "anomaly" ? "primary" : "secondary"}
            onClick={() => setActiveTab("anomaly")}
          >
            <Activity className="h-3.5 w-3.5" />
            Anomaly Detection
          </Button>
          <Button
            size="sm"
            variant={activeTab === "correlation" ? "primary" : "secondary"}
            onClick={() => setActiveTab("correlation")}
          >
            <BarChart3 className="h-3.5 w-3.5" />
            Sensor Relationships
          </Button>
        </div>
      </div>

      {/* Scientific Safeguard Banner */}
      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          <strong>Scientific Rule:</strong> Anomaly detection flags statistically unusual sensor
          patterns and does <strong>not</strong> automatically confirm a machine failure. Correlation
          analysis measures statistical co-variation and does <strong>not</strong> prove causation.
        </span>
      </div>

      {/* Configuration Panel */}
      <Card>
        <CardHeader
          title="Analysis Configuration"
          subtitle="Select a dataset, target sensors, and model parameters"
          action={
            recentRuns.length > 0 && (
              <select
                value=""
                onChange={(e) => e.target.value && handleLoadPreviousRun(e.target.value)}
                className="rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-200"
              >
                <option value="">Load saved run ({recentRuns.length})...</option>
                {recentRuns.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.analysis_type} • {r.dataset_name || r.dataset_id} • {formatDateTime(r.created_at)}
                  </option>
                ))}
              </select>
            )
          }
        />
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="lg:col-span-2">
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Dataset</label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
              >
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} {d.is_sample ? "[Sample]" : ""} ({formatNumber(d.row_count)} rows)
                  </option>
                ))}
              </select>
            </div>

            {activeTab === "anomaly" ? (
              <>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Contamination
                  </label>
                  <input
                    type="number"
                    step="0.005"
                    min="0.001"
                    max="0.25"
                    value={contamination}
                    onChange={(e) => setContamination(Number(e.target.value) || 0.02)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Estimators
                  </label>
                  <input
                    type="number"
                    min="10"
                    max="500"
                    value={nEstimators}
                    onChange={(e) => setNEstimators(Number(e.target.value) || 100)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Max Rows / Seed
                  </label>
                  <div className="flex gap-2">
                    <input
                      type="number"
                      min="10"
                      max="250000"
                      value={maxRows}
                      onChange={(e) => setMaxRows(Number(e.target.value) || 50000)}
                      title="Max rows evaluated"
                      className="w-2/3 rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-2 text-xs text-slate-100"
                    />
                    <input
                      type="number"
                      value={randomState}
                      onChange={(e) => setRandomState(Number(e.target.value) || 42)}
                      title="Random seed"
                      className="w-1/3 rounded-lg border border-slate-700 bg-navy-950 px-2 py-2 text-xs text-slate-100"
                    />
                  </div>
                </div>
              </>
            ) : (
              <>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Threshold |r|
                  </label>
                  <input
                    type="number"
                    step="0.05"
                    min="0"
                    max="1"
                    value={corrThreshold}
                    onChange={(e) => setCorrThreshold(Number(e.target.value) || 0.4)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Max Rows
                  </label>
                  <input
                    type="number"
                    min="10"
                    max="250000"
                    value={maxRows}
                    onChange={(e) => setMaxRows(Number(e.target.value) || 50000)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
                  />
                </div>
                <div className="flex items-end">
                  <Button onClick={handleRunCorrelation} loading={runningCorr} className="w-full">
                    <Play className="h-3.5 w-3.5" />
                    Compute Correlations
                  </Button>
                </div>
              </>
            )}
          </div>

          {/* Sensor Selection Pills */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-slate-300">
                Selected Sensors ({selectedSensors.length} of {availableSensors.length})
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    setSelectedSensors(
                      DEFAULT_CORE_SENSORS.filter((s) => availableSensors.includes(s))
                    )
                  }
                  className="text-[11px] text-cyan-400 hover:underline"
                >
                  Core 7
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedSensors(availableSensors)}
                  className="text-[11px] text-slate-400 hover:underline"
                >
                  Select All
                </button>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {availableSensors.map((s) => {
                const active = selectedSensors.includes(s);
                return (
                  <button
                    key={s}
                    type="button"
                    onClick={() => toggleSensor(s)}
                    className={`rounded-md border px-2.5 py-1 text-xs font-mono transition-colors ${
                      active
                        ? "border-cyan-500/60 bg-cyan-500/15 text-cyan-200"
                        : "border-slate-800 bg-navy-950 text-slate-400 hover:border-slate-700"
                    }`}
                  >
                    {s}
                  </button>
                );
              })}
            </div>
          </div>

          {activeTab === "anomaly" && (
            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800/80">
              <p className="text-[11px] text-slate-400">
                Large datasets evaluate the configured prefix ({formatNumber(maxRows)} rows) to remain responsive.
              </p>
              <Button onClick={handleRunAnomaly} loading={runningAnomaly}>
                <Play className="h-3.5 w-3.5" />
                Run Isolation Forest
              </Button>
            </div>
          )}

          {activeJob && (
            <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/5 p-3 space-y-1.5">
              <div className="flex justify-between text-xs text-cyan-200">
                <span>Job Status: {activeJob.status.toUpperCase()}</span>
                <span className="font-mono">{activeJob.progress}%</span>
              </div>
              <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
                <div className="h-full bg-cyan-400" style={{ width: `${activeJob.progress}%` }} />
              </div>
              <p className="text-[11px] text-slate-400">{activeJob.message}</p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* ANOMALY DETECTION VIEW */}
      {activeTab === "anomaly" ? (
        !currentRun ? (
          <Card>
            <CardContent className="py-12 text-center text-xs text-slate-400">
              No anomaly detection run selected yet. Configure sensors above and click{" "}
              <strong className="text-slate-200">Run Isolation Forest</strong>.
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-6">
            {/* Run KPIs */}
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-slate-400">Records Analysed</p>
                  <p className="mt-1 text-xl font-mono font-semibold text-slate-100">
                    {formatNumber(currentRun.total_records_analyzed)}
                  </p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-slate-400">Flagged Unusual</p>
                  <p className="mt-1 text-xl font-mono font-semibold text-amber-300">
                    {formatNumber(currentRun.detected_anomalies_count)}
                  </p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-slate-400">Anomaly Rate</p>
                  <p className="mt-1 text-xl font-mono font-semibold text-cyan-300">
                    {currentRun.anomaly_rate.toFixed(2)}%
                  </p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <p className="text-xs text-slate-400">Normal Records</p>
                  <p className="mt-1 text-xl font-mono font-semibold text-emerald-300">
                    {formatNumber(summary.normal_count)}
                  </p>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4 flex flex-col justify-between">
                  <p className="text-xs text-slate-400">Next Step</p>
                  <Button
                    size="sm"
                    className="mt-2"
                    onClick={handleGenerateRecommendations}
                    loading={generatingRec}
                  >
                    <Lightbulb className="h-3.5 w-3.5" />
                    Generate Guidance
                  </Button>
                </CardContent>
              </Card>
            </div>

            {summary.subset_note && (
              <p className="text-xs text-slate-400 font-mono">
                Run ID: {currentRun.id} • {summary.subset_note}
              </p>
            )}

            {/* Charts */}
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <Card className="xl:col-span-2">
                <CardHeader
                  title={`Sensor Time-Series with Anomaly Markers (${primaryChartSensor || "Sensor"})`}
                  subtitle="Cyan line = sensor readings; rose dots = Isolation Forest flagged points"
                />
                <CardContent>
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <ComposedChart data={timeSeries}>
                        <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" />
                        <XAxis
                          dataKey="row_index"
                          stroke="#64748B"
                          tick={{ fontSize: 11, fill: "#94A3B8" }}
                        />
                        <YAxis stroke="#64748B" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0A101E",
                            borderColor: "#334155",
                            borderRadius: "8px",
                            fontSize: "12px",
                          }}
                        />
                        <Legend wrapperStyle={{ fontSize: "11px" }} />
                        {chartSensors.slice(0, 2).map((s, idx) => (
                          <Line
                            key={s}
                            type="monotone"
                            dataKey={s}
                            stroke={idx === 0 ? "#22D3EE" : "#3B82F6"}
                            strokeWidth={1.6}
                            dot={false}
                            isAnimationActive={false}
                          />
                        ))}
                        {primaryChartSensor && (
                          <Scatter
                            dataKey="anomaly_marker"
                            name="Flagged Unusual"
                            fill="#F43F5E"
                            isAnimationActive={false}
                          />
                        )}
                      </ComposedChart>
                    </ResponsiveContainer>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader
                  title="Anomaly Score Distribution"
                  subtitle="Decision function scores (< 0 indicates unusual region)"
                />
                <CardContent>
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={summary.score_distribution || []}>
                        <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" />
                        <XAxis
                          dataKey="bin"
                          stroke="#64748B"
                          tick={{ fontSize: 9, fill: "#94A3B8" }}
                        />
                        <YAxis stroke="#64748B" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0A101E",
                            borderColor: "#334155",
                            borderRadius: "8px",
                            fontSize: "12px",
                          }}
                        />
                        <Bar dataKey="count" name="Records" isAnimationActive={false}>
                          {(summary.score_distribution || []).map((b: any, i: number) => (
                            <Cell
                              key={i}
                              fill={b.is_negative_region ? "#F43F5E" : "#3B82F6"}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Per-sensor Shift Summary */}
            <Card>
              <CardHeader
                title="Sensor Deviation Summary (Normal vs Flagged Observations)"
                subtitle="Sorted by standardized mean shift |Δ| / σ"
              />
              <DataTable
                headers={["Sensor", "Normal Mean", "Normal Std", "Flagged Mean", "Mean Z-Shift"]}
              >
                {(summary.sensor_comparison || []).map((row: any) => (
                  <tr key={row.sensor} className="hover:bg-navy-850/40">
                    <td className="px-4 py-2.5 font-mono text-slate-100">{row.sensor}</td>
                    <td className="px-4 py-2.5 font-mono">{row.normal_mean ?? "—"}</td>
                    <td className="px-4 py-2.5 font-mono">{row.normal_std ?? "—"}</td>
                    <td className="px-4 py-2.5 font-mono text-amber-300">
                      {row.anomaly_mean ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-cyan-300">
                      {row.mean_z_shift ?? "—"}
                    </td>
                  </tr>
                ))}
              </DataTable>
            </Card>

            {/* Anomaly Records Table + Inspector */}
            <Card>
              <CardHeader
                title={`Flagged Anomaly Records (${filteredRecords.length} shown)`}
                subtitle="Click any record to inspect full sensor readings at that timestamp"
                action={
                  <div className="flex items-center gap-1.5">
                    {["all", "high", "medium", "low"].map((sev) => (
                      <Button
                        key={sev}
                        size="sm"
                        variant={severityFilter === sev ? "primary" : "secondary"}
                        onClick={() => setSeverityFilter(sev)}
                      >
                        {sev.toUpperCase()}
                      </Button>
                    ))}
                  </div>
                }
              />
              <DataTable headers={["Row Index", "Timestamp", "Score", "Severity", "Inspect"]}>
                {filteredRecords.slice(0, 60).map((rec) => (
                  <tr
                    key={rec.id}
                    onClick={() => setInspectedRecord(rec)}
                    className="cursor-pointer hover:bg-navy-850/60"
                  >
                    <td className="px-4 py-2.5 font-mono text-slate-200">{rec.row_index}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-300">
                      {rec.timestamp_value || "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-rose-300">
                      {rec.anomaly_score.toFixed(5)}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge
                        tone={
                          rec.severity === "high"
                            ? "danger"
                            : rec.severity === "medium"
                            ? "warning"
                            : "info"
                        }
                      >
                        {rec.severity}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-cyan-400 text-xs">View sensors</td>
                  </tr>
                ))}
              </DataTable>
            </Card>

            {inspectedRecord && (
              <Card className="border-cyan-500/40">
                <CardHeader
                  title={`Record Inspector — Row #${inspectedRecord.row_index}`}
                  subtitle={`Timestamp: ${inspectedRecord.timestamp_value || "N/A"} • Score: ${inspectedRecord.anomaly_score}`}
                  action={
                    <Button size="sm" variant="ghost" onClick={() => setInspectedRecord(null)}>
                      Close
                    </Button>
                  }
                />
                <CardContent className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
                  {Object.entries(inspectedRecord.sensor_values).map(([k, v]) => (
                    <div
                      key={k}
                      className="rounded-lg border border-slate-800 bg-navy-950/70 p-3"
                    >
                      <p className="text-[11px] font-mono text-slate-400">{k}</p>
                      <p className="mt-1 text-sm font-mono font-semibold text-slate-100">
                        {v ?? "—"}
                      </p>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}
          </div>
        )
      ) : /* SENSOR RELATIONSHIP VIEW */ !corrRun ? (
        <Card>
          <CardContent className="py-12 text-center text-xs text-slate-400">
            Select sensors above and click{" "}
            <strong className="text-slate-200">Compute Correlations</strong> to build the Pearson &
            Spearman relationship matrix.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader
              title="Correlation Matrix Heatmap"
              subtitle={corrSummary.subset_note || "Statistical correlation matrix"}
              action={
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant={corrMetric === "pearson" ? "primary" : "secondary"}
                    onClick={() => setCorrMetric("pearson")}
                  >
                    Pearson r
                  </Button>
                  <Button
                    size="sm"
                    variant={corrMetric === "spearman" ? "primary" : "secondary"}
                    onClick={() => setCorrMetric("spearman")}
                  >
                    Spearman ρ
                  </Button>
                </div>
              }
            />
            <CardContent className="overflow-x-auto">
              <table className="border-collapse text-xs font-mono">
                <thead>
                  <tr>
                    <th className="p-2 text-left text-slate-400">Sensor</th>
                    {corrSensors.map((c) => (
                      <th key={c} className="p-2 text-center text-slate-300 whitespace-nowrap">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {corrSensors.map((r) => (
                    <tr key={r}>
                      <td className="p-2 font-semibold text-slate-200 whitespace-nowrap">{r}</td>
                      {corrSensors.map((c) => {
                        const val = corrMatrix[r]?.[c] ?? 0;
                        const alpha = Math.min(0.75, Math.abs(val) * 0.75);
                        const bg =
                          val >= 0
                            ? `rgba(34, 211, 238, ${alpha})`
                            : `rgba(245, 158, 11, ${alpha})`;
                        return (
                          <td
                            key={c}
                            style={{ backgroundColor: bg }}
                            className="p-2.5 text-center border border-slate-900 text-slate-100 min-w-[76px]"
                          >
                            {val.toFixed(3)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader
              title={`Pairwise Statistical Relationships (|r| >= ${corrSummary.threshold})`}
              subtitle="Correlation does not prove causation"
            />
            <DataTable
              headers={["Sensor A", "Sensor B", "Pearson r", "Spearman ρ", "Polarity", "Strength"]}
            >
              {(corrSummary.pairs_above_threshold || []).map((p: any) => (
                <tr key={`${p.source}-${p.target}`} className="hover:bg-navy-850/40">
                  <td className="px-4 py-2.5 font-mono text-slate-100">{p.source}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-100">{p.target}</td>
                  <td className="px-4 py-2.5 font-mono text-cyan-300">
                    {p.pearson_r >= 0 ? "+" : ""}
                    {p.pearson_r.toFixed(4)}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-blue-300">
                    {p.spearman_r != null ? p.spearman_r.toFixed(4) : "—"}
                  </td>
                  <td className="px-4 py-2.5">
                    <Badge tone={p.direction === "positive" ? "info" : "warning"}>
                      {p.direction}
                    </Badge>
                  </td>
                  <td className="px-4 py-2.5 text-slate-300">{p.strength.replace("_", " ")}</td>
                </tr>
              ))}
            </DataTable>
          </Card>
        </div>
      )}
    </div>
  );
}
