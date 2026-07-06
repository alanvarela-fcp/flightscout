# FlightScout Phase 0 (Skeleton) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the FlightScout monorepo skeleton — repo structure, Dockerized PostgreSQL 16, Alembic baseline, Makefile, README — verified end-to-end (`make db-up` → `make migrate` → `make dev` → `/health` returns `db: ok`; `make test` and `make lint` green).

**Architecture:** Monorepo per BRIEF §4: `backend/` (Python 3.11, FastAPI, SQLAlchemy 2 + Alembic, Typer CLI) + `frontend/` (deferred to Phase 5, placeholder README only) + root-level `docker-compose.yml`, `Makefile`, `README.md`. The backend is managed with `uv` (already installed on the machine); Postgres runs in Docker with a named volume and healthcheck. A `/health` endpoint that pings the DB makes the whole skeleton verifiable with one curl.

**Tech Stack:** Python 3.11 (pinned via uv), FastAPI, SQLAlchemy ≥2.0, Alembic, psycopg 3, pydantic-settings, Typer, pytest, httpx, ruff, PostgreSQL 16 (Docker Compose), GNU Make.

## Global Constraints

- Budget €0 — no paid APIs, no paid proxies, no cloud. Everything runs locally.
- Python 3.11+ with type hints throughout; `ruff` for linting.
- PostgreSQL 16 via Docker Compose (optional pgAdmin).
- Monorepo layout exactly as BRIEF §4 (`backend/app/{api,ingest,scoring,backtest,llm,models}`, `backend/cli.py`, `backend/tests/`, `frontend/`, `docker-compose.yml`, `Makefile`, `README.md`).
- Private GitHub repo; Conventional Commits.
- CLI-first data ops (ingest/refresh/score/backtest are CLI commands, not UI-triggered).
- No auth, no cron/schedulers, no ML, no goalkeepers in v1. Do not build placeholders for non-goals.
- `make test` must pass locally; no CI pipeline in v1.
- LLM key lives in `.env` (`GEMINI_API_KEY`), optional — everything degrades gracefully without it.
- README setup in <10 steps.

## Machine facts (verified 2026-07-06)

- Windows 11 Home; PowerShell 5.1 primary, Git Bash available.
- Present: git 2.53, Python 3.14 (default) **and 3.11** (via `py` launcher), node 24, npm 11, **uv 0.11.11**.
- Missing: **Docker Desktop**, **GNU Make**, gh CLI → Task 0 installs them (user action, needs admin).
- Repo location: decided with the user before execution (default assumed below: `<repo>`; adjust paths if another location was chosen). Source folder holding the BRIEF/CLAUDE.md/this plan: `<brief-source-folder>\`.

---

### Task 0: Install missing prerequisites (USER ACTION — needs admin)

**Files:** none.

**Interfaces:**
- Consumes: nothing.
- Produces: working `docker compose` and `make` commands, required by Tasks 4, 5, 8, 9.

- [ ] **Step 1: Install Docker Desktop**

Run (elevated PowerShell):
```powershell
winget install -e --id Docker.DockerDesktop
```
Then launch Docker Desktop once, accept the license, and let it enable the WSL2 backend. A logout/login or reboot may be required.

- [ ] **Step 2: Verify Docker**

Run: `docker compose version`
Expected: `Docker Compose version v2.x.x`

- [ ] **Step 3: Install GNU Make**

Run:
```powershell
winget install -e --id ezwinports.make
```
Open a NEW terminal afterwards so PATH refreshes.

- [ ] **Step 4: Verify make**

Run: `make --version`
Expected: `GNU Make 4.4.x` (or newer)

- [ ] **Step 5 (optional): GitHub CLI for the private remote (Task 9)**

Run:
```powershell
winget install -e --id GitHub.cli
gh auth login
```
If skipped, Task 9 falls back to manual repo creation on github.com.

---

### Task 1: Bootstrap repository at the chosen location

**Files:**
- Create: `<repo>/` (new folder, e.g. `<repo>`)
- Create: `<repo>/.gitignore`
- Create: `<repo>/docs/BRIEF.md` (copy of `flightscout_claude_code_prompt.md`)
- Create: `<repo>/CLAUDE.md` (copy from the source folder)
- Create: `<repo>/docs/superpowers/plans/2026-07-06-flightscout-phase-0-skeleton.md` (this file)
- Create: `<repo>/frontend/README.md`

**Interfaces:**
- Consumes: files in `<brief-source-folder>\`.
- Produces: a git repository on branch `main` that every later task commits into.

- [ ] **Step 1: Create folder tree and copy project docs**

Run (PowerShell; adjust `$repo` if another location was chosen):
```powershell
$src = '<brief-source-folder>'
$repo = '<repo>'
New-Item -ItemType Directory -Force "$repo\docs\superpowers\plans" | Out-Null
New-Item -ItemType Directory -Force "$repo\frontend" | Out-Null
Copy-Item "$src\flightscout_claude_code_prompt.md" "$repo\docs\BRIEF.md"
Copy-Item "$src\CLAUDE.md" "$repo\CLAUDE.md"
Copy-Item "$src\docs\superpowers\plans\2026-07-06-flightscout-phase-0-skeleton.md" "$repo\docs\superpowers\plans\"
```

- [ ] **Step 2: Write `.gitignore`**

`<repo>/.gitignore`:
```gitignore
# Python
__pycache__/
*.pyc
.venv/
.pytest_cache/
.ruff_cache/
htmlcov/

