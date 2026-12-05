# CausalTwin 2.0 — Complete Application Inventory

**Generated:** 2026-12-05  
**Scope:** Original CausalTwin Application (`http://localhost:3000` / `http://127.0.0.1:8000`) and Temporal Intelligence Extension (`http://localhost:3001` / `http://127.0.0.1:8001`).  
**Status Legend:** `WORKING` (verified via tests/builds/code), `PARTIALLY WORKING` (works with documented limitations), `NOT WORKING` (fails), `PLACEHOLDER` (UI exists without backend), `NOT TESTED` (not interactively tested in live browser).

---

## 1. Architecture Overview

CausalTwin 2.0 runs as **two decoupled full-stack applications** launched together by `N:\CausalTwin\start-causaltwin.ps1`:

| Layer | Port | Root Directory | Database / Storage |
| :--- | :---: | :--- | :--- |
| **Original Frontend** (Next.js 14 App Router) | `3000` | `frontend/` | `localStorage` (`causaltwin_active_project_id`) |
| **Original Backend** (FastAPI) | `8000` | `backend/` | `backend/data/causaltwin.db` + `backend/uploads/` |
| **Extension Frontend** (Next.js 14) | `3001` | `extensions/temporal_failure_intelligence/frontend/` | React state + backend persistence |
| **Extension Backend** (FastAPI) | `8001` | `extensions/temporal_failure_intelligence/` | `extensions/temporal_failure_intelligence/database/temporal_intelligence.db` + read-only `?mode=ro` access to `causaltwin.db` |

**Cross-App Navigation:**
- Original Dashboard (`/`, port 3000) → **Temporal Intelligence** button opens `http://localhost:3001` in a new tab.
- Temporal Intelligence Workspace (port 3001, all 6 sections) → **← Back to Main CausalTwin Dashboard** button in the top header navigates to `http://localhost:3000`.

---

## 2. Original CausalTwin Application (`http://localhost:3000`) — 9 Pages + Global Shell

### 2.0 Global Navigation Shell (`AppShell.tsx`)
- **Sidebar / Mobile Drawer Links (9 pages):** `Dashboard` (`/`), `Projects` (`/projects`), `Datasets` (`/datasets`), `Analysis` (`/analysis`), `Causal Graph` (`/causal-graph`), `Simulator` (`/simulator`), `Recommendations` (`/recommendations`), `History` (`/history`), `Settings` (`/settings`).
- **Active Investigation Project Selector (`<select>`):** Lists `"No project selected"` + active projects from `GET /api/projects`. **Limitation (`PARTIALLY WORKING`):** Persisted only in `window.localStorage`, not on the backend.
- **Backend Health Pill:** Polls `GET /api/health` every 30s (`WORKING`).

### 2.1 Dashboard (`/`, `frontend/src/app/page.tsx`)
- **Data Source:** Actual SQLite (`causaltwin.db`) + first 120 rows of linked CSV + static `historical_benchmark` summary (`GET /api/dashboard/overview`).
- **Controls:** `Current Investigation Project` dropdown, `Upload Dataset` link (`/datasets`), `Temporal Intelligence` link (`http://localhost:3001`), `Inspect Dataset` link (`/datasets`), `Retry` button (on error).
- **Visualizations:** 5 KPI cards, `SensorActivityChart` (Recharts `LineChart`), `SensorHealthChart` (Recharts `BarChart`), `Investigation Activity Timeline`, `Recent Recommendations`, and `Historical Benchmark` (`BenchmarkAnomalyChart` `PieChart`, correlations, RF vs Persistence MAE).
- **Status:** `WORKING` (build & API verified; live browser interaction `NOT TESTED` beyond HTTP 200).

### 2.2 Projects (`/projects`, `frontend/src/app/projects/page.tsx`)
- **Data Source:** SQLite `projects` + `datasets` (`GET /api/projects`, `GET /api/datasets`).
- **Controls:** `New Project` button, search input, status filter tabs (`All`, `Active`, `Archived`), project card/table actions (`Open`, `Edit`, `Archive`/`Restore`), and Create/Edit Modal (`Project Name`, `Machine / Equipment Name`, `Description`, `Associated Dataset` select, `Cancel`, `Create Project`/`Save Changes`).
- **Status:** `WORKING` (`POST`/`PATCH`/`archive`/`restore` backed by SQLite).

