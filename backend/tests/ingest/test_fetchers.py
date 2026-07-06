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
