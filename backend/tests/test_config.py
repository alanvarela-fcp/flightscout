from app.config import Settings


def test_default_database_url_points_to_local_flightscout_db() -> None:
    s = Settings(_env_file=None)
    assert (
        s.database_url == "postgresql+psycopg://flightscout:flightscout@localhost:5432/flightscout"
    )


def test_gemini_key_is_optional_and_blank_means_none() -> None:
    s = Settings(_env_file=None, gemini_api_key="")
    assert s.gemini_api_key is None
