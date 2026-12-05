# CausalTwin 2.0 — Testing and Issues Report

**Generated:** 2026-12-05  
**Scope:** Automated tests, build checks, live launcher checks, and verified code-level issues/limitations across both applications.

---

## 1. Tests & Verification Performed

| Check | Command / Scope | Outcome | Details |
| :--- | :--- | :---: | :--- |
| **Original Backend Tests** | `pytest backend/tests -q` | **PASSED** | `12 passed in 8.42s` |
| **Extension Backend & Integration Tests** | `pytest extensions/temporal_failure_intelligence/tests -q` | **PASSED** | `12 passed in 15.29s` (includes causal discovery, what-if, minimal intervention, simulated live stream, JARVIS grounding, baseline integrity) |
| **Baseline Integrity & DB Read-Only Tests** | `pytest extensions/temporal_failure_intelligence/tests/test_baseline_integrity.py -q` | **PASSED** | `2 passed in 2.32s` (94/94 SHA-256 hashes verified + `PRAGMA integrity_check == ok` + RO write rejection) |
| **Original Frontend Typecheck & Build** | `npm --prefix frontend run typecheck && build` | **PASSED** | 0 TypeScript errors; 12 Next.js routes built |
| **Extension Frontend Typecheck & Build** | `npm --prefix extensions/temporal_failure_intelligence/frontend run typecheck && build` | **PASSED** | 0 TypeScript errors; built cleanly after adding `← Back to Main CausalTwin Dashboard` |
| **4-Service Live Launcher** | `.\start-causaltwin.ps1` + `.\start-causaltwin.ps1 -Stop` | **PASSED** | All 4 URLs (`:8000/api/health`, `:8001/api/temporal-intelligence/health`, `:3000`, `:3001`) returned HTTP 200 and stopped cleanly |
| **Interactive Browser Click-Through** | Manual/Playwright UI clicks across all 9 + 6 pages | **NOT TESTED** | Verified via static source audit, TypeScript compilation, Next.js build, FastAPI `TestClient` integration tests, and HTTP 200 live server checks |

---

## 2. Verified Issues, Gaps & Limitations

### 2.1 High-Impact Functional / Data Issues
1. **Duplicate Dataset Uploads (`backend/api/datasets.py`):**
   - Uploading `MetroPT3(AirCompressor).csv` 3 times created 3 redundant 218.3 MB files in `backend/uploads/` and 3 duplicate rows in `causaltwin.db` (`datasets`). No file-hash deduplication check exists.
2. **Duplicate Investigation Creation (`extensions/temporal_failure_intelligence/api/routes.py`):**
   - Repeatedly clicking `Investigate` on MetroPT-3 windows or calling `from-baseline` creates duplicate `incidents` (7 duplicates out of 12 rows in `temporal_intelligence.db`) and multiplies `hypotheses`/`branches`.
3. **Disconnected `"Test What-If Intervention on Selected Hypothesis"` Button (`TemporalIntelligenceWorkspace.tsx` L593-600):**
   - In `Failure Branch Explorer`, clicking this button only calls `setSection("whatif")` without pre-populating `intervenedSensor`, `targetSensor`, or `deltaPercent` from the selected branch.

### 2.2 Moderate Limitations & UI/Backend Mismatches
4. **Settings Not Propagated to Original Pages (`frontend/src/app/settings/page.tsx`):**
   - `PUT /api/settings` persists `gap_threshold_seconds`, `default_preview_rows`, `contamination`, and `correlation_threshold` to SQLite, but `datasets`, `analysis`, `causal-graph`, and `simulator` pages use hardcoded defaults (`310`, `15`, `0.02`, `0.4`).
5. **Active Project Stored Only in `localStorage` (`AppShell.tsx`):**
   - Switching projects in the original app's header persists only in `window.localStorage` (`causaltwin_active_project_id`), not on the backend.
6. **Backend Endpoints Without Extension UI Controls (6-Section Refactor Trade-off):**
   - Extension backend routes for alert management (`/alerts/{id}/acknowledge`, `/alerts/{id}/resolve`), resolution verification (`/resolutions/{id}/verify`), regime detection (`/regimes/detect`), and `/assistant/voice` exist and work on the API, but have no interactive UI controls in the current 6-section workspace.
7. **Ignored `causal_run_id` in What-If & Optimizer Routes (`routes.py` L235, L277):**
   - `WhatIfSimulateRequest` and `MinimalInterventionRequest` accept `causal_run_id`, but the route handlers ignore it and always load `get_latest_causal_discovery_run(project_id)`.
8. **Causal Graph Node Selection Quirk (`frontend/src/app/causal-graph/page.tsx`):**
   - Clicking an SVG node calls `setSelectedNode(node)` without clearing `selectedEdge`, so the Evidence Inspector continues showing the previously selected edge until cleared.
9. **What-If Delta Range Mismatch:**
   - Extension UI slider limits `deltaPercent` to `[-30, +30]`, whereas backend schema allows `[-50, +50]`.
10. **In-Memory Live Stream Volatility:**
    - `SimulatedLiveStreamService` stores readings and anomalies in memory only; restarting port `8001` resets the buffer.

---

## 3. Unverified / `NOT TESTED` Items
- Live browser visual rendering and mouse drag/zoom interactions on SVG canvases (`BranchTimelineExplorer.tsx`, `causal-graph/page.tsx`) and Recharts charts.
- Browser Web Speech API (`SpeechRecognition` microphone input and `speechSynthesis` TTS) inside `JarvisAssistantPanel.tsx`.
- Live `← Back to Main CausalTwin Dashboard` click navigation inside an interactive browser session (verified in source as `<a href="http://localhost:3000">` across all 6 sections, compiled cleanly, and both `:3000` and `:3001` verified serving HTTP 200).
