from app.config import Settings


def test_default_database_url_points_to_local_flightscout_db() -> None:
    s = Settings(_env_file=None)
    assert (
        s.database_url == "postgresql+psycopg://flightscout:flightscout@localhost:5432/flightscout"
    )


def test_gemini_key_is_optional_and_blank_means_none() -> None:
    s = Settings(_env_file=None, gemini_api_key="")
    assert s.gemini_api_key is None


def test_cache_dir_defaults_under_repo_data() -> None:
    s = Settings(_env_file=None)
    assert s.cache_dir.parts[-2:] == ("data", "cache")


def test_scraper_politeness_defaults() -> None:
    s = Settings(_env_file=None)
    assert s.request_min_delay_seconds == 3.0
    assert s.request_max_delay_seconds == 6.0
    assert s.fbref_request_delay_seconds == 7.0
    assert "FlightScout" in s.scraper_user_agent


def test_fbref_settings_defaults() -> None:
    s = Settings(_env_file=None)
    assert s.fbref_base_url == "https://fbref.com"
    assert s.chrome_headless is True
    assert s.chrome_binary_path is None


def test_db_connect_timeout_default() -> None:
    s = Settings(_env_file=None)
    assert s.db_connect_timeout_seconds == 5


def test_entity_thresholds_present() -> None:
    from app.config import settings

    assert settings.entity_auto_threshold == 0.90
    assert settings.entity_review_threshold == 0.70
    assert settings.entity_method == "name_birth_year_v1"
