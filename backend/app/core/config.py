"""Environment-driven settings for RelayVault (local-first defaults, cloud-ready)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed application settings loaded from env vars or .env."""

    model_config = SettingsConfigDict(
        env_prefix="RELAYVAULT_",
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "testing", "production"] = "development"
    deploy_mode: Literal["local", "cloud"] = "local"
    host: str = "127.0.0.1"
    port: int = 8000
    frontend_origin: str = "http://127.0.0.1:5174"
    extra_allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5174",
            "http://127.0.0.1:5174",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]
    )
    allowed_hosts: list[str] = Field(default_factory=list)
    db_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'relayvault.db').as_posix()}"
    vault_backend: Literal["keyring", "db_encrypted", "memory"] = "keyring"
    keyring_service: str = "RelayVault"
    master_key: str = ""
    jwt_secret: str = ""
    jwt_ttl_hours: int = 24
    require_auth: bool = False
    api_token: str = ""
    seed_demo_data: bool = False
    rate_limit_per_minute: int = 60
    mcp_tool_mode: Literal["both", "namespaced", "discovery"] = "both"
    approval_ttl_minutes: int = 15

    @property
    def is_cloud(self) -> bool:
        return self.deploy_mode == "cloud"

    @property
    def auth_enforced(self) -> bool:
        return self.is_cloud or self.require_auth

    @property
    def allowed_origins(self) -> list[str]:
        origins = [self.frontend_origin, *self.extra_allowed_origins]
        return list(dict.fromkeys(o.rstrip("/") for o in origins if o))

    @property
    def db_file_path(self) -> Path | None:
        prefix = "sqlite:///"
        if not self.db_url.startswith(prefix):
            return None
        raw = self.db_url[len(prefix) :]
        if raw == ":memory:" or not raw:
            return None
        path = Path(raw)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton settings instance."""
    return Settings()


def reset_settings_cache() -> None:
    """Clear settings cache (used by tests overriding env vars)."""
    get_settings.cache_clear()
