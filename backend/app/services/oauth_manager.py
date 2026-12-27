"""Real Google OAuth 2.0 loopback PKCE manager with token refresh + readiness diagnostics."""

from __future__ import annotations

import base64
import contextlib
import hashlib
import os
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.errors import AuthExpiredError, DownstreamError, ValidationError

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

# Least-privilege read-only scopes by default.
DEFAULT_SCOPES_BY_PROVIDER: dict[str, list[str]] = {
    "gmail": ["openid", "email", "https://www.googleapis.com/auth/gmail.readonly"],
    "google_drive": ["openid", "email", "https://www.googleapis.com/auth/drive.readonly"],
    "google_sheets": ["openid", "email", "https://www.googleapis.com/auth/spreadsheets.readonly"],
    "google_docs": ["openid", "email", "https://www.googleapis.com/auth/documents.readonly"],
    "google_calendar": ["openid", "email", "https://www.googleapis.com/auth/calendar.readonly"],
    "google_tasks": ["openid", "email", "https://www.googleapis.com/auth/tasks.readonly"],
    "youtube": [
        "openid",
        "email",
        "https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/yt-analytics.readonly",
    ],
}


@dataclass(frozen=True)
class PkceChallenge:
    code_verifier: str
    code_challenge: str
    state: str
    method: str = "S256"


@dataclass
class PendingOAuthSession:
    connection_id: str
    code_verifier: str
    redirect_uri: str
    created_at: float


class OAuthManager:
    """Manages official Google OAuth 2.0 PKCE flows and refresh without hardcoding secrets."""

    def __init__(self) -> None:
        self._pending: dict[str, PendingOAuthSession] = {}

    def _google_creds(self) -> tuple[str, str, str]:
        client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
        redirect_uri = os.environ.get(
            "GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/oauth/google/callback"
        ).strip()
        return client_id, client_secret, redirect_uri

    def create_pkce_challenge(self) -> PkceChallenge:
        verifier = secrets.token_urlsafe(48)
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        state = secrets.token_urlsafe(24)
        return PkceChallenge(code_verifier=verifier, code_challenge=challenge, state=state)

    def build_google_auth_url(
        self, *, connection_id: str, provider_id: str, scopes: list[str] | None = None
    ) -> dict[str, str]:
        client_id, _secret, redirect_uri = self._google_creds()
        if not client_id:
            raise ValidationError(
                "GOOGLE_CLIENT_ID is not set. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET "
                "to .env, or paste an OAuth access token manually in Credentials."
            )
        cutoff = time.time() - 600
        self._pending = {k: v for k, v in self._pending.items() if v.created_at >= cutoff}

        pkce = self.create_pkce_challenge()
        self._pending[pkce.state] = PendingOAuthSession(
            connection_id=connection_id,
            code_verifier=pkce.code_verifier,
            redirect_uri=redirect_uri,
            created_at=time.time(),
        )
        chosen_scopes = scopes or DEFAULT_SCOPES_BY_PROVIDER.get(
            provider_id, ["openid", "email"]
        )
        query = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": " ".join(chosen_scopes),
                "access_type": "offline",
                "prompt": "consent",
                "state": pkce.state,
                "code_challenge": pkce.code_challenge,
                "code_challenge_method": pkce.method,
            }
        )
        return {"authorization_url": f"{GOOGLE_AUTH_URL}?{query}", "state": pkce.state}

    async def exchange_google_callback(self, *, code: str, state: str) -> tuple[str, dict[str, Any], str]:
        session = self._pending.pop(state, None)
        if session is None or (time.time() - session.created_at) > 600:
            raise ValidationError("OAuth state is invalid or expired. Start sign-in again.")
        client_id, client_secret, _ = self._google_creds()
        try:
            async with httpx.AsyncClient(timeout=20.0, verify=True) as client:
                tok_resp = await client.post(
                    GOOGLE_TOKEN_URL,
                    data={
                        "code": code,
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "redirect_uri": session.redirect_uri,
                        "grant_type": "authorization_code",
                        "code_verifier": session.code_verifier,
                    },
                )
                if tok_resp.status_code >= 400:
                    raise DownstreamError(f"Google token exchange failed ({tok_resp.status_code}).")
                tokens = dict(tok_resp.json())
                if "expires_in" in tokens:
                    with contextlib.suppress(TypeError, ValueError):
                        tokens["expires_at"] = time.time() + int(tokens["expires_in"])
                access_token = str(tokens.get("access_token", ""))
                email = ""
                if access_token:
                    info_resp = await client.get(
                        GOOGLE_USERINFO_URL,
                        headers={"Authorization": f"Bearer {access_token}"},
                    )
                    if info_resp.status_code == 200:
                        email = str(info_resp.json().get("email", ""))
        except httpx.HTTPError as exc:
            raise DownstreamError(f"Google OAuth network error: {type(exc).__name__}") from exc
        return session.connection_id, tokens, email

    async def refresh_google_token(self, refresh_token: str) -> dict[str, Any]:
        """Exchange a stored Google refresh_token for a fresh access_token."""
        client_id, client_secret, _ = self._google_creds()
        if not client_id or not client_secret:
            raise AuthExpiredError(
                "Google access token expired and GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET are not configured for refresh."
            )
        try:
            async with httpx.AsyncClient(timeout=20.0, verify=True) as client:
                resp = await client.post(
                    GOOGLE_TOKEN_URL,
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                )
        except httpx.HTTPError as exc:
            raise DownstreamError(f"Google token refresh network error: {type(exc).__name__}") from exc
        if resp.status_code in {400, 401}:
            raise AuthExpiredError("Google refresh token was revoked or expired. Reconnect this account.")
        if resp.status_code >= 400:
            raise DownstreamError(f"Google token refresh failed ({resp.status_code}).")
        data = dict(resp.json())
        if "expires_in" in data:
            with contextlib.suppress(TypeError, ValueError):
                data["expires_at"] = time.time() + int(data["expires_in"])
        return data

    def create_mock_credential_payload(
        self,
        *,
        provider_id: str,
        account_alias: str,
        scopes: list[str],
        auth_state: str = "authorized",
    ) -> dict[str, Any]:
        """Used exclusively by isolated mock unit tests (never called for real connections)."""
        nonce = secrets.token_hex(6)
        return {
            "kind": "synthetic_mock_credential",
            "provider_id": provider_id,
            "account_alias": account_alias,
            "access_token": f"synthetic-mock-{provider_id}-{account_alias}-{nonce}",
            "scopes": scopes,
            "state": auth_state,
        }

    def phase2_readiness(self) -> dict[str, Any]:
        client_id, client_secret, redirect_uri = self._google_creds()
        configured = bool(client_id and client_secret)
        return {
            "google_oauth_enabled": configured,
            "reason": (
                "Google OAuth 2.0 PKCE is configured and ready."
                if configured
                else "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env to enable browser Google sign-in."
            ),
            "pkce_supported": True,
            "refresh_supported": True,
            "redirect_uri": redirect_uri,
            "default_gmail_scope": "https://www.googleapis.com/auth/gmail.readonly",
            "supported_google_providers": sorted(DEFAULT_SCOPES_BY_PROVIDER.keys()),
        }
