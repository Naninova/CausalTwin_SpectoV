PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    equipment_name TEXT NOT NULL DEFAULT '',
    dataset_id TEXT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    last_analysis_at TEXT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    row_count INTEGER NULL,
    column_count INTEGER NULL,
    columns_json TEXT NOT NULL DEFAULT '[]',
    dtypes_json TEXT NOT NULL DEFAULT '{}',
    validation_status TEXT NOT NULL DEFAULT 'pending' CHECK (
        validation_status IN ('pending', 'validating', 'valid', 'warning', 'invalid')
    ),
    validation_summary_json TEXT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0 CHECK (is_sample IN (0, 1)),
    is_readonly INTEGER NOT NULL DEFAULT 0 CHECK (is_readonly IN (0, 1)),
    benchmark_metadata_json TEXT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS column_mappings (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    timestamp_column TEXT NULL,
    sensor_mappings_json TEXT NOT NULL DEFAULT '{}',
    required_fields_satisfied INTEGER NOT NULL DEFAULT 0 CHECK (required_fields_satisfied IN (0, 1)),
    validation_feedback_json TEXT NOT NULL DEFAULT '{}',
    confirmed_at TEXT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    job_type TEXT NOT NULL,
    dataset_id TEXT NULL,
    project_id TEXT NULL,
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'completed', 'failed')),
    progress INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    result_json TEXT NULL,
    error_message TEXT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE SET NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NULL,
    dataset_id TEXT NOT NULL,
    analysis_type TEXT NOT NULL,
    model_name TEXT NOT NULL,
    parameters_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    total_records_analyzed INTEGER NOT NULL DEFAULT 0,
    detected_anomalies_count INTEGER NOT NULL DEFAULT 0,
    anomaly_rate REAL NOT NULL DEFAULT 0.0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    is_historical_benchmark INTEGER NOT NULL DEFAULT 0 CHECK (is_historical_benchmark IN (0, 1)),
    created_at TEXT NOT NULL,
    completed_at TEXT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS anomaly_records (
    id TEXT PRIMARY KEY,
    analysis_run_id TEXT NOT NULL,
    row_index INTEGER NOT NULL,
    timestamp_value TEXT NULL,
    anomaly_score REAL NOT NULL,
    severity TEXT NOT NULL DEFAULT 'medium',
    sensor_values_json TEXT NOT NULL DEFAULT '{}',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS relationship_graphs (
    id TEXT PRIMARY KEY,
    project_id TEXT NULL,
    dataset_id TEXT NOT NULL,
    analysis_run_id TEXT NULL,
    method TEXT NOT NULL DEFAULT 'pearson_correlation',
    threshold REAL NOT NULL DEFAULT 0.4,
    nodes_json TEXT NOT NULL DEFAULT '[]',
    edges_json TEXT NOT NULL DEFAULT '[]',
    evidence_notes TEXT NOT NULL DEFAULT '',
    is_historical_benchmark INTEGER NOT NULL DEFAULT 0 CHECK (is_historical_benchmark IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE,
    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS simulation_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NULL,
    dataset_id TEXT NOT NULL,
    target_sensor TEXT NOT NULL,
    feature_sensors_json TEXT NOT NULL DEFAULT '[]',
    horizon_rows INTEGER NOT NULL DEFAULT 30,
    scenario_inputs_json TEXT NOT NULL DEFAULT '{}',
    baseline_prediction REAL NULL,
    scenario_prediction REAL NULL,
    metrics_json TEXT NOT NULL DEFAULT '{}',
    is_historical_benchmark INTEGER NOT NULL DEFAULT 0 CHECK (is_historical_benchmark IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    project_id TEXT NULL,
    dataset_id TEXT NULL,
    analysis_run_id TEXT NULL,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('high', 'medium', 'low')),
    title TEXT NOT NULL,
    rationale TEXT NOT NULL,
    supporting_evidence_json TEXT NOT NULL DEFAULT '{}',
    uncertainty_note TEXT NOT NULL DEFAULT '',
    suggested_actions_json TEXT NOT NULL DEFAULT '[]',
    evidence_strength TEXT NOT NULL DEFAULT 'moderate',
    is_historical_benchmark INTEGER NOT NULL DEFAULT 0 CHECK (is_historical_benchmark IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE SET NULL,
    FOREIGN KEY (analysis_run_id) REFERENCES analysis_runs(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
CREATE INDEX IF NOT EXISTS idx_projects_dataset ON projects(dataset_id);
CREATE INDEX IF NOT EXISTS idx_datasets_sample ON datasets(is_sample);
CREATE INDEX IF NOT EXISTS idx_mappings_dataset ON column_mappings(dataset_id);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_analysis_runs_project ON analysis_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_analysis_runs_dataset ON analysis_runs(dataset_id);
CREATE INDEX IF NOT EXISTS idx_anomaly_records_run ON anomaly_records(analysis_run_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_project ON recommendations(project_id);
