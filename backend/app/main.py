"""FlightScout API entrypoint."""

from fastapi import FastAPI
from sqlalchemy import text

from app.db import engine

app = FastAPI(title="FlightScout API", version="0.1.0")


def _db_status() -> str:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        return "unreachable"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "db": _db_status()}
