"""Import all model modules so Base.metadata is fully populated (Alembic autogenerate)."""

from app.models import facts, ingest, reference  # noqa: F401
