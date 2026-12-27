"""Mock Google Drive native adapter (Phase 1 synthetic documents)."""

from __future__ import annotations

from typing import Any

from app.core.errors import NotFoundError
from app.providers.base import HealthCheckResult, NativeProviderAdapter, ToolDefinition

_SYNTHETIC_FILES: dict[str, list[dict[str, Any]]] = {
    "college": [
        {
            "id": "drv-c-1",
            "name": "DBMS_Lab_Assignment_6_ER_Diagram.pdf",
            "mime_type": "application/pdf",
            "modified_at": "2026-12-20",
            "folder": "Semester 6 / DBMS",
        },
        {
            "id": "drv-c-2",
            "name": "RelayVault_Capstone_Architecture_Notes.docx",
            "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "modified_at": "2026-12-22",
            "folder": "Major Project",
        },
        {
            "id": "drv-c-3",
            "name": "Placement_Resume_Draft_2027.pdf",
            "mime_type": "application/pdf",
            "modified_at": "2026-12-18",
            "folder": "Placements",
        },
    ],
    "personal": [
        {
            "id": "drv-p-1",
            "name": "2026_Personal_Expense_Sheet.xlsx",
            "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "modified_at": "2026-12-15",
            "folder": "Finance",
        }
    ],
}

_DRIVE_TOOLS: list[ToolDefinition] = [
    ToolDefinition(
        raw_name="search_files",
        description="[MOCK] Search synthetic documents in this Google Drive account.",
        input_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Filename or folder keyword"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        risk_level="read",
        requires_approval=False,
        metadata={"is_mock": True, "scope": "drive.readonly"},
    ),
    ToolDefinition(
        raw_name="share_file",
        description="[MOCK] Share a Drive file externally (REQUIRES HUMAN APPROVAL).",
        input_schema={
            "type": "object",
            "properties": {
                "file_id": {"type": "string"},
                "recipient_email": {"type": "string"},
                "role": {"type": "string", "enum": ["viewer", "commenter", "editor"], "default": "viewer"},
            },
            "required": ["file_id", "recipient_email"],
            "additionalProperties": False,
        },
        risk_level="sensitive",
        requires_approval=True,
        metadata={"is_mock": True, "scope": "drive.file"},
    ),
]


class MockDriveAdapter(NativeProviderAdapter):
    provider_id = "gdrive_mock"

    def discover_tools(self) -> list[ToolDefinition]:
        return list(_DRIVE_TOOLS)

    async def health_check(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        auth_state: str,
        has_credential: bool,
    ) -> HealthCheckResult:
        if not has_credential or auth_state in {"expired", "revoked"}:
            return HealthCheckResult(
                healthy=False,
                auth_state=auth_state if has_credential else "revoked",
                status="expired",
                message="Mock Drive authorization expired or missing. Reconnect to restore.",
            )
        return HealthCheckResult(
            healthy=True,
            auth_state="authorized",
            status="healthy",
            message=f"Mock Google Drive healthy ({account_identity or account_alias}). Synthetic data only.",
        )

    async def execute_tool(
        self,
        *,
        connection_id: str,
        account_alias: str,
        account_identity: str,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        files = _SYNTHETIC_FILES.get(account_alias, [])
        if tool_name == "search_files":
            query = str(arguments["query"]).strip().lower()
            matched = [
                f
                for f in files
                if not query or query in f["name"].lower() or query in f["folder"].lower()
            ]
            return {
                "account": account_identity or f"{account_alias}@mock.example",
                "query": arguments["query"],
                "count": len(matched),
                "files": matched,
                "note": "SYNTHETIC DEMO DATA — no real Google Drive API called.",
            }
        if tool_name == "share_file":
            return {
                "simulated": True,
                "file_id": arguments["file_id"],
                "recipient_email": arguments["recipient_email"],
                "role": arguments.get("role", "viewer"),
                "note": "SIMULATED SHARE ONLY — approved by human, no real file shared.",
            }
        raise NotFoundError(f"Unknown Drive mock tool '{tool_name}'.")
