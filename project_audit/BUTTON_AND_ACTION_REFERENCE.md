# CausalTwin 2.0 — Button and Action Reference

**Generated:** 2026-12-05  
**Scope:** Every interactive button, link, tab, dropdown, input, slider, and clickable chart/table control across Original CausalTwin (port `3000`) and Temporal Intelligence Extension (port `3001`).

---

## 1. Original CausalTwin Application (`http://localhost:3000`)

### 1.1 Global Shell (`AppShell.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Dashboard` … `Settings` (9 items) | Nav Links | Left sidebar & mobile drawer | Client-side Next.js `<Link>` route navigation | None | `WORKING` |
| `Open navigation menu` / `Close navigation menu` | Icon Buttons | Mobile top bar | Toggles `mobileOpen` drawer state | None | `WORKING` |
| `Active investigation project` | `<select>` | Top header | Calls `setActiveProjectId` in `localStorage` | `GET /api/projects` (on mount) | `PARTIALLY WORKING` (localStorage only) |
| Health Status Pill | Read-only badge | Top header | Polls backend health every 30s | `GET /api/health` | `WORKING` |

### 1.2 Dashboard (`/` — `frontend/src/app/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Current Investigation Project` | `<select>` | Header card | Sets `activeProjectId` and reloads dashboard | `GET /api/dashboard/overview` | `WORKING` |
| `Upload Dataset` | Link Button | Header | Navigates to `/datasets` | None | `WORKING` |
| `Temporal Intelligence` | External Link | Header | Opens `http://localhost:3001` in new tab (`_blank`) | None (port 3001 app) | `WORKING` |
| `Upload or Select Dataset` | Link Button | Empty state | Navigates to `/datasets` | None | `WORKING` |
| `Retry` | Button | Error state | Calls `loadDashboard()` | `GET /api/dashboard/overview` | `WORKING` |
| `Inspect Dataset` | Link Button | Sensor Activity header | Navigates to `/datasets` | None | `WORKING` |

### 1.3 Projects (`/projects` — `frontend/src/app/projects/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `New Project` | Button | Page header | Opens Create Project modal | None | `WORKING` |
| Search input | `<input>` | Filter bar | Filters projects by text | `GET /api/projects?search=...` | `WORKING` |
| `All`, `Active`, `Archived` | Filter Buttons | Filter bar | Filters projects by status | `GET /api/projects?status=...` | `WORKING` |
| `Open` / `Active` | Button | Project card & table row | Sets `activeProjectId` (`localStorage`) + navigates `/` | None | `WORKING` |
| `Edit` | Button | Project card & table row | Opens Edit Project modal prefilled | None | `WORKING` |
| `Archive` / `Restore` | Button | Project card | Archives or restores project | `POST /api/projects/{id}/archive` or `/restore` | `WORKING` |
| `Create Project` / `Save Changes` | Submit Button | Modal form | Creates or updates project | `POST /api/projects` / `PATCH /api/projects/{id}` | `WORKING` |
| `Cancel` / Close (`X`) | Button | Modal | Closes modal | None | `WORKING` |

### 1.4 Datasets (`/datasets` — `frontend/src/app/datasets/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Dropzone / File Picker | Dropzone + `<input type="file">` | CSV Upload Card | Validates `.csv` (`<= 250 MB`), sets `selectedFile` | None | `WORKING` |
| `Dataset Label` | `<input>` | CSV Upload Card | Sets display name for upload | None | `WORKING` |
| `Clear` | Button | CSV Upload Card | Clears `selectedFile` | None | `WORKING` |
| `Upload & Validate` | Button | CSV Upload Card | Uploads CSV and starts async validation job | `POST /api/datasets/upload`, `GET /api/jobs/{id}` | `PARTIALLY WORKING` (no duplicate file check) |
| `Refresh` | Button | Registered Datasets Card | Reloads dataset list | `GET /api/datasets` | `WORKING` |
| Dataset Card | Clickable Card | Registered Datasets list | Selects dataset and loads preview | `GET /api/datasets/{id}/preview` | `WORKING` |
| `Validate` / `Run Full Validation Now` | Button | Dataset card & Validation tab | Triggers validation (hardcoded `gap_threshold_seconds: 310`) | `POST /api/datasets/{id}/validate` | `PARTIALLY WORKING` (ignores Settings) |
| `Use in Project` / `Linked to Project` | Button | Dataset card | Links dataset to `activeProject` | `PATCH /api/projects/{id}` | `WORKING` |
| `Validation Report`, `Column Mapping`, `Preview & Statistics` | Tabs | Inspector Card | Switches inspector tab | None | `WORKING` |
| `Auto-Suggest Columns` | Button | Column Mapping tab | Populates local mapping selects from `suggested_mapping` | None | `WORKING` |
| `Confirm Mapping` | Button | Column Mapping tab | Saves column mapping to SQLite | `POST /api/datasets/{id}/mapping` | `WORKING` |
| Timestamp + 7 Required + 8 Optional Selects | `<select>` (x16) | Column Mapping tab | Maps CSV columns to canonical sensor names | None (saved on Confirm) | `WORKING` |
| `10`, `15`, `20` | Limit Buttons | Preview & Statistics tab | Sets preview row count | `GET /api/datasets/{id}/preview?limit=...` | `PARTIALLY WORKING` (ignores Settings default) |

