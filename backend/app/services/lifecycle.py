"""Process lifecycle, single-instance PID lockfile, and port-conflict detection."""

from __future__ import annotations

import json
import os
import shutil
import socket
import time
from pathlib import Path
from typing import Any

import httpx

from app.core.config import BACKEND_DIR, get_settings

PID_FILE = BACKEND_DIR / "data" / "relayvault.pid"
_STARTED_AT = time.time()


def get_pid_file_path() -> Path:
    settings = get_settings()
    if settings.db_file_path is not None:
        return settings.db_file_path.parent / "relayvault.pid"
    return PID_FILE


def write_pid_file(host: str, port: int, pid_file: Path | None = None) -> Path:
    target = pid_file or get_pid_file_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pid": os.getpid(),
        "host": host,
        "port": port,
        "started_at": _STARTED_AT,
        "service": "RelayVault",
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


def read_pid_file(pid_file: Path | None = None) -> dict[str, Any] | None:
    target = pid_file or get_pid_file_path()
    if not target.exists():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def clear_pid_file(pid_file: Path | None = None) -> None:
    target = pid_file or get_pid_file_path()
    if not target.exists():
        return
    try:
        info = read_pid_file(target)
        # Only remove our own PID record so an unrelated instance stays tracked.
        if info is None or info.get("pid") == os.getpid():
            target.unlink(missing_ok=True)
    except OSError:
        return


def is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((host, port)) == 0


def inspect_port(host: str, port: int) -> dict[str, Any]:
    """Classify local port as 'free', 'relayvault', or 'conflict'."""
    if not is_port_in_use(host, port):
        return {"state": "free", "host": host, "port": port, "service": None}
    try:
        resp = httpx.get(f"http://{host}:{port}/api/health", timeout=1.0, trust_env=False)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict) and data.get("service") == "RelayVault":
                return {"state": "relayvault", "host": host, "port": port, "service": "RelayVault"}
    except (httpx.HTTPError, ValueError):
        pass
    return {
        "state": "conflict",
        "host": host,
        "port": port,
        "service": "unknown_process",
        "message": f"Port {port} on {host} is occupied by another process.",
    }


def detect_desktop_runtimes() -> dict[str, Any]:
    """Report real local availability of Tauri 2 prerequisites and app-window runtimes."""
    edge_paths = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    chrome_paths = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    ]
    return {
        "edge_app_window": any(p.exists() for p in edge_paths),
        "chrome_app_window": any(p.exists() for p in chrome_paths),
        "cargo_installed": shutil.which("cargo") is not None,
        "rustc_installed": shutil.which("rustc") is not None,
        "pyinstaller_installed": shutil.which("pyinstaller") is not None,
        "tauri_build_ready": shutil.which("cargo") is not None
        and shutil.which("rustc") is not None
        and shutil.which("pyinstaller") is not None,
        "tkinter_available": _check_tkinter(),
    }


def _check_tkinter() -> bool:
    try:
        import tkinter  # noqa: F401

        return True
    except ImportError:
        return False


def get_gateway_status() -> dict[str, Any]:
    settings = get_settings()
    uptime_s = round(max(0.0, time.time() - _STARTED_AT), 1)
    return {
        "service": "RelayVault",
        "pid": os.getpid(),
        "host": settings.host,
        "port": settings.port,
        "url": f"http://{settings.host}:{settings.port}",
        "mcp_http_url": f"http://{settings.host}:{settings.port}/mcp",
        "uptime_seconds": uptime_s,
        "pid_file": str(get_pid_file_path()),
        "runtimes": detect_desktop_runtimes(),
    }
