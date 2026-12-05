# CausalTwin 2.0 — Complete API Endpoint Reference

**Generated:** 2026-12-05  
**Total Endpoints Documented:** **75** (34 Original Backend + 41 Extension Backend).

---

## 1. Original CausalTwin Backend (`http://127.0.0.1:8000`) — 34 Endpoints

### 1.1 Health & Dashboard
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | None | `{status, app_name, version, environment, database_ok, sample_dataset_available, timestamp}` | Reads SQLite + sample CSV existence |
| `GET` | `/api/dashboard/overview` | Query: `project_id?` | `{summary, selected_project, dataset_info, live_metrics, sensor_series, sensor_health_overview, recent_runs, recent_recommendations, recent_jobs, historical_benchmark}` | Reads SQLite + up to 120 CSV rows |

### 1.2 Projects (`/api/projects`)
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/projects` | Query: `status?`, `search?` | `List[ProjectResponse]` | Reads `projects` + `datasets` |
| `POST` | `/api/projects` | Body: `{name, description?, equipment_name?, dataset_id?}` | `ProjectResponse` (201) | Inserts into `projects` |
| `GET` | `/api/projects/{project_id}` | Path: `project_id` | `ProjectResponse` | Reads `projects` (unused by UI) |
| `PATCH` | `/api/projects/{project_id}` | Body: `{name?, description?, equipment_name?, dataset_id?, clear_dataset?, status?}` | `ProjectResponse` | Updates `projects` |
| `POST` | `/api/projects/{project_id}/archive` | Path: `project_id` | `ProjectResponse` | Sets `status='archived'` |
| `POST` | `/api/projects/{project_id}/restore` | Path: `project_id` | `ProjectResponse` | Sets `status='active'` |

### 1.3 Datasets & Validation (`/api/datasets`)
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/datasets/samples` | None | `List[DatasetResponse]` | Reads `datasets` (`is_sample=1`) |
| `GET` | `/api/datasets` | Query: `samples_only?` | `List[DatasetResponse]` | Reads `datasets` |
| `POST` | `/api/datasets/upload` | Multipart: `file`, `name?`, `auto_validate=True` | `{dataset, job_id, suggested_mapping}` (201) | Saves CSV to `backend/uploads/`, inserts `datasets` + `jobs` |
| `GET` | `/api/datasets/{dataset_id}` | Path: `dataset_id` | `DatasetResponse` | Reads `datasets` |
| `GET` | `/api/datasets/{dataset_id}/preview` | Path: `dataset_id`, Query: `limit=15` | `{dataset_id, columns, dtypes, preview_rows, missing_summary, duplicate_count, timestamp_info, sensor_statistics, suggested_mapping, current_mapping}` | Reads `datasets`, `column_mappings`, CSV rows |
| `POST` | `/api/datasets/{dataset_id}/validate` | Body: `{timestamp_column?, gap_threshold_seconds=310, async_mode=True}` | `{mode, job?, dataset?, validation_summary?}` | Reads CSV chunks; updates `datasets` & `jobs` |
| `GET` | `/api/datasets/{dataset_id}/mapping` | Path: `dataset_id` | `Optional[ColumnMappingResponse]` | Reads `column_mappings` |
| `POST` | `/api/datasets/{dataset_id}/mapping` | Body: `{timestamp_column?, sensor_mappings, confirm=True}` | `ColumnMappingResponse` | Reads CSV (100 rows); upserts `column_mappings` |