### 1.5 Analysis (`/analysis` — `frontend/src/app/analysis/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Anomaly Detection`, `Sensor Relationships` | Mode Tabs | Header | Switches between Anomaly and Correlation modes | None | `WORKING` |
| `Load saved run ({n})...` | `<select>` | Config panel | Loads stored analysis run & anomaly records | `GET /api/analysis/{run_id}` | `WORKING` |
| `Dataset` | `<select>` | Config panel | Selects target dataset | None | `WORKING` |
| `Core 7`, `Select All`, sensor pills | Buttons | Sensor selector | Selects subset of sensors | None | `WORKING` |
| `Run Isolation Forest` | Button | Anomaly config | Runs Isolation Forest (async if >80k rows or >100k dataset) | `POST /api/analysis/anomaly` (+ `GET /api/jobs/{id}`) | `WORKING` |
| `Compute Correlations` | Button | Correlation config | Computes Pearson & Spearman matrices | `POST /api/analysis/correlation` | `WORKING` |
| `Generate Guidance` | Button | Anomaly KPI card | Generates recommendation and navigates to `/recommendations` | `POST /api/recommendations/generate` | `WORKING` |
| `ALL`, `HIGH`, `MEDIUM`, `LOW` | Filter Buttons | Flagged Anomalies table | Client-side severity filter over fetched records | None | `PARTIALLY WORKING` (client-side cap 200) |
| Anomaly Table Row + `Close` | Clickable Row / Button | Flagged Anomalies table | Opens/closes `Record Inspector` for row | None | `WORKING` |
| `Pearson r`, `Spearman ρ` | Toggle Buttons | Correlation Heatmap | Switches matrix metric displayed | None | `WORKING` |

### 1.6 Causal Graph (`/causal-graph` — `frontend/src/app/causal-graph/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Dataset` | `<select>` | Controls card | Switches dataset and loads cached/new graph | `GET /api/causal-graph/{dataset_id}` | `WORKING` |
| `Method` (`Pearson r`/`Spearman ρ`), `Threshold |r|` slider | `<select>` + range | Controls card | Updates local state (applied on Rebuild) | None | `WORKING` |
| `Filter Sensor` | `<input>` | Controls card | Filters visible edges/nodes client-side | None | `WORKING` |
| `Rebuild Graph` | Button | Controls card | Recomputes & saves correlation graph | `GET /api/causal-graph/{dataset_id}?refresh=true` | `WORKING` |
| SVG Edge / Table Row | Clickable `<g>` / row | Graph & table | Opens edge evidence in Inspector | None | `WORKING` |
| SVG Node | Clickable `<g>` | Graph | Sets `selectedNode` | None | `PARTIALLY WORKING` (does not clear `selectedEdge`) |

### 1.7 Simulator (`/simulator` — `frontend/src/app/simulator/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Dataset`, `Target Sensor` | `<select>` (x2) | Parameters card | Selects dataset & target sensor | None | `WORKING` |
| `Horizon (rows)`, `Gap Exclusion (sec)`, `Max rows evaluated` | `<input type="number">` (x3) | Parameters card | Configures RandomForest training & gap check | None | `WORKING` |
| Feature sensor toggle buttons | Buttons | Parameters card | Toggles input feature sensors | None | `WORKING` |
| Scenario sensor value inputs | `<input type="number">` | Scenario card | Sets hypothetical input values | None | `WORKING` |
| `Run Predictive Simulation` | Button | Parameters card | Trains RandomForest & evaluates scenario | `POST /api/simulator/run` | `WORKING` |

