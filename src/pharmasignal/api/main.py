"""API composition root.

Run: uvicorn --factory pharmasignal.api.main:create_app
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from pharmasignal.api.middleware import RequestIdMiddleware
from pharmasignal.api.problems import register_exception_handlers
from pharmasignal.api.repository import DocumentRepository, InMemoryDocumentRepository
from pharmasignal.api.routes import documents, health
from pharmasignal.core.config import Settings, load_settings
from pharmasignal.core.logging import configure_logging

logger = logging.getLogger("pharmasignal.api")


def create_app(
    settings: Settings | None = None, repository: DocumentRepository | None = None
) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level)
        logger.info("api started", extra={"app_env": settings.app_env})
        yield
        logger.info("api stopped")

    app = FastAPI(
        title="PharmaSignal API",
        version="0.1.0",
        description="Educational AE screening service. Not for clinical decisions.",
        lifespan=lifespan,
    )
    app.state.repository = repository or InMemoryDocumentRepository()
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)

    v1 = APIRouter(prefix="/v1")
    v1.include_router(health.router)
    v1.include_router(documents.router)
    app.include_router(v1)
    return app
