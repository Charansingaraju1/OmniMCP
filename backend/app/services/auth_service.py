"""Multi-user authentication for RelayVault cloud mode (stdlib scrypt + HS256 JWT)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, PermissionDeniedError, ValidationError
from app.db.base import get_db
from app.db.models import User


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_b64, dk_b64 = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(user: User) -> str:
    settings = get_settings()
    if len(settings.jwt_secret) < 16:
        raise RuntimeError("RELAYVAULT_JWT_SECRET must be set to at least 16 characters.")
    exp = datetime.now(UTC) + timedelta(hours=settings.jwt_ttl_hours)
    return jwt.encode(
        {"sub": user.id, "email": user.email, "exp": exp},
        settings.jwt_secret,
        algorithm="HS256",
    )


def decode_access_token(token: str) -> str:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise PermissionDeniedError("Invalid or expired session token.") from exc
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub:
        raise PermissionDeniedError("Malformed session token.")
    return sub


def register_user(db: Session, *, email: str, password: str, display_name: str = "") -> tuple[User, str]:
    clean_email = email.strip().lower()
    if "@" not in clean_email or len(clean_email) < 5:
        raise ValidationError("Enter a valid email address.")
    existing = db.scalar(select(User).where(User.email == clean_email))
    if existing is not None:
        raise ConflictError("An account with this email already exists.")
    user = User(
        id=f"usr_{uuid.uuid4().hex[:12]}",
        email=clean_email,
        password_hash=hash_password(password),
        display_name=display_name.strip() or clean_email.split("@")[0],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, create_access_token(user)


def authenticate_user(db: Session, *, email: str, password: str) -> tuple[User, str]:
    clean_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == clean_email))
    if user is None or not verify_password(password, user.password_hash):
        raise PermissionDeniedError("Invalid email or password.")
    return user, create_access_token(user)


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    """Resolve authenticated user when auth is enforced or Bearer token is supplied."""
    settings = get_settings()
    if not authorization or not authorization.lower().startswith("bearer "):
        if settings.auth_enforced:
            raise PermissionDeniedError("Authentication required. Please sign in.")
        return None
    token = authorization[7:].strip()
    user_id = decode_access_token(token)
    user = db.get(User, user_id)
    if user is None:
        raise PermissionDeniedError("User session is no longer valid.")
    return user
