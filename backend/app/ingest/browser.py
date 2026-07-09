"""Undetected-Chrome transport for Cloudflare-protected pages (FBref).

Implements the same Fetcher protocol as RequestsFetcher and reuses RawCache, so the
FBref adapter is transport-agnostic. The real browser (SeleniumBrowser) is injected as a
`page_fetch` callable, keeping BrowserFetcher unit-testable without Chrome.
"""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from app.ingest.cache import CachedResponse, RawCache

# Substrings that mark a Cloudflare interstitial rather than the real page.
_CHALLENGE_MARKERS = (
    "just a moment",
    "checking your browser",
    "cf-challenge",
    "cf-browser-verification",
    "attention required",
    "enable javascript and cookies",
)


def _default_now() -> str:
    return datetime.now(UTC).isoformat()


def _looks_like_challenge(html: str) -> bool:
    lowered = html.lower()
    return any(marker in lowered for marker in _CHALLENGE_MARKERS)


class SeleniumBrowser:
    """Lazily-created undetected-Chrome driver. Not unit-tested (needs real Chrome)."""

    def __init__(self, headless: bool = True, binary_location: str | None = None) -> None:
        self._headless = headless
        self._binary_location = binary_location
        self._driver = None

    def _ensure_driver(self) -> Any:
        if self._driver is None:
            from seleniumbase import Driver

            kwargs: dict = {"uc": True, "headless": self._headless}
            if self._binary_location:
                kwargs["binary_location"] = self._binary_location
            self._driver = Driver(**kwargs)
        return self._driver

    def get_html(self, url: str) -> str:
        driver = self._ensure_driver()
        driver.get(url)
        return driver.page_source

    def close(self) -> None:
        if self._driver is not None:
            self._driver.quit()
            self._driver = None


class BrowserFetcher:
    def __init__(
        self,
        cache: RawCache,
        source: str,
        delay: float,
        page_fetch: Callable[[str], str],
        is_challenge: Callable[[str], bool] = _looks_like_challenge,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], str] = _default_now,
        max_attempts: int = 3,
        cache_max_age_seconds: float | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._cache = cache
        self._source = source
        self._delay = delay
        self._page_fetch = page_fetch
        self._is_challenge = is_challenge
        self._sleep = sleep
        self._now = now
        self._max_attempts = max_attempts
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
        for attempt in range(self._max_attempts):
            self._sleep(self._delay)
            html = self._page_fetch(url)
            if not self._is_challenge(html):
                content = html.encode("utf-8")
                fetched_at = self._now()
                self._cache.set(self._source, url, content, 200, fetched_at)
                return CachedResponse(
                    content=content,
                    url=url,
                    fetched_at=fetched_at,
                    status=200,
                    source=self._source,
                )
            self._sleep(self._delay * (attempt + 1))  # escalating backoff before retry
        raise RuntimeError(
            f"{self._source}: Cloudflare challenge did not clear for {url} "
            f"after {self._max_attempts} attempts"
        )
