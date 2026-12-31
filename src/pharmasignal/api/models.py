"""HTTP contract, kept separate from domain models."""

from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from pharmasignal.data.schemas import Document, NonBlank, Source


class DocumentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Source
    text: NonBlank = Field(max_length=100_000)
    title: str | None = Field(default=None, max_length=500)


class DocumentOut(BaseModel):
    document_id: str
    source: Source
    title: str | None
    text: str
    retrieved_at: AwareDatetime
    content_sha256: str

    @classmethod
    def from_document(cls, document: Document) -> Self:
        return cls(**document.model_dump(), content_sha256=document.content_sha256)


class DocumentPage(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int
