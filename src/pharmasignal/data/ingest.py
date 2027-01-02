"""Idempotent ingestion job.

Run: python -m pharmasignal.data.ingest --source openfda --query '...'
"""

import argparse
import json
import logging
import sys
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

import httpx2
from pydantic import BaseModel

from pharmasignal.core.config import Settings, load_settings
from pharmasignal.core.errors import PharmaSignalError
from pharmasignal.core.logging import configure_logging
from pharmasignal.data.connectors.base import FetchResult, HttpFetcher, RateLimiter, RawCache
from pharmasignal.data.connectors.openfda import fetch_labels, label_to_document
from pharmasignal.data.connectors.pubmed import article_to_document, fetch_articles
from pharmasignal.data.quality import deduplicate, length_stats, validate_records
from pharmasignal.data.schemas import Document

logger = logging.getLogger("pharmasignal.ingest")
SourceName = Literal["openfda", "pubmed"]
Row = dict[str, Any]


class IngestReport(BaseModel):
    run_id: str
    source: SourceName
    query: str
    complete: bool
    fetched: int
    valid: int
    rejected: int
    duplicates: int
    new: int
    updated: int
    unchanged: int
    total_stored: int
    text_length: dict[str, float]


def _read_jsonl(path: Path, key: str) -> dict[str, Row]:
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line)
    return {row[key]: row for row in rows}


def _write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)  # readers see the old or the new file, never half of one


def _write_jsonl(path: Path, rows: dict[str, Row]) -> None:
    lines = (json.dumps(rows[key], ensure_ascii=False) for key in sorted(rows))
    _write_atomic(path, "".join(f"{line}\n" for line in lines))


def ingest(
    source: SourceName, query: str, result: FetchResult, root: Path, *, now: datetime
) -> IngestReport:
    run_id = uuid4().hex
    key_field = "set_id" if source == "openfda" else "pmid"
    convert = label_to_document if source == "openfda" else article_to_document

    def source_key(raw: Row) -> str:
        return str(raw.get(key_field, "unknown"))

    def to_document(raw: Row) -> Document:
        return convert(raw, now)

    store_path = root / "processed" / f"{source}.jsonl"
    store = _read_jsonl(store_path, "document_id")
    documents, invalid = validate_records(result.records, source_key, to_document)
    known = {row["content_sha256"]: document_id for document_id, row in store.items()}
    unique, duplicates = deduplicate(documents, known)

    new = updated = unchanged = 0
    for document in unique:
        old = store.get(document.document_id)
        if old and (old["content_sha256"], old["title"]) == (
            document.content_sha256,
            document.title,
        ):
            unchanged += 1  # keep the old row, including its lineage
            continue
        new += old is None
        updated += old is not None
        store[document.document_id] = {
            **document.model_dump(mode="json"),
            "content_sha256": document.content_sha256,
            "run_id": run_id,
        }
    _write_jsonl(store_path, store)

    quarantine_path = root / "quarantine" / f"{source}.jsonl"
    quarantine = _read_jsonl(quarantine_path, "source_key")
    quarantine.update({item.source_key: item.model_dump() for item in [*invalid, *duplicates]})
    _write_jsonl(quarantine_path, quarantine)

    report = IngestReport(
        run_id=run_id,
        source=source,
        query=query,
        complete=result.complete,
        fetched=len(result.records),
        valid=len(documents),
        rejected=len(invalid),
        duplicates=len(duplicates),
        new=new,
        updated=updated,
        unchanged=unchanged,
        total_stored=len(store),
        text_length=length_stats([row["text"] for row in store.values()]),
    )
    _write_atomic(root / "reports" / f"{source}.json", report.model_dump_json(indent=2))
    return report


def run(
    source: SourceName,
    query: str,
    fetcher: HttpFetcher,
    root: Path,
    settings: Settings,
    *,
    max_records: int = 50,
    incremental: bool = False,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> IngestReport:
    state_path = root / "state" / "watermarks.json"
    state: dict[str, str] = (
        json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    )
    key = f"{source}:{query}"
    since = date.fromisoformat(state[key]) if incremental and key in state else None
    started = clock()

    if source == "openfda":
        secret = settings.openfda_api_key
        result = fetch_labels(
            fetcher,
            query,
            max_records=max_records,
            since=since,
            api_key=secret.get_secret_value() if secret else None,
        )
    else:
        secret = settings.ncbi_api_key
        result = fetch_articles(
            fetcher,
            query,
            max_records=max_records,
            since=since,
            api_key=secret.get_secret_value() if secret else None,
            email=settings.ncbi_email,
        )

    report = ingest(source, query, result, root, now=started)
    if report.complete:  # a truncated run must not skip data next time
        state[key] = started.date().isoformat()
        _write_atomic(state_path, json.dumps(state, indent=2))
    logger.info("ingestion finished", extra={"run_id": report.run_id, "new": report.new})
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest public drug data.")
    parser.add_argument("--source", choices=["openfda", "pubmed"], required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--max", type=int, default=50, dest="max_records")
    parser.add_argument("--incremental", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="ignore the raw cache")
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
        configure_logging(settings.log_level)
        logging.getLogger("httpx2").setLevel(logging.WARNING)  # it logs full URLs
        fast = args.source == "pubmed" and settings.ncbi_api_key is not None
        interval = 0.11 if fast else 0.34
        ttl = timedelta(0) if args.refresh else timedelta(hours=24)
        with httpx2.Client(timeout=20) as client:
            fetcher = HttpFetcher(
                client,
                args.source,
                RateLimiter(interval),
                RawCache(args.root / "raw" / args.source, ttl),
            )
            report = run(
                args.source,
                args.query,
                fetcher,
                args.root,
                settings,
                max_records=args.max_records,
                incremental=args.incremental,
            )
    except PharmaSignalError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(report.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
