"""CurlCffiFetcher: same Fetcher protocol as RequestsFetcher, but transports via curl_cffi's
Chrome-impersonated TLS fingerprint (Transfermarkt's Cloudflare edge blocks the plain httpx JA3)."""

from datetime import UTC, datetime, timedelta

import pytest
from curl_cffi.requests.exceptions import RequestException

from app.ingest.cache import RawCache
from app.ingest.fetchers import CurlCffiFetcher


class _FakeResponse:
    def __init__(self, status_code: int, content: bytes) -> None:
        self.status_code = status_code
        self.content = content


class _FakeSession:
    """Fake curl_cffi session: `.get(url)` delegates to a handler that returns a
    _FakeResponse or raises."""

    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[str] = []

    def get(self, url: str):
        self.calls.append(url)
        return self._handler(url)


def _fetcher(tmp_path, handler, sleeps, **kwargs):
    session = _FakeSession(handler)
    return CurlCffiFetcher(
        cache=RawCache(tmp_path),
        source="transfermarkt",
        min_delay=3.0,
        max_delay=6.0,
        session=session,
        sleep=lambda s: sleeps.append(s),
        now=lambda: "2026-07-06T00:00:00Z",
        rng=lambda: 0.0,
        **kwargs,
    ), session


def test_fetch_hits_network_on_miss_and_caches(tmp_path) -> None:
    def handler(url):
        return _FakeResponse(200, b"PAYLOAD")

    sleeps: list[float] = []
    f, session = _fetcher(tmp_path, handler, sleeps)
    got = f.fetch("https://tm/x")
    assert got.content == b"PAYLOAD"
    assert got.status == 200
    assert len(session.calls) == 1
    assert sleeps == [3.0]  # min_delay + rng()*(max-min) with rng()=0, attempt 0 -> no backoff


def test_fresh_cache_hit_never_calls_session(tmp_path) -> None:
    cache = RawCache(tmp_path)
    cache.set("transfermarkt", "http://x", b"OLD", 200, datetime.now(UTC).isoformat())

    def handler(url):
        raise AssertionError("should not fetch: fresh cache hit must short-circuit")

    sleeps: list[float] = []
    f, session = _fetcher(tmp_path, handler, sleeps, cache_max_age_seconds=3600.0)
    got = f.fetch("http://x")
    assert got.content == b"OLD"
    assert session.calls == []
    assert sleeps == []


def test_stale_cache_entry_is_refetched(tmp_path) -> None:
    cache = RawCache(tmp_path)
    old = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    cache.set("transfermarkt", "http://x", b"OLD", 200, old)

    def handler(url):
        return _FakeResponse(200, b"NEW")

    sleeps: list[float] = []
    f, session = _fetcher(tmp_path, handler, sleeps, cache_max_age_seconds=60.0)
    got = f.fetch("http://x")
    assert got.content == b"NEW"  # 2h old > 60s -> re-fetch
    assert session.calls == ["http://x"]


def test_non_success_status_raises_and_is_not_cached(tmp_path) -> None:
    def handler(url):
        return _FakeResponse(404, b"not found")

    sleeps: list[float] = []
    f, session = _fetcher(tmp_path, handler, sleeps)
    with pytest.raises(RuntimeError, match="404"):
        f.fetch("https://tm/missing")
    with pytest.raises(RuntimeError, match="404"):
        f.fetch("https://tm/missing")
    assert len(session.calls) == 2  # not cached: second call hits the network again


def test_retries_on_transient_status_then_succeeds(tmp_path) -> None:
    attempts = {"n": 0}

    def handler(url):
        attempts["n"] += 1
        if attempts["n"] == 1:
            return _FakeResponse(502, b"bad gateway")
        return _FakeResponse(200, b"OK")

    sleeps: list[float] = []
    f, session = _fetcher(tmp_path, handler, sleeps)
    got = f.fetch("https://tm/x")
    assert got.status == 200
    assert attempts["n"] == 2


def test_transport_error_every_attempt_raises_with_underlying_error_repr(tmp_path) -> None:
    def handler(url):
        raise RequestException("connection reset [WinError 10054]")

    sleeps: list[float] = []
    f, session = _fetcher(tmp_path, handler, sleeps)
    with pytest.raises(RuntimeError) as exc_info:
        f.fetch("https://tm/x")
    message = str(exc_info.value)
    assert "connection reset [WinError 10054]" in message  # real error surfaced, not just None
    assert "RequestException" in message
    assert len(session.calls) == 3  # exhausted _MAX_ATTEMPTS


def test_escalating_backoff_grows_with_each_retry(tmp_path) -> None:
    def handler(url):
        return _FakeResponse(503, b"busy")

    sleeps: list[float] = []
    f, session = _fetcher(tmp_path, handler, sleeps)
    with pytest.raises(RuntimeError):
        f.fetch("https://tm/x")
    # attempt 0: 3.0 + 0*3.0 = 3.0; attempt 1: 3.0 + 1*3.0 = 6.0; attempt 2: 3.0 + 2*3.0 = 9.0
    assert sleeps == [3.0, 6.0, 9.0]


def test_default_session_is_chrome_impersonated_curl_cffi_session(tmp_path) -> None:
    from curl_cffi.requests import Session as CurlSession

    f = CurlCffiFetcher(
        cache=RawCache(tmp_path),
        source="transfermarkt",
        min_delay=0.0,
        max_delay=0.0,
        sleep=lambda _s: None,
    )
    assert isinstance(f._session, CurlSession)
