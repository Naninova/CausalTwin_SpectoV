from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

from backend.core.config import Settings
from backend.database.repositories import (
    ColumnMappingRepository,
    DatasetRepository,
    SettingsRepository,
)

METROPT3_SAMPLE_ID = "sample-metropt3-air-compressor"

METROPT3_COLUMNS = [
    "Unnamed: 0",
    "timestamp",
    "TP2",
    "TP3",
    "H1",
    "DV_pressure",
    "Reservoirs",
    "Oil_temperature",
    "Motor_current",
    "COMP",
    "DV_eletric",
    "Towers",
    "MPG",
    "LPS",
    "Pressure_switch",
    "Oil_level",
    "Caudal_impulses",
]

METROPT3_HISTORICAL_BENCHMARK: Dict[str, Any] = {
    "is_historical_benchmark": True,
    "label": "Historical Benchmark Evidence (Pre-recorded MetroPT-3 Evaluation)",
    "disclaimer": (
        "These figures come from a prior offline evaluation segment of the MetroPT-3 dataset. "
        "They are shown strictly as historical reference evidence and are NOT results from a new user analysis run."
    ),
    "dataset_notes": {
        "total_records": 1516948,
        "retained_columns_count": 16,
        "index_column_removed": True,
        "irregular_timestamps": True,
        "weak_labels_only": True,
        "failure_windows": [
            {"id": "#1", "start": "2020-04-18 00:00", "end": "2020-04-18 23:59", "failure": "Air leak", "severity": "High stress"},
            {"id": "#2", "start": "2020-05-29 23:30", "end": "2020-05-30 06:00", "failure": "Air leak", "severity": "High stress"},
            {"id": "#3", "start": "2020-06-05 10:00", "end": "2020-06-07 14:30", "failure": "Air leak", "severity": "High stress"},
            {"id": "#4", "start": "2020-07-15 14:30", "end": "2020-07-15 19:00", "failure": "Air leak", "severity": "High stress"},
        ],
    },
    "anomaly_detection": {
        "model": "Isolation Forest",
        "evaluated_records": 250000,
        "n_estimators": 100,
        "contamination": 0.02,
        "anomalies_detected": 5000,
        "anomaly_rate_percent": 2.00,
        "note": "Evaluated on the first 250,000 records. Anomaly detection identifies unusual patterns, not confirmed failures.",
    },
    "sensor_relationships": {
        "method": "Pearson correlation (|r| >= 0.40)",
        "note": "Statistical correlations only; correlation does not prove causation.",
        "pairs": [
            {"source": "TP3", "target": "Reservoirs", "pearson_r": 1.0000},
            {"source": "TP2", "target": "H1", "pearson_r": -0.9544},
            {"source": "TP2", "target": "Motor_current", "pearson_r": 0.6158},
            {"source": "TP3", "target": "Motor_current", "pearson_r": 0.5670},
            {"source": "Reservoirs", "target": "Motor_current", "pearson_r": 0.5659},
            {"source": "H1", "target": "Motor_current", "pearson_r": -0.4806},
        ],
    },
    "predictive_simulator": {
        "model": "Random Forest Regressor",
        "target": "Oil_temperature",
        "features": ["Motor_current", "Oil_temperature"],
        "horizon_rows": 30,
        "horizon_approx_minutes": 5,
        "gap_exclusion_seconds": 310,
        "random_forest_mae_c": 1.2485,
        "random_forest_rmse_c": 1.9536,
        "random_forest_r2": 0.6946,
        "persistence_baseline_mae_c": 1.5288,
        "mae_improvement_percent": 18.33,
        "note": "Specific evaluation segment only; predictive scenarios are not causal interventions.",
    },
    "recommendation_example": {
        "anomaly_rate_percent": 2.00,
        "priority": "Medium",
        "recommendation": "Monitor unusual sensor behaviour and inspect supporting evidence.",
    },
}