### 2.3 Datasets (`/datasets`, `frontend/src/app/datasets/page.tsx`)
- **Data Source:** SQLite `datasets`, `column_mappings`, `jobs`, and CSV files on disk.
- **Controls:**
  - Drag-and-drop CSV upload (`<= 250 MB`), `Dataset Label` input, `Clear` & `Upload & Validate` (`POST /api/datasets/upload` + job polling `GET /api/jobs/{id}`).
  - Registered datasets list with `Refresh`, `Validate` (`POST /api/datasets/{id}/validate`), and `Use in Project` (`PATCH /api/projects/{id}`).
  - 3 Inspector Tabs: `Validation Report` (`Run Full Validation Now`), `Column Mapping` (`Auto-Suggest Columns`, `Confirm Mapping`, Timestamp + 7 required + 8 optional sensor selects), `Preview & Statistics` (row limit `10`/`15`/`20`, preview table, column stats table).
- **Known Limitation (`PARTIALLY WORKING`):** `Validate` hardcodes `gap_threshold_seconds: 310` and `Preview` hardcodes `15` rows instead of reading `Settings`; `POST /api/datasets/upload` does not deduplicate identical CSV uploads.

### 2.4 Analysis (`/analysis`, `frontend/src/app/analysis/page.tsx`)
- **Data Source:** CSV files on disk + SQLite `analysis_runs`, `anomaly_records`, `jobs`.
- **Controls:**
  - Mode tabs: `Anomaly Detection` | `Sensor Relationships`.
  - Saved run selector (`Load saved run...` -> `GET /api/analysis/{run_id}`), Dataset selector, Sensor selection pills (`Core 7`, `Select All`, individual sensors).
  - Anomaly mode: `Contamination`, `Estimators`, `Max Rows`, `Seed`, `Run Isolation Forest` (`POST /api/analysis/anomaly`), `Generate Guidance` (`POST /api/recommendations/generate`), `ALL`/`HIGH`/`MEDIUM`/`LOW` severity filter buttons (client-side over up to 200 fetched records), clickable `Flagged Anomaly Records` table opening `Record Inspector`.
  - Correlation mode: `Threshold |r|`, `Max Rows`, `Compute Correlations` (`POST /api/analysis/correlation`), `Pearson r` / `Spearman ρ` matrix heatmap toggle, pairwise table.
- **Status:** `WORKING` (note: `ALL`/`HIGH`/`MEDIUM`/`LOW` filters client-side rather than re-querying backend).

### 2.5 Causal Graph (`/causal-graph`, `frontend/src/app/causal-graph/page.tsx`)
- **Data Source:** Statistical correlation matrices from `GET /api/causal-graph/{dataset_id}` (`relationship_graphs` table). **Not directed causal discovery** (`is_directed: false`, `causal_discovery_validated: false`).
- **Controls:** `Dataset` select, `Method` (`Pearson r`, `Spearman ρ`), `Threshold |r|` slider (`0.1–0.95`), `Filter Sensor` text input, `Rebuild Graph` button, interactive SVG nodes & edges, `Supporting Evidence Inspector`, and `Statistical Relationship Pairs` table.
- **Known Limitation (`PARTIALLY WORKING`):** Clicking an SVG node does not clear `selectedEdge`, so node stats remain hidden until edge selection is cleared; `POST /api/causal-graph` helper in `api.ts` is unused (`GET ...?refresh=true` is used instead).

### 2.6 Simulator (`/simulator`, `frontend/src/app/simulator/page.tsx`)
- **Data Source:** RandomForestRegressor trained on CSV (`POST /api/simulator/run`) + `simulation_runs` table.
- **Controls:** `Dataset` select, `Target Sensor` select, `Horizon (rows)` (`1–300`), `Gap Exclusion (sec)` (`10–86400`), `Feature Sensors` toggles, `Hypothetical Scenario Input Values` numeric inputs, `Max rows evaluated`, `Run Predictive Simulation` button.
- **Visualizations:** 6 KPI cards (`Baseline Prediction`, `Scenario Prediction`, `Scenario Delta`, `RF MAE / RMSE`, `Persistence MAE`, `Excluded Gap Pairs`), `Actual vs Predicted vs Persistence` chart, `Chronological Prediction Error` chart, `Historical Benchmark Reference`.
- **Status:** `WORKING` (`n_estimators` is hardcoded to `80`).

