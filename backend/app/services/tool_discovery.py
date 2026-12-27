"""Tool discovery, JSON schema normalization, and collision-free namespacing."""

from __future__ import annotations

import hashlib
import re
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Connection, ToolCatalogEntry, utcnow
from app.providers.base import ToolDefinition

MAX_MCP_TOOL_NAME_LEN = 64

RESERVED_MANAGEMENT_TOOLS = frozenset(
    {
        "list_providers",
        "list_connections",
        "list_workspaces",
        "get_connection_status",
        "list_connection_tools",
        "search_available_tools",
        "get_tool_schema",
        "test_connection",
        "get_usage_summary",
        "list_pending_approvals",
        "invoke_connection_tool",
    }
)


def _sanitize_part(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_") or "item"


def build_namespaced_tool_name(
    *,
    provider_id: str,
    account_alias: str,
    raw_tool_name: str,
    connection_id: str,
    taken: set[str],
) -> str:
    """Create a readable, deterministic MCP-safe tool name with zero collisions."""
    prov = _sanitize_part(provider_id.replace("_mock", "").replace("_mcp", ""))
    alias = _sanitize_part(account_alias)
    tool = _sanitize_part(raw_tool_name)
    candidate = f"{prov}_{alias}_{tool}"

    if (
        len(candidate) <= MAX_MCP_TOOL_NAME_LEN
        and candidate not in taken
        and candidate not in RESERVED_MANAGEMENT_TOOLS
    ):
        return candidate

    short_hash = hashlib.sha256(f"{connection_id}:{raw_tool_name}".encode()).hexdigest()[:6]
    suffix = f"_{short_hash}"
    trimmed = candidate[: MAX_MCP_TOOL_NAME_LEN - len(suffix)].rstrip("_")
    return f"{trimmed}{suffix}"


def normalize_input_schema(schema: dict[str, Any] | None) -> dict[str, Any]:
    """Ensure every discovered tool exposes a valid JSON Schema object."""
    if not isinstance(schema, dict) or schema.get("type") != "object":
        return {"type": "object", "properties": {}, "additionalProperties": True}
    normalized = dict(schema)
    normalized.setdefault("properties", {})
    return normalized


class ToolDiscoveryService:
    """Synchronizes discovered tools into SQLite with collision prevention."""

    def sync_connection_tools(
        self,
        db: Session,
        connection: Connection,
        tools: list[ToolDefinition],
    ) -> list[ToolCatalogEntry]:
        existing_rows = {
            row.raw_tool_name: row
            for row in db.scalars(
                select(ToolCatalogEntry).where(ToolCatalogEntry.connection_id == connection.id)
            ).all()
        }
        taken_global = set(
            db.scalars(
                select(ToolCatalogEntry.namespaced_name).where(
                    ToolCatalogEntry.connection_id != connection.id
                )
            ).all()
        )
        seen_names: set[str] = set()
        result: list[ToolCatalogEntry] = []

        for tool_def in tools:
            schema = normalize_input_schema(tool_def.input_schema)
            existing = existing_rows.get(tool_def.raw_name)
            namespaced = build_namespaced_tool_name(
                provider_id=connection.provider_id,
                account_alias=connection.account_alias,
                raw_tool_name=tool_def.raw_name,
                connection_id=connection.id,
                taken=taken_global | seen_names,
            )
            seen_names.add(namespaced)

            if existing is None:
                entry = ToolCatalogEntry(
                    id=f"tool_{uuid.uuid4().hex[:12]}",
                    connection_id=connection.id,
                    raw_tool_name=tool_def.raw_name,
                    namespaced_name=namespaced,
                    description=tool_def.description,
                    input_schema=schema,
                    risk_level=tool_def.risk_level,
                    requires_approval=tool_def.requires_approval,
                    enabled=True,
                    metadata_json=dict(tool_def.metadata),
                    discovered_at=utcnow(),
                )
                db.add(entry)
                result.append(entry)
            else:
                existing.namespaced_name = namespaced
                existing.description = tool_def.description
                existing.input_schema = schema
                existing.risk_level = tool_def.risk_level
                existing.requires_approval = tool_def.requires_approval
                existing.metadata_json = dict(tool_def.metadata)
                existing.discovered_at = utcnow()
                result.append(existing)

        # Remove tools that disappeared on the downstream server
        incoming_raw = {t.raw_name for t in tools}
        for raw_name, row in existing_rows.items():
            if raw_name not in incoming_raw:
                db.delete(row)

        db.commit()
        for entry in result:
            db.refresh(entry)
        return result