### 1.8 Recommendations (`/recommendations` — `frontend/src/app/recommendations/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Source Anomaly Detection Run` | `<select>` | Controls card | Selects source run for generation | None | `WORKING` |
| `Generate` | Button | Controls card | Generates & stores recommendation | `POST /api/recommendations/generate` | `WORKING` |
| `ALL`, `HIGH`, `MEDIUM`, `LOW` | Filter Buttons | Controls card | Filters recommendations by priority | `GET /api/recommendations?priority=...` | `WORKING` |
| `From Date` | `<input type="date">` | Controls card | Filters recommendations by date | `GET /api/recommendations?date_from=...` | `WORKING` |
| Recommendation Card | Clickable Card | List | Displays traceable evidence in right panel | None | `WORKING` |
| `Go to Analysis` / `View in History` | Link Buttons | Empty state / Evidence | Navigates to `/analysis` or `/history` | None | `WORKING` |

### 1.9 History (`/history` — `frontend/src/app/history/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Search input | `<input>` | Filters card | Searches runs by text | `GET /api/history?search=...` | `WORKING` |
| `All Types`, `Anomaly Detection`, `Correlations` | Filter Buttons | Filters card | Filters runs by analysis type | `GET /api/history?analysis_type=...` | `WORKING` |
| Sort (`Newest First`/`Oldest First`) | `<select>` | Filters card | Sorts runs chronologically | `GET /api/history?sort=...` | `WORKING` |
| `Inspect` | Button | History table row | Loads full run detail & recommendations | `GET /api/history/{run_id}` | `WORKING` |
| `MD`, `Export JSON`, `Export CSV`, `Export Markdown` | Link Buttons | Table row & Detail | Downloads report attachment | `GET /api/history/{run_id}/export?format=...` | `WORKING` |

### 1.10 Settings (`/settings` — `frontend/src/app/settings/page.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Profile & Model Default Inputs (7 fields) | `<input>` | Settings form | Edits profile, gap threshold, preview limit, contamination, threshold | None | `PARTIALLY WORKING` |
| `Save Settings` | Submit Button | Settings form | Persists settings to SQLite | `PUT /api/settings` | `PARTIALLY WORKING` (other pages ignore saved defaults) |

---

## 2. Temporal Intelligence Extension (`http://localhost:3001`)

### 2.1 Global Header & 6-Section Navigation (`TemporalIntelligenceWorkspace.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `← Back to Main CausalTwin Dashboard` | Link Button | Top header (all 6 sections) | Navigates to `http://localhost:3000` | None | `WORKING` |
| `Data source mode` (`Historical MetroPT-3 CSV` / `SIMULATED LIVE DATA`) | `<select>` | Top header | Switches `sourceMode` passed to Causal/What-If/Optimizer | None | `WORKING` |
| `Project memory scope` | `<select>` | Top header | Switches `projectId` and reloads workspace | Multiple `GET` calls | `WORKING` |
| `New project...` + `Add` | `<input>` + Submit | Top header | Adds project ID to selector & switches scope | Multiple `GET` calls | `WORKING` |
| `Refresh` | Button | Top header | Calls `loadWorkspace()` | `/baseline/projects`, `/dashboard`, `/incidents`, `/alerts`, `/live-stream/status`, `/incidents/{id}/graph` | `WORKING` |
| `Dashboard`, `Failure Branch Explorer`, `JARVIS Assistant`, `Causal Discovery Engine`, `What-if Intervention Simulator`, `Intervention Optimization Engine` | 6 Nav Tabs | Navigation bar | Switches active section (`setSection`) | None | `WORKING` |

### 2.2 Section 1: `Dashboard`
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Stream Scenario (`Normal Operation`, `Simulated Air Leak`, `Simulated Thermal Drift`) | `<select>` | Live Stream panel | Sets `streamScenario` | None | `WORKING` |
| `Start` | Button | Live Stream panel | Starts simulated stream & switches to `simulated_live` | `POST /live-stream/start` | `WORKING` |
| `Pause` | Button | Live Stream panel | Pauses simulated stream | `POST /live-stream/pause` | `WORKING` |
| `Resume` | Button | Live Stream panel | Resumes paused simulated stream | `POST /live-stream/resume` | `WORKING` |
| `Step` | Button | Live Stream panel | Emits 1 synthetic reading | `POST /live-stream/step` | `WORKING` |
| `Stop` | Button | Live Stream panel | Stops simulated stream | `POST /live-stream/stop` | `WORKING` |
| `Investigate` (4 buttons, `window-1`..`window-4`) | Buttons | MetroPT-3 Windows panel | Extracts CSV window, creates incident/branches, switches to `branches` | `POST /incidents/from-metropt3-window` | `PARTIALLY WORKING` (creates duplicate incident on repeat click) |