### 2.7 Recommendations (`/recommendations`, `frontend/src/app/recommendations/page.tsx`)
- **Data Source:** SQLite `recommendations` + `analysis_runs`.
- **Controls:** `Source Anomaly Detection Run` select, `Generate` (`POST /api/recommendations/generate`), priority filter buttons (`ALL`, `HIGH`, `MEDIUM`, `LOW`), `From Date` input, clickable recommendation cards, `Go to Analysis` & `View in History` links.
- **Status:** `WORKING`.

### 2.8 History (`/history`, `frontend/src/app/history/page.tsx`)
- **Data Source:** SQLite `analysis_runs`, `recommendations`, `simulation_runs` (`GET /api/history`).
- **Controls:** Search input, type filter buttons (`All Types`, `Anomaly Detection`, `Correlations`), `Sort` dropdown (`Newest First`, `Oldest First`), per-row `Inspect` (`GET /api/history/{id}`) & `MD` export, plus `Export JSON` / `Export CSV` / `Export Markdown` links in the detail panel, and read-only `Stored Predictive Simulations` table.
- **Status:** `WORKING`.

### 2.9 Settings (`/settings`, `frontend/src/app/settings/page.tsx`)
- **Data Source:** SQLite `settings` table (`GET /api/settings`, `PUT /api/settings`) + filesystem stats.
- **Controls:** `Display Name`, `Role`, `Organization`, `Timestamp Gap Threshold (sec)`, `Preview Rows Limit` (`5–25`), `Isolation Forest Contamination`, `Correlation Threshold |r|`, `Save Settings` button, plus read-only `Data Storage & Integrity` & `About CausalTwin` cards.
- **Known Limitation (`PARTIALLY WORKING`):** `PUT /api/settings` saves values to SQLite, but `datasets`, `analysis`, `causal-graph`, and `simulator` pages do not read `GET /api/settings` and instead use hardcoded defaults.

---

## 3. Temporal Intelligence Extension (`http://localhost:3001`) — Header + 6 Sections

### 3.0 Global Header & Navigation (`TemporalIntelligenceWorkspace.tsx`)
- **`← Back to Main CausalTwin Dashboard`** (`<a href="http://localhost:3000">`): Navigates directly to original CausalTwin dashboard from all 6 sections (`WORKING`).
- **Data Source Mode (`<select>`):** `Mode: Historical MetroPT-3 CSV` (`historical_csv`) vs `Mode: SIMULATED LIVE DATA` (`simulated_live`).
- **Project Memory Scope (`<select>`):** Filters all extension queries by `project_id` (`demo-apu-project`, `unassigned`, plus baseline projects).
- **`New project...` + `Add` form:** Client-side project addition (triggers `loadWorkspace` for new `project_id`).
- **`Refresh` button:** Re-fetches `/baseline/projects`, `/dashboard`, `/incidents`, `/alerts`, `/live-stream/status`, and `/incidents/{id}/graph`.
- **6 Section Tabs:** `Dashboard`, `Failure Branch Explorer`, `JARVIS Assistant`, `Causal Discovery Engine`, `What-if Intervention Simulator`, `Intervention Optimization Engine`.

### 3.1 Section 1: `Dashboard`
- **5 KPI Cards:** `Data Source Mode`, `Active Investigations`, `Candidate Causal Edges`, `Stream Anomalies`, `Minimal Intervention`.
- **Software-Based Simulated Live Telemetry Stream Panel (Synthetic Data, No Hardware):**
  - Scenario dropdown (`normal`, `air_leak`, `thermal_drift`), `Start`, `Pause`, `Resume`, `Step`, `Stop` buttons (`/live-stream/*`), 7 live sensor tiles, and 2-second polling while `running`.
  - **Limitation:** Stream buffer & causal refresh are in-memory only and reset if backend restarts.
