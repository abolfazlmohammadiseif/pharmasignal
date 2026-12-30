"""Domain models shared between layers."""

import hashlib
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return value  # unchanged: stripping would break evidence offsets


NonBlank = Annotated[str, AfterValidator(_not_blank)]


class Source(StrEnum):
    OPENFDA = "openfda"
    PUBMED = "pubmed"
    ADE_CORPUS = "ade_corpus_v2"
    MANUAL = "manual"


class Seriousness(StrEnum):
    SERIOUS = "serious"
    NON_SERIOUS = "non_serious"
    UNKNOWN = "unknown"


class DomainModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Document(DomainModel):
    document_id: NonBlank
    source: Source
    text: NonBlank
    title: str | None = None
    retrieved_at: AwareDatetime

    @property
    def content_sha256(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


class LabelSection(DomainModel):
    name: NonBlank
    text: NonBlank


class DrugLabel(DomainModel):
    set_id: NonBlank
    version: int = Field(ge=1)
    drug_name: NonBlank
    sections: tuple[LabelSection, ...]  # tuple: frozen does not freeze a list


class AEReport(DomainModel):
    report_id: NonBlank
    document_id: NonBlank
    drug: NonBlank
    reaction: NonBlank
    evidence: NonBlank
    seriousness: Seriousness = Seriousness.UNKNOWN
