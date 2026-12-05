# CausalTwin 2.0 — Dataset & Investigation Duplicate Inspection and Cleanup Report

**Generated:** 2026-12-05  
**Scope:** Original Baseline Storage (`backend/data/causaltwin.db`, `backend/uploads/`, `metropt+3+dataset/`) and Extension Storage (`extensions/temporal_failure_intelligence/database/temporal_intelligence.db`).  
**Backup Created Before Inspection/Cleanup:** `N:\CausalTwin\backups\tfi_20261205_1625_audit\` (includes `extension_files/` and `temporal_intelligence.db.bak`).

---

## 1. Executive Summary

| Storage Layer | Finding | Duplicate Count | Cleanup Action Taken |
| :--- | :--- | :---: | :--- |
| **Source CSV (`MetroPT3(AirCompressor).csv`)** | 1,516,948 rows, monotonic 10s intervals (`2020-02-01` to `2020-09-01`) | **0 exact row duplicates**, **0 duplicate timestamps** | None needed (strictly read-only). |
| **Uploaded CSVs (`backend/uploads/`)** | 3 identical copies of `MetroPT3(AirCompressor).csv` (218,300,507 bytes each) | **3 duplicate dataset files** (~654.9 MB redundant) | **Preserved** (pending user approval; baseline protection rule). |
| **Baseline DB (`causaltwin.db` → `datasets`)** | 4 dataset metadata rows for the same MetroPT-3 CSV | **3 duplicate dataset metadata rows** | **Preserved** (do not delete baseline DB records without approval). |
| **Extension DB (`temporal_intelligence.db` → `incidents`)** | 12 total incidents representing 5 unique `(project_id, title, dataset_ref)` keys | **7 duplicate incident records** (plus cascading hypotheses/branches) | **Preserved** (do not delete historical investigation records without approval). |

---

## 2. Dataset-Level Duplicate Inspection (CSV & Metadata)

### 2.1 Keys & Rules Used
- **Exact Row Duplicate Key:** Full 17-column row match (`df.duplicated()`).
- **Timestamp Duplicate Key:** `timestamp` column (`df["timestamp"].duplicated()`), distinguishing identical timestamps with identical values from identical timestamps with differing sensor values.
- **Repeated Dataset Import Key:** `(original_filename, file_size_bytes, row_count, column_count)`.

### 2.2 Per-Dataset Inspection Results

| Dataset ID | Name | Stored Path | Size (Bytes) | Rows (Meta / Actual) | Exact Dup Rows | Dup Timestamps (Same / Diff Values) | Created At (UTC) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `sample-metropt3-air-compressor` | MetroPT-3 Air Compressor (Sample) | `N:\CausalTwin\metropt+3+dataset\MetroPT3(AirCompressor).csv` | 218,300,507 | 1,516,948 / 1,516,948 | **0** | **0 / 0** | `2026-12-04T08:39:31` |
| `0a68096a-75af-4e52-b296-70624ad275d1` | MetroPT3(AirCompressor) | `N:\CausalTwin\backend\uploads\cc65f9f1b8d441ee957f67ae5a3cda04_MetroPT3_AirCompressor_.csv` | 218,300,507 | 1,516,948 / 1,516,948 | **0** | **0 / 0** | `2026-12-04T09:01:18` |
| `3e682903-aac5-4435-b1b1-f73115a92ce7` | MetroPT3(AirCompressor) | `N:\CausalTwin\backend\uploads\d3ace61545f54aeba2677f05587b6ee7_MetroPT3_AirCompressor_.csv` | 218,300,507 | 1,516,948 / 1,516,948 | **0** | **0 / 0** | `2026-12-04T09:07:11` |
| `41bb6831-7aac-45af-ae03-d54189dfb6eb` | MetroPT3(AirCompressor) | `N:\CausalTwin\backend\uploads\783870063db74c73a1b21c927dddeac0_MetroPT3_AirCompressor_.csv` | 218,300,507 | 1,516,948 / 1,516,948 | **0** | **0 / 0** | `2026-12-04T09:10:02` |

### 2.3 Referential Integrity Check in `causaltwin.db`
- `analysis_runs` (3 rows): All 3 reference `dataset_id = "sample-metropt3-air-compressor"`.
- `simulation_runs` (3 rows): All 3 reference `dataset_id = "sample-metropt3-air-compressor"`.
- `relationship_graphs` (9 rows): All 9 reference `dataset_id = "sample-metropt3-air-compressor"`.
- `anomaly_records` (600 rows): 300 rows linked to run `04a9eead-c009-4175-aa33-faaf728a3a26` and 300 rows linked to run `a37b1416-96a3-444c-8db1-f326bbe3474b`.
- **Conclusion:** The 3 uploaded duplicate dataset records (`0a68096a-...`, `3e682903-...`, `41bb6831-...`) have **zero downstream analysis, simulation, or causal graph references**. They were created by uploading the same `MetroPT3(AirCompressor).csv` file three times via `POST /api/datasets/upload` because the upload endpoint does not deduplicate by file hash.

---

## 3. Extension Investigation Duplicate Inspection (`temporal_intelligence.db`)

### 3.1 Cause of Duplicates
Repeated clicks or API calls to `POST /api/temporal-intelligence/incidents/from-metropt3-window`, `POST /api/temporal-intelligence/incidents/from-baseline/{run_id}`, or `POST /api/temporal-intelligence/incidents` create a new incident UUID and a fresh set of hypotheses, branches, and regimes each time, without checking whether an identical `(project_id, title, dataset_ref)` investigation already exists.

### 3.2 Incident Duplicate Breakdown (12 Total → 5 Unique, 7 Duplicates)

| Project ID | Incident Title | Dataset Ref | Total Records | Duplicate Records |
| :--- | :--- | :--- | :---: | :---: |
| `CT` | `MetroPT-3 WINDOW-1: Air leak (documented maintenance window #1)` | `sample-metropt3-air-compressor` | 3 | **2** |
| `CT` | `MetroPT-3 WINDOW-3: Air leak (documented maintenance window #3)` | `sample-metropt3-air-compressor` | 1 | **0** |
| `demo-apu-project` | `Abnormal Pressure Drop` | `sample-metropt3-air-compressor` | 2 | **1** |
| `demo-apu-project` | `Imported Anomaly Event (Run 04a9eead — 2.00%)` | `sample-metropt3-air-compressor` | 3 | **2** |
| `demo-apu-project` | `Imported Anomaly Event (Run f507ac03 — 0.00%)` | `sample-metropt3-air-compressor` | 3 | **2** |

**Cascading Volume in `temporal_intelligence.db`:**
- `incidents`: 12 rows (5 unique, 7 duplicate)
- `hypotheses`: 60 rows (~5 per incident)
- `branches`: 110 rows (~9–10 per incident)
- `branch_history`: 111 rows
- `operating_regimes`: 28 rows
- `alerts`: 6 rows

---

## 4. Cleanup Decisions & Verification

### 4.1 Why Irreversible Deletion Was Not Performed
Per project governance rules:
1. *"Do not modify the original MetroPT-3 source file."*
2. *"Do not delete original baseline database records."*
3. *"Do not delete historical analysis or investigation records."*
4. *"Do not perform irreversible deletion without my approval."*

### 4.2 Recommended Safe Cleanup Plan (Ready Upon User Approval)
1. **Baseline (`causaltwin.db` + `backend/uploads/`):**
   - Since `0a68096a-...`, `3e682903-...`, and `41bb6831-...` have zero referencing `analysis_runs`, `simulation_runs`, or `relationship_graphs`, they can be safely removed via `DELETE /api/datasets/{id}` (or DB + file cleanup) to reclaim **654.9 MB**, leaving `sample-metropt3-air-compressor` intact.
2. **Extension (`temporal_intelligence.db`):**
   - Retain the canonical (earliest or most-progressed) incident per `(project_id, title, dataset_ref)` and archive/delete the 7 duplicate incident trees (along with their child `hypotheses`, `branches`, `branch_history`, `incident_events`, `operating_regimes`, and `orchestration_checkpoints`) after backing up `temporal_intelligence.db` (backup already exists at `backups/tfi_20261205_1625_audit/temporal_intelligence.db.bak`).
   - Add an idempotency check in `create_incident` / `from-metropt3-window` / `from-baseline` (or an optional `force_new=False` flag) so demoing the **Investigate** button multiple times does not multiply duplicate incidents.

### 4.3 Post-Inspection Verification
- **Row-level integrity of `MetroPT3(AirCompressor).csv`:** Verified 1,516,948 rows, 0 exact duplicate rows, 0 duplicate timestamps.
- **Database integrity:** `causaltwin.db` and `temporal_intelligence.db` both remain intact and pass `PRAGMA integrity_check` (`ok`).
