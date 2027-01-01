"""Runs against a real, migrated PostgreSQL database."""

import asyncio
import os
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from pharmasignal.core.errors import ConflictError
from pharmasignal.data.database import create_engine
from pharmasignal.data.postgres_repository import PostgresDocumentRepository
from pharmasignal.data.schemas import Document, Source

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(URL is None, reason="TEST_DATABASE_URL is not set"),
]

Sessions = async_sessionmaker[AsyncSession]
Scenario = Callable[[PostgresDocumentRepository, Sessions], Awaitable[None]]


def run(scenario: Scenario) -> None:
    async def main() -> None:
        assert URL is not None
        engine = create_engine(URL)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            await scenario(PostgresDocumentRepository(sessions), sessions)
        finally:
            await engine.dispose()

    asyncio.run(main())


def make_document() -> Document:
    return Document(
        document_id=uuid4().hex,
        source=Source.MANUAL,
        text="Patient developed a rash.",
        retrieved_at=datetime.now(UTC),
    )


def test_add_get_and_replay() -> None:
    async def scenario(repository: PostgresDocumentRepository, sessions: Sessions) -> None:
        document, key = make_document(), uuid4().hex

        assert await repository.add(document, key, "f1") == (document, True)
        assert await repository.add(make_document(), key, "f1") == (document, False)
        assert await repository.get(document.document_id) == document

    run(scenario)


def test_same_key_with_other_body_conflicts() -> None:
    async def scenario(repository: PostgresDocumentRepository, sessions: Sessions) -> None:
        key = uuid4().hex
        await repository.add(make_document(), key, "f1")

        with pytest.raises(ConflictError):
            await repository.add(make_document(), key, "f2")

    run(scenario)


def test_concurrent_requests_create_one_document() -> None:
    async def scenario(repository: PostgresDocumentRepository, sessions: Sessions) -> None:
        key = uuid4().hex

        results = await asyncio.gather(
            *(repository.add(make_document(), key, "f1") for _ in range(5))
        )

        assert sum(created for _, created in results) == 1
        assert len({document.document_id for document, _ in results}) == 1

    run(scenario)


def test_audit_events_are_append_only() -> None:
    async def scenario(repository: PostgresDocumentRepository, sessions: Sessions) -> None:
        await repository.add(make_document(), None, "f1")

        with pytest.raises(DBAPIError, match="append-only"):
            async with sessions.begin() as session:
                await session.execute(text("DELETE FROM audit_events"))

    run(scenario)