### 1.4 Analysis (`/api/analysis`)
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/analysis/anomaly` | Body: `{dataset_id, project_id?, sensors, contamination=0.02, n_estimators=100, random_state=42, max_rows=50000, async_mode=False}` | `{mode, job?, run?, anomaly_records?}` | Reads CSV; writes `analysis_runs`, `anomaly_records`, `jobs`, `projects` |
| `POST` | `/api/analysis/correlation` | Body: `{dataset_id, project_id?, sensors, threshold=0.40, max_rows=100000}` | `{run}` | Reads CSV; writes `analysis_runs`, updates `projects` |
| `GET` | `/api/analysis` | Query: `project_id?`, `dataset_id?`, `analysis_type?` | `List[Dict]` | Reads `analysis_runs` |
| `GET` | `/api/analysis/{run_id}` | Path: `run_id`, Query: `severity?`, `limit=200` | `{run, anomaly_records}` | Reads `analysis_runs` + `anomaly_records` |

### 1.5 Causal Graph (`/api/causal-graph`)
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/causal-graph` | Body: `{dataset_id, project_id?, sensors, threshold=0.40, method="pearson"|"spearman", max_rows=100000}` | `{id, nodes, edges, is_directed: false, causal_discovery_validated: false, limitations}` | Reads CSV; inserts `relationship_graphs` (unused by UI) |
| `GET` | `/api/causal-graph/{dataset_id}` | Path: `dataset_id`, Query: `threshold=0.40, method="pearson", project_id?, refresh=False` | Relationship graph dict | Reads `relationship_graphs` or CSV + inserts |

### 1.6 Predictive Simulator (`/api/simulator`)
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/simulator/run` | Body: `{dataset_id, project_id?, target_sensor, feature_sensors, horizon_rows=30, gap_threshold_seconds=310, n_estimators=80, max_rows=50000, scenario_inputs}` | `{id, baseline_prediction, scenario_prediction, metrics, ...}` | Reads CSV; inserts `simulation_runs`, updates `projects` |
| `GET` | `/api/simulator` | Query: `project_id?`, `dataset_id?` | `List[Dict]` | Reads `simulation_runs` |
| `GET` | `/api/simulator/{run_id}` | Path: `run_id` | `Dict` | Reads `simulation_runs` |

### 1.7 Recommendations, History, Jobs & Settings
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/recommendations/generate` | Body: `{analysis_run_id, project_id?}` | `List[Dict]` | Reads `analysis_runs`, `relationship_graphs`, `simulation_runs`; inserts `recommendations` |
| `GET` | `/api/recommendations` | Query: `project_id?`, `priority?`, `analysis_run_id?`, `date_from?` | `List[Dict]` | Reads `recommendations` |
| `GET` | `/api/recommendations/{rec_id}` | Path: `rec_id` | `Dict` | Reads `recommendations` |
| `GET` | `/api/history` | Query: `project_id?`, `dataset_id?`, `analysis_type?`, `search?`, `sort="desc"` | `{analysis_runs, simulation_runs}` | Reads `analysis_runs`, `recommendations`, `simulation_runs` |
| `GET` | `/api/history/{run_id}` | Path: `run_id` | `{run, anomaly_records, recommendations, latest_relationship_graph, related_simulations}` | Reads SQLite |
| `GET` | `/api/history/{run_id}/export` | Path: `run_id`, Query: `format="json"|"csv"|"md"` | File attachment response | Reads SQLite |
| `GET` | `/api/jobs/{job_id}` | Path: `job_id` | `JobResponse` | Reads `jobs` |
| `GET` | `/api/settings` | None | `{user_profile, application_preferences, model_configuration, storage_info, about}` | Reads `settings` + filesystem stats |
| `PUT` | `/api/settings` | Body: `{user_profile?, application_preferences?, model_configuration?}` | `SettingsResponse` | Upserts `settings` |

---

## 2. Temporal Intelligence Extension Backend (`http://127.0.0.1:8001/api/temporal-intelligence`) — 41 Endpoints

### 2.1 Health, Baseline Read-Only & Dashboard
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | None | `{status, module, version, extension_db_ok, baseline_db_present, llm_configured, notifications, thresholds, timestamp}` | Reads `temporal_intelligence.db` |
| `GET` | `/baseline/projects` | None | `List[{id, name, equipment_name, dataset_id, status}]` | Reads `causaltwin.db` (`?mode=ro`) |
| `GET` | `/baseline/runs` | Query: `limit=25` | `List[Dict]` | Reads `causaltwin.db` (`?mode=ro`) *(Unused by UI)* |
| `GET` | `/dashboard` | Query: `project_id?` | `{project_id, metrics, metropt3, baseline_runs_count, recent_incidents, latest_causal_run, latest_optimization, latest_simulations, live_stream_status}` | Reads `temporal_intelligence.db`, `causaltwin.db` RO, CSV check, live stream |

