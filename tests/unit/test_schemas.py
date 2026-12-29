from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from pharmasignal.data.schemas import Document, Source

def make_document(text: str = "  Patient developed a rash.  ") -> Document:
    return Document(
        document_id="d1", source=Source.MANUAL, text=text, retrieved_at=datetime.now(UTC)
    )

def test_text_is_preserved_exactly() -> None:
    assert make_document().text == "  Patient developed a rash.  "

def test_blank_text_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make_document(text="   ")

def test_document_is_immutable() -> None:
    document = make_document()

    with pytest.raises(ValidationError):
        setattr(document, "text", "changed")
        