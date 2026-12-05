PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS incidents (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    machine_id TEXT NOT NULL,
    dataset_ref TEXT NOT NULL,
    source_run_id TEXT NULL,
    timestamp TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    sensor_measurements_json TEXT NOT NULL DEFAULT '{}',
    detected_anomaly_json TEXT NOT NULL DEFAULT '{}',
    operating_regime_json TEXT NOT NULL DEFAULT '{}',
    event_sequence_json TEXT NOT NULL DEFAULT '[]',
    resolution_status TEXT NOT NULL DEFAULT 'open' CHECK (
        resolution_status IN ('open', 'investigating', 'resolved_verified', 'unresolved', 'dismissed')
    ),
    engineer_verified INTEGER NOT NULL DEFAULT 0 CHECK (engineer_verified IN (0, 1)),
    engineer_notes TEXT NOT NULL DEFAULT '',
    is_synthetic_scenario INTEGER NOT NULL DEFAULT 0 CHECK (is_synthetic_scenario IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incident_events (
    id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    description TEXT NOT NULL,
    sensor_snapshot_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS operating_regimes (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    dataset_ref TEXT NOT NULL,
    incident_id TEXT NULL,
    regime_label TEXT NOT NULL CHECK (
        regime_label IN ('idle', 'normal_operation', 'high_load', 'transition_state', 'unknown')
    ),
    start_timestamp TEXT NOT NULL,
    end_timestamp TEXT NOT NULL,
    sensor_summary_json TEXT NOT NULL DEFAULT '{}',
    classification_method TEXT NOT NULL,
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    confidence_note TEXT NOT NULL DEFAULT '',
    data_quality_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS hypotheses (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    incident_id TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    expected_behaviour_json TEXT NOT NULL DEFAULT '{}',
    observed_behaviour_json TEXT NOT NULL DEFAULT '{}',
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    contradicting_evidence_json TEXT NOT NULL DEFAULT '[]',
    missing_evidence_json TEXT NOT NULL DEFAULT '[]',
    temporal_consistency REAL NOT NULL DEFAULT 0.0,
    historical_similarity REAL NOT NULL DEFAULT 0.0,
    evidence_quality REAL NOT NULL DEFAULT 0.0,
    heuristic_score REAL NOT NULL DEFAULT 0.0,
    score_explanation TEXT NOT NULL DEFAULT '',
    suggested_verification TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS branches (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    parent_branch_id TEXT NULL,
    incident_id TEXT NOT NULL,
    hypothesis_id TEXT NULL,
    branch_code TEXT NOT NULL,
    depth INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL,
    hypothesis_text TEXT NOT NULL,
    expected_behaviour_json TEXT NOT NULL DEFAULT '{}',
    observed_behaviour_json TEXT NOT NULL DEFAULT '{}',
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    contradicting_evidence_json TEXT NOT NULL DEFAULT '[]',
    missing_evidence_json TEXT NOT NULL DEFAULT '[]',
    historical_references_json TEXT NOT NULL DEFAULT '[]',
    evidence_score REAL NOT NULL DEFAULT 0.0,
    score_explanation TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active' CHECK (
        status IN ('active', 'investigating', 'supported', 'contradicted', 'pruned', 'unresolved', 'verified')
    ),
    pruning_reason TEXT NOT NULL DEFAULT '',
    suggested_next_investigation TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE,
    FOREIGN KEY (parent_branch_id) REFERENCES branches(id) ON DELETE CASCADE,
    FOREIGN KEY (hypothesis_id) REFERENCES hypotheses(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS branch_history (
    id TEXT PRIMARY KEY,
    branch_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    previous_status TEXT NULL,
    new_status TEXT NOT NULL,
    previous_score REAL NULL,
    new_score REAL NOT NULL,
    change_reason TEXT NOT NULL,
    evidence_summary_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (branch_id) REFERENCES branches(id) ON DELETE CASCADE,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS branch_evidence (
    id TEXT PRIMARY KEY,
    branch_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    polarity TEXT NOT NULL CHECK (polarity IN ('supporting', 'contradicting', 'missing')),
    source TEXT NOT NULL,
    description TEXT NOT NULL,
    sensor_name TEXT NULL,
    observed_value REAL NULL,
    expected_range TEXT NULL,
    weight REAL NOT NULL DEFAULT 0.1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (branch_id) REFERENCES branches(id) ON DELETE CASCADE,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resolutions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    incident_id TEXT NOT NULL,
    branch_id TEXT NULL,
    title TEXT NOT NULL,
    reason TEXT NOT NULL,
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    expected_observation TEXT NOT NULL,
    verification_method TEXT NOT NULL,
    safety_considerations TEXT NOT NULL,
    requires_engineer_approval INTEGER NOT NULL DEFAULT 1 CHECK (requires_engineer_approval IN (0, 1)),
    status TEXT NOT NULL DEFAULT 'proposed' CHECK (
        status IN ('proposed', 'awaiting_approval', 'approved_for_inspection', 'suggested', 'verified', 'rejected', 'unresolved')
    ),
    verified_by TEXT NULL,
    verification_notes TEXT NOT NULL DEFAULT '',
    verified_at TEXT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE,
    FOREIGN KEY (branch_id) REFERENCES branches(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    alert_source TEXT NOT NULL DEFAULT 'tfbi_monitor',
    dedup_key TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('info', 'warning', 'high', 'critical')),
    incident_id TEXT NULL,
    branch_id TEXT NULL,
    description TEXT NOT NULL,
    supporting_evidence_json TEXT NOT NULL DEFAULT '{}',
    recommended_next_step TEXT NOT NULL,
    acknowledged INTEGER NOT NULL DEFAULT 0 CHECK (acknowledged IN (0, 1)),
    acknowledged_by TEXT NULL,
    acknowledged_at TEXT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    timestamp TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS jarvis_messages (
    id TEXT PRIMARY KEY,
    incident_id TEXT NULL,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    role TEXT NOT NULL CHECK (role IN ('engineer', 'jarvis')),
    content TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL DEFAULT '[]',
    suggested_actions_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS orchestration_checkpoints (
    id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    step_name TEXT NOT NULL,
    state_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_tfi_incidents_project ON incidents(project_id);
CREATE INDEX IF NOT EXISTS idx_tfi_incidents_machine ON incidents(machine_id);
CREATE INDEX IF NOT EXISTS idx_tfi_incidents_dataset ON incidents(dataset_ref);
CREATE INDEX IF NOT EXISTS idx_tfi_incidents_ts ON incidents(timestamp);
CREATE INDEX IF NOT EXISTS idx_tfi_branches_project ON branches(project_id);
CREATE INDEX IF NOT EXISTS idx_tfi_branches_incident ON branches(incident_id);
CREATE INDEX IF NOT EXISTS idx_tfi_branches_parent ON branches(parent_branch_id);
CREATE INDEX IF NOT EXISTS idx_tfi_evidence_branch ON branch_evidence(branch_id);
CREATE INDEX IF NOT EXISTS idx_tfi_alerts_project ON alerts(project_id, acknowledged);
CREATE INDEX IF NOT EXISTS idx_tfi_alerts_dedup ON alerts(dedup_key, acknowledged);
CREATE INDEX IF NOT EXISTS idx_tfi_jarvis_project ON jarvis_messages(project_id, incident_id);
CREATE INDEX IF NOT EXISTS idx_tfi_resolutions_project ON resolutions(project_id, incident_id);

CREATE TABLE IF NOT EXISTS causal_discovery_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    dataset_ref TEXT NOT NULL,
    source_mode TEXT NOT NULL DEFAULT 'historical_csv',
    regime_filter TEXT NOT NULL DEFAULT 'all',
    max_lag INTEGER NOT NULL DEFAULT 3,
    alpha REAL NOT NULL DEFAULT 0.05,
    sample_count INTEGER NOT NULL DEFAULT 0,
    nodes_json TEXT NOT NULL DEFAULT '[]',
    edges_json TEXT NOT NULL DEFAULT '[]',
    assumptions_json TEXT NOT NULL DEFAULT '[]',
    limitations_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'completed',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS intervention_simulations (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    causal_run_id TEXT NULL,
    target_sensor TEXT NOT NULL,
    intervened_sensor TEXT NOT NULL,
    delta_percent REAL NOT NULL,
    baseline_value REAL NOT NULL,
    intervened_value REAL NOT NULL,
    baseline_outcome REAL NOT NULL,
    intervention_outcome REAL NOT NULL,
    outcome_change_percent REAL NOT NULL,
    failure_risk_before REAL NOT NULL,
    failure_risk_after REAL NOT NULL,
    uncertainty_std REAL NOT NULL,
    affected_downstream_json TEXT NOT NULL DEFAULT '[]',
    causal_paths_json TEXT NOT NULL DEFAULT '[]',
    confidence_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS intervention_optimizations (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL DEFAULT 'unassigned',
    causal_run_id TEXT NULL,
    target_sensor TEXT NOT NULL,
    target_improvement_percent REAL NOT NULL,
    direction TEXT NOT NULL DEFAULT 'reduce',
    feasible_found INTEGER NOT NULL DEFAULT 0 CHECK (feasible_found IN (0, 1)),
    recommended_json TEXT NULL,
    candidates_json TEXT NOT NULL DEFAULT '[]',
    explanation TEXT NOT NULL DEFAULT '',
    uncertainty_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tfi_causal_project ON causal_discovery_runs(project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_tfi_sim_project ON intervention_simulations(project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_tfi_opt_project ON intervention_optimizations(project_id, created_at);