- **MetroPT-3 Historical Failure Windows Panel (Actual Read-Only CSV):**
  - Lists `window-1` through `window-4`, each with an `Investigate` button (`POST /incidents/from-metropt3-window`) that creates an incident/branches and switches to `Failure Branch Explorer`.
  - **Limitation:** Clicking `Investigate` repeatedly on the same window creates duplicate incident trees in `temporal_intelligence.db`.

### 3.2 Section 2: `Failure Branch Explorer` (`BranchTimelineExplorer.tsx`)
- **Controls:** Incident selector dropdown, `Test What-If Intervention on Selected Hypothesis` button, SVG canvas (`Reset View`, `Zoom out`, `Zoom in`, drag pan, clickable branch nodes, collapse/expand child toggles).
- **Selected Branch Actions:** `Compare` branch dropdown + button (`GET /branches/{id}/compare/{other}`), `Add Evidence & Re-Score` form (`POST /branches/{id}/evidence`), `Create Sub-Branch` form (`POST /incidents/{id}/branches`), `Investigate` / `Downgrade` / `Archive (Preserve History)` status buttons (`POST /branches/{id}/status`), and `Branch Evolution Timeline`.
- **Known Limitation (`PARTIALLY WORKING`):** `Test What-If Intervention on Selected Hypothesis` only switches to the `whatif` tab and does **not** pre-fill `intervenedSensor`, `targetSensor`, or `deltaPercent` from the selected branch.

### 3.3 Section 3: `JARVIS Assistant` (`JarvisAssistantPanel.tsx`)
- **Controls:** `{openAlertsCount} open alert(s)` badge, `Speak replies` checkbox (browser `speechSynthesis`), 6 quick-prompt buttons, message thread with per-message `Speak response` button, text input, `Mic` button (browser `SpeechRecognition`), and `Ask` button (`POST /assistant/chat`).
- **Known Limitations (`PARTIALLY WORKING`):**
  - Alert badge is display-only (there is no UI panel to view, acknowledge, or resolve alerts, even though `/alerts`, `/alerts/{id}/acknowledge`, `/alerts/{id}/resolve` exist on the backend).
  - `Mic` button populates the text input via browser Web Speech API and does not call backend `POST /assistant/voice`.

### 3.4 Section 4: `Causal Discovery Engine`
- **Controls:** `Operating Regime Filter` (`all`, `idle`, `normal_operation`, `high_load`), `Max Time Lag` (`1–5`), `Significance α` (`0.001–0.2`), `Run Causal Discovery` button (`POST /causal-discovery/run`).
- **Outputs:** Directed SVG causal graph (`candidate_causal` solid cyan vs `predictive_dependency` dashed amber) and `Causal Edges` table (`Direction`, `Lag`, `Tier`, `Partial r`, `p-value`, `Evidence`).
- **Known Limitation (`PARTIALLY WORKING`):** `dataset_ref` (`"sample-metropt3-air-compressor"`) and `sensors` (`[]`) are not exposed in UI controls.

### 3.5 Section 5: `What-if Intervention Simulator`
- **Controls:** `Intervened Parameter do(X)` select, `Target Outcome Sensor` select, `Proposed Change` range slider (`-30%` to `+30%`), `Run What-If Intervention` button (`POST /what-if/simulate`).
- **Outputs:** 4 result KPI cards (`Intervened Input`, `Target Outcome`, `Failure Risk Proxy`, `Residual Uncertainty`), `estimable=false` warning when no causal path exists, and `Scenario Comparison History` list.
- **Known Limitation (`PARTIALLY WORKING`):** UI slider caps delta at `±30%` while backend allows `±50%`; backend ignores `payload.causal_run_id` and always uses the latest causal run for the project.

### 3.6 Section 6: `Intervention Optimization Engine`
- **Controls:** `Target Outcome Sensor` select, `Objective Direction` (`reduce` / `increase`), `Target Improvement (%)` input (`0.5–35`), `Find Minimal Intervention` button (`POST /optimization/minimal-intervention`).
- **Outputs:** `Smallest Effective Intervention Found (Advisory)` / `No Feasible Intervention Met Target` card (`Advisory Only • Human Approval Required` badge) and `Evaluated Candidate Interventions Comparison Table`.
- **Status:** `WORKING`.
