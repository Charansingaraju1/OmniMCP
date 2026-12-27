"""Tests for cloud-mode Postgres URL normalization, encrypted DB vault, multi-user auth, and tenant isolation."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import reset_settings_cache
from app.db import base as db_base
from app.db.models import EncryptedSecret
from app.main import create_app
from app.services.credential_vault import EncryptedDatabaseVault, set_vault_override


def test_normalize_db_url_handles_aiven_and_render_schemes() -> None:
    assert (
        db_base.normalize_db_url("postgres://u:p@host:5432/db?sslmode=require")
        == "postgresql+psycopg://u:p@host:5432/db?sslmode=require"
    )
    assert (
        db_base.normalize_db_url("postgresql://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )
    assert db_base.normalize_db_url("sqlite:///./local.db") == "sqlite:///./local.db"


def test_encrypted_db_vault_stores_ciphertext_only(db_session_factory: object) -> None:
    key = Fernet.generate_key().decode("utf-8")
    vault = EncryptedDatabaseVault(key)
    ref = "relayvault://conn/cloud_1/secret"
    secret = {"api_key": "cloud-super-secret-value-123"}

    vault.put(ref, secret)
    assert vault.exists(ref) is True
    assert vault.get(ref) == secret

    with db_base.SessionLocal() as db:
        row = db.get(EncryptedSecret, ref)
        assert row is not None
        assert "cloud-super-secret-value-123" not in row.ciphertext

    vault.delete(ref)
    assert vault.exists(ref) is False
    assert vault.get(ref) is None


def test_cloud_mode_fails_closed_without_required_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RELAYVAULT_DEPLOY_MODE", "cloud")
    monkeypatch.setenv("RELAYVAULT_JWT_SECRET", "short")
    reset_settings_cache()
    try:
        with pytest.raises(RuntimeError, match="RELAYVAULT_JWT_SECRET"):
            create_app(seed_demo=False, enable_mcp_http=False)
    finally:
        reset_settings_cache()


def test_cloud_multi_user_isolation_and_stdio_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "cloud_test.db"
    master_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("RELAYVAULT_DEPLOY_MODE", "cloud")
    monkeypatch.setenv("RELAYVAULT_VAULT_BACKEND", "db_encrypted")
    monkeypatch.setenv("RELAYVAULT_MASTER_KEY", master_key)
    monkeypatch.setenv("RELAYVAULT_JWT_SECRET", "cloud-test-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("RELAYVAULT_DB_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("RELAYVAULT_ALLOWED_HOSTS", '["relayvault.example.com"]')
    monkeypatch.setenv("RELAYVAULT_SEED_DEMO_DATA", "false")
    reset_settings_cache()
    db_base.configure_database(f"sqlite:///{db_file.as_posix()}")
    set_vault_override(None)

    try:
        app = create_app(seed_demo=False, enable_mcp_http=False)
        with TestClient(app, base_url="https://relayvault.example.com") as client:
            health = client.get("/api/health").json()
            assert health["deploy_mode"] == "cloud"
            assert health["auth_required"] is True

            # Unauthenticated access is blocked
            assert client.get("/api/connections").status_code == 403
            # Disallowed host is blocked
            assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 403
            # Remote shutdown disabled in cloud mode
            assert (
                client.post(
                    "/api/desktop/shutdown", headers={"X-RelayVault-Confirm-Quit": "true"}
                ).status_code
                == 403
            )

            # Register User A and User B (both automatically receive their own "Personal" workspace!)
            a_res = client.post(
                "/api/auth/register",
                json={"email": "alice@example.com", "password": "strongpassword1", "display_name": "Alice"},
            )
            b_res = client.post(
                "/api/auth/register",
                json={"email": "bob@example.com", "password": "strongpassword2", "display_name": "Bob"},
            )
            assert a_res.status_code == 201 and b_res.status_code == 201
            a_hdr = {"Authorization": f"Bearer {a_res.json()['access_token']}"}
            b_hdr = {"Authorization": f"Bearer {b_res.json()['access_token']}"}

            a_ws = client.get("/api/workspaces", headers=a_hdr).json()[0]["id"]
            b_ws = client.get("/api/workspaces", headers=b_hdr).json()[0]["id"]
            assert a_ws != b_ws

            # Both users can create a connection with the SAME alias ("personal") without collision
            a_conn = client.post(
                "/api/connections",
                headers=a_hdr,
                json={
                    "provider_id": "gmail_mock",
                    "workspace_id": a_ws,
                    "display_name": "Alice Gmail",
                    "account_alias": "personal",
                },
            )
            b_conn = client.post(
                "/api/connections",
                headers=b_hdr,
                json={
                    "provider_id": "gmail_mock",
                    "workspace_id": b_ws,
                    "display_name": "Bob Gmail",
                    "account_alias": "personal",
                },
            )
            assert a_conn.status_code == 201 and b_conn.status_code == 201
            a_id = a_conn.json()["id"]

            # Strict tenant isolation: Bob cannot read, modify, or invoke Alice's connection
            assert client.get(f"/api/connections/{a_id}", headers=b_hdr).status_code == 404
            assert (
                client.patch(f"/api/connections/{a_id}", headers=b_hdr, json={"display_name": "Hack"}).status_code
                == 404
            )
            assert (
                client.post(
                    "/api/tools/invoke",
                    headers=b_hdr,
                    json={"connection_id": a_id, "tool_name": "search_emails", "arguments": {"query": "x"}},
                ).status_code
                == 404
            )
            assert len(client.get("/api/export/config", headers=b_hdr).json()["connections"]) == 1

            # Local stdio MCP servers are hard-blocked in cloud mode
            stdio_res = client.post(
                "/api/connections",
                headers=a_hdr,
                json={
                    "provider_id": "custom_mcp",
                    "workspace_id": a_ws,
                    "display_name": "Evil Stdio",
                    "account_alias": "evil",
                    "transport_type": "stdio",
                    "command": "python",
                    "args": ["-V"],
                    "user_approved_command": True,
                },
            )
            assert stdio_res.status_code == 403
    finally:
        set_vault_override(None)
        reset_settings_cache()
