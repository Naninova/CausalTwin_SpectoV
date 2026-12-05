from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from extensions.temporal_failure_intelligence.api.routes import router
from extensions.temporal_failure_intelligence.config.settings import get_extension_settings
from extensions.temporal_failure_intelligence.database.extension_repository import (
    init_extension_database,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_extension_settings()
    init_extension_database(str(settings.resolved_extension_db_path))
    yield


def create_extension_app() -> FastAPI:
    settings = get_extension_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Isolated CausalTwin 2.0 Extension — Temporal Failure Branch Intelligence (TFBI) "
            "and JARVIS Proactive Industrial AI Assistant."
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
    app.include_router(router)
    return app


app = create_extension_app()
