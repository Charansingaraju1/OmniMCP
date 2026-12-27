"""Generates secret-free MCP client configs and provides explicit opt-in 1-click install."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from app.core.config import BACKEND_DIR, get_settings
from app.core.errors import NotFoundError, PermissionDeniedError, ValidationError


def _toml_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _resolve_client_path(client_id: str) -> Path:
    """Resolve user-local config file path for each supported AI client."""
    home = Path.home()
    if client_id == "antigravity":
        return home / ".gemini" / "config" / "mcp_config.json"
    if client_id == "claude_code":
        return home / ".claude.json"
    if client_id == "claude_desktop":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "Claude" / "claude_desktop_config.json"
        return home / ".config" / "Claude" / "claude_desktop_config.json"
    if client_id == "codex":
        return home / ".codex" / "config.toml"
    raise NotFoundError(f"Unsupported AI client '{client_id}'.")


def _check_installed(path: Path, fmt: str) -> bool:
    """Read-only check whether an 'omnimcp' entry exists (never returns other servers' contents)."""
    if not path.is_file():
        return False
    try:
        raw = path.read_text(encoding="utf-8")
        if fmt == "toml":
            return "[mcp_servers.omnimcp]" in raw
        data = json.loads(raw) if raw.strip() else {}
        servers = data.get("mcpServers") if isinstance(data, dict) else None
        return isinstance(servers, dict) and "omnimcp" in servers
    except (OSError, ValueError):
        return False


class ConfigurationManager:
    """Produces copy-pasteable MCP client setup configs with zero exposed secrets."""

    def get_mcp_setup_info(self) -> dict[str, Any]:
        settings = get_settings()
        python_exe = str(Path(sys.executable))
        http_url = f"http://{settings.host}:{settings.port}/mcp"

        stdio_entry: dict[str, Any] = {
            "command": python_exe,
            "args": ["-m", "app.mcp_stdio"],
            "env": {
                "PYTHONPATH": str(BACKEND_DIR),
                "PYTHONUNBUFFERED": "1",
            },
        }
        stdio_config: dict[str, Any] = {"mcpServers": {"omnimcp": stdio_entry}}

        antigravity_http_entry: dict[str, Any] = {"serverUrl": http_url}
        if settings.api_token:
            antigravity_http_entry["headers"] = {"Authorization": "Bearer <SET_OMNIMCP_API_TOKEN>"}
        http_config: dict[str, Any] = {"mcpServers": {"omnimcp": antigravity_http_entry}}

        claude_code_http_entry: dict[str, Any] = {"type": "http", "url": http_url}
        if settings.api_token:
            claude_code_http_entry["headers"] = {"Authorization": "Bearer ${OMNIMCP_API_TOKEN}"}
        claude_code_http_config: dict[str, Any] = {"mcpServers": {"omnimcp": claude_code_http_entry}}

        codex_stdio_toml = "\n".join(
            [
                "[mcp_servers.omnimcp]",
                f"command = {_toml_str(python_exe)}",
                'args = ["-m", "app.mcp_stdio"]',
                "",
                "[mcp_servers.omnimcp.env]",
                f"PYTHONPATH = {_toml_str(str(BACKEND_DIR))}",
                'PYTHONUNBUFFERED = "1"',
            ]
        )
        codex_http_toml = "\n".join(
            [
                "[mcp_servers.omnimcp]",
                f"url = {_toml_str(http_url)}",
            ]
        )

        defs: list[tuple[str, str, str, str, Any, Any, list[str]]] = [
            (
                "antigravity",
                "Google Antigravity",
                "json",
                "~/.gemini/config/mcp_config.json",
                stdio_config,
                http_config,
                [
                    "Click Auto-Connect below (backs up existing file and preserves all other servers).",
                    "Reload MCP servers in Antigravity — OmniMCP starts automatically.",
                ],
            ),
            (
                "claude_code",
                "Claude Code",
                "json",
                "~/.claude.json",
                stdio_config,
                claude_code_http_config,
                [
                    "Click Auto-Connect below, or copy the snippet into project `.mcp.json`.",
                    "Run `claude mcp list` to verify.",
                ],
            ),
            (
                "claude_desktop",
                "Claude Desktop",
                "json",
                "%APPDATA%\\Claude\\claude_desktop_config.json",
                stdio_config,
                None,
                [
                    "Click Auto-Connect below (safe merge with backup).",
                    "Restart Claude Desktop completely.",
                ],
            ),
            (
                "codex",
                "OpenAI Codex",
                "toml",
                "~/.codex/config.toml",
                codex_stdio_toml,
                codex_http_toml,
                [
                    "Click Auto-Connect below (appends `[mcp_servers.omnimcp]` cleanly).",
                    "Run `codex mcp list` to verify.",
                ],
            ),
        ]

        clients = []
        for cid, name, fmt, display_path, stdio_cfg, http_cfg, steps in defs:
            resolved = _resolve_client_path(cid) if not settings.is_cloud else None
            installed = _check_installed(resolved, fmt) if resolved is not None else False
            clients.append(
                {
                    "id": cid,
                    "name": name,
                    "config_path": display_path,
                    "resolved_path": str(resolved) if resolved is not None else display_path,
                    "format": fmt,
                    "preferred_transport": "stdio",
                    "installed": installed,
                    "status": "installed" if installed else "not_configured",
                    "status_label": "Connected ✓" if installed else "Not added yet",
                    "stdio_config": stdio_cfg,
                    "http_config": http_cfg,
                    "steps": steps,
                }
            )

        return {
            "server_name": "OmniMCP",
            "tool_mode": settings.mcp_tool_mode,
            "http_endpoint": http_url,
            "stdio_entrypoint": f"{python_exe} -m app.mcp_stdio",
            "backend_dir": str(BACKEND_DIR),
            "antigravity_config_path_global": "~/.gemini/config/mcp_config.json",
            "antigravity_config_path_workspace": ".agents/mcp_config.json",
            "stdio_config": stdio_config,
            "streamable_http_config": http_config,
            "clients": clients,
            "auth_token_required": bool(settings.api_token),
            "notes": [
                "Configure OmniMCP once per AI client — newly connected accounts appear automatically.",
                "Generated configurations intentionally contain zero tokens, passwords, or secrets.",
            ],
        }

    def install_client_config(
        self, client_id: str, *, mode: str = "stdio", confirm: bool = False
    ) -> dict[str, Any]:
        """Explicitly merge OmniMCP into a local AI client config with automatic .omnimcp.bak backup."""
        if get_settings().is_cloud:
            raise PermissionDeniedError("Auto-connecting local AI clients is disabled in cloud mode.")
        if not confirm:
            raise PermissionDeniedError("Explicit user confirmation is required before editing a client config.")
        if mode not in {"stdio", "http"}:
            raise ValidationError("mode must be 'stdio' or 'http'.")

        info = self.get_mcp_setup_info()
        client_meta = next((c for c in info["clients"] if c["id"] == client_id), None)
        if client_meta is None:
            raise NotFoundError(f"Unsupported AI client '{client_id}'.")

        target = _resolve_client_path(client_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        backup_path: str | None = None
        if target.exists():
            bak = target.with_name(target.name + ".omnimcp.bak")
            shutil.copy2(target, bak)
            backup_path = str(bak)

        fmt = client_meta["format"]
        if fmt == "toml":
            block = client_meta["stdio_config"] if mode == "stdio" else client_meta["http_config"]
            existing = target.read_text(encoding="utf-8") if target.exists() else ""
            if "[mcp_servers.omnimcp]" in existing:
                return {
                    "installed": True,
                    "already_configured": True,
                    "client_id": client_id,
                    "path": str(target),
                    "backup_path": backup_path,
                }
            sep = "" if not existing or existing.endswith("\n\n") else ("\n" if existing.endswith("\n") else "\n\n")
            target.write_text(existing + sep + str(block) + "\n", encoding="utf-8")
        else:
            entry_cfg = client_meta["stdio_config"] if mode == "stdio" else client_meta["http_config"]
            if entry_cfg is None:
                raise ValidationError(f"Client '{client_id}' supports stdio mode only.")
            if target.exists() and target.read_text(encoding="utf-8").strip():
                try:
                    existing_json = json.loads(target.read_text(encoding="utf-8"))
                except ValueError as exc:
                    raise ValidationError(
                        f"Existing config at {target} is not valid JSON. Back it up or fix syntax first."
                    ) from exc
                if not isinstance(existing_json, dict):
                    raise ValidationError(f"Existing config at {target} must be a JSON object.")
            else:
                existing_json = {}
            servers = existing_json.get("mcpServers")
            if not isinstance(servers, dict):
                servers = {}
                existing_json["mcpServers"] = servers
            servers["omnimcp"] = entry_cfg["mcpServers"]["omnimcp"]
            target.write_text(json.dumps(existing_json, indent=2) + "\n", encoding="utf-8")

        return {
            "installed": True,
            "already_configured": False,
            "client_id": client_id,
            "path": str(target),
            "backup_path": backup_path,
        }
