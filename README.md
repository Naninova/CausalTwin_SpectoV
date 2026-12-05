# CausalTwin — AI That Discovers Why a System Is Failing

> *From sensor anomalies to evidence-based failure investigation.*

**Workflow:** `DETECT → UNDERSTAND → EXPERIMENT → ACT`

## Platform Capabilities (Milestones 1–9)

1. **Dashboard (`/`)**: Live project KPIs, dataset validation status, real telemetry preview charts, sensor operating overview, investigation timeline, and a clearly separated **Historical Benchmark Evidence** section for UCI MetroPT-3.
2. **Projects (`/projects`)**: Create, edit, open, archive, restore, search, and associate industrial telemetry datasets with SQLite persistence.
3. **Datasets (`/datasets`)**: Drag-and-drop CSV upload (up to 250 MB), non-blocking background validation (row/column counts, missing values, duplicates, timestamp monotonicity, irregular gap detection without auto-interpolation), automatic + manual column mapping (preserving source column spellings such as `DV_eletric`), 10–20 row preview, and read-only MetroPT-3 sample selection.
4. **Analysis (`/analysis`)**: Scikit-learn `IsolationForest` anomaly detection with configurable contamination, estimators, random seed, and row cap; time-series chart with anomaly markers, score distribution histogram, normal-vs-flagged sensor comparison, inspectable anomaly table, and Pearson/Spearman correlation heatmap.
5. **Causal Graph (`/causal-graph`)**: NetworkX-backed exploratory sensor relationship graph with threshold slider, Pearson/Spearman toggle, sensor filtering, interactive SVG node/edge inspector, and explicit non-causality disclaimers.
6. **Simulator (`/simulator`)**: Chronological `RandomForestRegressor` future-horizon predictor (e.g. `Oil_temperature` 30 rows ahead) excluding irregular timestamp gaps above threshold, chronological 80/20 split, persistence baseline comparison (`MAE`, `RMSE`, `R²`), and hypothetical scenario inputs.
7. **Recommendations (`/recommendations`)**: Rule-based traceable investigation guidance (`High >= 5%`, `Medium 2%–5%`, `Low < 2%` anomaly rate) linked to stored run IDs, deviating sensors, related correlations, and uncertainty notes.
8. **History (`/history`)**: Searchable, filterable, sortable investigation archive with full report viewer and **JSON / CSV / Markdown** report exports.
9. **Settings (`/settings`)**: Engineer profile, dataset/model default thresholds, SQLite & upload storage inspection, and application metadata.

## Prerequisites

- **Python**: 3.9+ (verified with `backend/.venv` on Python 3.9.6)
- **Node.js**: 18+ (verified on Node v24.18.0 / npm 11.16.0)

## Windows Startup Instructions

### Quick Scripts

Run in two separate PowerShell terminals from `N:\CausalTwin`:

```powershell
.\start-backend.ps1
```

```powershell
.\start-frontend.ps1
```

### Manual Commands

**Terminal 1 — FastAPI Backend** (`http://127.0.0.1:8000`, OpenAPI docs at `http://127.0.0.1:8000/docs`):

```powershell
cd N:\CausalTwin
copy backend\.env.example backend\.env   # optional
backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Next.js Frontend** (`http://localhost:3000`):

```powershell
cd N:\CausalTwin\frontend
copy .env.example .env.local             # optional
npm run dev
```

## Automated Verification Commands

```powershell
cd N:\CausalTwin
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

## Demonstration Walkthrough (10 Steps)

1. Open `http://localhost:3000` to inspect the **Dashboard** and historical MetroPT-3 benchmark section.
2. Open **Projects** (`/projects`), create a project (e.g. *APU Compressor Investigation*), and link the MetroPT-3 sample or an uploaded CSV.
3. Open **Datasets** (`/datasets`) to upload a CSV (or select **MetroPT-3 Air Compressor (Sample)**), inspect the validation report, confirm column mappings, and review the 15-row preview.
4. Open **Analysis** (`/analysis`), select core sensors, and run **Isolation Forest** anomaly detection; inspect flagged records and compute the Pearson/Spearman correlation heatmap.
5. Open **Causal Graph** (`/causal-graph`), adjust the `|r|` threshold slider, and click nodes/edges to inspect undirected statistical hypotheses.
6. Open **Simulator** (`/simulator`), run the chronological Random Forest predictor for `Oil_temperature` (30-row horizon, 310s gap exclusion), and test hypothetical scenario inputs against the persistence baseline.
7. Open **Recommendations** (`/recommendations`) (or click *Generate Guidance* from Analysis) to inspect prioritized investigation actions and uncertainty notes.
8. Open **History** (`/history`), search/filter runs, click **Inspect**, and export the investigation report as **JSON**, **CSV**, or **Markdown**.

## Scientific Safeguards

- Statistical correlation does not prove causation; the relationship graph is strictly exploratory and undirected.
- Anomaly detection flags statistically unusual observations and does not confirm a mechanical failure.
- Historical MetroPT-3 benchmark metrics are clearly separated from new user analysis runs.
- Predictive scenario outputs are non-causal estimates and do not represent calibrated confidence intervals.
- Original files inside `metropt+3+dataset/` remain read-only and unmodified.
