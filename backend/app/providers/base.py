"""Provider adapter protocol and shared tool/health dataclasses."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolDefinition:
    """Normalized tool contract discovered from a native adapter or external MCP server."""

    raw_name: str
    description: str
    input_schema: dict[str, Any]
    risk_level: str = "read"  # read | write | sensitive | destructive
    requires_approval: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HealthCheckResult:
    healthy: bool
    auth_state: str  # authorized | expired | revoked | error
    status: str  # healthy | expired | error | warning
    message: str


class NativeProviderAdapter(ABC):
    """Interface every native API provider adapter implements.

    Adding a new provider only requires implementing this interface and
    registering it in `registry_loader.py`.
    """

    provider_id: str

    @abstractmethod
    def discover_tools(self) -> list[ToolDefinition]:
        """Return all tools supported by this provider."""

    @abstractmethod
    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        """Check connection authorization and reachability independently."""

    @abstractmethod
    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute a validated tool call against the specific account."""
