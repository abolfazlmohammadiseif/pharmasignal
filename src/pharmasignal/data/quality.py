"""Data contract: validate, deduplicate and describe."""

from collections.abc import Callable
from typing import Any

import polars as pl
from pydantic import BaseModel, ValidationError

from pharmasignal.data.schemas import Document

MIN_TEXT = 20
MAX_TEXT = 500_000


class Rejection(BaseModel):
    source_key: str
    reason: str
    raw: dict[str, Any]


def validate_records(
    records: list[dict[str, Any]],
    source_key: Callable[[dict[str, Any]], str],
    to_document: Callable[[dict[str, Any]], Document],
) -> tuple[list[Document], list[Rejection]]:
    valid: list[Document] = []
    rejected: list[Rejection] = []
    for raw in records:
        try:
            document = to_document(raw)
        except ValidationError as exc:
            reason = "; ".join(
                f"{'.'.join(map(str, error['loc']))}: {error['msg']}"
                for error in exc.errors(include_input=False, include_url=False)
            )
        except TypeError:
            reason = "unexpected field type"
        else:
            if MIN_TEXT <= len(document.text) <= MAX_TEXT:
                valid.append(document)
                continue
            reason = "text length out of range"
        rejected.append(Rejection(source_key=source_key(raw), reason=reason, raw=raw))
    return valid, rejected


def deduplicate(
    documents: list[Document], known_hashes: dict[str, str]
) -> tuple[list[Document], list[Rejection]]:
    """Keep one document per ID; reject the same text under another ID."""
    owners = dict(known_hashes)  # content hash -> document_id
    unique: dict[str, Document] = {}
    duplicates: list[Rejection] = []
    for document in documents:
        owner = owners.setdefault(document.content_sha256, document.document_id)
        if owner != document.document_id:
            duplicates.append(
                Rejection(
                    source_key=document.document_id,
                    reason=f"duplicate content of {owner}",
                    raw={},
                )
            )
        else:
            unique[document.document_id] = document
    return list(unique.values()), duplicates


def length_stats(texts: list[str]) -> dict[str, float]:
    if not texts:
        return {}
    frame = pl.DataFrame({"length": [len(text) for text in texts]})
    stats = frame.select(
        pl.col("length").min().alias("min"),
        pl.col("length").median().alias("median"),
        pl.col("length").max().alias("max"),
    )
    return {name: float(value) for name, value in stats.row(0, named=True).items()}