# Environment
.env

# Node (Phase 5)
node_modules/
dist/

# OS / editor
.DS_Store
Thumbs.db
```

- [ ] **Step 3: Write `frontend/README.md`**

```markdown
# FlightScout frontend

Scaffolded in Phase 5: React + Vite + TypeScript + TailwindCSS + Recharts, UI in pt-PT
with all strings in a single i18n dictionary. Until then the backend API is the product.
```

- [ ] **Step 4: Update the `Current state` section of `<repo>/CLAUDE.md`**

Replace the whole `## Current state` section body with:
```markdown
- **Phase 0 in progress.** Repo bootstrapped at its final location; BRIEF lives at `docs/BRIEF.md`.
- Phase 0 plan: `docs/superpowers/plans/2026-07-06-flightscout-phase-0-skeleton.md`.
```

- [ ] **Step 5: Initialize git and commit**

```bash
cd "<repo>"
git init -b main
git add .
git commit -m "chore: bootstrap flightscout repository with brief, claude.md and phase 0 plan"
```
Expected: `git log --oneline` shows exactly 1 commit.

---

### Task 2: Backend package skeleton with uv, ruff and pytest

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/.python-version` (via `uv python pin`)
- Create: `backend/conftest.py`
- Create: `backend/app/__init__.py`, `backend/app/api/__init__.py`, `backend/app/ingest/__init__.py`, `backend/app/scoring/__init__.py`, `backend/app/backtest/__init__.py`, `backend/app/llm/__init__.py`, `backend/app/models/__init__.py`
- Create: `backend/tests/__init__.py`, `backend/tests/fixtures/.gitkeep`

**Interfaces:**
- Consumes: git repo from Task 1; uv 0.11+ on PATH; Python 3.11 via `py` launcher.
- Produces: importable `app` package; `uv run <cmd>` working inside `backend/`; ruff + pytest configured. All later backend tasks run commands from `backend/`.

- [ ] **Step 1: Write `backend/pyproject.toml`**

```toml
[project]
name = "flightscout-backend"
version = "0.1.0"
description = "FlightScout backend - football talent identification and backtesting"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "sqlalchemy>=2.0",
    "alembic>=1.13",
    "psycopg[binary]>=3.2",
    "pydantic-settings>=2.4",
    "typer>=0.12",
]

[dependency-groups]
dev = [
    "pytest>=8",
    "httpx>=0.27",
    "ruff>=0.6",
]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 2: Create the package tree**

