export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database_ok: boolean;
  sample_dataset_available: boolean;
  timestamp: string;
}

export interface Project {
  id: string;
  name: string;
  description: string;
  equipment_name: string;
  dataset_id: string | null;
  dataset_name?: string | null;
  status: "active" | "archived";
  last_analysis_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ValidationTimestampInfo {
  exists: boolean;
  column: string | null;
  valid_count?: number;
  invalid_count?: number;
  is_monotonic_increasing?: boolean;
  out_of_order_count?: number;
  min_timestamp?: string | null;
  max_timestamp?: string | null;
  gap_threshold_seconds?: number;
  irregular_gap_count?: number;
  max_gap_seconds?: number;
  median_interval_seconds?: number | null;
  interpolation_applied?: boolean;
  preview_only?: boolean;
}

export interface SensorStat {
  valid_count: number;
  missing_count: number;
  non_numeric_count: number;
  min: number | null;
  max: number | null;
  mean: number | null;
  std: number | null;
  sample_only?: boolean;
}

export interface ValidationSummary {
  readable?: boolean;
  row_count?: number;
  column_count?: number;
  missing_values_total?: number;
  missing_values_by_column?: Record<string, number>;
  duplicate_rows?: number;
  duplicate_note?: string;
  timestamp_validation?: ValidationTimestampInfo;
  numeric_sensor_validation?: {
    columns_with_non_numeric: string[];
    sensor_statistics: Record<string, SensorStat>;
  };
  required_fields?: {
    required: string[];
    mapped: Record<string, string>;
    missing: string[];
    satisfied: boolean;
  };
  errors?: string[];
  warnings?: string[];
  note?: string;
}

export interface HistoricalBenchmark {
  is_historical_benchmark: boolean;
  label: string;
  disclaimer: string;
  dataset_notes: {
    total_records: number;
    retained_columns_count: number;
    index_column_removed: boolean;
    irregular_timestamps: boolean;
    weak_labels_only: boolean;
    failure_windows: Array<{
      id: string;
      start: string;
      end: string;
      failure: string;
      severity: string;
    }>;
  };
  anomaly_detection: {
    model: string;
    evaluated_records: number;
    n_estimators: number;
    contamination: number;
    anomalies_detected: number;
    anomaly_rate_percent: number;
    note: string;
  };
  sensor_relationships: {
    method: string;
    note: string;
    pairs: Array<{
      source: string;
      target: string;
      pearson_r: number;
    }>;
  };
  predictive_simulator: {
    model: string;
    target: string;
    features: string[];
    horizon_rows: number;
    horizon_approx_minutes: number;
    gap_exclusion_seconds: number;
    random_forest_mae_c: number;
    random_forest_rmse_c: number;
    random_forest_r2: number;
    persistence_baseline_mae_c: number;
    mae_improvement_percent: number;
    note: string;
  };
  recommendation_example: {
    anomaly_rate_percent: number;
    priority: string;
    recommendation: string;
  };
}

export interface Dataset {
  id: string;
  name: string;
  original_filename: string;
  file_size_bytes: number;
  row_count: number | null;
  column_count: number | null;
  columns: string[];
  dtypes: Record<string, string>;
  validation_status: "pending" | "validating" | "valid" | "warning" | "invalid";
  validation_summary: ValidationSummary | null;
  is_sample: boolean;
  is_readonly: boolean;
  benchmark_metadata: HistoricalBenchmark | null;
  created_at: string;
  updated_at: string;
}

export interface SuggestedMapping {
  timestamp_column: string | null;
  sensor_mappings: Record<string, string>;
  required_fields: string[];
  optional_fields: string[];
  missing_required_fields: string[];
  required_fields_satisfied: boolean;
}

export interface ColumnMapping {
  id: string;
  dataset_id: string;
  timestamp_column: string | null;
  sensor_mappings: Record<string, string>;
  required_fields_satisfied: boolean;
  validation_feedback: {
    status?: string;
    errors?: string[];
    warnings?: string[];
    missing_required_fields?: string[];
    messages?: string[];
  };
  confirmed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DatasetUploadResponse {
  dataset: Dataset;
  job_id: string | null;
  suggested_mapping: SuggestedMapping;
}

export interface DatasetPreviewResponse {
  dataset_id: string;
  dataset_name: string;
  is_sample: boolean;
  is_readonly: boolFallback;
  columns: string[];
  dtypes: Record<string, string>;
  row_count: number | null;
  column_count: number;
  preview_rows: Array<Record<string, string | number | null>>;
  missing_summary: Record<string, number>;
  duplicate_count: number | null;
  timestamp_info: ValidationTimestampInfo | null;
  sensor_statistics: Record<string, SensorStat>;
  suggested_mapping: SuggestedMapping;
  current_mapping: ColumnMapping | null;
}

type boolFallback = boolean;

export interface JobStatus {
  id: string;
  job_type: string;
  dataset_id: string | null;
  project_id: string | null;
  status: "queued" | "running" | "completed" | "failed";
  progress: number;
  message: string;
  result: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface DashboardOverview {
  summary: {
    active_projects: number;
    total_datasets: number;
    uploaded_datasets: number;
  };
  selected_project: (Project & {
    dataset_validation_status?: string | null;
    dataset_row_count?: number | null;
    dataset_is_sample?: number | null;
  }) | null;
  dataset_info: {
    id: string;
    name: string;
    validation_status: string;
    row_count: number | null;
    column_count: number | null;
    is_sample: boolean;
    is_readonly: boolean;
    mapping_confirmed: boolean;
  } | null;
  live_metrics: {
    has_live_analysis: boolean;
    total_records_analyzed: number | null;
    detected_anomalies: number | null;
    anomaly_percentage: number | null;
    latest_analysis_status: string;
    latest_model_name: string | null;
  };
  sensor_series: Array<Record<string, string | number | null>>;
  sensor_health_overview: Array<{
    sensor: string;
    min: number | null;
    max: number | null;
    mean: number | null;
    std: number | null;
    missing_count: number;
    source: string;
  }>;
  recent_runs: Array<{
    id: string;
    project_name?: string;
    dataset_name?: string;
    analysis_type: string;
    model_name: string;
    status: string;
    created_at: string;
  }>;
  recent_recommendations: Array<{
    id: string;
    priority: "high" | "medium" | "low";
    title: string;
    rationale: string;
    created_at: string;
  }>;
  recent_jobs: Array<JobStatus & { dataset_name?: string | null }>;
  historical_benchmark: HistoricalBenchmark;
}

export interface AppSettings {
  user_profile: {
    display_name: string;
    role: string;
    organization: string;
  };
  application_preferences: {
    theme: string;
    default_preview_rows: number;
    max_upload_mb: number;
    timestamp_gap_threshold_seconds: number;
  };
  model_configuration: {
    anomaly_contamination: number;
    anomaly_n_estimators: number;
    correlation_threshold: number;
    prediction_horizon_rows: number;
  };
  storage_info: {
    database_path: string;
    database_size_bytes: number;
    upload_dir: string;
    uploaded_file_count: number;
    uploaded_total_bytes: number;
    sample_dataset_path: string;
    sample_dataset_exists: boolean;
  };
  about: {
    name: string;
    tagline: string;
    workflow: string;
    version: string;
    authentication: string;
  };
}

export interface AnomalyRecord {
  id: string;
  analysis_run_id: string;
  row_index: number;
  timestamp_value: string | null;
  anomaly_score: number;
  severity: "high" | "medium" | "low";
  sensor_values: Record<string, number | null>;
  notes: string;
  created_at: string;
}

export interface AnalysisRun {
  id: string;
  project_id: string | null;
  project_name?: string | null;
  dataset_id: string;
  dataset_name?: string | null;
  analysis_type: "anomaly_detection" | "sensor_correlation" | string;
  model_name: string;
  parameters: Record<string, unknown>;
  status: string;
  total_records_analyzed: number;
  detected_anomalies_count: number;
  anomaly_rate: number;
  summary: Record<string, any>;
  is_historical_benchmark: boolean;
  created_at: string;
  completed_at: string | null;
}

export interface GraphNode {
  id: string;
  label: string;
  x: number;
  y: number;
  degree: number;
  weighted_degree: number;
  betweenness: number;
  mean: number | null;
  std: number | null;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  method: string;
  correlation: number;
  pearson_r: number | null;
  spearman_r: number | null;
  abs_weight: number;
  polarity: "positive" | "negative";
  strength: string;
  relationship_type: string;
  is_directed: boolean;
  hypothesis_note: string;
}

export interface RelationshipGraph {
  id: string;
  project_id: string | null;
  dataset_id: string;
  dataset_name?: string | null;
  method: string;
  threshold: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
  evidence_notes: string;
  causal_discovery_validated?: boolean;
  is_directed?: boolean;
  rows_evaluated?: number;
  limitations?: string[];
  created_at: string;
}

export interface SimulationRun {
  id: string;
  project_id: string | null;
  project_name?: string | null;
  dataset_id: string;
  dataset_name?: string | null;
  target_sensor: string;
  feature_sensors: string[];
  horizon_rows: number;
  scenario_inputs: Record<string, number>;
  baseline_prediction: number;
  scenario_prediction: number;
  metrics: {
    model: string;
    n_estimators: number;
    evaluation_split: string;
    evaluated_pairs: number;
    train_pairs: number;
    test_pairs: number;
    excluded_gap_pairs: number;
    gap_threshold_seconds: number;
    mae: number;
    rmse: number;
    r2: number;
    persistence_mae: number;
    mae_improvement_percent: number;
    baseline_inputs: Record<string, number>;
    prediction_difference: number;
    historical_tail: Array<{ index: number; timestamp: string; value: number | null }>;
    evaluation_series: Array<{
      index: number;
      timestamp: string;
      actual: number;
      predicted: number;
      persistence: number;
      error: number;
    }>;
    subset_note: string;
    scientific_limitations: string[];
  };
  created_at: string;
}

export interface RecommendationItem {
  id: string;
  project_id: string | null;
  project_name?: string | null;
  dataset_id: string | null;
  dataset_name?: string | null;
  analysis_run_id: string | null;
  priority: "high" | "medium" | "low";
  title: string;
  rationale: string;
  supporting_evidence: Record<string, any>;
  uncertainty_note: string;
  suggested_actions: string[];
  evidence_strength: string;
  is_historical_benchmark: boolean;
  created_at: string;
}

export interface HistoryResponse {
  analysis_runs: Array<
    AnalysisRun & {
      compact_summary?: Record<string, any>;
      recommendations: RecommendationItem[];
    }
  >;
  simulation_runs: SimulationRun[];
}

export interface HistoryDetailResponse {
  run: AnalysisRun;
  anomaly_records: AnomalyRecord[];
  recommendations: RecommendationItem[];
  latest_relationship_graph: RelationshipGraph | null;
  related_simulations: SimulationRun[];
}
