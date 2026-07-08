"""Engine and session factory. Import `engine`/`SessionLocal` from here only."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings

CONNECT_ARGS = {"connect_timeout": settings.db_connect_timeout_seconds}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=CONNECT_ARGS)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
