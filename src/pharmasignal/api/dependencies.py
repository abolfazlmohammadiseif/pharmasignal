"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, Request

from pharmasignal.data.repository import DocumentRepository


def get_repository(request: Request) -> DocumentRepository:
    repository: DocumentRepository = request.app.state.repository
    return repository


Repository = Annotated[DocumentRepository, Depends(get_repository)]
