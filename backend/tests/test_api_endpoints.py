"""FastAPI REST endpoint, local security middleware, and Alembic migration tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import BACKEND_DIR
from app.main import create_app


def test_rest_endpoints_and_security_headers(db_session_factory: object) -> None:
    app = create_app(seed_demo=False, enable_mcp_http=False)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.headers["x-frame-options"] == "DENY"

        # Disallowed origin blocked (CSRF guard)
        bad_origin = client.get("/api/overview", headers={"Origin": "https://evil.example"})
        assert bad_origin.status_code == 403

        # DNS rebinding Host header blocked
        bad_host = client.get("/api/overview", headers={"Host": "evil.example:8000"})
        assert bad_host.status_code == 403

        # Create workspace + connection via REST
        ws_res = client.post("/api/workspaces", json={"name": "College", "description": "Uni"})
        assert ws_res.status_code == 201
        ws_id = ws_res.json()["id"]

        conn_res = client.post(
            "/api/connections",
            json={
                "provider_id": "gmail_mock",
                "workspace_id": ws_id,
                "display_name": "College Gmail",
                "account_alias": "college",
            },
        )
        assert conn_res.status_code == 201
        assert conn_res.json()["is_mock"] is True
        assert "access_token" not in conn_res.text

        ov = client.get("/api/overview").json()
        assert ov["total_connections"] == 1
        assert ov["available_tools"] == 3

        setup = client.get("/api/mcp/setup").json()
        assert "mcpServers" in setup["stdio_config"]
        assert "synthetic-mock-" not in str(setup)

        # CORS preflight allows X-RelayVault-Confirm-Quit from local Vite dev origin
        preflight = client.options(
            "/api/desktop/shutdown",
            headers={
                "Origin": "http://127.0.0.1:5174",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-RelayVault-Confirm-Quit",
            },
        )
        assert preflight.status_code == 200
        allowed_hdrs = preflight.headers.get("access-control-allow-headers", "").lower()
        assert "x-relayvault-confirm-quit" in allowed_hdrs

        # Non-secret config backup omits credential_ref and secrets
        backup = client.get("/api/export/config")
        assert backup.status_code == 200
        body = backup.json()
        assert body["contains_secrets"] is False
        assert len(body["connections"]) == 1
        assert "credential_ref" not in backup.text
        assert "synthetic-mock-" not in backup.text


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_file = tmp_path / "mig_test.db"
    env = dict(os.environ)
    env["RELAYVAULT_DB_URL"] = f"sqlite:///{db_file.as_posix()}"
    env["RELAYVAULT_VAULT_BACKEND"] = "memory"

    up = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert up.returncode == 0, up.stderr

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "base"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert down.returncode == 0, down.stderr