DEFAULT_SETTINGS: Dict[str, Any] = {
    "user_profile": {
        "display_name": "Reliability Engineering Team",
        "role": "Industrial Telemetry Investigator",
        "organization": "CausalTwin Lab",
    },
    "application_preferences": {
        "theme": "dark-industrial",
        "default_preview_rows": 15,
        "max_upload_mb": 250,
        "timestamp_gap_threshold_seconds": 310,
    },
    "model_configuration": {
        "anomaly_contamination": 0.02,
        "anomaly_n_estimators": 100,
        "correlation_threshold": 0.40,
        "prediction_horizon_rows": 30,
    },
}


def seed_initial_data(settings: Settings) -> None:
    """Ensure default settings and read-only MetroPT-3 sample metadata exist."""
    db_path = str(settings.resolved_database_path)
    settings_repo = SettingsRepository(db_path)
    existing_settings = settings_repo.get_all()
    missing_settings = {
        k: v for k, v in DEFAULT_SETTINGS.items() if k not in existing_settings
    }
    if missing_settings:
        settings_repo.set_many(missing_settings)

    if os.getenv("CT_DISABLE_SAMPLE_SEED", "").lower() in ("1", "true", "yes"):
        return

    sample_path: Path = settings.resolved_sample_metropt3_path
    file_size = sample_path.stat().st_size if sample_path.exists() else 0

    dataset_repo = DatasetRepository(db_path)
    existing_sample = dataset_repo.get(METROPT3_SAMPLE_ID)

    # Preserve any validation summary already computed if present, otherwise provide structural metadata
    existing_summary = existing_sample.get("validation_summary") if existing_sample else None

    dataset_repo.upsert_sample(
        {
            "id": METROPT3_SAMPLE_ID,
            "name": "MetroPT-3 Air Compressor (Sample)",
            "original_filename": "MetroPT3(AirCompressor).csv",
            "stored_path": str(sample_path),
            "file_size_bytes": file_size,
            "row_count": 1516948,
            "column_count": 17,
            "columns": METROPT3_COLUMNS,
            "dtypes": {
                "Unnamed: 0": "int64",
                "timestamp": "datetime64[ns]",
                "TP2": "float64",
                "TP3": "float64",
                "H1": "float64",
                "DV_pressure": "float64",
                "Reservoirs": "float64",
                "Oil_temperature": "float64",
                "Motor_current": "float64",
                "COMP": "float64",
                "DV_eletric": "float64",
                "Towers": "float64",
                "MPG": "float64",
                "LPS": "float64",
                "Pressure_switch": "float64",
                "Oil_level": "float64",
                "Caudal_impulses": "float64",
            },
            "validation_status": existing_sample["validation_status"] if existing_sample else "valid",
            "validation_summary": existing_summary
            or {
                "source_exists": sample_path.exists(),
                "is_readonly_sample": True,
                "row_count": 1516948,
                "column_count": 17,
                "retained_feature_columns": 16,
                "note": "Read-only UCI MetroPT-3 sample dataset. Run on-demand validation to inspect live gap/missing statistics.",
            },
            "is_sample": True,
            "is_readonly": True,
            "benchmark_metadata": METROPT3_HISTORICAL_BENCHMARK,
        }
    )

    mapping_repo = ColumnMappingRepository(db_path)
    if not mapping_repo.get_by_dataset(METROPT3_SAMPLE_ID):
        mapping_repo.save(
            dataset_id=METROPT3_SAMPLE_ID,
            timestamp_column="timestamp",
            sensor_mappings={
                "TP2": "TP2",
                "TP3": "TP3",
                "H1": "H1",
                "DV_pressure": "DV_pressure",
                "Reservoirs": "Reservoirs",
                "Oil_temperature": "Oil_temperature",
                "Motor_current": "Motor_current",
                "COMP": "COMP",
                "DV_eletric": "DV_eletric",
                "Towers": "Towers",
                "MPG": "MPG",
                "LPS": "LPS",
                "Pressure_switch": "Pressure_switch",
                "Oil_level": "Oil_level",
                "Caudal_impulses": "Caudal_impulses",
            },
            required_fields_satisfied=True,
            validation_feedback={
                "status": "valid",
                "messages": ["Canonical MetroPT-3 schema mapped (includes DV_eletric spelling)."],
            },
            confirmed=True,
        )
