from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from extensions.temporal_failure_intelligence.api.app import create_extension_app
from extensions.temporal_failure_intelligence.config.settings import get_extension_settings


@pytest.fixture()
def ext_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    ext_db = tmp_path / "test_tfi.db"
    monkeypatch.setenv("CT_TFI_EXTENSION_DB_PATH", str(ext_db))
    monkeypatch.setenv(
        "CT_TFI_BASELINE_DB_PATH",
        str(Path(__file__).resolve().parents[3] / "backend" / "data" / "causaltwin.db"),
    )
    monkeypatch.setenv(
        "CT_TFI_SAMPLE_METROPT3_PATH",
        str(Path(__file__).resolve().parents[3] / "metropt+3+dataset" / "MetroPT3(AirCompressor).csv"),
    )
    get_extension_settings.cache_clear()
    app = create_extension_app()
    with TestClient(app) as client:
        yield client
    get_extension_settings.cache_clear()
