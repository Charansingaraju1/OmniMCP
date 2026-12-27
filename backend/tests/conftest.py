"""Shared pytest fixtures providing isolated SQLite DB and InMemoryVault."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import reset_settings_cache
from app.db.base import Base, SessionLocal, configure_database
from app.services.credential_vault import InMemoryVault, set_vault_override
from app.services.provider_registry import ProviderRegistry


@pytest.fixture()
def vault() -> Generator[InMemoryVault, None, None]:
    mem = InMemoryVault()
    set_vault_override(mem)
    yield mem
    set_vault_override(None)


@pytest.fixture()
def db_session_factory(
    tmp_path: Path, vault: InMemoryVault, monkeypatch: pytest.MonkeyPatch
) -> Generator[sessionmaker[Session], None, None]:
    db_file = tmp_path / "test_relayvault.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("RELAYVAULT_DB_URL", db_url)
    monkeypatch.setenv("RELAYVAULT_VAULT_BACKEND", "memory")
    monkeypatch.setenv("RELAYVAULT_SEED_DEMO_DATA", "false")
    reset_settings_cache()

    configure_database(db_url)
    from app.db import base as db_base

    Base.metadata.create_all(bind=db_base.engine)
    with SessionLocal() as session:
        ProviderRegistry().sync_catalog(session)
    yield SessionLocal
    db_base.engine.dispose()
    reset_settings_cache()


@pytest.fixture()
def db(db_session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    with db_session_factory() as session:
        yield session
