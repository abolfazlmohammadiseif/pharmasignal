"""Polite HTTP fetching: rate limit, retry with jitter and a raw response cache."""

import hashlib
import random
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
from pydantic import AwareDatetime, BaseModel

from pharmasignal.core.errors import ExternalServiceError

RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


class Page(BaseModel):
    url: str
    body: str
    next_url: str | None = None
    fetched_at: AwareDatetime


class FetchResult(BaseModel):
    records: list[dict[str, Any]]
    complete: bool  # False when max_records cut the result short


class RateLimiter:
    def __init__(
        self,
        min_interval: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._min_interval = min_interval
        self._clock = clock
        self._sleep = sleep
        self._last: float | None = None

    def wait(self) -> None:
        if self._last is not None:
            delay = self._last + self._min_interval - self._clock()
            if delay > 0:
                self._sleep(delay)
        self._last = self._clock()


class RawCache:
    def __init__(self, directory: Path, ttl: timedelta = timedelta(hours=24)) -> None:
        self._directory = directory
        self._ttl = ttl

    def _path(self, url: str) -> Path:
        return self._directory / f"{hashlib.sha256(url.encode()).hexdigest()}.json"

    def get(self, url: str) -> Page | None:
        path = self._path(url)
        if not path.exists():
            return None
        page = Page.model_validate_json(path.read_text(encoding="utf-8"))
        return page if datetime.now(UTC) - page.fetched_at < self._ttl else None

    def put(self, page: Page) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        self._path(page.url).write_text(page.model_dump_json(), encoding="utf-8")


def _retry_after(response: httpx2.Response) -> float:
    value = response.headers.get("retry-after", "")
    return min(float(value), 60.0) if value.isdigit() else 0.0


class HttpFetcher:
    def __init__(
        self,
        client: httpx2.Client,
        service: str,
        limiter: RateLimiter,
        cache: RawCache | None = None,
        max_attempts: int = 4,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[float, float], float] = random.uniform,
    ) -> None:
        self._client = client
        self._service = service
        self._limiter = limiter
        self._cache = cache
        self._max_attempts = max_attempts
        self._sleep = sleep
        self._jitter = jitter

    def get(
        self,
        url: str,
        params: Mapping[str, str] | None = None,
        *,
        auth: tuple[str, str] | None = None,
    ) -> Page | None:
        """Return the page, or None for 404 (openFDA uses it for 'no matches')."""
        request = self._client.build_request("GET", url, params=params or None)
        safe_url = str(request.url.copy_remove_param("api_key"))  # never store keys
        if self._cache and (cached := self._cache.get(safe_url)):
            return cached

        reason = "unknown error"
        for attempt in range(1, self._max_attempts + 1):
            self._limiter.wait()
            retry_after = 0.0
            try:
                response = (
                    self._client.send(request, auth=auth) if auth else self._client.send(request)
                )
            except httpx2.TransportError:
                reason = "transport error"
            else:
                if response.status_code == 404:
                    return None
                if response.is_success:
                    page = Page(
                        url=safe_url,
                        body=response.text,
                        next_url=response.links.get("next", {}).get("url"),
                        fetched_at=datetime.now(UTC),
                    )
                    if self._cache:
                        self._cache.put(page)
                    return page
                reason = f"HTTP {response.status_code}"  # the URL is left out on purpose
                if response.status_code not in RETRY_STATUSES:
                    raise ExternalServiceError(self._service, reason)
                retry_after = _retry_after(response)

            if attempt < self._max_attempts:
                backoff = self._jitter(0.0, min(30.0, 2.0 ** (attempt - 1)))
                self._sleep(max(backoff, retry_after))

        raise ExternalServiceError(
            self._service,
            f"gave up after {self._max_attempts} attempts: {reason}",
            retryable=True,
        )
