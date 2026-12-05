from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from extensions.temporal_failure_intelligence.database.extension_repository import (
    BaselineReadOnlyAdapter,
)


def test_immutable_baseline_files_remain_unchanged() -> None:
    """Verify via SHA-256 manifest that all 94 immutable source/config/dataset files are unchanged."""
    root = Path(__file__).resolve().parents[3]
    manifest_path = (
        root / "backups" / "tfi_20261205_1600" / "protected_baseline_manifest.json"
    )
    assert manifest_path.exists(), "Immutable baseline SHA-256 manifest must exist."
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    changed = []
    missing = []
    for rel, meta in manifest.items():
        target = root / rel
        if not target.exists():
            missing.append(rel)
            continue
        h = hashlib.sha256()
        with open(target, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest() != meta["sha256"]:
            changed.append(rel)

    assert not missing, f"Missing immutable baseline files: {missing}"
    assert not changed, f"Modified immutable baseline files detected: {changed}"


def test_baseline_database_integrity_and_readonly_protection() -> None:
    """Verify baseline DB passes integrity_check and BaselineReadOnlyAdapter rejects writes."""
    root = Path(__file__).resolve().parents[3]
    db_path = root / "backend" / "data" / "causaltwin.db"
    assert db_path.exists()

    adapter = BaselineReadOnlyAdapter(str(db_path))
    conn = adapter._connect_ro()
    assert conn is not None
    try:
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        fks = conn.execute("PRAGMA foreign_key_check;").fetchall()
        assert integrity == "ok"
        assert len(fks) == 0

        # Confirm extension's read-only adapter cannot write to baseline DB
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("CREATE TABLE should_fail (id TEXT)")
    finally:
        conn.close()
