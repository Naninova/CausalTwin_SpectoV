import type {
  AnalysisRun,
  AnomalyRecord,
  AppSettings,
  ColumnMapping,
  DashboardOverview,
  Dataset,
  DatasetPreviewResponse,
  DatasetUploadResponse,
  HealthResponse,
  HistoryDetailResponse,
  HistoryResponse,
  JobStatus,
  Project,
  RecommendationItem,
  RelationshipGraph,
  SimulationRun,
} from "@/types/api";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(
    message: string,
    status = 500,
    code = "API_ERROR",
    details?: Record<string, unknown>
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });

  let payload: unknown = null;
  try {
    payload = await res.json();
  } catch {
    payload = null;
  }

  if (!res.ok) {
    const errObj =
      payload && typeof payload === "object" && "error" in payload
        ? (payload as { error?: { message?: string; code?: string; details?: Record<string, unknown> } }).error
        : undefined;
    throw new ApiError(
      errObj?.message || `Request failed with HTTP ${res.status}`,
      res.status,
      errObj?.code || `HTTP_${res.status}`,
      errObj?.details
    );
  }

  return payload as T;
}

export function uploadDatasetWithProgress(
  file: File,
  options: { name?: string; autoValidate?: boolean },
  onProgress: (percent: number) => void
): Promise<DatasetUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const formData = new FormData();
    formData.append("file", file);
    if (options.name) formData.append("name", options.name);
    formData.append("auto_validate", String(options.autoValidate ?? true));

    xhr.open("POST", `${API_BASE_URL}/api/datasets/upload`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        const pct = Math.round((event.loaded / event.total) * 100);
        onProgress(pct);
      }
    };

    xhr.onload = () => {
      try {
        const parsed = JSON.parse(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(parsed as DatasetUploadResponse);
        } else {
          const err = parsed?.error;
          reject(
            new ApiError(
              err?.message || `Upload failed (HTTP ${xhr.status})`,
              xhr.status,
              err?.code || "UPLOAD_FAILED",
              err?.details
            )
          );
        }
      } catch {
        reject(new ApiError(`Upload failed with status ${xhr.status}`, xhr.status));
      }
    };

    xhr.onerror = () => {
      reject(new ApiError("Network error while uploading CSV dataset.", 0, "NETWORK_ERROR"));
    };

    xhr.send(formData);
  });
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),

  dashboardOverview: (projectId?: string | null) =>
    request<DashboardOverview>(
      projectId ? `/api/dashboard/overview?project_id=${encodeURIComponent(projectId)}` : "/api/dashboard/overview"
    ),

  listProjects: (params?: { status?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.search) qs.set("search", params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<Project[]>(`/api/projects${suffix}`);
  },
  createProject: (payload: {
    name: string;
    description: string;
    equipment_name: string;
    dataset_id?: string | null;
  }) => request<Project>("/api/projects", { method: "POST", body: JSON.stringify(payload) }),
  updateProject: (
    projectId: string,
    payload: {
      name?: string;
      description?: string;
      equipment_name?: string;
      dataset_id?: string | null;
      clear_dataset?: boolean;
      status?: "active" | "archived";
    }
  ) =>
    request<Project>(`/api/projects/${encodeURIComponent(projectId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  archiveProject: (projectId: string) =>
    request<Project>(`/api/projects/${encodeURIComponent(projectId)}/archive`, { method: "POST" }),
  restoreProject: (projectId: string) =>
    request<Project>(`/api/projects/${encodeURIComponent(projectId)}/restore`, { method: "POST" }),

  listSampleDatasets: () => request<Dataset[]>("/api/datasets/samples"),
  listDatasets: (samplesOnly?: boolean) =>
    request<Dataset[]>(
      samplesOnly === undefined ? "/api/datasets" : `/api/datasets?samples_only=${samplesOnly}`
    ),
  getDataset: (datasetId: string) =>
    request<Dataset>(`/api/datasets/${encodeURIComponent(datasetId)}`),
  previewDataset: (datasetId: string, limit = 15) =>
    request<DatasetPreviewResponse>(
      `/api/datasets/${encodeURIComponent(datasetId)}/preview?limit=${limit}`
    ),
  validateDataset: (
    datasetId: string,
    payload: { timestamp_column?: string | null; gap_threshold_seconds?: number; async_mode?: boolean }
  ) =>
    request<{ mode: "async" | "sync"; job?: JobStatus; dataset?: Dataset }>(
      `/api/datasets/${encodeURIComponent(datasetId)}/validate`,
      { method: "POST", body: JSON.stringify(payload) }
    ),
  saveMapping: (
    datasetId: string,
    payload: {
      timestamp_column: string | null;
      sensor_mappings: Record<string, string>;
      confirm: boolean;
    }
  ) =>
    request<ColumnMapping>(`/api/datasets/${encodeURIComponent(datasetId)}/mapping`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getJob: (jobId: string) => request<JobStatus>(`/api/jobs/${encodeURIComponent(jobId)}`),

  getSettings: () => request<AppSettings>("/api/settings"),
  updateSettings: (payload: {
    user_profile?: Partial<AppSettings["user_profile"]>;
    application_preferences?: Partial<AppSettings["application_preferences"]>;
    model_configuration?: Partial<AppSettings["model_configuration"]>;
  }) => request<AppSettings>("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),

  runAnomalyAnalysis: (payload: {
    dataset_id: string;
    project_id?: string | null;
    sensors: string[];
    contamination: number;
    n_estimators: number;
    random_state: number;
    max_rows: number;
    async_mode: boolean;
  }) =>
    request<{
      mode: "sync" | "async";
      job?: JobStatus;
      run?: AnalysisRun;
      anomaly_records?: AnomalyRecord[];
    }>("/api/analysis/anomaly", { method: "POST", body: JSON.stringify(payload) }),

  runCorrelationAnalysis: (payload: {
    dataset_id: string;
    project_id?: string | null;
    sensors: string[];
    threshold: number;
    max_rows: number;
  }) =>
    request<{ run: AnalysisRun }>("/api/analysis/correlation", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listAnalysisRuns: (params?: {
    project_id?: string;
    dataset_id?: string;
    analysis_type?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.project_id) qs.set("project_id", params.project_id);
    if (params?.dataset_id) qs.set("dataset_id", params.dataset_id);
    if (params?.analysis_type) qs.set("analysis_type", params.analysis_type);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AnalysisRun[]>(`/api/analysis${suffix}`);
  },

  getAnalysisRun: (runId: string, severity?: string) =>
    request<{ run: AnalysisRun; anomaly_records: AnomalyRecord[] }>(
      `/api/analysis/${encodeURIComponent(runId)}${
        severity && severity !== "all" ? `?severity=${encodeURIComponent(severity)}` : ""
      }`
    ),

  getCausalGraph: (
    datasetId: string,
    params?: { threshold?: number; method?: string; project_id?: string | null; refresh?: boolean }
  ) => {
    const qs = new URLSearchParams();
    if (params?.threshold != null) qs.set("threshold", String(params.threshold));
    if (params?.method) qs.set("method", params.method);
    if (params?.project_id) qs.set("project_id", params.project_id);
    if (params?.refresh) qs.set("refresh", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<RelationshipGraph>(
      `/api/causal-graph/${encodeURIComponent(datasetId)}${suffix}`
    );
  },

  generateCausalGraph: (payload: {
    dataset_id: string;
    project_id?: string | null;
    sensors: string[];
    threshold: number;
    method: "pearson" | "spearman";
    max_rows?: number;
  }) =>
    request<RelationshipGraph>("/api/causal-graph", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  runSimulation: (payload: {
    dataset_id: string;
    project_id?: string | null;
    target_sensor: string;
    feature_sensors: string[];
    horizon_rows: number;
    gap_threshold_seconds: number;
    n_estimators?: number;
    max_rows?: number;
    scenario_inputs?: Record<string, number>;
  }) =>
    request<SimulationRun>("/api/simulator/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listSimulations: (params?: { project_id?: string; dataset_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.project_id) qs.set("project_id", params.project_id);
    if (params?.dataset_id) qs.set("dataset_id", params.dataset_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<SimulationRun[]>(`/api/simulator${suffix}`);
  },

  getSimulation: (runId: string) =>
    request<SimulationRun>(`/api/simulator/${encodeURIComponent(runId)}`),

  generateRecommendations: (payload: { analysis_run_id: string; project_id?: string | null }) =>
    request<RecommendationItem[]>("/api/recommendations/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listRecommendations: (params?: {
    project_id?: string;
    priority?: string;
    analysis_run_id?: string;
    date_from?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.project_id) qs.set("project_id", params.project_id);
    if (params?.priority && params.priority !== "all") qs.set("priority", params.priority);
    if (params?.analysis_run_id) qs.set("analysis_run_id", params.analysis_run_id);
    if (params?.date_from) qs.set("date_from", params.date_from);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<RecommendationItem[]>(`/api/recommendations${suffix}`);
  },

  getHistory: (params?: {
    project_id?: string;
    dataset_id?: string;
    analysis_type?: string;
    search?: string;
    sort?: "asc" | "desc";
  }) => {
    const qs = new URLSearchParams();
    if (params?.project_id) qs.set("project_id", params.project_id);
    if (params?.dataset_id) qs.set("dataset_id", params.dataset_id);
    if (params?.analysis_type && params.analysis_type !== "all")
      qs.set("analysis_type", params.analysis_type);
    if (params?.search) qs.set("search", params.search);
    if (params?.sort) qs.set("sort", params.sort);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<HistoryResponse>(`/api/history${suffix}`);
  },

  getHistoryDetail: (runId: string) =>
    request<HistoryDetailResponse>(`/api/history/${encodeURIComponent(runId)}`),

  exportHistoryUrl: (runId: string, format: "json" | "csv" | "md") =>
    `${API_BASE_URL}/api/history/${encodeURIComponent(runId)}/export?format=${format}`,
};
