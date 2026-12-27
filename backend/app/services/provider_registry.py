"""Provider registry syncing catalog metadata and adapter lookups."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Connection, ProviderRecord
from app.providers.base import NativeProviderAdapter
from app.providers.registry_loader import BUILTIN_ADAPTERS, PROVIDER_CATALOG
from app.schemas.api import ProviderOut


class ProviderRegistry:
    """Manages native provider adapters and provider catalog entries."""

    def sync_catalog(self, db: Session) -> None:
        for meta in PROVIDER_CATALOG:
            pid = str(meta["id"])
            existing = db.get(ProviderRecord, pid)
            if existing is None:
                db.add(ProviderRecord(**meta))
            else:
                for key, val in meta.items():
                    if key != "id":
                        setattr(existing, key, val)
        db.commit()

    def get_adapter(self, provider_id: str) -> NativeProviderAdapter | None:
        return BUILTIN_ADAPTERS.get(provider_id)

    def get_provider(self, db: Session, provider_id: str) -> ProviderRecord | None:
        return db.get(ProviderRecord, provider_id)

    def list_providers(self, db: Session) -> list[ProviderOut]:
        counts = dict(
            db.execute(
                select(Connection.provider_id, func.count(Connection.id)).group_by(
                    Connection.provider_id
                )
            ).all()
        )
        rows = list(db.scalars(select(ProviderRecord).order_by(ProviderRecord.name)).all())
        if not get_settings().seed_demo_data:
            rows = [p for p in rows if not p.is_mock]
        return [
            ProviderOut(
                id=p.id,
                name=p.name,
                category=p.category,
                integration_type=p.integration_type,
                implementation_status=p.implementation_status,
                auth_method=p.auth_method,
                description=p.description,
                capabilities=list(p.capabilities or []),
                rate_limit_note=p.rate_limit_note,
                is_mock=p.is_mock,
                supports_multi_account=p.supports_multi_account,
                docs_url=p.docs_url,
                connection_count=int(counts.get(p.id, 0)),
            )
            for p in rows
        ]
