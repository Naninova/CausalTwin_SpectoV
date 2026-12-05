from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import (
    analysis,
    causal_graph,
    dashboard,
    datasets,
    health,
    history,
    jobs,
    projects,
    recommendations,
    settings as settings_api,
    simulator,
)
from backend.core.config import get_settings
from backend.core.exceptions import register_exception_handlers
from backend.core.jobs import JobManager
from backend.database.connection import init_database
from backend.database.seed import seed_initial_data


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    db_path = str(settings.resolved_database_path)
    init_database(db_path)
    seed_initial_data(settings)
    job_manager = JobManager(db_path=db_path)
    app.state.job_manager = job_manager
    try:
        yield
    finally:
        job_manager.shutdown()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "CausalTwin Industrial Failure Investigation Platform API — "
            "From sensor anomalies to evidence-based failure investigation."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(settings_api.router)
    app.include_router(projects.router)
    app.include_router(datasets.router)
    app.include_router(jobs.router)
    app.include_router(dashboard.router)
    app.include_router(analysis.router)
    app.include_router(causal_graph.router)
    app.include_router(simulator.router)
    app.include_router(recommendations.router)
    app.include_router(history.router)

    return app


app = create_app()
