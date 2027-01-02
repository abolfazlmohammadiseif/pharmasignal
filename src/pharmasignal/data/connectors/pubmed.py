"""PubMed E-utilities connector: esearch for IDs, then efetch for XML."""

import json
from datetime import date, datetime
from typing import Any
from xml.etree.ElementTree import Element

from defusedxml.ElementTree import fromstring

from pharmasignal.data.connectors.base import FetchResult, HttpFetcher
from pharmasignal.data.schemas import Document, Source

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
BATCH = 100


def _text(node: Element | None) -> str:
    return "" if node is None else "".join(node.itertext()).strip()


def parse_articles(xml: str) -> list[dict[str, Any]]:
    articles = []
    for article in fromstring(xml).findall("PubmedArticle"):
        parts = []
        for node in article.findall(".//Abstract/AbstractText"):
            label = node.get("Label")
            parts.append(f"{label}: {_text(node)}" if label else _text(node))
        articles.append(
            {
                "pmid": _text(article.find("MedlineCitation/PMID")),
                "title": _text(article.find(".//ArticleTitle")),
                "abstract": "\n".join(parts),
            }
        )
    return articles


def fetch_articles(
    fetcher: HttpFetcher,
    query: str,
    *,
    max_records: int,
    since: date | None = None,
    api_key: str | None = None,
    email: str | None = None,
) -> FetchResult:
    common = {"db": "pubmed", "tool": "pharmasignal"}
    if api_key:
        common["api_key"] = api_key
    if email:
        common["email"] = email

    search = {**common, "term": query, "retmode": "json", "retmax": str(max_records)}
    if since:
        search.update(datetype="edat", mindate=f"{since:%Y/%m/%d}", maxdate="3000")
    page = fetcher.get(f"{BASE_URL}/esearch.fcgi", search)
    if page is None:
        return FetchResult(records=[], complete=True)

    result = json.loads(page.body)["esearchresult"]
    ids: list[str] = result.get("idlist", [])
    records: list[dict[str, Any]] = []
    for start in range(0, len(ids), BATCH):
        batch = {**common, "id": ",".join(ids[start : start + BATCH]), "retmode": "xml"}
        fetched = fetcher.get(f"{BASE_URL}/efetch.fcgi", batch)
        if fetched is not None:
            records.extend(parse_articles(fetched.body))
    return FetchResult(records=records, complete=int(result.get("count", 0)) <= len(ids))


def article_to_document(raw: dict[str, Any], retrieved_at: datetime) -> Document:
    return Document(
        document_id=f"pubmed-{raw.get('pmid', '')}",
        source=Source.PUBMED,
        title=raw.get("title") or None,
        text=raw.get("abstract", ""),
        retrieved_at=retrieved_at,
    )
