"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Columns,
  Database,
  FileSpreadsheet,
  Lock,
  Play,
  RefreshCw,
  ShieldCheck,
  Table as TableIcon,
  UploadCloud,
} from "lucide-react";
import { api, uploadDatasetWithProgress } from "@/lib/api";
import { formatBytes, formatDateTime, formatNumber } from "@/lib/format";
import { useToast } from "@/hooks/useToast";
import { useActiveProject } from "@/hooks/useActiveProject";
import type {
  ColumnMapping,
  Dataset,
  DatasetPreviewResponse,
  JobStatus,
} from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/Table";
import { ErrorState, LoadingState } from "@/components/ui/States";

const MAX_UPLOAD_BYTES = 250 * 1024 * 1024; // 250 MB

const REQUIRED_FIELDS = [
  "TP2",
  "TP3",
  "H1",
  "DV_pressure",
  "Reservoirs",
  "Oil_temperature",
  "Motor_current",
];

const OPTIONAL_FIELDS = [
  "COMP",
  "DV_eletric",
  "Towers",
  "MPG",
  "LPS",
  "Pressure_switch",
  "Oil_level",
  "Caudal_impulses",
];

export default function DatasetsPage() {
  const { pushToast } = useToast();
  const { projects, activeProjectId, refreshProjects } = useActiveProject();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string | null>(null);
  const [preview, setPreview] = useState<DatasetPreviewResponse | null>(null);
  const [previewLimit, setPreviewLimit] = useState<number>(15);

  const [loadingList, setLoadingList] = useState(true);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [listError, setListError] = useState<string | null>(null);

  // Upload state
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [customName, setCustomName] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Background job polling state
  const [activeJob, setActiveJob] = useState<JobStatus | null>(null);

  // Column mapping state
  const [tsColumn, setTsColumn] = useState<string>("");
  const [sensorMap, setSensorMap] = useState<Record<string, string>>({});
  const [savingMapping, setSavingMapping] = useState(false);
  const [mappingResult, setMappingResult] = useState<ColumnMapping | null>(null);

  // Active tab in details panel
  const [activeTab, setActiveTab] = useState<"validation" | "mapping" | "preview">("validation");

  const loadDatasets = useCallback(async (keepSelectionId?: string) => {
    setLoadingList(true);
    setListError(null);
    try {
      const list = await api.listDatasets();
      setDatasets(list);
      const targetId = keepSelectionId || selectedDatasetId || list[0]?.id || null;
      if (targetId && list.some((d) => d.id === targetId)) {
        setSelectedDatasetId(targetId);
      } else if (list[0]) {
        setSelectedDatasetId(list[0].id);
      }
    } catch (err) {
      setListError(err instanceof Error ? err.message : "Failed to load datasets.");
    } finally {
      setLoadingList(false);
    }
  }, [selectedDatasetId]);

  useEffect(() => {
    loadDatasets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadPreview = useCallback(async (datasetId: string, limit: number) => {
    setLoadingPreview(true);
    try {
      const p = await api.previewDataset(datasetId, limit);
      setPreview(p);
      const effectiveMapping = p.current_mapping;
      setMappingResult(effectiveMapping);
      setTsColumn(
        effectiveMapping?.timestamp_column || p.suggested_mapping.timestamp_column || ""
      );
      setSensorMap(
        effectiveMapping?.sensor_mappings && Object.keys(effectiveMapping.sensor_mappings).length > 0
          ? effectiveMapping.sensor_mappings
          : p.suggested_mapping.sensor_mappings
      );
    } catch (err) {
      pushToast({
        title: "Preview failed",
        description: err instanceof Error ? err.message : "Unable to preview dataset.",
        variant: "error",
      });
    } finally {
      setLoadingPreview(false);
    }
  }, [pushToast]);

  useEffect(() => {
    if (selectedDatasetId) {
      loadPreview(selectedDatasetId, previewLimit);
    }
  }, [selectedDatasetId, previewLimit, loadPreview]);

  // Poll active validation job
  useEffect(() => {
    if (!activeJob || activeJob.status === "completed" || activeJob.status === "failed") return;
    const timer = setInterval(async () => {
      try {
        const updated = await api.getJob(activeJob.id);
        setActiveJob(updated);
        if (updated.status === "completed") {
          pushToast({
            title: "Validation completed",
            description: "Dataset integrity and timestamp gap checks finished.",
            variant: "success",
          });
          await loadDatasets(updated.dataset_id || undefined);
          if (updated.dataset_id) await loadPreview(updated.dataset_id, previewLimit);
        } else if (updated.status === "failed") {
          pushToast({
            title: "Validation failed",
            description: updated.error_message || "Background validation encountered an error.",
            variant: "error",
          });
          await loadDatasets(updated.dataset_id || undefined);
        }
      } catch {
        // Retry on next interval
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [activeJob, loadDatasets, loadPreview, previewLimit, pushToast]);

  const validateSelectedFileClient = (file: File): string | null => {
    if (!file.name.toLowerCase().endsWith(".csv")) {
      return `Invalid file type "${file.name}". Only .csv files are accepted.`;
    }
    if (file.size === 0) {
      return "Selected CSV file is empty (0 bytes).";
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      return `File size (${formatBytes(file.size)}) exceeds the 250 MB upload limit.`;
    }
    return null;
  };

  const handleFileChosen = (file: File | null) => {
    setUploadError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const err = validateSelectedFileClient(file);
    if (err) {
      setUploadError(err);
      setSelectedFile(null);
      pushToast({ title: "File rejected", description: err, variant: "error" });
      return;
    }
    setSelectedFile(file);
    if (!customName) {
      setCustomName(file.name.replace(/\.csv$/i, ""));
    }
  };

  const handleUploadSubmit = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setUploadProgress(0);
    setUploadError(null);
    try {
      const res = await uploadDatasetWithProgress(
        selectedFile,
        { name: customName.trim() || undefined, autoValidate: true },
        (pct) => setUploadProgress(pct)
      );
      pushToast({
        title: "CSV uploaded",
        description: `"${res.dataset.name}" uploaded. Background validation running.`,
        variant: "success",
      });
      setSelectedFile(null);
      setCustomName("");
      setUploadProgress(0);
      await loadDatasets(res.dataset.id);
      setSelectedDatasetId(res.dataset.id);
      if (res.job_id) {
        const job = await api.getJob(res.job_id);
        setActiveJob(job);
      }
      setActiveTab("validation");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Upload failed.";
      setUploadError(msg);
      pushToast({ title: "Upload failed", description: msg, variant: "error" });
    } finally {
      setUploading(false);
    }
  };

  const handleRunValidation = async (datasetId: string) => {
    try {
      const res = await api.validateDataset(datasetId, {
        timestamp_column: tsColumn || null,
        gap_threshold_seconds: 310,
        async_mode: true,
      });
      if (res.job) {
        setActiveJob(res.job);
        pushToast({
          title: "Validation started",
          description: "Running non-blocking validation in background.",
          variant: "info",
        });
      }
    } catch (err) {
      pushToast({
        title: "Validation error",
        description: err instanceof Error ? err.message : "Could not start validation.",
        variant: "error",
      });
    }
  };

  const handleApplySuggestions = () => {
    if (!preview) return;
    setTsColumn(preview.suggested_mapping.timestamp_column || "");
    setSensorMap({ ...preview.suggested_mapping.sensor_mappings });
    pushToast({
      title: "Suggestions applied",
      description: "Review dropdown mappings and click Confirm Mapping to save.",
      variant: "info",
    });
  };

  const handleSaveMapping = async () => {
    if (!selectedDatasetId) return;
    setSavingMapping(true);
    try {
      const saved = await api.saveMapping(selectedDatasetId, {
        timestamp_column: tsColumn || null,
        sensor_mappings: sensorMap,
        confirm: true,
      });
      setMappingResult(saved);
      pushToast({
        title: saved.required_fields_satisfied
          ? "Column mapping confirmed"
          : "Mapping saved (missing required sensors)",
        description: saved.validation_feedback.messages?.[0],
        variant: saved.required_fields_satisfied ? "success" : "warning",
      });
      await loadPreview(selectedDatasetId, previewLimit);
    } catch (err) {
      pushToast({
        title: "Mapping validation failed",
        description: err instanceof Error ? err.message : "Invalid column mapping.",
        variant: "error",
      });
    } finally {
      setSavingMapping(false);
    }
  };

  const handleAttachToActiveProject = async (dataset: Dataset) => {
    if (!activeProjectId) {
      pushToast({
        title: "No active project selected",
        description: "Create or select a project on the Projects page first.",
        variant: "warning",
      });
      return;
    }
    try {
      await api.updateProject(activeProjectId, { dataset_id: dataset.id });
      await refreshProjects();
      pushToast({
        title: "Dataset linked to project",
        description: `Linked "${dataset.name}" to the active investigation project.`,
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Failed to link dataset",
        description: err instanceof Error ? err.message : "Error linking dataset.",
        variant: "error",
      });
    }
  };

  const selectedDataset = datasets.find((d) => d.id === selectedDatasetId) || null;
  const activeProject = projects.find((p) => p.id === activeProjectId) || null;
  const validation = selectedDataset?.validation_summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100 tracking-tight">
            Datasets & Validation
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Upload industrial telemetry CSVs, inspect timestamp gaps & sensor quality, map schema columns, or select MetroPT-3.
          </p>
        </div>
        {activeProject && (
          <div className="rounded-lg border border-slate-800 bg-navy-900 px-3 py-2 text-xs text-slate-300">
            Active Project: <span className="font-semibold text-cyan-300">{activeProject.name}</span>
          </div>
        )}
      </div>

      {/* Top Grid: Upload Dropzone + Dataset Registry / Sample Selector */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* CSV Upload Card */}
        <Card className="xl:col-span-5">
          <CardHeader
            title="Upload Industrial CSV Dataset"
            subtitle="Supports .csv files up to 250 MB • Non-blocking background validation"
            action={<Badge tone="info">CSV Only</Badge>}
          />
          <CardContent className="space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(false);
                const file = e.dataTransfer.files?.[0] || null;
                handleFileChosen(file);
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`cursor-pointer rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
                dragOver
                  ? "border-cyan-400 bg-cyan-500/10"
                  : "border-slate-700/90 bg-navy-950/60 hover:border-slate-600"
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                className="hidden"
                onChange={(e) => handleFileChosen(e.target.files?.[0] || null)}
              />
              <UploadCloud className="mx-auto h-8 w-8 text-cyan-400" />
              <p className="mt-2.5 text-sm font-medium text-slate-200">
                Drag and drop CSV telemetry file here
              </p>
              <p className="mt-1 text-xs text-slate-400">
                or click to browse local filesystem (max 250 MB)
              </p>
            </div>

            {uploadError && (
              <div className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{uploadError}</span>
              </div>
            )}

            {selectedFile && (
              <div className="rounded-lg border border-slate-800 bg-navy-950/80 p-3.5 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <FileSpreadsheet className="h-4 w-4 text-cyan-400 shrink-0" />
                    <span className="text-xs font-medium text-slate-200 truncate">
                      {selectedFile.name}
                    </span>
                  </div>
                  <Badge tone="neutral">{formatBytes(selectedFile.size)}</Badge>
                </div>

                <div>
                  <label className="block text-[11px] font-medium text-slate-400 mb-1">
                    Dataset Label
                  </label>
                  <input
                    type="text"
                    value={customName}
                    onChange={(e) => setCustomName(e.target.value)}
                    placeholder="Dataset display name"
                    className="w-full rounded-lg border border-slate-700/80 bg-navy-900 px-3 py-1.5 text-xs text-slate-100 focus:border-cyan-500/70 focus:outline-none"
                  />
                </div>

                {uploading && (
                  <div className="space-y-1.5">
                    <div className="flex justify-between text-[11px] text-slate-400">
                      <span>Uploading CSV...</span>
                      <span className="font-mono text-cyan-300">{uploadProgress}%</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                      <div
                        className="h-full bg-cyan-400 transition-all"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  </div>
                )}

                <div className="flex justify-end gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleFileChosen(null)}
                    disabled={uploading}
                  >
                    Clear
                  </Button>
                  <Button size="sm" onClick={handleUploadSubmit} loading={uploading}>
                    Upload & Validate
                  </Button>
                </div>
              </div>
            )}

            {activeJob && (
              <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/5 p-3 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-cyan-200">
                    Background Job: {activeJob.status.toUpperCase()}
                  </span>
                  <span className="font-mono text-cyan-300">{activeJob.progress}%</span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                  <div
                    className="h-full bg-cyan-400 transition-all"
                    style={{ width: `${activeJob.progress}%` }}
                  />
                </div>
                <p className="text-[11px] text-slate-400">{activeJob.message}</p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Dataset Catalog & Sample Dataset Selection */}
        <Card className="xl:col-span-7">
          <CardHeader
            title="Registered & Sample Datasets"
            subtitle="Select MetroPT-3 (read-only sample) without duplicating data, or choose an uploaded CSV"
            action={
              <Button size="sm" variant="ghost" onClick={() => loadDatasets()}>
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </Button>
            }
          />
          <CardContent>
            {loadingList ? (
              <LoadingState message="Loading datasets..." />
            ) : listError ? (
              <ErrorState message={listError} onRetry={() => loadDatasets()} />
            ) : (
              <div className="space-y-3">
                {datasets.map((ds) => {
                  const selected = ds.id === selectedDatasetId;
                  return (
                    <div
                      key={ds.id}
                      onClick={() => setSelectedDatasetId(ds.id)}
                      className={`cursor-pointer rounded-xl border p-4 transition-colors ${
                        selected
                          ? "border-cyan-500/60 bg-cyan-500/5"
                          : "border-slate-800 bg-navy-950/60 hover:border-slate-700"
                      }`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <Database className="h-4 w-4 text-cyan-400 shrink-0" />
                            <span className="text-sm font-semibold text-slate-100">
                              {ds.name}
                            </span>
                            {ds.is_sample && <Badge tone="purple">Primary Sample</Badge>}
                            {ds.is_readonly && (
                              <Badge tone="neutral">
                                <Lock className="h-3 w-3" />
                                Read-Only
                              </Badge>
                            )}
                            <Badge
                              tone={
                                ds.validation_status === "valid"
                                  ? "success"
                                  : ds.validation_status === "warning"
                                  ? "warning"
                                  : ds.validation_status === "invalid"
                                  ? "danger"
                                  : "info"
                              }
                            >
                              {ds.validation_status.toUpperCase()}
                            </Badge>
                          </div>
                          <p className="text-xs text-slate-400 font-mono">
                            {ds.original_filename} • {formatBytes(ds.file_size_bytes)} •{" "}
                            {ds.row_count != null ? `${formatNumber(ds.row_count)} rows` : "Row count pending"} •{" "}
                            {ds.column_count ?? ds.columns.length} columns
                          </p>
                        </div>

                        <div
                          className="flex items-center gap-2"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => handleRunValidation(ds.id)}
                          >
                            <Play className="h-3.5 w-3.5" />
                            Validate
                          </Button>
                          {activeProject && (
                            <Button
                              size="sm"
                              variant={
                                activeProject.dataset_id === ds.id ? "subtle" : "primary"
                              }
                              onClick={() => handleAttachToActiveProject(ds)}
                            >
                              {activeProject.dataset_id === ds.id
                                ? "Linked to Project"
                                : "Use in Project"}
                            </Button>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Selected Dataset Inspection Workspace */}
      {selectedDataset && (
        <Card>
          <CardHeader
            title={`Dataset Inspector — ${selectedDataset.name}`}
            subtitle={`File: ${selectedDataset.original_filename} • Status: ${selectedDataset.validation_status.toUpperCase()}`}
            action={
              <div className="flex flex-wrap gap-1.5">
                <Button
                  size="sm"
                  variant={activeTab === "validation" ? "primary" : "secondary"}
                  onClick={() => setActiveTab("validation")}
                >
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Validation Report
                </Button>
                <Button
                  size="sm"
                  variant={activeTab === "mapping" ? "primary" : "secondary"}
                  onClick={() => setActiveTab("mapping")}
                >
                  <Columns className="h-3.5 w-3.5" />
                  Column Mapping
                </Button>
                <Button
                  size="sm"
                  variant={activeTab === "preview" ? "primary" : "secondary"}
                  onClick={() => setActiveTab("preview")}
                >
                  <TableIcon className="h-3.5 w-3.5" />
                  Preview & Statistics
                </Button>
              </div>
            }
          />
          <CardContent>
            {loadingPreview && !preview ? (
              <LoadingState message="Loading dataset preview and schema..." />
            ) : activeTab === "validation" ? (
              <div className="space-y-5">
                {!validation ? (
                  <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-6 text-center space-y-3">
                    <p className="text-sm text-slate-300">
                      Full validation has not finished or been triggered yet.
                    </p>
                    <Button size="sm" onClick={() => handleRunValidation(selectedDataset.id)}>
                      Run Full Validation Now
                    </Button>
                  </div>
                ) : (
                  <>
                    {/* Summary KPIs */}
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3.5">
                        <p className="text-[11px] text-slate-400">Row Count</p>
                        <p className="mt-1 text-lg font-mono font-semibold text-slate-100">
                          {formatNumber(validation.row_count ?? selectedDataset.row_count)}
                        </p>
                      </div>
                      <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3.5">
                        <p className="text-[11px] text-slate-400">Column Count</p>
                        <p className="mt-1 text-lg font-mono font-semibold text-slate-100">
                          {validation.column_count ?? selectedDataset.column_count}
                        </p>
                      </div>
                      <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3.5">
                        <p className="text-[11px] text-slate-400">Missing Values</p>
                        <p className="mt-1 text-lg font-mono font-semibold text-slate-100">
                          {formatNumber(validation.missing_values_total ?? 0)}
                        </p>
                      </div>
                      <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3.5">
                        <p className="text-[11px] text-slate-400">Duplicate Records</p>
                        <p className="mt-1 text-lg font-mono font-semibold text-slate-100">
                          {formatNumber(validation.duplicate_rows ?? 0)}
                        </p>
                      </div>
                    </div>

                    {/* Errors & Warnings */}
                    {validation.errors && validation.errors.length > 0 && (
                      <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 space-y-1.5">
                        <p className="text-xs font-semibold text-rose-300">Validation Errors</p>
                        {validation.errors.map((e, i) => (
                          <p key={i} className="text-xs text-rose-200">
                            • {e}
                          </p>
                        ))}
                      </div>
                    )}

                    {validation.warnings && validation.warnings.length > 0 && (
                      <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 space-y-1.5">
                        <p className="text-xs font-semibold text-amber-300">Validation Findings & Warnings</p>
                        {validation.warnings.map((w, i) => (
                          <p key={i} className="text-xs text-amber-200">
                            • {w}
                          </p>
                        ))}
                      </div>
                    )}

                    {/* Timestamp Validation Details */}
                    {validation.timestamp_validation && (
                      <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-4 space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                            Timestamp & Gap Validation
                          </h4>
                          <Badge
                            tone={
                              validation.timestamp_validation.interpolation_applied === false
                                ? "info"
                                : "neutral"
                            }
                          >
                            Long gaps preserved (no auto-interpolation)
                          </Badge>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                          <div>
                            <span className="text-slate-500 block">Timestamp Column</span>
                            <span className="font-mono text-slate-200">
                              {validation.timestamp_validation.column || "Not found"}
                            </span>
                          </div>
                          <div>
                            <span className="text-slate-500 block">Ordering</span>
                            <span className="font-mono text-slate-200">
                              {validation.timestamp_validation.is_monotonic_increasing
                                ? "Monotonic Increasing"
                                : `${validation.timestamp_validation.out_of_order_count ?? 0} out-of-order`}
                            </span>
                          </div>
                          <div>
                            <span className="text-slate-500 block">
                              Irregular Gaps (&gt;{validation.timestamp_validation.gap_threshold_seconds ?? 310}s)
                            </span>
                            <span className="font-mono text-amber-300">
                              {formatNumber(validation.timestamp_validation.irregular_gap_count ?? 0)}{" "}
                              (max {validation.timestamp_validation.max_gap_seconds ?? 0}s)
                            </span>
                          </div>
                          <div>
                            <span className="text-slate-500 block">Range</span>
                            <span className="font-mono text-[11px] text-slate-300">
                              {formatDateTime(validation.timestamp_validation.min_timestamp)} →{" "}
                              {formatDateTime(validation.timestamp_validation.max_timestamp)}
                            </span>
                          </div>
                        </div>
                      </div>
                    )}

                    {validation.note && (
                      <p className="text-xs text-slate-400">{validation.note}</p>
                    )}
                  </>
                )}
              </div>
            ) : activeTab === "mapping" ? (
              <div className="space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-navy-950/60 p-4">
                  <div>
                    <p className="text-xs font-semibold text-slate-200">
                      Schema Column Mapping (Source columns are preserved unchanged)
                    </p>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      Map uploaded CSV headers to CausalTwin fields. Supports canonical MetroPT-3 spelling such as <code className="text-cyan-300">DV_eletric</code>.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button size="sm" variant="secondary" onClick={handleApplySuggestions}>
                      Auto-Suggest Columns
                    </Button>
                    <Button size="sm" onClick={handleSaveMapping} loading={savingMapping}>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Confirm Mapping
                    </Button>
                  </div>
                </div>

                {mappingResult && (
                  <div
                    className={`rounded-lg border p-3 text-xs ${
                      mappingResult.required_fields_satisfied
                        ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                        : "border-amber-500/30 bg-amber-500/10 text-amber-200"
                    }`}
                  >
                    <span className="font-semibold">
                      {mappingResult.required_fields_satisfied
                        ? "Mapping Verified: "
                        : "Partial Mapping Saved: "}
                    </span>
                    {mappingResult.validation_feedback?.messages?.join(" ") ||
                      "Column mapping stored."}
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Timestamp Mapping */}
                  <div className="rounded-lg border border-cyan-500/30 bg-navy-950/70 p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-100">
                        Timestamp Column <span className="text-rose-400">*</span>
                      </span>
                      <Badge tone="info">Required</Badge>
                    </div>
                    <select
                      value={tsColumn}
                      onChange={(e) => setTsColumn(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-xs text-slate-100"
                    >
                      <option value="">-- Select Timestamp Column --</option>
                      {(preview?.columns || selectedDataset.columns).map((col) => (
                        <option key={col} value={col}>
                          {col}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Required Sensors */}
                  {REQUIRED_FIELDS.map((field) => (
                    <div
                      key={field}
                      className="rounded-lg border border-slate-800 bg-navy-950/70 p-4 space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold font-mono text-slate-100">
                          {field} <span className="text-rose-400">*</span>
                        </span>
                        <Badge tone={sensorMap[field] ? "success" : "warning"}>
                          {sensorMap[field] ? "Mapped" : "Required"}
                        </Badge>
                      </div>
                      <select
                        value={sensorMap[field] || ""}
                        onChange={(e) =>
                          setSensorMap((prev) => ({
                            ...prev,
                            [field]: e.target.value,
                          }))
                        }
                        className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-xs text-slate-100"
                      >
                        <option value="">-- Unmapped --</option>
                        {(preview?.columns || selectedDataset.columns).map((col) => (
                          <option key={col} value={col}>
                            {col}
                          </option>
                        ))}
                      </select>
                    </div>
                  ))}
                </div>

                {/* Optional Digital / Auxiliary Signals */}
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                    Optional Auxiliary & Digital Signals
                  </h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                    {OPTIONAL_FIELDS.map((field) => (
                      <div
                        key={field}
                        className="rounded-lg border border-slate-800/80 bg-navy-950/50 p-3 space-y-1.5"
                      >
                        <span className="text-xs font-mono text-slate-300 block">{field}</span>
                        <select
                          value={sensorMap[field] || ""}
                          onChange={(e) =>
                            setSensorMap((prev) => ({
                              ...prev,
                              [field]: e.target.value,
                            }))
                          }
                          className="w-full rounded border border-slate-700/80 bg-navy-900 px-2 py-1.5 text-xs text-slate-200"
                        >
                          <option value="">-- Optional --</option>
                          {(preview?.columns || selectedDataset.columns).map((col) => (
                            <option key={col} value={col}>
                              {col}
                            </option>
                          ))}
                        </select>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              /* Preview & Statistics Tab */
              <div className="space-y-6">
                {preview && (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                        <span>
                          Rows:{" "}
                          <strong className="text-slate-200 font-mono">
                            {formatNumber(preview.row_count)}
                          </strong>
                        </span>
                        <span>•</span>
                        <span>
                          Columns:{" "}
                          <strong className="text-slate-200 font-mono">
                            {preview.column_count}
                          </strong>
                        </span>
                        {preview.duplicate_count != null && (
                          <>
                            <span>•</span>
                            <span>
                              Duplicates:{" "}
                              <strong className="text-slate-200 font-mono">
                                {formatNumber(preview.duplicate_count)}
                              </strong>
                            </span>
                          </>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-slate-400">Preview rows:</span>
                        {[10, 15, 20].map((n) => (
                          <Button
                            key={n}
                            size="sm"
                            variant={previewLimit === n ? "primary" : "secondary"}
                            onClick={() => setPreviewLimit(n)}
                          >
                            {n}
                          </Button>
                        ))}
                      </div>
                    </div>

                    {/* First N Actual Rows */}
                    <div className="rounded-lg border border-slate-800 overflow-hidden">
                      <DataTable headers={preview.columns}>
                        {preview.preview_rows.map((row, idx) => (
                          <tr key={idx} className="hover:bg-navy-850/40">
                            {preview.columns.map((col) => {
                              const val = row[col];
                              return (
                                <td
                                  key={col}
                                  className="px-4 py-2 font-mono text-[11px] whitespace-nowrap"
                                >
                                  {val === null || val === undefined ? (
                                    <span className="text-amber-400">NULL</span>
                                  ) : (
                                    String(val)
                                  )}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </DataTable>
                    </div>

                    {/* Column Types & Sensor Statistical Summary */}
                    <div>
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                        Column Types, Missing Indicators & Statistical Summary
                      </h4>
                      <div className="rounded-lg border border-slate-800 overflow-hidden">
                        <DataTable
                          headers={[
                            "Column",
                            "Data Type",
                            "Missing",
                            "Min",
                            "Max",
                            "Mean",
                            "Std Dev",
                          ]}
                        >
                          {preview.columns.map((col) => {
                            const stat = preview.sensor_statistics[col];
                            const missing = preview.missing_summary[col] ?? 0;
                            return (
                              <tr key={col} className="hover:bg-navy-850/40">
                                <td className="px-4 py-2 font-mono text-slate-100">{col}</td>
                                <td className="px-4 py-2 font-mono text-cyan-300">
                                  {preview.dtypes[col] || "unknown"}
                                </td>
                                <td className="px-4 py-2 font-mono">
                                  <Badge tone={missing > 0 ? "warning" : "success"}>
                                    {formatNumber(missing)}
                                  </Badge>
                                </td>
                                <td className="px-4 py-2 font-mono">
                                  {stat?.min != null ? stat.min : "—"}
                                </td>
                                <td className="px-4 py-2 font-mono">
                                  {stat?.max != null ? stat.max : "—"}
                                </td>
                                <td className="px-4 py-2 font-mono">
                                  {stat?.mean != null ? stat.mean : "—"}
                                </td>
                                <td className="px-4 py-2 font-mono">
                                  {stat?.std != null ? stat.std : "—"}
                                </td>
                              </tr>
                            );
                          })}
                        </DataTable>
                      </div>
                    </div>
                  </>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
