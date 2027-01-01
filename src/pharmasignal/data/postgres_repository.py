"""PostgreSQL implementation of DocumentRepository."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from pharmasignal.core.errors import ConflictError, ExternalServiceError
from pharmasignal.data.orm import AuditEventRow, DocumentRow
from pharmasignal.data.schemas import Document, Source


@contextmanager
def _database_errors() -> Generator[None, None, None]:
    try:
        yield
    except (OperationalError, InterfaceError, TimeoutError) as exc:
        raise ExternalServiceError("database", "unavailable", retryable=True) from exc


def _to_document(row: DocumentRow) -> Document:
    return Document(
        document_id=row.document_id,
        source=Source(row.source),
        title=row.title,
        text=row.text,
        retrieved_at=row.retrieved_at,
    )


class PostgresDocumentRepository:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def add(
        self, document: Document, idempotency_key: str | None, fingerprint: str
    ) -> tuple[Document, bool]:
        statement = (
            insert(DocumentRow)
            .values(
                document_id=document.document_id,
                source=document.source.value,
                title=document.title,
                text=document.text,
                retrieved_at=document.retrieved_at,
                content_sha256=document.content_sha256,
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint,
            )
            .on_conflict_do_nothing(index_elements=[DocumentRow.idempotency_key])
            .returning(DocumentRow.document_id)
        )
        with _database_errors():
            async with self._sessions.begin() as session:  # one transaction
                if await session.scalar(statement) is not None:
                    session.add(
                        AuditEventRow(
                            actor="api",
                            action="document.created",
                            entity_type="document",
                            entity_id=document.document_id,
                        )
                    )
                    return document, True

                existing = await session.scalar(
                    select(DocumentRow).where(DocumentRow.idempotency_key == idempotency_key)
                )
                if existing is None or existing.request_fingerprint != fingerprint:
                    raise ConflictError("Idempotency-Key was already used with a different body")
                return _to_document(existing), False

    async def get(self, document_id: str) -> Document | None:
        with _database_errors():
            async with self._sessions() as session:
                row = await session.get(DocumentRow, document_id)
                return None if row is None else _to_document(row)

    async def page(self, limit: int, offset: int) -> tuple[list[Document], int]:
        query = (
            select(DocumentRow)
            .order_by(DocumentRow.retrieved_at, DocumentRow.document_id)
            .limit(limit)
            .offset(offset)
        )
        with _database_errors():
            async with self._sessions() as session:
                total = await session.scalar(select(func.count()).select_from(DocumentRow))
                rows = (await session.scalars(query)).all()
                return [_to_document(row) for row in rows], total or 0

    async def ping(self) -> None:
        with _database_errors():
            async with self._sessions() as session:
                await session.execute(text("SELECT 1"))
