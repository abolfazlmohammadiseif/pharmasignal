import hashlib
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from pharmasignal.api.models import DocumentIn, DocumentOut, DocumentPage
from pharmasignal.api.problems import problem_responses
from pharmasignal.api.repository import DocumentRepository
from pharmasignal.core.errors import NotFoundError
from pharmasignal.data.schemas import Document

router = APIRouter(prefix="/documents", tags=["documents"])


def get_repository(request: Request) -> DocumentRepository:
    repository: DocumentRepository = request.app.state.repository
    return repository


Repository = Annotated[DocumentRepository, Depends(get_repository)]

CREATE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"model": DocumentOut, "description": "Replay of an earlier request"},
    **problem_responses(409, 422, 500),
}


@router.post("", status_code=201, summary="Store a document", responses=CREATE_RESPONSES)
async def create_document(
    payload: DocumentIn,
    response: Response,
    repository: Repository,
    idempotency_key: Annotated[str | None, Header(min_length=1, max_length=128)] = None,
) -> DocumentOut:
    document = Document(
        document_id=uuid4().hex, retrieved_at=datetime.now(UTC), **payload.model_dump()
    )
    fingerprint = hashlib.sha256(payload.model_dump_json().encode("utf-8")).hexdigest()
    stored, created = await repository.add(document, idempotency_key, fingerprint)
    response.status_code = 201 if created else 200
    response.headers["Location"] = f"/v1/documents/{stored.document_id}"
    return DocumentOut.from_document(stored)


@router.get("", summary="List documents", responses=problem_responses(422, 500, 502, 503))
async def list_documents(
    repository: Repository,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentPage:
    documents, total = await repository.page(limit, offset)
    items = [DocumentOut.from_document(document) for document in documents]
    return DocumentPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/{document_id}", summary="Get a document", responses=problem_responses(404, 422, 500))
async def get_document(document_id: str, repository: Repository) -> DocumentOut:
    document = await repository.get(document_id)
    if document is None:
        raise NotFoundError("document not found")
    return DocumentOut.from_document(document)
