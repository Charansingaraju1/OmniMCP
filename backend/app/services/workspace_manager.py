"""Workspace manager supporting local single-user and cloud tenant-scoped workspaces."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.db.models import Connection, ToolCatalogEntry, Workspace
from app.schemas.api import WorkspaceCreate, WorkspaceOut, WorkspaceUpdate


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")
    return slug[:48] or f"ws_{uuid.uuid4().hex[:6]}"


class WorkspaceManager:
    """CRUD and policy management for RelayVault workspaces."""

    def list_workspaces(
        self, db: Session, *, owner_user_id: str | None = None
    ) -> list[WorkspaceOut]:
        conn_stmt = select(Connection.workspace_id, func.count(Connection.id))
        tool_stmt = select(Connection.workspace_id, func.count(ToolCatalogEntry.id)).join(
            ToolCatalogEntry, ToolCatalogEntry.connection_id == Connection.id
        )
        ws_stmt = select(Workspace).order_by(Workspace.created_at)
        if owner_user_id is not None:
            conn_stmt = conn_stmt.where(Connection.owner_user_id == owner_user_id)
            tool_stmt = tool_stmt.where(Connection.owner_user_id == owner_user_id)
            ws_stmt = ws_stmt.where(Workspace.owner_user_id == owner_user_id)
        conn_counts = dict(db.execute(conn_stmt.group_by(Connection.workspace_id)).all())
        tool_counts = dict(db.execute(tool_stmt.group_by(Connection.workspace_id)).all())
        rows = list(db.scalars(ws_stmt).all())
        return [
            self._to_out(w, int(conn_counts.get(w.id, 0)), int(tool_counts.get(w.id, 0)))
            for w in rows
        ]

    def get_workspace(
        self, db: Session, workspace_id: str, *, owner_user_id: str | None = None
    ) -> Workspace:
        ws = db.get(Workspace, workspace_id)
        if ws is None or (owner_user_id is not None and ws.owner_user_id != owner_user_id):
            raise NotFoundError(f"Workspace '{workspace_id}' not found.")
        return ws

    def create_workspace(
        self, db: Session, data: WorkspaceCreate, *, owner_user_id: str | None = None
    ) -> WorkspaceOut:
        name = data.name.strip()
        slug = slugify(name)
        dup_stmt = select(Workspace).where((Workspace.name == name) | (Workspace.slug == slug))
        if owner_user_id is not None:
            dup_stmt = dup_stmt.where(Workspace.owner_user_id == owner_user_id)
        else:
            dup_stmt = dup_stmt.where(Workspace.owner_user_id.is_(None))
        existing = db.scalar(dup_stmt)
        if existing is not None:
            raise ConflictError(f"Workspace '{name}' already exists.")
        ws = Workspace(
            id=f"ws_{slug}_{uuid.uuid4().hex[:6]}",
            owner_user_id=owner_user_id,
            name=name,
            slug=slug,
            description=data.description.strip(),
            color=data.color,
            default_write_policy=data.default_write_policy,
            allowed_risk_levels=list(data.allowed_risk_levels),
        )
        db.add(ws)
        db.commit()
        db.refresh(ws)
        return self._to_out(ws, 0, 0)

    def update_workspace(
        self,
        db: Session,
        workspace_id: str,
        data: WorkspaceUpdate,
        *,
        owner_user_id: str | None = None,
    ) -> WorkspaceOut:
        ws = self.get_workspace(db, workspace_id, owner_user_id=owner_user_id)
        if data.name is not None:
            new_name = data.name.strip()
            dup_stmt = select(Workspace).where(Workspace.name == new_name, Workspace.id != ws.id)
            if owner_user_id is not None:
                dup_stmt = dup_stmt.where(Workspace.owner_user_id == owner_user_id)
            else:
                dup_stmt = dup_stmt.where(Workspace.owner_user_id.is_(None))
            if db.scalar(dup_stmt) is not None:
                raise ConflictError(f"Workspace '{new_name}' already exists.")
            ws.name = new_name
            ws.slug = slugify(new_name)
        if data.description is not None:
            ws.description = data.description.strip()
        if data.color is not None:
            ws.color = data.color
        if data.default_write_policy is not None:
            ws.default_write_policy = data.default_write_policy
        if data.allowed_risk_levels is not None:
            ws.allowed_risk_levels = list(data.allowed_risk_levels)
        db.commit()
        db.refresh(ws)
        conn_count = int(
            db.scalar(select(func.count(Connection.id)).where(Connection.workspace_id == ws.id))
            or 0
        )
        tool_count = int(
            db.scalar(
                select(func.count(ToolCatalogEntry.id))
                .join(Connection, ToolCatalogEntry.connection_id == Connection.id)
                .where(Connection.workspace_id == ws.id)
            )
            or 0
        )
        return self._to_out(ws, conn_count, tool_count)

    def delete_workspace(
        self, db: Session, workspace_id: str, *, owner_user_id: str | None = None
    ) -> None:
        ws = self.get_workspace(db, workspace_id, owner_user_id=owner_user_id)
        assigned = int(
            db.scalar(select(func.count(Connection.id)).where(Connection.workspace_id == ws.id))
            or 0
        )
        if assigned > 0:
            raise ConflictError(
                f"Cannot delete workspace '{ws.name}' while {assigned} connection(s) are assigned to it. Move them first."
            )
        db.delete(ws)
        db.commit()

    def _to_out(self, ws: Workspace, conn_count: int, tool_count: int) -> WorkspaceOut:
        return WorkspaceOut(
            id=ws.id,
            name=ws.name,
            slug=ws.slug,
            description=ws.description,
            color=ws.color,
            default_write_policy=ws.default_write_policy,
            allowed_risk_levels=list(ws.allowed_risk_levels or []),
            connection_count=conn_count,
            tool_count=tool_count,
            created_at=ws.created_at,
            updated_at=ws.updated_at,
        )
