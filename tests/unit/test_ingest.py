import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2

from pharmasignal.core.config import Settings
from pharmasignal.data.connectors.base import FetchResult, HttpFetcher, RateLimiter
from pharmasignal.data.ingest import IngestReport, ingest, run

NOW = datetime(2027, 1, 2, tzinfo=UTC)


def label(set_id: str, text: str = "Nausea and rash were reported.") -> dict[str, Any]:
    return {
        "set_id": set_id,
        "version": "1",
        "openfda": {"generic_name": ["EXAMPLE"]},
        "adverse_reactions": [text],
    }


def do(root: Path, *records: dict[str, Any]) -> IngestReport:
    result = FetchResult(records=list(records), complete=True)
    return ingest("openfda", "q", result, root, now=NOW)


def test_rerun_creates_no_duplicates(tmp_path: Path) -> None:
    store = tmp_path / "processed" / "openfda.jsonl"
    first = do(tmp_path, label("a"))
    before = store.read_bytes()

    second = do(tmp_path, label("a"))

    assert (first.new, second.new, second.unchanged, second.total_stored) == (1, 0, 1, 1)
    assert store.read_bytes() == before


def test_invalid_record_is_quarantined_with_reason(tmp_path: Path) -> None:
    report = do(tmp_path, label("a"), {"set_id": "broken"})

    assert (report.valid, report.rejected) == (1, 1)
    row = json.loads((tmp_path / "quarantine" / "openfda.jsonl").read_text())
    assert row["source_key"] == "broken"
    assert row["reason"]


def test_changed_text_is_an_update(tmp_path: Path) -> None:
    do(tmp_path, label("a"))

    report = do(tmp_path, label("a", "Headache was also reported often."))

    assert (report.new, report.updated, report.total_stored) == (0, 1, 1)


def test_same_text_under_another_id_is_a_duplicate(tmp_path: Path) -> None:
    do(tmp_path, label("a"))

    report = do(tmp_path, label("b"))

    assert (report.duplicates, report.total_stored) == (1, 1)


def test_watermark_moves_only_after_a_complete_fetch(tmp_path: Path) -> None:
    body = {"results": [label("a"), label("b", "Another long adverse reaction.")]}
    transport = httpx2.MockTransport(lambda _: httpx2.Response(200, json=body))
    fetcher = HttpFetcher(httpx2.Client(transport=transport), "openfda", RateLimiter(0))
    settings = Settings.model_construct(openfda_api_key=None)
    state = tmp_path / "state" / "watermarks.json"

    run("openfda", "q", fetcher, tmp_path, settings, max_records=1, clock=lambda: NOW)
    assert not state.exists()

    run("openfda", "q", fetcher, tmp_path, settings, max_records=5, clock=lambda: NOW)
    assert json.loads(state.read_text()) == {"openfda:q": "2027-01-02"}
