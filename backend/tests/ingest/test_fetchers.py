from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.ingest.cache import RawCache
from app.ingest.fetchers import RequestsFetcher


def _fetcher(tmp_path, handler, sleeps):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return RequestsFetcher(
        cache=RawCache(tmp_path),
        source="transfermarkt",
        user_agent="FlightScout/test",
        min_delay=3.0,
        max_delay=6.0,
        client=client,
        sleep=lambda s: sleeps.append(s),
        now=lambda: "2026-07-06T00:00:00Z",
        rng=lambda: 0.0,
    )


def test_fetch_hits_network_on_miss_and_caches(tmp_path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        return httpx.Response(200, content=b"PAYLOAD")

    sleeps: list[float] = []
    f = _fetcher(tmp_path, handler, sleeps)
    got = f.fetch("https://tm/x")
    assert got.content == b"PAYLOAD"
    assert got.status == 200
    assert len(calls) == 1
    assert sleeps == [3.0]  # min_delay + rng()*(max-min) with rng()=0


def test_second_fetch_is_cache_hit_no_network_no_sleep(tmp_path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        return httpx.Response(200, content=b"PAYLOAD")

    sleeps: list[float] = []
    f = _fetcher(tmp_path, handler, sleeps)
    f.fetch("https://tm/x")
    f.fetch("https://tm/x")
    assert len(calls) == 1  # only the first hit the network
    assert sleeps == [3.0]  # only the first slept


def test_sends_user_agent(tmp_path) -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(200, content=b"OK")

    f = _fetcher(tmp_path, handler, [])
    f.fetch("https://tm/x")
    assert seen["ua"] == "FlightScout/test"


def test_retries_on_transient_error_then_succeeds(tmp_path) -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(503, content=b"busy")
        return httpx.Response(200, content=b"OK")

    f = _fetcher(tmp_path, handler, [])
    got = f.fetch("https://tm/x")
    assert got.status == 200
    assert attempts["n"] == 2


def test_raises_after_exhausting_retries(tmp_path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, content=b"busy")

    f = _fetcher(tmp_path, handler, [])
    with pytest.raises(RuntimeError):
        f.fetch("https://tm/x")


def test_default_now_produces_iso_timestamp(tmp_path) -> None:
    from datetime import datetime

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"OK")

    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    f = RequestsFetcher(
        cache=RawCache(tmp_path),
        source="transfermarkt",
        user_agent="FlightScout/test",
        min_delay=0.0,
        max_delay=0.0,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=lambda s: None,
        # now is intentionally NOT injected: exercises _default_now
    )
    got = f.fetch("https://tm/now-path")
    # must be a valid ISO 8601 timestamp, not a crash
    datetime.fromisoformat(got.fetched_at)


def test_created_client_follows_redirects(tmp_path) -> None:
    # White-box: the internally-created client must follow redirects (TM redirects a lot).
    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    f = RequestsFetcher(
        cache=RawCache(tmp_path),
        source="transfermarkt",
        user_agent="FlightScout/test",
        min_delay=0.0,
        max_delay=0.0,
    )
    assert f._client.follow_redirects is True


def test_non_success_status_raises_and_is_not_cached(tmp_path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        return httpx.Response(404, content=b"not found")

    f = _fetcher(tmp_path, handler, [])
    with pytest.raises(RuntimeError):
        f.fetch("https://tm/missing")
    # not cached: a second fetch hits the network again rather than returning a stored 404
    with pytest.raises(RuntimeError):
        f.fetch("https://tm/missing")
    assert len(calls) == 2


def test_retry_sleeps_before_each_attempt(tmp_path) -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(503, content=b"busy")
        return httpx.Response(200, content=b"OK")

    sleeps: list[float] = []
    f = _fetcher(tmp_path, handler, sleeps)
    f.fetch("https://tm/x")
    assert len(sleeps) == 2  # politeness delay applied before BOTH attempts


def test_transport_error_is_retried_then_succeeds(tmp_path) -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise httpx.ConnectError("boom")
        return httpx.Response(200, content=b"OK")

    f = _fetcher(tmp_path, handler, [])
    got = f.fetch("https://tm/x")
    assert got.status == 200
    assert attempts["n"] == 2


def test_transport_error_every_attempt_surfaces_underlying_error_in_message(tmp_path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("[WinError 10054] connection reset")

    f = _fetcher(tmp_path, handler, [])
    with pytest.raises(RuntimeError) as exc_info:
        f.fetch("https://tm/x")
    message = str(exc_info.value)
    assert "[WinError 10054] connection reset" in message  # real error, not just "None"
    assert "ConnectError" in message


def test_stale_cache_entry_is_refetched(tmp_path) -> None:
    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    cache = RawCache(tmp_path)
    old = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    cache.set("tm", "http://x", b"OLD", 200, old)

    calls: list[str] = []

    class _Client:
        headers: dict = {}

        def get(self, url: str):
            calls.append(url)

            class _R:
                status_code = 200
                content = b"NEW"

            return _R()

    f = RequestsFetcher(
        cache, "tm", "UA", 0.0, 0.0, client=_Client(),
        sleep=lambda _s: None, cache_max_age_seconds=60.0,
    )
    assert f.fetch("http://x").content == b"NEW"  # 2h old > 60s -> re-fetch
    assert calls == ["http://x"]


def test_fresh_cache_entry_is_served(tmp_path) -> None:
    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    cache = RawCache(tmp_path)
    cache.set("tm", "http://x", b"OLD", 200, datetime.now(UTC).isoformat())

    class _Client:
        headers: dict = {}

        def get(self, url: str):  # must never be called
            raise AssertionError("should not fetch")

    f = RequestsFetcher(
        cache, "tm", "UA", 0.0, 0.0, client=_Client(),
        sleep=lambda _s: None, cache_max_age_seconds=3600.0,
    )
    assert f.fetch("http://x").content == b"OLD"


def test_no_max_age_serves_any_cached_entry(tmp_path) -> None:
    from app.ingest.cache import RawCache
    from app.ingest.fetchers import RequestsFetcher

    cache = RawCache(tmp_path)
    old = (datetime.now(UTC) - timedelta(days=999)).isoformat()
    cache.set("tm", "http://x", b"OLD", 200, old)

    class _Client:
        headers: dict = {}

        def get(self, url: str):
            raise AssertionError("should not fetch")

    f = RequestsFetcher(cache, "tm", "UA", 0.0, 0.0, client=_Client(), sleep=lambda _s: None)
    assert f.fetch("http://x").content == b"OLD"  # cache_max_age_seconds default None
