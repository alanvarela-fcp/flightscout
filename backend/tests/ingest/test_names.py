import pytest

from app.ingest.names import normalize_name


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Bernardo Silva", "bernardo silva"),
        ("Bernardo  Silva", "bernardo silva"),  # collapse whitespace
        ("Rúben Dias", "ruben dias"),  # diacritics transliterated
        ("Odysseas Vlachodimos", "odysseas vlachodimos"),
        ("Silva, Bernardo", "bernardo silva"),  # "Last, First" reorder
        ("O'Brien", "obrien"),  # apostrophe stripped, no split
        ("Kevin De Bruyne", "kevin de bruyne"),
        ("Cristiano Ronaldo dos Santos", "cristiano ronaldo dos santos"),
        ("N'Golo Kanté", "ngolo kante"),
        ("  João   ", "joao"),
        ("", ""),
        (None, ""),
        ("Jr., Vinícius", "vinicius jr"),  # comma reorder + diacritics + dot strip
    ],
)
def test_normalize_name(raw, expected) -> None:
    assert normalize_name(raw) == expected