Run (PowerShell, from repo root):
```powershell
foreach ($p in 'app','app\api','app\ingest','app\scoring','app\backtest','app\llm','app\models','tests') {
  New-Item -ItemType Directory -Force "backend\$p" | Out-Null
  New-Item -ItemType File -Force "backend\$p\__init__.py" | Out-Null
}
New-Item -ItemType Directory -Force "backend\tests\fixtures" | Out-Null
New-Item -ItemType File "backend\tests\fixtures\.gitkeep" | Out-Null
New-Item -ItemType File "backend\conftest.py" | Out-Null
```
(`conftest.py` stays empty; it anchors pytest's rootdir so `app` and `cli` are importable in tests.)

- [ ] **Step 3: Pin Python 3.11 and create the environment**

Run (from `backend/`):
```bash
uv python pin 3.11
uv sync
```
Expected: `.venv` created, `uv.lock` written, dependencies + dev group installed.

- [ ] **Step 4: Verify import, lint and empty test run**

Run (from `backend/`):
```bash
uv run python --version        # Expected: Python 3.11.x
uv run python -c "import app; print('ok')"   # Expected: ok
uv run ruff check .            # Expected: All checks passed!
uv run pytest -q               # Expected: exit code 5 (no tests collected) - fine for now
```

- [ ] **Step 5: Commit**

```bash
git add backend
git commit -m "chore: scaffold backend package layout with uv, ruff and pytest"
```

---

### Task 3: Typed settings loaded from .env (TDD)

**Files:**
- Create: `backend/tests/test_config.py`
- Create: `backend/app/config.py`
- Create: `.env.example` (repo root)

**Interfaces:**
- Consumes: package tree from Task 2.
- Produces: `app.config.Settings` (pydantic-settings model) and module-level `app.config.settings` with fields `database_url: str` and `gemini_api_key: str | None`. Tasks 5 and 6 import `settings`.

- [ ] **Step 1: Write the failing test**

`backend/tests/test_config.py`:
```python
from app.config import Settings


def test_default_database_url_points_to_local_flightscout_db() -> None:
    s = Settings(_env_file=None)
    assert s.database_url == "postgresql+psycopg://flightscout:flightscout@localhost:5432/flightscout"


def test_gemini_key_is_optional_and_blank_means_none() -> None:
    s = Settings(_env_file=None, gemini_api_key="")
    assert s.gemini_api_key is None
```

- [ ] **Step 2: Run test to verify it fails**

Run (from `backend/`): `uv run pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.config'`

- [ ] **Step 3: Write the implementation**

`backend/app/config.py`:
```python
"""Application settings. Single source of truth for environment configuration."""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> app -> backend -> repo root
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://flightscout:flightscout@localhost:5432/flightscout"
    gemini_api_key: str | None = None

    @field_validator("gemini_api_key", mode="before")
    @classmethod
    def _blank_is_none(cls, v: str | None) -> str | None:
        return v or None


settings = Settings()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_config.py -v`
Expected: 2 passed

- [ ] **Step 5: Write `.env.example` at the repo root**

```dotenv
# PostgreSQL (read by docker-compose; keep DATABASE_URL below in sync)
POSTGRES_USER=flightscout
POSTGRES_PASSWORD=flightscout
POSTGRES_DB=flightscout
POSTGRES_PORT=5432

# Backend
DATABASE_URL=postgresql+psycopg://flightscout:flightscout@localhost:5432/flightscout

# LLM (optional - features degrade gracefully without it)
GEMINI_API_KEY=
```

- [ ] **Step 6: Lint and commit**

```bash
uv run ruff check .
git add backend/app/config.py backend/tests/test_config.py .env.example
git commit -m "feat: add typed settings with .env loading and blank-key normalization"
```

---

### Task 4: PostgreSQL 16 via Docker Compose

**Files:**
- Create: `docker-compose.yml` (repo root)
- Create: `.env` (repo root, copied from `.env.example`, never committed)

**Interfaces:**
- Consumes: `.env.example` from Task 3; Docker Desktop from Task 0.
- Produces: service `db` (Postgres 16, named volume `pgdata`, healthcheck) reachable at `localhost:${POSTGRES_PORT:-5432}`; optional `pgadmin` behind compose profile `admin`. Tasks 5, 6, 9 assume `docker compose up -d db` works.

- [ ] **Step 1: Write `docker-compose.yml`**

```yaml
services:
  db:
    image: postgres:16-alpine
    container_name: flightscout-db
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-flightscout}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-flightscout}
      POSTGRES_DB: ${POSTGRES_DB:-flightscout}
    ports:
      - "${POSTGRES_PORT:-5432}:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-flightscout} -d ${POSTGRES_DB:-flightscout}"]
      interval: 5s
      timeout: 3s
      retries: 10

  pgadmin:
    image: dpage/pgadmin4:latest
    profiles: ["admin"]
    environment:
      PGADMIN_DEFAULT_EMAIL: admin@flightscout.local
      PGADMIN_DEFAULT_PASSWORD: admin
    ports:
      - "5050:80"
    depends_on:
      - db

volumes:
  pgdata:
```

- [ ] **Step 2: Create `.env` from the example**

Run (PowerShell, repo root): `Copy-Item .env.example .env`

- [ ] **Step 3: Start and verify health**

Run:
```bash
docker compose up -d db
docker compose ps
```
Expected: `flightscout-db` with status `Up ... (healthy)` (give it ~15 s).

- [ ] **Step 4: Verify SQL round-trip**

Run: `docker compose exec db psql -U flightscout -d flightscout -c "SELECT 1;"`
Expected output contains a row with `1`.

- [ ] **Step 5: Commit**

```bash
git add docker-compose.yml
git commit -m "feat: add postgres 16 docker compose with healthcheck and optional pgadmin"
```

---

### Task 5: SQLAlchemy engine + Alembic baseline migration

**Files:**
- Create: `backend/app/models/base.py`
- Create: `backend/app/db.py`
- Create: `backend/alembic.ini`, `backend/alembic/` (via `alembic init`), then modify `backend/alembic/env.py`
- Create: `backend/alembic/versions/<rev>_baseline.py` (via `alembic revision`)

**Interfaces:**
- Consumes: `app.config.settings.database_url` (Task 3); running `db` container (Task 4).
- Produces: `app.models.base.Base` (DeclarativeBase) — ALL future models inherit from it; `app.db.engine` and `app.db.SessionLocal`; working `alembic upgrade head`. Task 6 imports `app.db.engine`.

- [ ] **Step 1: Write `backend/app/models/base.py`**

```python
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all FlightScout models."""
```

- [ ] **Step 2: Write `backend/app/db.py`**

```python
"""Engine and session factory. Import `engine`/`SessionLocal` from here only."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
```

- [ ] **Step 3: Initialize Alembic**

Run (from `backend/`): `uv run alembic init alembic`
Expected: creates `alembic.ini`, `alembic/env.py`, `alembic/versions/`.

- [ ] **Step 4: Wire Alembic to app settings**

In `backend/alembic/env.py`, after the existing `config = context.config` line, add:
```python
from app.config import settings
from app.models.base import Base

config.set_main_option("sqlalchemy.url", settings.database_url)
```
and replace `target_metadata = None` with:
```python
target_metadata = Base.metadata
```
(`alembic.ini` keeps its placeholder `sqlalchemy.url`; the runtime value always comes from settings. The template's `prepend_sys_path = .` line makes `app` importable — do not remove it.)

- [ ] **Step 5: Create the empty baseline revision and apply it**

Run (from `backend/`, with the db container up):
```bash
uv run alembic revision -m "baseline"
uv run alembic upgrade head
uv run alembic current
```
Expected: `alembic current` prints one revision id followed by `(head)`.

- [ ] **Step 6: Verify the version table exists in Postgres**

Run (repo root): `docker compose exec db psql -U flightscout -d flightscout -c "\dt"`
Expected: table list contains `alembic_version`.

- [ ] **Step 7: Lint and commit**

```bash
uv run ruff check .
git add backend/app/models/base.py backend/app/db.py backend/alembic.ini backend/alembic
git commit -m "feat: add sqlalchemy engine and alembic baseline migration"
```

---

### Task 6: FastAPI app with DB-aware /health endpoint (TDD)

**Files:**
- Create: `backend/tests/test_health.py`
- Create: `backend/app/main.py`

**Interfaces:**
- Consumes: `app.db.engine` (Task 5).
- Produces: ASGI app `app.main:app` (FastAPI) with `GET /health` returning `{"status": "ok", "db": "ok" | "unreachable"}`. The Makefile `dev` target (Task 8) serves exactly `app.main:app`.

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_health.py`:
```python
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
```
(The first test passes whether or not Docker is running — `db` may be `"ok"` or `"unreachable"` — so `make test` never depends on the container.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_health.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.main'`

- [ ] **Step 3: Write the implementation**

`backend/app/main.py`:
```python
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
```

Note: `_db_status` must read the module-global `engine` (as written above) so the monkeypatch in test 2 takes effect.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_health.py -v`
Expected: 2 passed

- [ ] **Step 5: Manual end-to-end check (db container up)**

Run (from `backend/`): `uv run uvicorn app.main:app --port 8000`
Then in another terminal: `curl http://localhost:8000/health`
Expected: `{"status":"ok","db":"ok"}` — stop uvicorn with Ctrl+C afterwards.

- [ ] **Step 6: Lint and commit**

```bash
uv run ruff check .
git add backend/app/main.py backend/tests/test_health.py
git commit -m "feat: add fastapi app with db-aware health endpoint"
```

---

### Task 7: Typer CLI skeleton with v1 command signatures (TDD)

**Files:**
- Create: `backend/tests/test_cli.py`
- Create: `backend/cli.py`

**Interfaces:**
- Consumes: package tree from Task 2 (nothing else — commands are stubs by design; Phase 0 delivers the *interface*, later phases the behavior).
- Produces: `cli.app` (Typer app) with commands `ingest`, `refresh`, `score --as-of`, `backtest --cutoff --profile`, each exiting with code 2 and a "Phase N" message until implemented. The Makefile data-ops targets (Task 8) call `python cli.py <command>`.

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_cli.py`:
```python
from typer.testing import CliRunner

from cli import app

runner = CliRunner()


def test_score_accepts_as_of_and_reports_phase_2() -> None:
    result = runner.invoke(app, ["score", "--as-of", "2023-07-01"])
    assert result.exit_code == 2
    assert "Phase 2" in result.output


def test_ingest_reports_phase_1() -> None:
    result = runner.invoke(app, ["ingest"])
    assert result.exit_code == 2
    assert "Phase 1" in result.output


def test_backtest_has_cutoff_default() -> None:
    result = runner.invoke(app, ["backtest"])
    assert result.exit_code == 2
    assert "Phase 3" in result.output
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'cli'`

- [ ] **Step 3: Write the implementation**

`backend/cli.py`:
```python
"""FlightScout CLI - data operations entrypoint (ingest, refresh, score, backtest)."""

import typer

app = typer.Typer(help="FlightScout data operations", no_args_is_help=True)


def _not_implemented(phase: str) -> None:
    typer.echo(f"Not implemented yet - arrives in {phase}.")
    raise typer.Exit(code=2)


@app.command()
def ingest(
    leagues: str = typer.Option("all", help="Comma-separated league codes, or 'all'"),
    seasons: str = typer.Option("2017-2026", help="Season range, e.g. 2017-2026"),
) -> None:
    """Scrape FBref + Transfermarkt into the DB (Phase 1)."""
    _not_implemented("Phase 1")


@app.command()
def refresh() -> None:
    """Re-scrape the current season and create a new dated snapshot (Phase 1)."""
    _not_implemented("Phase 1")


@app.command()
def score(
    as_of: str = typer.Option(..., "--as-of", help="Cutoff date YYYY-MM-DD"),
    profile: str = typer.Option("equilibrado", help="Scoring profile name"),
) -> None:
    """Compute player scores as of a cutoff date (Phase 2)."""
    _not_implemented("Phase 2")


@app.command()
def backtest(
    cutoff: str = typer.Option("2023-07-01", help="Cutoff date YYYY-MM-DD"),
    profile: str = typer.Option("equilibrado", help="Scoring profile name"),
) -> None:
    """Run a point-in-time backtest (Phase 3)."""
    _not_implemented("Phase 3")


if __name__ == "__main__":
    app()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_cli.py -v`
Expected: 3 passed

- [ ] **Step 5: Lint and commit**

```bash
uv run ruff check .
git add backend/cli.py backend/tests/test_cli.py
git commit -m "feat: add typer cli skeleton with v1 command signatures"
```

---

### Task 8: Makefile

**Files:**
- Create: `Makefile` (repo root)

**Interfaces:**
- Consumes: docker compose service `db` (Task 4), backend commands from Tasks 2–7.
- Produces: targets `help`, `setup`, `db-up`, `db-down`, `db-logs`, `migrate`, `dev`, `test`, `lint`, `ingest`, `refresh`, `score`, `backtest` — the project's canonical entrypoints from here on.

- [ ] **Step 1: Write `Makefile`**

IMPORTANT: recipe lines must be indented with TABs, not spaces. Run make from Git Bash (or any shell after Task 0's ezwinports install).

```makefile
AS_OF ?= 2023-07-01

.DEFAULT_GOAL := help

.PHONY: help setup db-up db-down db-logs migrate dev test lint ingest refresh score backtest

help:
	@echo "FlightScout targets:"
	@echo "  make setup     - install backend deps (uv sync)"
	@echo "  make db-up     - start PostgreSQL (Docker)"
	@echo "  make db-down   - stop containers (data kept)"
	@echo "  make db-logs   - tail Postgres logs"
	@echo "  make migrate   - apply Alembic migrations"
	@echo "  make dev       - run backend API on :8000 (frontend arrives in Phase 5)"
	@echo "  make test      - run backend tests"
	@echo "  make lint      - ruff check + format check"
	@echo "  make ingest    - scrape data into DB (Phase 1)"
	@echo "  make refresh   - new snapshot of current season (Phase 1)"
	@echo "  make score     - score players as-of a date (Phase 2), e.g. make score AS_OF=2023-07-01"
	@echo "  make backtest  - run backtest (Phase 3)"

setup:
	cd backend && uv sync

db-up:
	docker compose up -d db

db-down:
	docker compose down

db-logs:
	docker compose logs -f db

migrate:
	cd backend && uv run alembic upgrade head

dev:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

test:
	cd backend && uv run pytest -q

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .

ingest:
	cd backend && uv run python cli.py ingest

refresh:
	cd backend && uv run python cli.py refresh

score:
	cd backend && uv run python cli.py score --as-of $(AS_OF)

backtest:
	cd backend && uv run python cli.py backtest
```

- [ ] **Step 2: Normalize formatting so `make lint` passes**

Run (from `backend/`): `uv run ruff format .`
Expected: reformats 0+ files; re-run `uv run ruff check .` → All checks passed!

- [ ] **Step 3: Verify targets**

Run (repo root, in Git Bash):
```bash
make help      # Expected: the target list above
make test      # Expected: all tests pass (7 passed)
make lint      # Expected: All checks passed! + "N files already formatted"
make score     # Expected: "Not implemented yet - arrives in Phase 2." and exit code 2
```

- [ ] **Step 4: Commit**

```bash
git add Makefile backend
git commit -m "feat: add makefile with setup, db, dev, test and data-ops targets"
```

---

### Task 9: README, state update and (optional) private GitHub remote

**Files:**
- Create: `README.md` (repo root)
- Modify: `CLAUDE.md` (Current state section)

**Interfaces:**
- Consumes: everything above.
- Produces: documented, reproducible setup; Phase 0 closed.

- [ ] **Step 1: Write `README.md`**

```markdown
# FlightScout

Football talent identification and backtesting platform. Scores young players with a
transparent, configurable model over public data (FBref + Transfermarkt) and validates
the model with point-in-time backtests against a market baseline. Runs 100% locally,
budget €0. Product UI (from Phase 5) is in Portuguese (pt-PT).

Full specification: [docs/BRIEF.md](docs/BRIEF.md) · Working rules: [CLAUDE.md](CLAUDE.md)

## Prerequisites

- Windows/macOS/Linux with [Docker Desktop](https://docs.docker.com/desktop/) running
- [uv](https://docs.astral.sh/uv/) (manages Python 3.11 automatically)
- GNU Make (`winget install ezwinports.make` on Windows) and git

## Setup (8 steps)

1. Clone the repo and `cd` into it
2. `cp .env.example .env` (PowerShell: `Copy-Item .env.example .env`)
3. `make setup` — install backend dependencies
4. `make db-up` — start PostgreSQL 16 in Docker
5. `make migrate` — apply database migrations
6. `make test` — everything should pass
7. `make dev` — API at http://localhost:8000 (docs at /docs)
8. Open http://localhost:8000/health — expect `{"status":"ok","db":"ok"}`

## Commands

| Command | What it does |
|---|---|
| `make help` | list all targets |
| `make db-up` / `make db-down` / `make db-logs` | manage the Postgres container |
| `make dev` | run the API with reload |
| `make test` / `make lint` | pytest / ruff |
| `make ingest` / `make refresh` | data ingestion (Phase 1) |
| `make score AS_OF=2023-07-01` | scoring run (Phase 2) |
| `make backtest` | point-in-time backtest (Phase 3) |

Optional pgAdmin: `docker compose --profile admin up -d` → http://localhost:5050.

## Structure

    backend/   Python 3.11 · FastAPI · SQLAlchemy + Alembic · Typer CLI · pytest
    frontend/  React + Vite + TS + Tailwind + Recharts (Phase 5)
    docs/      BRIEF.md (full spec) and implementation plans

## Roadmap

| Phase | Deliverable | Status |
|---|---|---|
| 0 | Skeleton: repo, Docker Postgres, Alembic, Makefile, README | done |
| 1 | Ingestion: FBref + Transfermarkt, entity resolution, snapshots | next |
| 2 | Scoring engine (as-of-date, anti-leakage proven by tests) | |
| 3 | Backtest: matched baseline + naive strategies | |
| 4 | REST API | |
| 5 | Frontend (pt-PT) | |
| 6 | LLM summaries + polish | |
```

- [ ] **Step 2: Update `CLAUDE.md` Current state**

Replace the `## Current state` section body with:
```markdown
- **Phase 0 complete (2026-07-06).** Repo skeleton, Dockerized Postgres 16, Alembic
  baseline, Makefile, README all verified (`make test`, `make lint`, `/health` db ok).
- Known limitations: frontend not scaffolded (Phase 5); DB-dependent checks are manual
  commands, not pytest; no GitHub remote unless Task 9 optional step was done.
- **Next: Phase 1 — Ingestion** (present plan for approval first, per working agreement).
```

- [ ] **Step 3: Commit**

```bash
git add README.md CLAUDE.md
git commit -m "docs: add readme setup walkthrough and close phase 0"
```

- [ ] **Step 4 (optional, needs gh from Task 0): create the private GitHub repo**

```bash
gh auth status                 # must show a logged-in account
gh repo create flightscout --private --source . --push
```
Expected: repo visible at github.com/<user>/flightscout (Private), `git log` pushed.
If gh was skipped: create an empty private repo named `flightscout` on github.com, then
`git remote add origin <url> && git push -u origin main`.

---

## End-of-phase verification (BRIEF §11 ritual)

Run from the repo root:

| Check | Command | Expected |
|---|---|---|
| DB up + healthy | `make db-up && docker compose ps` | `flightscout-db ... (healthy)` |
| Migrations | `make migrate` | `Running upgrade -> <rev>, baseline` (idempotent on re-run) |
| API + DB round-trip | `make dev` then `curl localhost:8000/health` | `{"status":"ok","db":"ok"}` |
| Tests | `make test` | 7 passed |
| Lint | `make lint` | All checks passed! |
| CLI interface | `make score AS_OF=2023-07-01` | "arrives in Phase 2", exit 2 |
| Conventional commits | `git log --oneline` | 9 commits, all `chore:`/`feat:`/`docs:` prefixed |

**Known limitations to state at phase close:** no frontend scaffold yet (Phase 5); Alembic baseline is an empty revision (first real tables arrive with Phase 1 models); DB-dependent verification is manual, not in pytest; GitHub remote optional pending gh auth.
