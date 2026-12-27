"""Redacted activity/audit logger persisted to SQLite."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.redaction import redact_text, redact_value
from app.db.models import ActivityLog


class ActivityLogger:
    """Records security-relevant actions with automatic credential redaction."""

    def log(
        self,
        db: Session,
        *,
        action: str,
        status: str,
        summary: str,
        actor: str = "system",
        connection_id: str | None = None,
        connection_label: str = "",
        workspace_id: str | None = None,
        tool_name: str = "",
        metadata: dict[str, Any] | None = None,
        commit: bool = True,
    ) -> ActivityLog:
        entry = ActivityLog(
            id=f"log_{uuid.uuid4().hex[:12]}",
            actor=actor,
            action=action,
            connection_id=connection_id,
            connection_label=connection_label,
            workspace_id=workspace_id,
            tool_name=tool_name,
            status=status,
            summary=redact_text(summary),
            metadata_json=redact_value(metadata or {}),
        )
        db.add(entry)
        if commit:
            db.commit()
            db.refresh(entry)
        return entry

    def list_logs(
        self,
        db: Session,
        *,
        limit: int = 100,
        connection_id: str | None = None,
        status: str | None = None,
        action: str | None = None,
    ) -> list[ActivityLog]:
        stmt = select(ActivityLog).order_by(ActivityLog.timestamp.desc())
        if connection_id:
            stmt = stmt.where(ActivityLog.connection_id == connection_id)
        if status:
            stmt = stmt.where(ActivityLog.status == status)
        if action:
            stmt = stmt.where(ActivityLog.action.ilike(f"%{action}%"))
        stmt = stmt.limit(max(1, min(limit, 500)))
        return list(db.scalars(stmt).all())
