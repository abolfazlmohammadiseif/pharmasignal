"""API composition root.

Run: uvicorn --factory pharmasignal.api.main:create_app
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from pharmasignal.api.middleware import RequestIdMiddleware
from pharmasignal.api.problems import register_exception_handlers
from pharmasignal.api.routes import documents, health
from pharmasignal.core.config import Settings, load_settings
from pharmasignal.core.logging import configure_logging
from pharmasignal.data.database import create_engine
from pharmasignal.data.postgres_repository import PostgresDocumentRepository
from pharmasignal.data.repository import DocumentRepository, InMemoryDocumentRepository

logger = logging.getLogger("pharmasignal.api")


def create_app(
    settings: Settings | None = None, repository: DocumentRepository | None = None
) -> FastAPI:
    settings = settings or load_settings()
    engine: AsyncEngine | None = None
    if repository is None:
        if settings.database_url is not None:
            engine = create_engine(settings.database_url.get_secret_value())
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            repository = PostgresDocumentRepository(sessions)
        else:
            repository = InMemoryDocumentRepository()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        configure_logging(settings.log_level)
        storage = "postgres" if engine is not None else "custom_or_memory"
        logger.info("api started", extra={"app_env": settings.app_env, "storage": storage})
        yield
        if engine is not None:
            await engine.dispose()
        logger.info("api stopped")

    app = FastAPI(
        title="PharmaSignal API",
        version="0.1.0",
        description="Educational AE screening service. Not for clinical decisions.",
        lifespan=lifespan,
    )
    app.state.repository = repository
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)

    v1 = APIRouter(prefix="/v1")
    v1.include_router(health.router)
    v1.include_router(documents.router)
    app.include_router(v1)
    return app
