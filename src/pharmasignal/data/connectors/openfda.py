"""openFDA drug label connector."""

import json
from datetime import date, datetime
from typing import Any

from pharmasignal.core.errors import ExternalServiceError
from pharmasignal.data.connectors.base import FetchResult, HttpFetcher
from pharmasignal.data.schemas import Document, DrugLabel, Source

HOST = "https://api.fda.gov/"
LABEL_URL = f"{HOST}drug/label.json"
SECTIONS = (
    "boxed_warning",
    "indications_and_usage",
    "warnings_and_cautions",
    "warnings",
    "adverse_reactions",
    "drug_interactions",
)


def fetch_labels(
    fetcher: HttpFetcher,
    query: str,
    *,
    max_records: int,
    since: date | None = None,
    api_key: str | None = None,
) -> FetchResult:
    search = f"({query})"
    if since:
        search += f" AND effective_time:[{since:%Y%m%d} TO 99991231]"
    params: dict[str, str] | None = {"search": search, "limit": str(min(max_records, 100))}
    auth = (api_key, "") if api_key else None  # keeps the key out of URLs

    records: list[dict[str, Any]] = []
    url: str | None = LABEL_URL
    while url and len(records) < max_records:
        page = fetcher.get(url, params, auth=auth)
        if page is None:
            url = None
            break
        records.extend(json.loads(page.body).get("results", []))
        url, params = page.next_url, None
        if url and not url.startswith(HOST):
            raise ExternalServiceError("openfda", "unexpected host in next link")

    complete = url is None and len(records) <= max_records
    return FetchResult(records=records[:max_records], complete=complete)


def _first(values: list[str] | None) -> str:
    return values[0] if values else ""


def parse_label(raw: dict[str, Any]) -> DrugLabel:
    names = raw.get("openfda", {})
    return DrugLabel.model_validate(
        {
            "set_id": raw.get("set_id", ""),
            "version": raw.get("version"),
            "drug_name": _first(names.get("brand_name")) or _first(names.get("generic_name")),
            "sections": [
                {"name": name, "text": "\n".join(raw[name])} for name in SECTIONS if raw.get(name)
            ],
        }
    )


def label_to_document(raw: dict[str, Any], retrieved_at: datetime) -> Document:
    label = parse_label(raw)
    return Document(
        document_id=f"openfda-{label.set_id}",
        source=Source.OPENFDA,
        title=label.drug_name,
        text="\n\n".join(f"{section.name}\n{section.text}" for section in label.sections),
        retrieved_at=retrieved_at,
    )
