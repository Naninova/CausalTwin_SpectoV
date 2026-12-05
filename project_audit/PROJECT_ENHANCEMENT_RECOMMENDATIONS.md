# CausalTwin 2.0 — Project Enhancement Recommendations

**Generated:** 2026-12-05  
**Core Innovation Focus:** **Minimal Intervention Intelligence** — identifying the smallest feasible intervention that can improve a failing system's outcome.

---

## Priority Legend
- **P0 — Essential before demonstration** (high impact on demo reliability, clarity, and scientific credibility).
- **P1 — High-value improvement** (strengthens technical depth and UX).
- **P2 — Optional future enhancement** (post-submission roadmap).

---

## P0 — Essential Before Final Demonstration

### P0-1: Deduplicate Incident Creation on Repeat `Investigate` Clicks
- **Area:** Failure Branch Explorer / Data Reliability
- **Current Limitation:** Clicking `Investigate` on a MetroPT-3 failure window (`window-1`..`window-4`) creates a brand-new duplicate incident and 9–10 branches every time (7 of 12 incidents in `temporal_intelligence.db` are duplicates).
- **Proposed Improvement:** Check for an existing incident matching `(project_id, title, dataset_ref)` before creating a new one (or return the existing incident unless `force_new=True`), and clean up the 7 existing duplicate incident trees after user approval.
- **Why It Matters:** During a 5-minute live demo or repeated rehearsal, duplicate incidents clutter the dropdown and skew `Active Investigations` KPI counts.
- **Complexity:** Low (~20 lines in `routes.py` / `extension_repository.py`).
- **Expected Benefit:** Clean, deterministic investigation list and accurate KPI counts.

### P0-2: Wire `"Test What-If Intervention on Selected Hypothesis"` to Pre-Fill What-If Parameters
- **Area:** Failure Branch Explorer → What-if Simulator Integration
- **Current Limitation:** Clicking `Test What-If Intervention on Selected Hypothesis` in `Failure Branch Explorer` only switches to the `whatif` tab without passing the selected branch's sensor/hypothesis context.
- **Proposed Improvement:** Map the selected branch's primary sensor/hypothesis to `intervenedSensor`, `targetSensor`, and a sensible `deltaPercent` before switching to `whatif`.
- **Why It Matters:** Creates a seamless end-to-end story for the demo video: *Detect Failure Branch → Test What-If Intervention → Find Minimal Intervention*.
- **Complexity:** Low (~15 lines in `TemporalIntelligenceWorkspace.tsx`).
- **Expected Benefit:** Demonstrates cohesive integration between TFBI and Minimal Intervention Intelligence.

### P0-3: Add Alert Acknowledge Button in Dashboard / JARVIS Header
- **Area:** Dashboard Usability & Proactive Monitoring
- **Current Limitation:** JARVIS displays `{openAlertsCount} open alert(s)` as a static badge, and backend endpoints `/alerts/{id}/acknowledge` and `/alerts/{id}/resolve` exist, but there is no UI to view or acknowledge alerts.
- **Proposed Improvement:** Add a compact collapsible alert drawer or inline acknowledge action in `Dashboard` / `JARVIS Assistant`.
- **Why It Matters:** Completes the "Proactive Industrial AI Assistant" loop visibly during demonstration.
- **Complexity:** Low.
- **Expected Benefit:** Turns a dead/display-only counter into a working human-in-the-loop workflow.

---

## P1 — High-Value Improvements

### P1-1: Non-Linear / Regime-Specific What-If & Optimizer Sensitivity
- **Area:** What-if Intervention Accuracy & Minimal Intervention Optimization
- **Current Limitation:** `InterventionSimulator` propagates linear OLS edge weights learned over the whole dataset slice, which may average across `idle` and `high_load` compressor regimes.
- **Proposed Improvement:** Conditioning the structural equations on the currently selected `operating_regime` (e.g., `high_load` only) and reporting out-of-sample cross-validation residual `σ` per regime.
- **Why It Matters:** Industrial compressors behave differently under load vs idle; regime-conditioned SCM weights improve physical credibility.
- **Complexity:** Medium.
- **Expected Benefit:** Tighter uncertainty bounds (`σ`) and more accurate minimal intervention targets.

### P1-2: Multi-Sensor Combined Minimal Intervention Search
- **Area:** Minimal Intervention Optimization (Core Innovation)
- **Current Limitation:** `InterventionOptimizer` evaluates single-sensor interventions (`delta` on one parameter at a time).
- **Proposed Improvement:** Add a bounded 2-sensor joint intervention search (e.g., `Motor_current` + `TP2`) when single-sensor interventions are infeasible or high-cost.
- **Why It Matters:** Directly strengthens the flagship novelty (**Minimal Intervention Intelligence**) when single-lever changes hit safety bounds.
- **Complexity:** Medium.
- **Expected Benefit:** Higher feasibility rate under strict operational constraints.

### P1-3: Dataset Upload SHA-256 Deduplication
- **Area:** Dataset Validation & Storage Efficiency
- **Current Limitation:** Uploading `MetroPT3(AirCompressor).csv` multiple times saved 3 identical 218.3 MB copies in `backend/uploads/`.
- **Proposed Improvement:** Compute SHA-256 on upload and warn/reuse existing dataset metadata if an identical file hash is already registered.
- **Why It Matters:** Prevents disk bloat (~655 MB wasted) and duplicate dataset dropdown entries.
- **Complexity:** Low.
- **Expected Benefit:** Cleaner dataset selector and faster UX.

### P1-4: Causal Graph & Branch Explorer Visual Polish
- **Area:** Causal Graph Quality & Result Visualization
- **Current Limitation:** `Causal Discovery Engine` SVG lays out nodes in a fixed circle without edge-weight labels on hover; `causal-graph/page.tsx` node click does not clear `selectedEdge`.
- **Proposed Improvement:** Display `partial_r` and `lag` tooltips/labels on causal edges and clear `selectedEdge` when clicking a node.
- **Why It Matters:** Makes the causal DAG immediately readable in a screen-recorded demo video.
- **Complexity:** Low.
- **Expected Benefit:** Clearer visual storytelling without extra clutter.

---

## P2 — Optional Future Enhancements

### P2-1: Persist Simulated Live Stream Snapshots Across Restarts
- **Area:** Simulated Live-Data Behavior & Reliability
- **Current Limitation:** `SimulatedLiveStreamService` is in-memory only; restarting port `8001` loses stream history.
- **Proposed Improvement:** Optionally snapshot stream anomalies and causal refreshes to `temporal_intelligence.db`.
- **Complexity:** Low–Medium.

### P2-2: Propagate Saved `Settings` Defaults to Analysis, Validation & Simulator Pages
- **Area:** Baseline App Consistency
- **Current Limitation:** Original pages use hardcoded defaults (`310s`, `15` rows, `0.02`, `0.4`) instead of reading `GET /api/settings`.
- **Proposed Improvement:** Hydrate initial form states from `GET /api/settings` on mount (requires modifying baseline `frontend/`, so defer unless approved).
- **Complexity:** Low.

### P2-3: Multi-Step Counterfactual Validation Metrics (SHD / Bootstrap Stability)
- **Area:** Causal Discovery Reliability & Model Evaluation
- **Current Limitation:** Causal discovery reports single-pass p-values and `partial_r` without bootstrap edge stability across sub-windows.
- **Proposed Improvement:** Run 5-fold temporal block bootstrap to report edge stability frequency (`0–100%`).
- **Complexity:** Medium–High.
