AS_OF ?= 2023-07-01
SLICE ?=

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
	cd backend && uv run python cli.py ingest $(if $(SLICE),--slice $(SLICE),)

refresh:
	cd backend && uv run python cli.py refresh

score:
	cd backend && uv run python cli.py score --as-of $(AS_OF)

backtest:
	cd backend && uv run python cli.py backtest
