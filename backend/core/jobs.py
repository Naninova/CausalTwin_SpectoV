from __future__ import annotations

import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from backend.database.repositories import JobRepository


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobManager:
    """Lightweight thread-backed background job manager persisted in SQLite."""

    def __init__(self, db_path: str, max_workers: int = 2) -> None:
        self._db_path = db_path
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="causaltwin-job"
        )
        self._lock = threading.Lock()

    def submit(
        self,
        job_type: str,
        fn: Callable[[Callable[[int, str], None]], Dict[str, Any]],
        dataset_id: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        job_id = str(uuid.uuid4())
        repo = JobRepository(self._db_path)
        job = repo.create(
            job_id=job_id,
            job_type=job_type,
            status="queued",
            progress=0,
            message="Job queued",
            dataset_id=dataset_id,
            project_id=project_id,
        )

        def progress_cb(progress: int, message: str) -> None:
            JobRepository(self._db_path).update_status(
                job_id=job_id,
                status="running",
                progress=max(0, min(100, int(progress))),
                message=message,
            )

        def runner() -> None:
            try:
                JobRepository(self._db_path).update_status(
                    job_id=job_id,
                    status="running",
                    progress=5,
                    message="Processing started",
                )
                result = fn(progress_cb)
                JobRepository(self._db_path).update_status(
                    job_id=job_id,
                    status="completed",
                    progress=100,
                    message="Completed",
                    result_json=json.dumps(result),
                )
            except Exception as exc:  # noqa: BLE001
                JobRepository(self._db_path).update_status(
                    job_id=job_id,
                    status="failed",
                    progress=100,
                    message=str(exc),
                    error_message=str(exc),
                )

        self._executor.submit(runner)
        return job

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False)
