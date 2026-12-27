"""OS-backed Credential Vault abstraction.

Secrets are stored in Windows Credential Manager (via `keyring` / `WinVaultKeyring`)
and never written to SQLite. Only `credential_ref` pointers exist in the database.
"""

from __future__ import annotations

import json
import threading
from abc import ABC, abstractmethod
from typing import Any

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from app.core.config import get_settings


class CredentialVault(ABC):
    """Abstract vault storing JSON secret payloads keyed by credential_ref."""

    backend_name: str

    @abstractmethod
    def put(self, credential_ref: str, payload: dict[str, Any]) -> None:
        """Store or overwrite a secret payload."""

    @abstractmethod
    def get(self, credential_ref: str) -> dict[str, Any] | None:
        """Fetch a secret payload, or None if missing."""

    @abstractmethod
    def exists(self, credential_ref: str) -> bool:
        """Return True if a credential entry exists without exposing its contents."""

    @abstractmethod
    def delete(self, credential_ref: str) -> None:
        """Delete a credential entry if present."""

    def health_probe(self) -> dict[str, Any]:
        """Verify read/write/delete round-trip using a temporary key."""
        probe_ref = "relayvault://internal/vault_probe"
        try:
            self.put(probe_ref, {"probe": True})
            loaded = self.get(probe_ref)
            self.delete(probe_ref)
            ok = loaded == {"probe": True}
            return {"ok": ok, "backend": self.backend_name}
        except (KeyringError, OSError, RuntimeError, ValueError) as exc:
            return {"ok": False, "backend": self.backend_name, "error": str(exc)}


class KeyringVault(CredentialVault):
    """OS Credential Manager vault backed by `keyring`."""

    def __init__(self, service_name: str = "RelayVault") -> None:
        self._service_name = service_name
        active = keyring.get_keyring()
        self.backend_name = f"keyring:{active.__class__.__name__}"

    def put(self, credential_ref: str, payload: dict[str, Any]) -> None:
        serialized = json.dumps(payload, separators=(",", ":"))
        keyring.set_password(self._service_name, credential_ref, serialized)

    def get(self, credential_ref: str) -> dict[str, Any] | None:
        raw = keyring.get_password(self._service_name, credential_ref)
        if raw is None:
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {"raw_present": True}
        return data if isinstance(data, dict) else {"value": data}

    def exists(self, credential_ref: str) -> bool:
        return keyring.get_password(self._service_name, credential_ref) is not None

    def delete(self, credential_ref: str) -> None:
        try:
            keyring.delete_password(self._service_name, credential_ref)
        except PasswordDeleteError:
            return


class InMemoryVault(CredentialVault):
    """In-memory vault for isolated automated tests and dev sandboxes."""

    backend_name = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, str] = {}

    def put(self, credential_ref: str, payload: dict[str, Any]) -> None:
        with self._lock:
            self._store[credential_ref] = json.dumps(payload, separators=(",", ":"))

    def get(self, credential_ref: str) -> dict[str, Any] | None:
        with self._lock:
            raw = self._store.get(credential_ref)
        if raw is None:
            return None
        data = json.loads(raw)
        return data if isinstance(data, dict) else {"value": data}

    def exists(self, credential_ref: str) -> bool:
        with self._lock:
            return credential_ref in self._store

    def delete(self, credential_ref: str) -> None:
        with self._lock:
            self._store.pop(credential_ref, None)


class EncryptedDatabaseVault(CredentialVault):
    """Cloud-ready vault encrypting JSON payloads with Fernet before storing in SQL/Postgres."""

    backend_name = "db_encrypted:fernet"

    def __init__(self, master_key: str) -> None:
        from cryptography.fernet import Fernet

        if not master_key.strip():
            raise ValueError("RELAYVAULT_MASTER_KEY is required when vault_backend='db_encrypted'.")
        self._fernet = Fernet(master_key.strip().encode("utf-8"))

    def put(self, credential_ref: str, payload: dict[str, Any]) -> None:
        from app.db import base as db_base
        from app.db.models import EncryptedSecret

        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        token = self._fernet.encrypt(raw).decode("utf-8")
        with db_base.SessionLocal() as db:
            row = db.get(EncryptedSecret, credential_ref)
            if row is None:
                db.add(EncryptedSecret(credential_ref=credential_ref, ciphertext=token))
            else:
                row.ciphertext = token
            db.commit()

    def get(self, credential_ref: str) -> dict[str, Any] | None:
        from app.db import base as db_base
        from app.db.models import EncryptedSecret

        with db_base.SessionLocal() as db:
            row = db.get(EncryptedSecret, credential_ref)
            if row is None:
                return None
            decrypted = self._fernet.decrypt(row.ciphertext.encode("utf-8")).decode("utf-8")
        data = json.loads(decrypted)
        return data if isinstance(data, dict) else {"value": data}

    def exists(self, credential_ref: str) -> bool:
        from app.db import base as db_base
        from app.db.models import EncryptedSecret

        with db_base.SessionLocal() as db:
            return db.get(EncryptedSecret, credential_ref) is not None

    def delete(self, credential_ref: str) -> None:
        from app.db import base as db_base
        from app.db.models import EncryptedSecret

        with db_base.SessionLocal() as db:
            row = db.get(EncryptedSecret, credential_ref)
            if row is not None:
                db.delete(row)
                db.commit()


_vault_singleton: CredentialVault | None = None


def build_credential_ref(connection_id: str, slot: str = "secret") -> str:
    """Create a deterministic vault pointer stored in SQLite/Postgres."""
    return f"relayvault://conn/{connection_id}/{slot}"


def get_vault() -> CredentialVault:
    global _vault_singleton
    if _vault_singleton is None:
        settings = get_settings()
        if settings.vault_backend == "memory":
            _vault_singleton = InMemoryVault()
        elif settings.vault_backend == "db_encrypted" or settings.is_cloud:
            _vault_singleton = EncryptedDatabaseVault(settings.master_key)
        else:
            _vault_singleton = KeyringVault(service_name=settings.keyring_service)
    return _vault_singleton


def set_vault_override(vault: CredentialVault | None) -> None:
    """Allow tests to inject an isolated InMemoryVault cleanly."""
    global _vault_singleton
    _vault_singleton = vault