### 2.2 Causal Discovery, What-If & Minimal Intervention Optimization
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/causal-discovery/run` | Body: `{project_id?, dataset_ref, source_mode, regime_filter, sensors?, max_lag=3, alpha=0.05, max_rows=5000}` | `{id, status, sample_count, nodes, edges, candidate_causal_count, assumptions, limitations}` | Reads CSV or live stream; writes `causal_discovery_runs` |
| `GET` | `/causal-discovery/latest` | Query: `project_id?` | Latest run dict or `null` | Reads `causal_discovery_runs` *(Unused by UI)* |
| `POST` | `/what-if/simulate` | Body: `{project_id?, dataset_ref, source_mode, causal_run_id?, intervened_sensor, target_sensor, delta_percent, max_rows=5000}` | `{estimable, baseline_outcome, intervention_outcome, outcome_change_percent, failure_risk_before, failure_risk_after, uncertainty_std, ...}` | Reads/auto-runs causal discovery; writes `intervention_simulations` if estimable |
| `GET` | `/what-if/history` | Query: `project_id?` | `List[Dict]` (up to 20) | Reads `intervention_simulations` *(Unused by UI)* |
| `POST` | `/optimization/minimal-intervention` | Body: `{project_id?, dataset_ref, source_mode, causal_run_id?, target_sensor, target_improvement_percent, direction, candidate_sensors?, max_rows=5000}` | `{feasible_found, recommended, best_partial_candidate?, candidates, explanation, uncertainty_note, advisory_only}` | Reads/auto-runs causal discovery; writes `intervention_optimizations` |
| `GET` | `/optimization/latest` | Query: `project_id?` | Latest optimization dict or `null` | Reads `intervention_optimizations` *(Unused by UI)* |

### 2.3 Simulated Live Telemetry Stream (In-Memory)
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/live-stream/start` | Body?: `{scenario, interval_seconds, seed_initial_rows}` | Stream `status()` dict | In-memory only |
| `POST` | `/live-stream/pause` | None | Stream `status()` dict | In-memory only |
| `POST` | `/live-stream/resume` | None | Stream `status()` dict | In-memory only |
| `POST` | `/live-stream/stop` | None | Stream `status()` dict | In-memory only |
| `POST` | `/live-stream/step` | Body?: `{scenario?}` | `{reading, status}` | In-memory only |
| `GET` | `/live-stream/status` | None | `{state, data_source: "SIMULATED_LIVE_DATA", is_hardware: false, scenario, total_readings, anomaly_count, latest_reading, ...}` | In-memory only |

