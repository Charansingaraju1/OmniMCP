"""Permission engine and parameter-bound human approval enforcement.

SECURITY INVARIANT:
Approvals are bound to (connection_id, tool_name, sha256(canonical_params)),
expire after a TTL, and are consumed once on execution.
There is intentionally NO MCP tool that can approve an ApprovalRequest.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApprovalRequiredError, NotFoundError, PermissionDeniedError
from app.core.redaction import redact_value
from app.db.models import ApprovalRequest, Connection, ToolCatalogEntry, Workspace, utcnow


def canonical_params_hash(arguments: dict[str, Any]) -> str:
    """Compute a stable SHA-256 hash of canonicalized tool arguments."""
    canonical = json.dumps(arguments, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def classify_tool_risk(raw_tool_name: str, description: str = "") -> tuple[str, bool]:
    """Heuristic risk classification for dynamically discovered external MCP tools."""
    haystack = f"{raw_tool_name} {description}".lower()
    if any(k in haystack for k in ("delete", "remove", "drop", "destroy", "wipe", "purge")):
        return "destructive", True
    if any(k in haystack for k in ("transfer", "pay", "charge", "invoice", "purchase", "permission", "share", "send", "publish", "post_")):
        return "sensitive", True
    if any(k in haystack for k in ("create", "update", "write", "append", "trigger", "execute", "run_zap", "edit", "set_")):
        return "write", True
    return "read", False


class PermissionEngine:
    """Enforces workspace rules, connection read-only mode, and bound approvals."""

    def expire_stale_approvals(self, db: Session) -> None:
        now = utcnow()
        stale = list(
            db.scalars(
                select(ApprovalRequest).where(
                    ApprovalRequest.status.in_(["pending", "approved"]),
                    ApprovalRequest.expires_at <= now,
                )
            ).all()
        )
        for req in stale:
            req.status = "expired"
        if stale:
            db.commit()

    def enforce(
        self,
        db: Session,
        *,
        connection: Connection,
        workspace: Workspace,
        tool: ToolCatalogEntry,
        arguments: dict[str, Any],
        approval_id: str | None = None,
        actor: str = "mcp_client",
    ) -> ApprovalRequest | None:
        """Verify permission or raise ApprovalRequiredError / PermissionDeniedError.

        Returns the consumed ApprovalRequest when one was required and matched.
        """
        self.expire_stale_approvals(db)

        risk = tool.risk_level
        if risk not in workspace.allowed_risk_levels:
            raise PermissionDeniedError(
                f"Workspace '{workspace.name}' blocks '{risk}' risk tools.",
                details={
                    "workspace": workspace.name,
                    "tool": tool.raw_tool_name,
                    "risk_level": risk,
                },
            )

        needs_write = risk != "read" or tool.requires_approval

        if needs_write and connection.permission_mode == "read_only":
            raise PermissionDeniedError(
                f"Connection '{connection.display_name}' is in read_only mode. "
                "Switch it to 'approval_required' in Connections or Permissions before running write/sensitive tools.",
                details={
                    "connection_id": connection.id,
                    "permission_mode": connection.permission_mode,
                    "tool": tool.raw_tool_name,
                },
            )

        if needs_write and workspace.default_write_policy == "read_only":
            raise PermissionDeniedError(
                f"Workspace '{workspace.name}' enforces a read_only default policy.",
                details={"workspace_id": workspace.id, "tool": tool.raw_tool_name},
            )

        if not needs_write:
            return None

        params_hash = canonical_params_hash(arguments)

        if approval_id:
            req = db.get(ApprovalRequest, approval_id)
            if req is None:
                raise ApprovalRequiredError(
                    f"Approval request '{approval_id}' was not found.",
                    details={"approval_id": approval_id},
                )
            if req.status != "approved":
                raise ApprovalRequiredError(
                    f"Approval '{approval_id}' cannot be used (status={req.status}). "
                    "A human must approve it in RelayVault Permissions.",
                    details={"approval_id": approval_id, "status": req.status},
                )
            if req.expires_at <= utcnow():
                req.status = "expired"
                db.commit()
                raise ApprovalRequiredError(
                    f"Approval '{approval_id}' has expired. Request a new approval.",
                    details={"approval_id": approval_id},
                )
            if req.connection_id != connection.id or req.tool_name != tool.raw_tool_name or req.params_hash != params_hash:
                raise ApprovalRequiredError(
                    "Approval mismatch: approvals are strictly bound to the exact account, tool, and parameters.",
                    details={
                        "approval_id": approval_id,
                        "expected_connection_id": req.connection_id,
                        "actual_connection_id": connection.id,
                        "expected_tool": req.tool_name,
                        "actual_tool": tool.raw_tool_name,
                    },
                )
            # Single-use consumption prevents replay attacks
            req.status = "consumed"
            db.commit()
            return req

        # Look for an existing pending request matching exact binding to avoid spam
        existing = db.scalar(
            select(ApprovalRequest).where(
                ApprovalRequest.connection_id == connection.id,
                ApprovalRequest.tool_name == tool.raw_tool_name,
                ApprovalRequest.params_hash == params_hash,
                ApprovalRequest.status == "pending",
            )
        )
        if existing is None:
            ttl = get_settings().approval_ttl_minutes
            existing = ApprovalRequest(
                id=f"apr_{uuid.uuid4().hex[:12]}",
                connection_id=connection.id,
                connection_label=f"{connection.display_name} ({connection.account_alias})",
                tool_name=tool.raw_tool_name,
                risk_level=risk,
                redacted_params=redact_value(arguments),
                params_hash=params_hash,
                reason=f"Tool '{tool.raw_tool_name}' ({risk}) modifies external state or accesses sensitive operations.",
                requested_by=actor,
                status="pending",
                expires_at=utcnow() + timedelta(minutes=ttl),
            )
            db.add(existing)
            db.commit()
            db.refresh(existing)

        raise ApprovalRequiredError(
            f"Human approval required for '{tool.raw_tool_name}' on '{connection.display_name}'. "
            f"Approve request '{existing.id}' in the RelayVault Permissions page, then re-invoke with approval_id='{existing.id}'.",
            details={
                "approval_id": existing.id,
                "connection_id": connection.id,
                "tool_name": tool.raw_tool_name,
                "risk_level": risk,
                "params_hash": existing.params_hash,
                "expires_at": existing.expires_at.isoformat(),
            },
        )

    def decide(self, db: Session, approval_id: str, decision: str) -> ApprovalRequest:
        self.expire_stale_approvals(db)
        req = db.get(ApprovalRequest, approval_id)
        if req is None:
            raise NotFoundError(f"Approval request '{approval_id}' not found.")
        if req.status != "pending":
            raise PermissionDeniedError(
                f"Cannot decide approval '{approval_id}' because status is '{req.status}'."
            )
        req.status = decision
        req.decided_at = utcnow()
        db.commit()
        db.refresh(req)
        return req

    def list_approvals(self, db: Session, status: str | None = None) -> list[ApprovalRequest]:
        self.expire_stale_approvals(db)
        stmt = select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc())
        if status:
            stmt = stmt.where(ApprovalRequest.status == status)
        return list(db.scalars(stmt).all())
