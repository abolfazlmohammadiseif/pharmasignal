"""Contract check against responses recorded from the real APIs."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pharmasignal.data.connectors.openfda import label_to_document
from pharmasignal.data.connectors.pubmed import article_to_document, parse_articles

RECORDED = Path(__file__).parents[1] / "fixtures" / "recorded"


def test_recorded_openfda_response() -> None:
    path = RECORDED / "openfda_label.json"
    if not path.exists():
        pytest.skip("not recorded yet")
    records = json.loads(path.read_text(encoding="utf-8"))["results"]

    assert label_to_document(records[0], datetime.now(UTC)).text


def test_recorded_pubmed_response() -> None:
    path = RECORDED / "pubmed_efetch.xml"
    if not path.exists():
        pytest.skip("not recorded (kept out of Git)")
    articles = parse_articles(path.read_text(encoding="utf-8"))

    assert article_to_document(articles[0], datetime.now(UTC)).text