### 2.4 Incidents, Branches, Evidence, Resolutions, Regimes & Alerts
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/incidents/from-metropt3-window` | Body: `{project_id?, window_id, machine_id}` | `{incident, regime, explanation, similar_incidents, hypotheses, branches, resolutions, alerts}` (201) | Reads CSV RO; writes full investigation |
| `POST` | `/incidents` | Body: `{project_id?, machine_id, dataset_ref, title, ...}` | Investigation bundle (201) | Writes `temporal_intelligence.db` *(Unused by UI)* |
| `POST` | `/incidents/from-baseline/{run_id}` | Path: `run_id`, Body?: `{project_id?, machine_id}` | Investigation bundle (201) | Reads `causaltwin.db` RO; writes investigation *(Unused by UI)* |
| `POST` | `/monitor/scan` | Body?: `{project_id?, monitoring_mode, anomaly_rate_threshold?}` | `{scanned_baseline_runs, unresolved_project_incidents, alerts}` | Reads `causaltwin.db` RO; writes `alerts` *(Unused by UI)* |
| `GET` | `/incidents` | Query: `project_id?, machine_id?, limit=100` | `List[Dict]` | Reads `incidents` |
| `GET` | `/incidents/{incident_id}` | Path: `incident_id`, Query: `project_id?` | `{incident, explanation, events, hypotheses, branches, branch_history, resolutions, similar_incidents}` | Reads `temporal_intelligence.db` *(Unused by UI)* |
| `GET` | `/incidents/{incident_id}/explain` | Path: `incident_id`, Query: `project_id?` | `{incident_id, project_id, explanation, nearby_events}` | Reads `incidents`, `incident_events` *(Unused by UI)* |
| `GET` | `/incidents/{incident_id}/graph` | Path: `incident_id`, Query: `project_id?` | `{incident_id, node_count, edge_count, nodes, edges, timeline}` | Reads `incidents`, `branches`, `branch_history` |
| `POST` | `/incidents/{incident_id}/branches` | Body: `{project_id?, parent_branch_id, title, hypothesis_text, suggested_next?}` | Created branch dict (201) | Writes `branches`, `branch_history` |
| `GET` | `/branches/{branch_id}/compare/{other_branch_id}` | Path IDs, Query: `project_id?` | `{left_branch, right_branch, score_difference, ...}` | Reads `branches` |
| `POST` | `/branches/{branch_id}/evidence` | Body: `{project_id?, polarity, source, description, sensor_name?, observed_value?, expected_range?, allow_prune=True}` | Updated branch dict | Writes `branch_evidence`, `branches`, `branch_history` |
| `POST` | `/branches/{branch_id}/evaluate` | Body: `{project_id?, change_reason, allow_prune=True}` | Updated branch dict | Writes `branches`, `branch_history` *(Unused by UI)* |
| `POST` | `/branches/{branch_id}/status` | Body: `{project_id?, status, reason}` | Updated branch dict | Writes `branches`, `branch_history` |
| `GET` | `/incidents/{incident_id}/resolutions` | Path: `incident_id`, Query: `project_id?` | `List[Dict]` | Reads `resolutions` *(Unused by UI)* |
| `POST` | `/resolutions/{resolution_id}/verify` | Body: `{project_id?, status, verified_by, verification_notes}` | Updated resolution dict | Writes `resolutions`, `incidents`, `branches` *(Unused by UI)* |
| `GET` | `/regimes` | Query: `project_id?, dataset_ref?, incident_id?` | `List[Dict]` | Reads `operating_regimes` *(Unused by UI)* |
| `POST` | `/regimes/detect` | Body: `{project_id?, dataset_ref, max_rows=500}` | `List[Dict]` | Reads CSV; writes `operating_regimes` *(Unused by UI)* |
| `GET` | `/alerts` | Query: `project_id?, unacknowledged_only=False, severity?` | `List[Dict]` | Reads `alerts` |
| `POST` | `/alerts/{alert_id}/acknowledge` | Path: `alert_id`, Body: `{project_id?, acknowledged_by}` | Updated alert dict | Writes `alerts` *(Unused by UI)* |
| `POST` | `/alerts/{alert_id}/resolve` | Path: `alert_id`, Body: `{project_id?, acknowledged_by}` | Updated alert dict | Writes `alerts` *(Unused by UI)* |

### 2.5 JARVIS Assistant, Memory & Notifications
| Method | Path | Request Params / Body | Response Structure | DB / File Action |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/assistant/chat` | Body: `{question, incident_id?, project_id?}` | `{id, role: "jarvis", content, evidence_refs, suggested_actions, created_at}` | Reads investigation + causal/sim/opt tables; writes `jarvis_messages` |
| `GET` | `/assistant/history` | Query: `project_id?, incident_id?` | `List[Dict]` | Reads `jarvis_messages` |
| `POST` | `/assistant/voice` | Body: `{transcript, incident_id?, project_id?}` | `{...jarvis_message, voice_mode, spoken_summary}` | Writes `jarvis_messages` *(Unused by UI)* |
| `GET` | `/memory/patterns` | Query: `project_id?, machine_id?` | `{total_stored_incidents, verified_resolved_count, unresolved_count, regime_breakdown}` | Reads `incidents` *(Unused by UI)* |
| `GET` | `/notifications/status` | None | `{in_app_enabled, telegram_configured, webhook_configured}` | Reads `ExtensionSettings` *(Unused by UI)* |
