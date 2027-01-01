"""Document storage boundary."""

from typing import Protocol

from pharmasignal.core.errors import ConflictError
from pharmasignal.data.schemas import Document


class DocumentRepository(Protocol):
    async def add(
        self, document: Document, idempotency_key: str | None, fingerprint: str
    ) -> tuple[Document, bool]: ...

    async def get(self, document_id: str) -> Document | None: ...

    async def page(self, limit: int, offset: int) -> tuple[list[Document], int]: ...

    async def ping(self) -> None: ...


class InMemoryDocumentRepository:
    def __init__(self) -> None:
        self._documents: dict[str, Document] = {}
        self._keys: dict[str, tuple[str, str]] = {}  # key -> (fingerprint, document_id)

    async def add(
        self, document: Document, idempotency_key: str | None, fingerprint: str
    ) -> tuple[Document, bool]:
        # no await below, so this block is atomic within one event loop
        if idempotency_key and idempotency_key in self._keys:
            stored_fingerprint, document_id = self._keys[idempotency_key]
            if stored_fingerprint != fingerprint:
                raise ConflictError("Idempotency-Key was already used with a different body")
            return self._documents[document_id], False

        self._documents[document.document_id] = document
        if idempotency_key:
            self._keys[idempotency_key] = (fingerprint, document.document_id)
        return document, True

    async def get(self, document_id: str) -> Document | None:
        return self._documents.get(document_id)

    async def page(self, limit: int, offset: int) -> tuple[list[Document], int]:
        items = list(self._documents.values())
        return items[offset : offset + limit], len(items)

    async def ping(self) -> None:
        return None
