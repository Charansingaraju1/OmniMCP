"""SQLAlchemy engine, session factory, Postgres URL normalization & SQLite PRAGMAs."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all RelayVault ORM models."""


def normalize_db_url(url: str) -> str:
    """Convert standard postgres:// or postgresql:// URLs to SQLAlchemy psycopg v3 format."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def _configure_sqlite(dbapi_connection: Any, _connection_record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def build_engine(db_url: str | None = None) -> Engine:
    settings = get_settings()
    url = normalize_db_url(db_url or settings.db_url)
    if db_url is None and settings.db_file_path is not None:
        settings.db_file_path.parent.mkdir(parents=True, exist_ok=True)
    elif url.startswith("sqlite:///") and ":memory:" not in url:
        from pathlib import Path

        Path(url[len("sqlite:///") :]).resolve().parent.mkdir(parents=True, exist_ok=True)

    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False}, future=True)
        event.listen(engine, "connect", _configure_sqlite)
        return engine

    # Keep pool small to stay well inside Aiven free PostgreSQL's 20-connection cap
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        future=True,
    )


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def configure_database(db_url: str) -> None:
    """Rebind global engine/sessionmaker (used by isolated tests)."""
    global engine
    engine.dispose()
    engine = build_engine(db_url)
    SessionLocal.configure(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