### 2.3 Section 2: `Failure Branch Explorer` (`BranchTimelineExplorer.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Incident Selector | `<select>` | Top bar | Selects incident and loads branch graph | `GET /incidents/{id}/graph` | `WORKING` |
| `Test What-If Intervention on Selected Hypothesis` | Button | Top bar | Switches to `whatif` tab | None | `PARTIALLY WORKING` (does not pre-fill selected branch parameters) |
| `Reset View`, `Zoom out`, `Zoom in` | Buttons | Canvas header | Resets pan (`Reset View`) or adjusts zoom (`60%–180%`) | None | `WORKING` |
| SVG Branch Node & Collapse/Expand toggle | Clickable `<g>` | SVG canvas | Selects branch or collapses/expands children | None | `WORKING` |
| `Compare with another branch...` + `Compare` | `<select>` + Button | Branch Detail card | Compares two branches' evidence & scores | `GET /branches/{id}/compare/{other}` | `WORKING` |
| `Add Evidence & Re-Score` form (`Polarity`, `Sensor`, `Description`, Submit) | Form | Branch Detail card | Adds evidence, re-scores, & reloads graph | `POST /branches/{id}/evidence` | `WORKING` |
| `Create Sub-Branch` form (`Title`, `Hypothesis`, Submit) | Form | Branch Detail card | Spawns child branch & reloads graph | `POST /incidents/{id}/branches` | `WORKING` |
| `Investigate`, `Downgrade`, `Archive (Preserve History)` + reason input | `<input>` + 3 Buttons | Branch Detail card | Updates branch status & logs history | `POST /branches/{id}/status` | `WORKING` |

### 2.4 Section 3: `JARVIS Assistant` (`JarvisAssistantPanel.tsx`)
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `{openAlertsCount} open alert(s)` | Badge | Panel header | Displays unacknowledged alert count | None | `PARTIALLY WORKING` (no UI to view/acknowledge alerts) |
| `Speak replies` | Checkbox | Panel header | Enables browser TTS on new JARVIS replies | None | `WORKING` |
| 6 Quick-Prompt Buttons | Buttons | Quick prompts bar | Sends pre-written question to JARVIS | `POST /assistant/chat` | `WORKING` |
| `Speak response` (`Volume2`) | Icon Button | Each JARVIS message | Speaks message via browser `speechSynthesis` | None | `WORKING` |
| `Optional voice input` (`Mic`) | Icon Button | Chat form | Uses browser `SpeechRecognition` to fill input | None (does not call `/assistant/voice`) | `PARTIALLY WORKING` |
| Chat input + `Ask` | `<input>` + Submit | Chat form | Sends engineer question to JARVIS | `POST /assistant/chat` | `WORKING` |

### 2.5 Section 4: `Causal Discovery Engine`
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Operating Regime Filter` | `<select>` | Parameters bar | Filters rows (`all`, `idle`, `normal_operation`, `high_load`) | None | `WORKING` |
| `Max Time Lag` (`1–5`), `Significance α` (`0.001–0.2`) | `<input type="number">` (x2) | Parameters bar | Sets lag and alpha threshold | None | `WORKING` |
| `Run Causal Discovery` | Button | Parameters bar | Runs lagged partial-correlation discovery | `POST /causal-discovery/run` | `WORKING` |

### 2.6 Section 5: `What-if Intervention Simulator`
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Intervened Parameter do(X)`, `Target Outcome Sensor` | `<select>` (x2) | Controls bar | Selects intervened and target sensors | None | `WORKING` |
| `Proposed Change` (`-30%` to `+30%`) | `<input type="range">` | Controls bar | Sets `deltaPercent` | None | `PARTIALLY WORKING` (UI capped at `±30%`, backend `±50%`) |
| `Run What-If Intervention` | Button | Controls bar | Simulates `do(X)` propagation & refreshes workspace | `POST /what-if/simulate` | `WORKING` |

### 2.7 Section 6: `Intervention Optimization Engine`
| Control / Label | Type | Location | Action / Handler | Backend API | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Target Outcome Sensor`, `Objective Direction` | `<select>` (x2) | Controls bar | Selects target sensor & `reduce`/`increase` | None | `WORKING` |
| `Target Improvement (%)` (`0.5–35`) | `<input type="number">` | Controls bar | Sets target improvement % | None | `WORKING` |
| `Find Minimal Intervention` | Button | Controls bar | Evaluates feasible interventions & refreshes workspace | `POST /optimization/minimal-intervention` | `WORKING` |
