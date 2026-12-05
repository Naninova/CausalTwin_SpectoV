from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

EXT_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = EXT_DIR.parent.parent


class ExtensionSettings(BaseSettings):
    """Isolated settings for Temporal Failure Intelligence & JARVIS."""

    app_name: str = "CausalTwin 2.0 — Temporal Failure Intelligence & JARVIS API"
    app_version: str = "2.0.0-ext"
    host: str = "127.0.0.1"
    port: int = 8001
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"
    extension_db_path: str = str(EXT_DIR / "database" / "temporal_intelligence.db")
    baseline_db_path: str = str(WORKSPACE_DIR / "backend" / "data" / "causaltwin.db")
    sample_metropt3_path: str = str(
        WORKSPACE_DIR / "metropt+3+dataset" / "MetroPT3(AirCompressor).csv"
    )
    # Configurable monitoring & alert thresholds (no hardcoded magic alert rules)
    alert_score_threshold: float = 0.60
    alert_similarity_threshold: float = 0.60
    alert_anomaly_rate_threshold: float = 2.0
    alert_escalating_delta_percent: float = 1.0
    # Opt-in external integrations (never hardcoded)
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    webhook_url: str = ""
    llm_api_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    model_config = SettingsConfigDict(
        env_prefix="CT_TFI_",
        env_file=str(EXT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_extension_db_path(self) -> Path:
        p = Path(self.extension_db_path)
        return p if p.is_absolute() else (EXT_DIR / p).resolve()

    @property
    def resolved_baseline_db_path(self) -> Path:
        p = Path(self.baseline_db_path)
        return p if p.is_absolute() else (WORKSPACE_DIR / p).resolve()

    @property
    def resolved_sample_metropt3_path(self) -> Path:
        p = Path(self.sample_metropt3_path)
        return p if p.is_absolute() else (WORKSPACE_DIR / p).resolve()


@lru_cache(maxsize=1)
def get_extension_settings() -> ExtensionSettings:
    s = ExtensionSettings()
    s.resolved_extension_db_path.parent.mkdir(parents=True, exist_ok=True)
    return s
