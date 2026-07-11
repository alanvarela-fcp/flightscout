"""Polite HTTP transport. Read-through the raw cache; delay + retry only on real hits."""

import random
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol

import httpx
from curl_cffi import requests as curl_requests
from curl_cffi.requests.exceptions import RequestException

from app.ingest.cache import CachedResponse, RawCache

_MAX_ATTEMPTS = 3
_TRANSIENT_STATUS = {429, 500, 502, 503, 504}


def _default_now() -> str:
    return datetime.now(UTC).isoformat()


class Fetcher(Protocol):
    def fetch(self, url: str) -> CachedResponse: ...


class RequestsFetcher:
    def __init__(
        self,
        cache: RawCache,
        source: str,
        user_agent: str,
        min_delay: float,
        max_delay: float,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], str] = _default_now,
        rng: Callable[[], float] = random.random,
        cache_max_age_seconds: float | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._cache = cache
        self._source = source
        self._min_delay = min_delay
        self._max_delay = max_delay
        self._client = client or httpx.Client(
            headers={"User-Agent": user_agent}, follow_redirects=True
        )
        if client is not None:
            client.headers["User-Agent"] = user_agent
        self._sleep = sleep
        self._now = now
        self._rng = rng
        self._cache_max_age_seconds = cache_max_age_seconds
        self._clock = clock

    def _is_fresh(self, cached: CachedResponse) -> bool:
        if self._cache_max_age_seconds is None:
            return True
        try:
            fetched = datetime.fromisoformat(cached.fetched_at)
        except ValueError:
            return False
        return (self._clock() - fetched).total_seconds() <= self._cache_max_age_seconds

    def fetch(self, url: str) -> CachedResponse:
        cached = self._cache.get(self._source, url)
        if cached is not None and self._is_fresh(cached):
            return cached
        last_status: int | None = None
        last_error: Exception | None = None
        response: httpx.Response | None = None
        for _ in range(_MAX_ATTEMPTS):
            self._sleep(self._min_delay + self._rng() * (self._max_delay - self._min_delay))
            try:
                response = self._client.get(url)
            except httpx.TransportError as exc:
                last_status = None
                last_error = exc
                continue
            last_status = response.status_code
            if last_status not in _TRANSIENT_STATUS:
                break
        else:
            raise RuntimeError(
                f"{self._source} fetch failed for {url}: "
                f"exhausted retries (last status {last_status}, last error {last_error!r})"
            )
        assert response is not None  # loop broke on a real response
        if not (200 <= last_status < 300):
            raise RuntimeError(f"{self._source} fetch for {url}: non-success HTTP {last_status}")
        fetched_at = self._now()
        self._cache.set(self._source, url, response.content, last_status, fetched_at)
        return CachedResponse(
            content=response.content,
            url=url,
            fetched_at=fetched_at,
            status=last_status,
            source=self._source,
        )


class CurlCffiFetcher:
    """Same Fetcher protocol as RequestsFetcher, but transports via curl_cffi's
    Chrome-impersonated TLS fingerprint. Transfermarkt's Cloudflare edge drops plain httpx
    at the JA3 fingerprint level once a scrape's volume flags the source IP (intermittent
    502 / TCP RST); a real Chrome TLS handshake is not blocked. Also applies an escalating
    backoff on retries so a flagged IP gets a growing cooldown rather than a flat 3-6s delay.
    """

    def __init__(
        self,
        cache: RawCache,
        source: str,
        min_delay: float,
        max_delay: float,
        impersonate: str = "chrome",
        session: curl_requests.Session | None = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], str] = _default_now,
        rng: Callable[[], float] = random.random,
        cache_max_age_seconds: float | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._cache = cache
        self._source = source
        self._min_delay = min_delay
        self._max_delay = max_delay
        self._session = session or curl_requests.Session(impersonate=impersonate)
        self._sleep = sleep
        self._now = now
        self._rng = rng
        self._cache_max_age_seconds = cache_max_age_seconds
        self._clock = clock

    def _is_fresh(self, cached: CachedResponse) -> bool:
        if self._cache_max_age_seconds is None:
            return True
        try:
            fetched = datetime.fromisoformat(cached.fetched_at)
        except ValueError:
            return False
        return (self._clock() - fetched).total_seconds() <= self._cache_max_age_seconds

    def fetch(self, url: str) -> CachedResponse:
        cached = self._cache.get(self._source, url)
        if cached is not None and self._is_fresh(cached):
            return cached
        last_status: int | None = None
        last_error: Exception | None = None
        response: curl_requests.Response | None = None
        for attempt in range(_MAX_ATTEMPTS):
            # politeness delay + escalating backoff: a flagged IP gets a growing cooldown
            # on each retry (attempt 0 -> +0, attempt 1 -> +min_delay, attempt 2 -> +2*min_delay)
            self._sleep(
                self._min_delay
                + self._rng() * (self._max_delay - self._min_delay)
                + attempt * self._min_delay
            )
            try:
                response = self._session.get(url)
            except RequestException as exc:
                last_status = None
                last_error = exc
                continue
            last_status = response.status_code
            if last_status not in _TRANSIENT_STATUS:
                break
        else:
            raise RuntimeError(
                f"{self._source} fetch failed for {url}: "
                f"exhausted retries (last status {last_status}, last error {last_error!r})"
            )
        assert response is not None  # loop broke on a real response
        if not (200 <= last_status < 300):
            raise RuntimeError(f"{self._source} fetch for {url}: non-success HTTP {last_status}")
        fetched_at = self._now()
        self._cache.set(self._source, url, response.content, last_status, fetched_at)
        return CachedResponse(
            content=response.content,
            url=url,
            fetched_at=fetched_at,
            status=last_status,
            source=self._source,
        )
