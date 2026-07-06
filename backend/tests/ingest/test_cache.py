from app.ingest.cache import RawCache


def test_miss_returns_none(tmp_path) -> None:
    cache = RawCache(tmp_path)
    assert cache.get("fbref", "https://x/y") is None


def test_set_then_get_roundtrips(tmp_path) -> None:
    cache = RawCache(tmp_path)
    cache.set("fbref", "https://x/y", b"<html>hi</html>", 200, "2026-07-06T00:00:00Z")
    got = cache.get("fbref", "https://x/y")
    assert got is not None
    assert got.content == b"<html>hi</html>"
    assert got.url == "https://x/y"
    assert got.status == 200
    assert got.source == "fbref"
    assert got.fetched_at == "2026-07-06T00:00:00Z"


def test_distinct_urls_do_not_collide(tmp_path) -> None:
    cache = RawCache(tmp_path)
    cache.set("fbref", "https://x/a", b"AAA", 200, "t")
    cache.set("fbref", "https://x/b", b"BBB", 200, "t")
    assert cache.get("fbref", "https://x/a").content == b"AAA"
    assert cache.get("fbref", "https://x/b").content == b"BBB"


def test_sources_are_isolated(tmp_path) -> None:
    cache = RawCache(tmp_path)
    cache.set("fbref", "https://x/y", b"F", 200, "t")
    assert cache.get("transfermarkt", "https://x/y") is None
