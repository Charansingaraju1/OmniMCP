"""Local API hardening, SSRF URL validation, and local command safety checks."""

from __future__ import annotations

import ipaddress
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from app.core.errors import SecurityPolicyError

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]", "testserver"})

BLOCKED_SHELL_EXECUTABLES = frozenset(
    {"cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe", "bash", "sh", "zsh"}
)

PACKAGE_RUNNER_EXECUTABLES = frozenset({"npx", "npx.cmd", "uvx", "uvx.exe", "pip", "pipx"})

SHELL_META_PATTERN = re.compile(r"(?:&&|\|\||[;|`<>]|\$\()")

ALLOWED_ENV_PASSTHROUGH_SAFE = frozenset({"PYTHONPATH", "PYTHONUNBUFFERED", "NODE_ENV", "LANG", "LC_ALL"})


def validate_remote_mcp_url(url: str) -> str:
    """Ensure remote MCP URLs enforce HTTPS (loopback HTTP allowed) and block metadata/link-local hosts."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise SecurityPolicyError(
            "MCP server URL must be an absolute https:// URL (or http:// on loopback only)."
        )
    if parsed.username or parsed.password:
        raise SecurityPolicyError("Do not embed credentials in server URLs; use a credential reference.")

    host = parsed.hostname.lower()
    is_loopback = host in {"127.0.0.1", "localhost", "::1"}

    if parsed.scheme == "http" and not is_loopback:
        raise SecurityPolicyError(
            "Plain HTTP is only permitted for localhost/127.0.0.1. Remote MCP endpoints must use HTTPS."
        )

    # Check literal IPs against cloud metadata / link-local / unspecified ranges
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None

    if ip is not None and (ip.is_link_local or ip.is_multicast or ip.is_unspecified):
        raise SecurityPolicyError(f"Blocked unsafe remote endpoint IP address: {host}")

    if host == "metadata.google.internal":
        raise SecurityPolicyError("Blocked cloud metadata hostname.")

    return cleaned


def validate_local_stdio_command(
    command: str,
    args: list[str],
    *,
    user_approved_command: bool,
) -> tuple[str, list[str], list[str]]:
    """Validate a local stdio MCP command and return (command, args, warnings)."""
    cmd = command.strip()
    if not cmd:
        raise SecurityPolicyError("Executable command cannot be empty.")

    exe_name = Path(cmd).name.lower()
    if exe_name in BLOCKED_SHELL_EXECUTABLES:
        raise SecurityPolicyError(
            f"Shell interpreter '{exe_name}' is blocked for local MCP commands. "
            "Invoke the server executable directly (e.g., python or node)."
        )

    if SHELL_META_PATTERN.search(cmd) or any(SHELL_META_PATTERN.search(a) for a in args):
        raise SecurityPolicyError("Shell metacharacters (&&, ||, ;, |, redirection) are not permitted.")

    warnings: list[str] = []
    if exe_name in PACKAGE_RUNNER_EXECUTABLES:
        warnings.append(
            f"'{exe_name}' can download and run external packages. Verify the exact package name and version before approving."
        )

    if not user_approved_command:
        raise SecurityPolicyError(
            "Executing a local MCP command requires explicit user approval.",
            details={"warnings": warnings, "command": cmd},
        )

    return cmd, list(args), warnings


def resolve_env_references(env_refs: dict[str, str]) -> dict[str, str]:
    """Resolve ENV_VAR names from the local process environment safely.

    shortcut: passes through non-secret helper keys literally only from ALLOWED_ENV_PASSTHROUGH_SAFE,
    rejects inline secrets in values. Upgrade to full vault env injection in Phase 3.
    """
    resolved: dict[str, str] = {}
    for target_key, ref in env_refs.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", target_key):
            raise SecurityPolicyError(f"Invalid environment variable name: {target_key}")
        if ref.startswith("env:"):
            source_name = ref[4:]
            value = os.environ.get(source_name)
            if value is None:
                raise SecurityPolicyError(f"Referenced environment variable '{source_name}' is not set.")
            resolved[target_key] = value
        elif target_key in ALLOWED_ENV_PASSTHROUGH_SAFE:
            resolved[target_key] = ref
        else:
            raise SecurityPolicyError(
                f"Use 'env:VAR_NAME' reference for '{target_key}' instead of storing raw values in config."
            )
    return resolved


def is_loopback_host_header(host_header: str) -> bool:
    """Validate HTTP Host header against loopback hosts (DNS rebinding protection)."""
    raw = host_header.strip().lower()
    if not raw:
        return False
    # Handle IPv6 bracketed host:port
    host = raw.split("]")[0] + "]" if raw.startswith("[") else raw.split(":")[0]
    return host in LOOPBACK_HOSTS


def is_allowed_host_header(
    host_header: str, *, allowed_hosts: list[str] | None = None, is_cloud: bool = False
) -> bool:
    """Validate Host header: loopback-only locally, explicit allowlist in cloud mode."""
    if not is_cloud:
        return is_loopback_host_header(host_header)
    raw = host_header.strip().lower()
    if not raw:
        return False
    host = raw.split("]")[0] + "]" if raw.startswith("[") else raw.split(":")[0]
    if host in LOOPBACK_HOSTS:
        return True
    normalized = {h.strip().lower().split(":")[0] for h in (allowed_hosts or []) if h.strip()}
    if not normalized:
        return False
    return host in normalized
