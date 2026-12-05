from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or defaults."""

    app_name: str = "CausalTwin API"
    app_version: str = "0.4.0"
    environment: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    database_path: str = str(BACKEND_DIR / "data" / "causaltwin.db")
    upload_dir: str = str(BACKEND_DIR / "uploads")
    max_upload_bytes: int = 250 * 1024 * 1024  # 250 MB
    sample_metropt3_path: str = str(
        WORKSPACE_DIR / "metropt+3+dataset" / "MetroPT3(AirCompressor).csv"
    )

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_database_path(self) -> Path:
        p = Path(self.database_path)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def resolved_upload_dir(self) -> Path:
        p = Path(self.upload_dir)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def resolved_sample_metropt3_path(self) -> Path:
        p = Path(self.sample_metropt3_path)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.resolved_database_path.parent.mkdir(parents=True, exist_ok=True)
    settings.resolved_upload_dir.mkdir(parents=True, exist_ok=True)
    return settings
