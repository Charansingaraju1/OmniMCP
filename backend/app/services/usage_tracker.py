"""Real recorded usage tracker (never invents metrics, supports tenant scoping)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Connection, ProviderRecord, UsageRecord, Workspace


class UsageTracker:
    """Records tool execution telemetry and computes real summaries."""

    def record(
        self,
        db: Session,
        *,
        connection_id: str,
        provider_id: str,
        workspace_id: str,
        tool_name: str,
        duration_ms: float,
        status: str,
        estimated_units: int = 1,
        commit: bool = True,
    ) -> UsageRecord:
        rec = UsageRecord(
            id=f"use_{uuid.uuid4().hex[:12]}",
            connection_id=connection_id,
            provider_id=provider_id,
            workspace_id=workspace_id,
            tool_name=tool_name,
            duration_ms=round(max(0.0, duration_ms), 2),
            status=status,
            estimated_units=estimated_units,
        )
        db.add(rec)
        if commit:
            db.commit()
            db.refresh(rec)
        return rec

    def summary(self, db: Session, *, connection_ids: set[str] | None = None) -> dict[str, Any]:
        if connection_ids is not None and len(connection_ids) == 0:
            return {
                "total_calls": 0,
                "ok_calls": 0,
                "error_calls": 0,
                "blocked_calls": 0,
                "avg_duration_ms": 0.0,
                "by_connection": [],
                "by_provider": [],
                "by_workspace": [],
                "recent_calls": [],
            }

        def _scope(stmt: Any) -> Any:
            return stmt.where(UsageRecord.connection_id.in_(connection_ids)) if connection_ids is not None else stmt

        total = int(db.scalar(_scope(select(func.count(UsageRecord.id)))) or 0)
        ok = int(db.scalar(_scope(select(func.count(UsageRecord.id)).where(UsageRecord.status == "ok"))) or 0)
        errors = int(db.scalar(_scope(select(func.count(UsageRecord.id)).where(UsageRecord.status == "error"))) or 0)
        blocked = int(db.scalar(_scope(select(func.count(UsageRecord.id)).where(UsageRecord.status == "blocked"))) or 0)
        avg_ms = float(db.scalar(_scope(select(func.avg(UsageRecord.duration_ms)))) or 0.0)

        conn_map = {c.id: c.display_name for c in db.scalars(select(Connection)).all()}
        prov_map = {p.id: p.name for p in db.scalars(select(ProviderRecord)).all()}
        ws_map = {w.id: w.name for w in db.scalars(select(Workspace)).all()}

        by_conn_rows = db.execute(
            _scope(
                select(
                    UsageRecord.connection_id,
                    func.count(UsageRecord.id),
                    func.avg(UsageRecord.duration_ms),
                )
            ).group_by(UsageRecord.connection_id)
        ).all()
        by_connection = [
            {
                "connection_id": cid,
                "label": conn_map.get(cid, cid),
                "calls": int(cnt),
                "avg_duration_ms": round(float(avg or 0.0), 2),
            }
            for cid, cnt, avg in by_conn_rows
        ]

        by_prov_rows = db.execute(
            _scope(select(UsageRecord.provider_id, func.count(UsageRecord.id))).group_by(
                UsageRecord.provider_id
            )
        ).all()
        by_provider = [
            {"provider_id": pid, "label": prov_map.get(pid, pid), "calls": int(cnt)}
            for pid, cnt in by_prov_rows
        ]

        by_ws_rows = db.execute(
            _scope(select(UsageRecord.workspace_id, func.count(UsageRecord.id))).group_by(
                UsageRecord.workspace_id
            )
        ).all()
        by_workspace = [
            {"workspace_id": wid, "label": ws_map.get(wid, wid), "calls": int(cnt)}
            for wid, cnt in by_ws_rows
        ]

        recent = list(
            db.scalars(_scope(select(UsageRecord)).order_by(UsageRecord.timestamp.desc()).limit(25)).all()
        )
        recent_calls = [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat(),
                "connection_id": r.connection_id,
                "connection_label": conn_map.get(r.connection_id, r.connection_id),
                "provider_id": r.provider_id,
                "tool_name": r.tool_name,
                "duration_ms": r.duration_ms,
                "status": r.status,
            }
            for r in recent
        ]

        return {
            "total_calls": total,
            "ok_calls": ok,
            "error_calls": errors,
            "blocked_calls": blocked,
            "avg_duration_ms": round(avg_ms, 2),
            "by_connection": sorted(by_connection, key=lambda x: x["calls"], reverse=True),
            "by_provider": sorted(by_provider, key=lambda x: x["calls"], reverse=True),
            "by_workspace": sorted(by_workspace, key=lambda x: x["calls"], reverse=True),
            "recent_calls": recent_calls,
        }
