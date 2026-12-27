"""Downstream MCP client manager supporting stdio and Streamable HTTP transports.

Acts as RelayVault's MCP client role, validating configs before launching
subprocesses or opening remote HTTP connections.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from app.core.errors import DownstreamError, SecurityPolicyError, ValidationError
from app.core.security import (
    resolve_env_references,
    validate_local_stdio_command,
    validate_remote_mcp_url,
)
from app.providers.base import HealthCheckResult, ToolDefinition
from app.schemas.api import CustomMcpServerPreview
from app.services.credential_vault import get_vault
from app.services.permission_engine import classify_tool_risk


def build_mcp_auth_headers(credential_ref: str | None) -> dict[str, str]:
    """Read an optional Bearer token from the vault strictly in memory."""
    if not credential_ref:
        return {}
    payload = get_vault().get(credential_ref)
    if not isinstance(payload, dict):
        return {}
    for key in ("access_token", "secret", "token", "api_key"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip() and not val.startswith("synthetic-mock-"):
            return {"Authorization": f"Bearer {val.strip()}"}
    return {}


def _serialize_tool_result(result: Any) -> dict[str, Any]:
    """Convert an MCP CallToolResult into JSON-safe structured data."""
    if getattr(result, "structuredContent", None) is not None:
        return {
            "is_error": bool(getattr(result, "isError", False)),
            "structured": result.structuredContent,
        }

    contents: list[Any] = []
    for block in getattr(result, "content", []) or []:
        text = getattr(block, "text", None)
        if text is not None:
            try:
                contents.append(json.loads(text))
            except json.JSONDecodeError:
                contents.append({"type": "text", "text": text})
        else:
            block_type = getattr(block, "type", type(block).__name__)
            contents.append({"type": str(block_type), "repr": str(block)})

    if len(contents) == 1 and isinstance(contents[0], dict):
        return {
            "is_error": bool(getattr(result, "isError", False)),
            "result": contents[0],
        }
    return {
        "is_error": bool(getattr(result, "isError", False)),
        "content": contents,
    }


def _extract_alias(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in name.strip().lower()).strip("_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned[:48] or "custom_mcp"


class MCPClientManager:
    """Connects on-demand to downstream stdio and Streamable HTTP MCP servers."""

    def parse_mcp_json_config(self, raw_json: str) -> list[CustomMcpServerPreview]:
        """Parse and validate compatible MCP client JSON (`mcpServers` or single object)."""
        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Invalid JSON configuration: {exc.msg}") from exc

        if not isinstance(parsed, dict):
            raise ValidationError("MCP JSON configuration must be a JSON object.")

        servers_obj: dict[str, Any]
        if "mcpServers" in parsed and isinstance(parsed["mcpServers"], dict):
            servers_obj = parsed["mcpServers"]
        elif "servers" in parsed and isinstance(parsed["servers"], dict):
            servers_obj = parsed["servers"]
        elif any(k in parsed for k in ("command", "serverUrl", "url", "httpUrl")):
            name = str(parsed.get("name") or "custom_server")
            servers_obj = {name: parsed}
        else:
            raise ValidationError(
                "Expected an object containing 'mcpServers', 'servers', or a single server with 'command'/'serverUrl'."
            )

        if not servers_obj:
            raise ValidationError("No MCP server entries found in JSON config.")

        previews: list[CustomMcpServerPreview] = []
        for server_name, entry in servers_obj.items():
            if not isinstance(entry, dict):
                previews.append(
                    CustomMcpServerPreview(
                        name=str(server_name),
                        account_alias=_extract_alias(str(server_name)),
                        transport_type="stdio",
                        valid=False,
                        error="Server entry must be a JSON object.",
                    )
                )
                continue

            url = entry.get("serverUrl") or entry.get("url") or entry.get("httpUrl")
            command = entry.get("command")
            args = entry.get("args") or []
            env_raw = entry.get("env") or {}
            warnings: list[str] = []

            if url:
                try:
                    valid_url = validate_remote_mcp_url(str(url))
                    if entry.get("headers"):
                        warnings.append(
                            "Headers were detected. Do not store plaintext tokens in JSON; use OS Credential Vault references."
                        )
                    previews.append(
                        CustomMcpServerPreview(
                            name=str(server_name),
                            account_alias=_extract_alias(str(server_name)),
                            transport_type="streamable_http",
                            server_url=valid_url,
                            warnings=warnings,
                            valid=True,
                        )
                    )
                except SecurityPolicyError as exc:
                    previews.append(
                        CustomMcpServerPreview(
                            name=str(server_name),
                            account_alias=_extract_alias(str(server_name)),
                            transport_type="streamable_http",
                            server_url=str(url),
                            valid=False,
                            error=exc.message,
                        )
                    )
            elif command:
                if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
                    previews.append(
                        CustomMcpServerPreview(
                            name=str(server_name),
                            account_alias=_extract_alias(str(server_name)),
                            transport_type="stdio",
                            command=str(command),
                            valid=False,
                            error="'args' must be a list of strings.",
                        )
                    )
                    continue
                if not isinstance(env_raw, dict):
                    previews.append(
                        CustomMcpServerPreview(
                            name=str(server_name),
                            account_alias=_extract_alias(str(server_name)),
                            transport_type="stdio",
                            command=str(command),
                            valid=False,
                            error="'env' must be an object mapping variable names to references.",
                        )
                    )
                    continue
                env_refs: dict[str, str] = {}
                for k, v in env_raw.items():
                    key_s = str(k)
                    val_s = str(v)
                    if val_s.startswith("env:") or key_s in {"PYTHONPATH", "PYTHONUNBUFFERED", "NODE_ENV"}:
                        env_refs[key_s] = val_s
                    else:
                        # Convert suspected secret env values into references instead of persisting raw secrets
                        env_refs[key_s] = f"env:{key_s}"
                        warnings.append(
                            f"Inline value for env '{key_s}' was replaced with 'env:{key_s}' reference so secrets are not stored in SQLite."
                        )
                # Validate command safety without yet requiring approval (dry-run preview)
                try:
                    validate_local_stdio_command(str(command), list(args), user_approved_command=True)
                    exe = Path(str(command)).name.lower()
                    if exe in {"npx", "npx.cmd", "uvx", "uvx.exe", "pip", "pipx"}:
                        warnings.append(
                            f"Command uses '{exe}' which may fetch external packages. Only approve if you trust the package."
                        )
                    else:
                        warnings.append(
                            "Local stdio command will NOT execute until you explicitly approve it."
                        )
                    previews.append(
                        CustomMcpServerPreview(
                            name=str(server_name),
                            account_alias=_extract_alias(str(server_name)),
                            transport_type="stdio",
                            command=str(command),
                            args=list(args),
                            env_refs=env_refs,
                            warnings=warnings,
                            valid=True,
                        )
                    )
                except SecurityPolicyError as exc:
                    previews.append(
                        CustomMcpServerPreview(
                            name=str(server_name),
                            account_alias=_extract_alias(str(server_name)),
                            transport_type="stdio",
                            command=str(command),
                            args=list(args),
                            env_refs=env_refs,
                            valid=False,
                            error=exc.message,
                        )
                    )
            else:
                previews.append(
                    CustomMcpServerPreview(
                        name=str(server_name),
                        account_alias=_extract_alias(str(server_name)),
                        transport_type="stdio",
                        valid=False,
                        error="Entry must specify either 'serverUrl' (Streamable HTTP) or 'command' (stdio).",
                    )
                )

        return previews

    def _build_stdio_params(
        self,
        config_json: dict[str, Any],
        *,
        user_approved_command: bool,
    ) -> StdioServerParameters:
        raw_command = str(config_json.get("command") or "").strip()
        if raw_command == "${PYTHON}":
            raw_command = sys.executable
        raw_args = [str(a) for a in (config_json.get("args") or [])]
        cmd, args, _warnings = validate_local_stdio_command(
            raw_command, raw_args, user_approved_command=user_approved_command
        )
        env_refs = config_json.get("env_refs") or {}
        env = resolve_env_references(env_refs) if isinstance(env_refs, dict) and env_refs else None
        return StdioServerParameters(command=cmd, args=args, env=env)

    async def discover_tools(
        self,
        *,
        transport_type: str,
        config_json: dict[str, Any],
        user_approved_command: bool,
        headers: dict[str, str] | None = None,
    ) -> list[ToolDefinition]:
        """Open a downstream MCP session, list tools, and normalize schemas + risk metadata."""
        try:
            if transport_type == "stdio":
                params = self._build_stdio_params(
                    config_json, user_approved_command=user_approved_command
                )
                async with stdio_client(params) as (read, write), ClientSession(
                    read, write
                ) as session:
                    await session.initialize()
                    listed = await session.list_tools()
            elif transport_type == "streamable_http":
                url = validate_remote_mcp_url(str(config_json.get("server_url") or ""))
                async with (
                    httpx.AsyncClient(headers=headers or {}, verify=True, timeout=30.0) as http_cli,
                    streamable_http_client(url, http_client=http_cli) as (
                        read,
                        write,
                        _get_session_id,
                    ),
                    ClientSession(read, write) as session,
                ):
                    await session.initialize()
                    listed = await session.list_tools()
            else:
                raise ValidationError(f"Unsupported MCP transport_type: '{transport_type}'")
        except (SecurityPolicyError, ValidationError):
            raise
        except Exception as exc:
            raise DownstreamError(
                f"Failed to discover tools from downstream MCP server ({transport_type}): {type(exc).__name__}: {exc}"
            ) from exc

        defs: list[ToolDefinition] = []
        for tool in listed.tools:
            risk, needs_approval = classify_tool_risk(tool.name, tool.description or "")
            schema = tool.inputSchema if isinstance(tool.inputSchema, dict) else {"type": "object", "properties": {}}
            defs.append(
                ToolDefinition(
                    raw_name=tool.name,
                    description=tool.description or "",
                    input_schema=schema,
                    risk_level=risk,
                    requires_approval=needs_approval,
                    metadata={"source": "external_mcp", "transport": transport_type},
                )
            )
        return defs

    async def call_tool(
        self,
        *,
        transport_type: str,
        config_json: dict[str, Any],
        user_approved_command: bool,
        tool_name: str,
        arguments: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Execute a single tool call against a downstream MCP server."""
        try:
            if transport_type == "stdio":
                params = self._build_stdio_params(
                    config_json, user_approved_command=user_approved_command
                )
                async with stdio_client(params) as (read, write), ClientSession(
                    read, write
                ) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments)
            elif transport_type == "streamable_http":
                url = validate_remote_mcp_url(str(config_json.get("server_url") or ""))
                async with (
                    httpx.AsyncClient(headers=headers or {}, verify=True, timeout=30.0) as http_cli,
                    streamable_http_client(url, http_client=http_cli) as (
                        read,
                        write,
                        _get_session_id,
                    ),
                    ClientSession(read, write) as session,
                ):
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments)
            else:
                raise ValidationError(f"Unsupported MCP transport_type: '{transport_type}'")
        except (SecurityPolicyError, ValidationError):
            raise
        except Exception as exc:
            raise DownstreamError(
                f"Downstream MCP call '{tool_name}' failed ({transport_type}): {type(exc).__name__}: {exc}"
            ) from exc

        return _serialize_tool_result(result)

    async def health_check(
        self,
        *,
        transport_type: str,
        config_json: dict[str, Any],
        user_approved_command: bool,
        headers: dict[str, str] | None = None,
    ) -> HealthCheckResult:
        """Probe downstream MCP server by initializing and listing tools."""
        if transport_type == "stdio" and not user_approved_command:
            return HealthCheckResult(
                healthy=False,
                auth_state="pending",
                status="warning",
                message="Awaiting explicit user approval before executing local stdio command.",
            )
        try:
            tools = await self.discover_tools(
                transport_type=transport_type,
                config_json=config_json,
                user_approved_command=user_approved_command,
                headers=headers,
            )
            return HealthCheckResult(
                healthy=True,
                auth_state="authorized",
                status="healthy",
                message=f"Connected via {transport_type}; {len(tools)} tool(s) discovered.",
            )
        except (SecurityPolicyError, ValidationError, DownstreamError) as exc:
            return HealthCheckResult(
                healthy=False,
                auth_state="error",
                status="error",
                message=exc.message,
            )
