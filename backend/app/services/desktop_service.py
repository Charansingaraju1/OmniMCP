"""Persisted desktop/launcher/tray preferences stored in SQLite app_settings."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AppSetting
from app.schemas.api import DesktopPreferences, DesktopPreferencesUpdate

PREFS_KEY = "desktop.preferences"


class DesktopPreferencesService:
    """Reads and updates desktop window, floating launcher, and startup settings."""

    def get(self, db: Session) -> DesktopPreferences:
        row = db.get(AppSetting, PREFS_KEY)
        if row is None or not isinstance(row.value_json, dict):
            return DesktopPreferences()
        return DesktopPreferences(**row.value_json)

    def update(self, db: Session, patch: DesktopPreferencesUpdate) -> DesktopPreferences:
        current = self.get(db).model_dump()
        updates: dict[str, Any] = patch.model_dump(exclude_unset=True)
        current.update(updates)
        validated = DesktopPreferences(**current)

        row = db.get(AppSetting, PREFS_KEY)
        if row is None:
            row = AppSetting(key=PREFS_KEY, value_json=validated.model_dump())
            db.add(row)
        else:
            row.value_json = validated.model_dump()
        db.commit()
        return validated
