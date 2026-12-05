# CausalTwin — Temporal Failure Branch Intelligence (TFBI) & JARVIS Extension

> *AI That Remembers, Investigates and Explains Why a System Is Failing.*

This directory is an **isolated extension** (`extensions/temporal_failure_intelligence/`) built without modifying the frozen CausalTwin M1–M9 baseline (`backend/`, `frontend/`, `metropt+3+dataset/`).

## Modules Implemented

1. **Temporal Failure Memory (`engine/memory_engine.py`)**: Stores incidents, sensor snapshots, event sequences, and engineer-verified outcomes in `temporal_intelligence.db` with cosine + magnitude + sequence similarity retrieval.
2. **Adaptive Operating-Regime Detection (`engine/regime_engine.py`)**: Classifies `idle`, `normal_operation`, `high_load`, `transition_state`, and `unknown` with data-quality and uncertainty notes.
3. **Explainable Anomaly Intelligence (`engine/anomaly_explainer.py`)**: Explains what happened, when, which sensors deviated from reference bands, active regime, timestamp gaps, and remaining uncertainty (read-only access to baseline DB).
4. **Failure Hypothesis Engine (`engine/hypothesis_engine.py`)**: Generates competing explanations (air leakage, pressure-system abnormality, sensor malfunction, electrical abnormality, thermal abnormality, operating-regime change) with deterministic non-double-counted heuristic scoring.
5. **Temporal Failure Branch Intelligence (`engine/branch_engine.py`, `pruning_engine.py`, `evidence_engine.py`)**: Multi-level Root → Branch → Sub-branch NetworkX investigation trees, explainable non-destructive pruning (`contradicted` / `pruned` branches preserved in `branch_history`), and engineer-supervised resolution verification (`engine/resolution_engine.py`).
6. **JARVIS Industrial AI Assistant (`agents/jarvis_agent.py`)**: Grounded conversational assistant answering questions from stored incidents, branches, evidence, memory, and alerts.
7. **Proactive Monitoring, Alerts & Opt-In Notifications (`agents/monitoring_agent.py`, `services/alert_service.py`, `services/notification_service.py`)**: Deduplicated alerts plus opt-in Telegram & Webhook dispatch via `CT_TFI_*` environment variables (no hardcoded tokens).
8. **Isolated Frontend (`frontend/`)**: Loki-inspired Temporal palette (`#0B1020`, `#111B2E`, `#22D3EE`, `#EAB308`, `#22C55E`, `#F59E0B`, `#EF4444`) with interactive zoom/pan `BranchTimelineExplorer`, `JarvisAssistantPanel` (with optional Web Speech voice), and `TemporalIntelligenceWorkspace`.

## Standalone Execution (Without Modifying Baseline)

```powershell
cd N:\CausalTwin
backend\.venv\Scripts\python.exe -m uvicorn extensions.temporal_failure_intelligence.api.app:app --host 127.0.0.1 --port 8001 --reload
```

- Extension OpenAPI docs: `http://127.0.0.1:8001/docs`
- Extension Health: `http://127.0.0.1:8001/api/temporal-intelligence/health`

## Optional External Notifications (Opt-In)

Set environment variables before starting the extension server:
- `CT_TFI_TELEGRAM_BOT_TOKEN` & `CT_TFI_TELEGRAM_CHAT_ID` for Telegram alerts.
- `CT_TFI_WEBHOOK_URL` for generic JSON webhook alerts.

## Running Isolated Extension Tests

```powershell
cd N:\CausalTwin
backend\.venv\Scripts\python.exe -m pytest extensions\temporal_failure_intelligence\tests -v
```

## M12 Integration Proposal (Pending Explicit Approval)

To integrate into the main CausalTwin app later:
1. Mount `extensions.temporal_failure_intelligence.api.routes.router` inside `backend/main.py`.
2. Add a **Temporal Intelligence** navigation item in `frontend/src/components/layout/AppShell.tsx`.
3. Create `frontend/src/app/temporal-intelligence/page.tsx` rendering `TemporalIntelligenceWorkspace`.
