from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import httpx2
import pytest

from pharmasignal.core.errors import ExternalServiceError
from pharmasignal.data.connectors.base import HttpFetcher, RateLimiter, RawCache
from pharmasignal.data.connectors.openfda import fetch_labels
from pharmasignal.data.connectors.pubmed import parse_articles

Handler = Callable[[httpx2.Request], httpx2.Response]
URL = "https://api.fda.gov/drug/label.json"


def make_fetcher(
    handler: Handler, sleeps: list[float] | None = None, cache: RawCache | None = None
) -> HttpFetcher:
    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    record = [] if sleeps is None else sleeps
    return HttpFetcher(client, "test", RateLimiter(0), cache, max_attempts=3, sleep=record.append)


def test_retries_and_honours_retry_after() -> None:
    responses = [httpx2.Response(429, headers={"retry-after": "2"}), httpx2.Response(200)]
    sleeps: list[float] = []

    page = make_fetcher(lambda _: responses.pop(0), sleeps).get(URL)

    assert page is not None
    assert sleeps == [2.0]


@pytest.mark.parametrize(("status", "calls", "retryable"), [(400, 1, False), (503, 3, True)])
def test_only_transient_errors_are_retried(status: int, calls: int, retryable: bool) -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(status)

    with pytest.raises(ExternalServiceError) as error:
        make_fetcher(handler).get(URL)

    assert (len(seen), error.value.retryable) == (calls, retryable)


def test_cache_avoids_second_call_and_hides_key(tmp_path: Path) -> None:
    calls: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return httpx2.Response(200, text="ok")

    fetcher = make_fetcher(handler, cache=RawCache(tmp_path, timedelta(hours=1)))
    fetcher.get(URL, {"api_key": "private-key"})
    fetcher.get(URL, {"api_key": "private-key"})

    assert len(calls) == 1
    assert all("private-key" not in path.read_text() for path in tmp_path.iterdir())


def test_openfda_follows_next_link() -> None:
    link = f'<{URL}?search_after=x>; rel="next"'
    responses = [
        httpx2.Response(200, json={"results": [{"set_id": "a"}]}, headers={"link": link}),
        httpx2.Response(200, json={"results": [{"set_id": "b"}]}),
    ]

    result = fetch_labels(make_fetcher(lambda _: responses.pop(0)), "q", max_records=10)

    assert [record["set_id"] for record in result.records] == ["a", "b"]
    assert result.complete


def test_openfda_404_means_no_matches() -> None:
    result = fetch_labels(make_fetcher(lambda _: httpx2.Response(404)), "q", max_records=10)

    assert result.records == []
    assert result.complete


def test_pubmed_xml_keeps_inline_markup_text() -> None:
    xml = """<PubmedArticleSet><PubmedArticle><MedlineCitation>
    <PMID>1</PMID><Article><ArticleTitle>T</ArticleTitle><Abstract>
    <AbstractText Label="RESULTS">A <i>severe</i> rash.</AbstractText>
    </Abstract></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"""

    assert parse_articles(xml) == [
        {"pmid": "1", "title": "T", "abstract": "RESULTS: A severe rash."}
    ]


def test_rate_limiter_waits_between_calls() -> None:
    sleeps: list[float] = []
    limiter = RateLimiter(1.0, clock=lambda: 100.0, sleep=sleeps.append)

    limiter.wait()
    limiter.wait()

    assert sleeps == [1.0]
