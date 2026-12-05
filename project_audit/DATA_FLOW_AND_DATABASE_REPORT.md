# CausalTwin 2.0 — Data Flow and Database Report

**Generated:** 2026-12-05  
**Scope:** Data sources, ingestion/processing pipelines, and database schemas/relationships across both Original CausalTwin and Temporal Intelligence Extension.

---

## 1. Data Sources Classification

| Data Source | Location / Origin | Mode | Authenticity |
| :--- | :--- | :--- | :--- |
| **MetroPT-3 Air Compressor CSV** | `N:\CausalTwin\metropt+3+dataset\MetroPT3(AirCompressor).csv` (218.3 MB, 1,516,948 rows, 17 cols) | Read-only CSV | **Actual industrial dataset** (`2020-02-01` to `2020-09-01`, 10s interval) |
| **Uploaded CSV Copies** | `N:\CausalTwin\backend\uploads\*.csv` (3 copies of MetroPT-3 CSV) | Read-only after upload | **Actual dataset** (duplicate uploads) |
| **Simulated Live Telemetry Stream** | In-memory `SimulatedLiveStreamService` (`services/live_stream_service.py`) | In-memory ring buffer (max 400 readings) | **Synthetic/Simulated Data** (`data_source: "SIMULATED_LIVE_DATA"`, `is_hardware: false`) |
| **Historical Benchmark Summary** | Returned by `GET /api/dashboard/overview` (`historical_benchmark`) | Static/pre-computed summary | **Historical reference** (MetroPT-3 benchmark metrics) |

---

## 2. End-to-End Data Flows

### 2.1 Original CausalTwin Pipeline (Port 8000 / 3000)
1. **Ingest & Validate:** `POST /api/datasets/upload` saves CSV to `backend/uploads/`, inspects 200 rows, creates a `datasets` row, and queues a `jobs` entry to run chunked validation (`missing_values`, `duplicate_rows`, `timestamp_validation` with 310s gap threshold, `numeric_sensor_validation`).
2. **Column Mapping:** `POST /api/datasets/{id}/mapping` stores timestamp + 7 required (`TP2`, `TP3`, `H1`, `DV_pressure`, `Reservoirs`, `Oil_temperature`, `Motor_current`) + 8 optional sensor mappings in `column_mappings`.
3. **Anomaly & Correlation Analysis:**
   - `POST /api/analysis/anomaly` runs scikit-learn `IsolationForest` on up to `max_rows` (default 50,000), stores run metadata in `analysis_runs`, and stores up to 300 flagged rows in `anomaly_records`.
   - `POST /api/analysis/correlation` computes Pearson & Spearman matrices and stores them in `analysis_runs`.
4. **Relationship Graph:** `GET /api/causal-graph/{dataset_id}` builds an **undirected correlation graph** (`relationship_graphs`) and explicitly marks `is_directed: false`, `causal_discovery_validated: false`.
5. **Predictive Simulator:** `POST /api/simulator/run` trains a `RandomForestRegressor` (respecting timestamp gap exclusion) and persists baseline vs scenario predictions in `simulation_runs`.
6. **Recommendations & History:** `POST /api/recommendations/generate` joins `analysis_runs`, `relationship_graphs`, and `simulation_runs` into `recommendations`; `/api/history/{run_id}/export` renders JSON/CSV/Markdown reports in-memory.

### 2.2 Temporal Intelligence & Minimal Intervention Pipeline (Port 8001 / 3001)
1. **Read-Only Baseline Bridge:** `BaselineReadOnlyAdapter` opens `backend/data/causaltwin.db` strictly with `?mode=ro` URI mode (verified by `test_baseline_database_integrity_and_readonly_protection`).
2. **Causal Discovery Engine (`POST /causal-discovery/run`):**
   - Loads `historical_csv` (via `causaltwin.db` RO `datasets.stored_path` or MetroPT-3 CSV) or `simulated_live` (`_live_stream.get_dataframe()`).
   - Filters by operating regime (`all`, `idle`, `normal_operation`, `high_load`), computes lagged partial correlations controlling for target lags & confounders + OLS p-values, and persists to `causal_discovery_runs`.
3. **What-If Intervention Simulator (`POST /what-if/simulate`):**
   - Uses latest `causal_discovery_runs` edges (auto-runs discovery if none exists for project), propagates `do(X = x0 * (1 + delta%))` topologically, estimates `uncertainty_std` & `failure_risk_before/after`, and persists estimable runs to `intervention_simulations`.
4. **Minimal Intervention Optimizer (`POST /optimization/minimal-intervention`):**
   - Searches candidate sensors within feasible delta bounds and cost weights to find the smallest intervention achieving `target_improvement_percent` (`advisory_only: true`), persisting to `intervention_optimizations`.
5. **Failure Branch Intelligence & JARVIS:**
   - `POST /incidents/from-metropt3-window` extracts a real MetroPT-3 failure window snapshot, detects operating regime, generates competing hypotheses + temporal branches, and logs `incidents`, `incident_events`, `operating_regimes`, `hypotheses`, `branches`, `branch_history`, `alerts`, `orchestration_checkpoints`.
   - `POST /assistant/chat` grounds JARVIS responses in persisted investigation, branch, alert, causal discovery, what-if, and optimization records, storing conversation history in `jarvis_messages`.

---

## 3. Database Inventories & Current Row Counts

### 3.1 Baseline Database (`N:\CausalTwin\backend\data\causaltwin.db` — 10 Tables)
| Table | Row Count | Purpose |
| :--- | :---: | :--- |
| `projects` | 0 | Investigation project workspaces |
| `datasets` | 4 | Registered sample + 3 uploaded MetroPT-3 CSVs |
| `column_mappings` | 1 | Confirmed sensor column mappings |
| `analysis_runs` | 3 | Anomaly detection & correlation run summaries |
| `anomaly_records` | 600 | Flagged anomaly rows (300 each for 2 runs) |
| `relationship_graphs` | 9 | Undirected correlation graphs |
| `simulation_runs` | 3 | RandomForest predictive simulation runs |
| `recommendations` | 13 | Engineering recommendations linked to runs |
| `jobs` | 7 | Async validation/analysis job tracking |
| `settings` | 3 | Saved user profile, app prefs, model config |

### 3.2 Extension Database (`N:\CausalTwin\extensions\temporal_failure_intelligence\database\temporal_intelligence.db` — 14 Tables)
| Table | Row Count | Purpose |
| :--- | :---: | :--- |
| `incidents` | 12 | Failure investigation incidents (5 unique, 7 duplicates) |
| `incident_events` | 24 | Timeline events around incidents |
| `operating_regimes` | 28 | Detected operating regime segments |
| `hypotheses` | 60 | Competing failure hypotheses |
| `branches` | 110 | Temporal investigation branch tree nodes |
| `branch_evidence` | 0 | Engineer-submitted evidence items |
| `branch_history` | 111 | Audit trail of branch score/status changes |
| `resolutions` | 0 | Candidate resolution verification records |
| `alerts` | 6 | Proactive monitoring alerts |
| `jarvis_messages` | 22 | Engineer & JARVIS conversation history |
| `orchestration_checkpoints` | 72 | Multi-step investigation checkpoints |
| `causal_discovery_runs` | 1 | Persisted lagged causal discovery graphs |
| `intervention_simulations` | 1 | Persisted what-if `do(X)` simulation results |
| `intervention_optimizations` | 1 | Persisted minimal intervention optimization results |
