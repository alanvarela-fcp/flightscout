from fastapi.testclient import TestClient
from sqlalchemy import create_engine


def test_health_returns_ok_with_db_status_field() -> None:
    from app.main import app

    response = TestClient(app).get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["db"] in {"ok", "unreachable"}


def test_health_reports_unreachable_db(monkeypatch) -> None:
    import app.main as main

    dead_engine = create_engine(
        "postgresql+psycopg://x:x@localhost:1/x",
        connect_args={"connect_timeout": 1},
    )
    monkeypatch.setattr(main, "engine", dead_engine)
    body = TestClient(main.app).get("/health").json()
    assert body["db"] == "unreachable"


def test_engine_configured_with_connect_timeout() -> None:
    from app.config import settings
    from app.db import CONNECT_ARGS

    assert CONNECT_ARGS["connect_timeout"] == settings.db_connect_timeout_seconds
