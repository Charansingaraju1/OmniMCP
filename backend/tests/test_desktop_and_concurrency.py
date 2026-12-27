"""Tests for desktop prefs, shutdown guard, port conflicts, PID file, launcher math, and concurrent MCP stdio."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.core.config import BACKEND_DIR, PROJECT_ROOT
from app.main import create_app
from app.services.lifecycle import clear_pid_file, inspect_port, read_pid_file, write_pid_file

# Import pure geometry helpers from desktop/floating_launcher.py without opening a window
sys.path.insert(0, str(PROJECT_ROOT / "desktop"))
from floating_launcher import clamp_position, snap_to_edge  # type: ignore[import-not-found]


def test_desktop_preferences_and_shutdown_confirmation_guard(db_session_factory: object) -> None:
    app = create_app(seed_demo=False, enable_mcp_http=False)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        prefs = client.get("/api/desktop/preferences")
        assert prefs.status_code == 200
        assert prefs.json()["launcher_enabled"] is True
        assert prefs.json()["launch_on_startup"] is False

        patched = client.patch(
            "/api/desktop/preferences",
            json={
                "launcher_x": 1600,
                "launcher_y": 820,
                "launcher_always_on_top": False,
                "close_to_background": False,
                "window_width": 1440,
                "window_height": 900,
                "map_node_positions": {"acc:first@example.com": {"x": 24.0, "y": -12.0}},
            },
        )
        assert patched.status_code == 200
        data = patched.json()
        assert data["launcher_x"] == 1600
        assert data["launcher_always_on_top"] is False
        assert data["close_to_background"] is False
        assert data["window_width"] == 1440
        assert data["map_node_positions"]["acc:first@example.com"] == {"x": 24.0, "y": -12.0}

        status = client.get("/api/desktop/status")
        assert status.status_code == 200
        assert status.json()["service"] == "RelayVault"
        assert "runtimes" in status.json()

        # Shutdown MUST be rejected without explicit confirmation header
        denied = client.post("/api/desktop/shutdown")
        assert denied.status_code == 403


def test_pid_file_and_port_conflict_detection(tmp_path: Path) -> None:
    pid_file = tmp_path / "relayvault.pid"
    write_pid_file("127.0.0.1", 8000, pid_file)
    info = read_pid_file(pid_file)
    assert info is not None and info["pid"] == os.getpid()
    clear_pid_file(pid_file)
    assert not pid_file.exists()

    # Bind a dummy TCP listener to simulate an unrelated process occupying a port
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        busy_port = int(sock.getsockname()[1])
        report = inspect_port("127.0.0.1", busy_port)
        assert report["state"] == "conflict"


def test_floating_launcher_clamp_and_edge_snap() -> None:
    # Off-screen coordinates clamp safely inside monitor bounds
    assert clamp_position(-50, 9999, screen_w=1920, screen_h=1080) == (8, 1018)
    rx, ry = snap_to_edge(500, 400, edge="right", screen_w=1920, screen_h=1080, margin=16)
    assert rx == 1920 - 54 - 16 and ry == 400
    lx, _ = snap_to_edge(500, 400, edge="left", screen_w=1920, screen_h=1080, margin=16)
    assert lx == 16


async def test_concurrent_antigravity_stdio_clients_share_sqlite_safely(tmp_path: Path) -> None:
    """Two simultaneous app.mcp_stdio subprocesses must share one SQLite WAL DB cleanly."""
    db_file = tmp_path / "shared_mcp.db"
    env = {
        **os.environ,
        "PYTHONPATH": str(BACKEND_DIR),
        "PYTHONUNBUFFERED": "1",
        "RELAYVAULT_DB_URL": f"sqlite:///{db_file.as_posix()}",
        "RELAYVAULT_VAULT_BACKEND": "memory",
        "RELAYVAULT_SEED_DEMO_DATA": "false",
    }
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_stdio"],
        env=env,
    )

    async def _run_client(idx: int) -> dict[str, object]:
        async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            ws = json.loads((await session.call_tool("list_workspaces", {})).content[0].text)
            provs = json.loads((await session.call_tool("list_providers", {})).content[0].text)
            conns = await session.call_tool("list_connections", {})
            raw = conns.content[0].text
            assert "synthetic-mock-" not in raw
            return {"idx": idx, "ws_count": len(ws), "prov_count": len(provs)}

    results = await asyncio.gather(_run_client(1), _run_client(2))
    assert len(results) == 2
    assert results[0]["prov_count"] == results[1]["prov_count"] >= 10
