import pytest

from app.ingest.browser import BrowserFetcher, _looks_like_challenge
from app.ingest.cache import RawCache

GOOD = "<html><body><table id='stats_standard'></table></body></html>"
CHALLENGE = (
    "<html><head><title>Just a moment...</title></head>"
    "<body>Checking your browser</body></html>"
)


def _fetcher(tmp_path, pages, sleeps):
    """pages: a callable url->html (a fake driver). sleeps records sleep durations."""
    return BrowserFetcher(
        cache=RawCache(tmp_path),
        source="fbref",
        delay=7.0,
        page_fetch=pages,
        sleep=lambda s: sleeps.append(s),
        now=lambda: "2026-07-06T00:00:00Z",
        max_attempts=3,
    )


def test_detects_cloudflare_challenge() -> None:
    assert _looks_like_challenge(CHALLENGE) is True
    assert _looks_like_challenge(GOOD) is False


def test_fetch_returns_and_caches_good_page(tmp_path) -> None:
    calls = []

    def pages(url):
        calls.append(url)
        return GOOD

    sleeps: list[float] = []
    f = _fetcher(tmp_path, pages, sleeps)
    got = f.fetch("https://fbref/x")
    assert got.content == GOOD.encode("utf-8")
    assert got.status == 200
    assert got.source == "fbref"
    assert len(calls) == 1
    assert sleeps[0] == 7.0  # politeness delay before the fetch


def test_second_fetch_is_cache_hit(tmp_path) -> None:
    calls = []

    def pages(url):
        calls.append(url)
        return GOOD

    f = _fetcher(tmp_path, pages, [])
    f.fetch("https://fbref/x")
    f.fetch("https://fbref/x")
    assert len(calls) == 1  # second served from cache, browser not called


def test_retries_past_challenge_then_succeeds(tmp_path) -> None:
    seq = [CHALLENGE, GOOD]

    def pages(url):
        return seq.pop(0)

    got = _fetcher(tmp_path, pages, []).fetch("https://fbref/x")
    assert got.content == GOOD.encode("utf-8")


def test_raises_when_challenge_never_clears(tmp_path) -> None:
    def pages(url):
        return CHALLENGE

    with pytest.raises(RuntimeError):
        _fetcher(tmp_path, pages, []).fetch("https://fbref/x")


def test_default_now_is_utc_iso_timestamp() -> None:
    from datetime import datetime

    from app.ingest.browser import _default_now

    parsed = datetime.fromisoformat(_default_now())
    assert parsed.tzinfo is not None
    assert parsed.utcoffset().total_seconds() == 0


def test_stale_cache_entry_is_refetched(tmp_path) -> None:
    from datetime import UTC, datetime, timedelta

    cache = RawCache(tmp_path)
    old = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    cache.set("fbref", "https://fbref/x", b"OLD", 200, old)

    calls: list[str] = []

    def pages(url):
        calls.append(url)
        return GOOD

    f = BrowserFetcher(
        cache=cache,
        source="fbref",
        delay=0.0,
        page_fetch=pages,
        sleep=lambda _s: None,
        cache_max_age_seconds=60.0,
    )
    got = f.fetch("https://fbref/x")
    assert got.content == GOOD.encode("utf-8")  # 2h old > 60s -> re-fetch
    assert calls == ["https://fbref/x"]
