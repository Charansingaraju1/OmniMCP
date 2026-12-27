"""Tests for OmniMCP real native adapters, OAuth refresh, Vercel env-secret stripping, 4 AI clients, and workflows."""

from __future__ import annotations

import time

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import AuthExpiredError, ValidationError
from app.main import create_app
from app.providers.real_adapters import (
    RealGitHubAdapter,
    RealGmailAdapter,
    RealGoogleCalendarAdapter,
    RealGoogleDriveAdapter,
    RealGoogleSheetsAdapter,
    RealNotionAdapter,
    RealSlackAdapter,
    RealTelegramAdapter,
)
from app.providers.real_adapters_ext import (
    RealCloudflareAdapter,
    RealGoogleDocsAdapter,
    RealGoogleTasksAdapter,
    RealVercelAdapter,
    RealYouTubeAdapter,
)
from app.schemas.api import ConnectionCreate, ConnectionUpdate, WorkspaceCreate
from app.services.config_manager import ConfigurationManager
from app.services.connection_registry import ConnectionRegistry
from app.services.credential_vault import InMemoryVault, build_credential_ref
from app.services.oauth_manager import OAuthManager
from app.services.provider_registry import ProviderRegistry
from app.services.workflows import ACTIVITY_TAGS, build_workflows_status
from app.services.workspace_manager import WorkspaceManager


def test_clean_catalog_hides_mock_providers_and_covers_12_categories(db: Session) -> None:
    provs = ProviderRegistry().list_providers(db)
    assert all(not p.is_mock for p in provs)
    ids = {p.id for p in provs}
    for real_id in (
        "gmail",
        "google_drive",
        "google_sheets",
        "google_docs",
        "google_calendar",
        "google_tasks",
        "github",
        "github_mcp",
        "vercel",
        "vercel_mcp",
        "cloudflare",
        "cloudflare_mcp",
        "youtube",
        "notion",
        "slack",
        "telegram",
        "zapier_mcp",
        "custom_mcp",
    ):
        assert real_id in ids
    categories = {p.category for p in provs}
    assert len(categories) == 12


async def test_real_connection_has_no_synthetic_token_and_reports_pending(
    db: Session, vault: InMemoryVault
) -> None:
    ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="Default"))
    reg = ConnectionRegistry()
    conn = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="github",
            workspace_id=ws.id,
            display_name="My GitHub",
            account_alias="main",
            account_identity="me@example.com",
            activity_tags=["College", "Personal Projects"],
        ),
    )
    assert conn.is_mock is False
    assert conn.status == "warning"
    assert conn.auth_state == "pending"
    assert conn.config_json["activity_tags"] == ["College", "Personal Projects"]
    assert vault.exists(conn.credential_ref) is False

    updated = reg.update_connection(
        db, conn.id, ConnectionUpdate(activity_tags=["Stickman", "Career"])
    )
    assert updated.config_json["activity_tags"] == ["Stickman", "Career"]

    health = await RealGitHubAdapter().health_check(
        connection_id=conn.id,
        account_alias="main",
        account_identity="me@example.com",
        auth_state="pending",
        has_credential=False,
    )
    assert health.healthy is False
    assert health.auth_state == "pending"

    with pytest.raises(AuthExpiredError):
        await RealGitHubAdapter().execute_tool(
            connection_id=conn.id,
            account_alias="main",
            account_identity="",
            tool_name="list_repositories",
            arguments={},
        )

    wf = build_workflows_status(db)
    assert "Stickman" in ACTIVITY_TAGS
    stickman = next(w for w in wf if w["id"] == "stickman")
    assert stickman["tagged_connections"][0]["account_identity"] == "me@example.com"


async def test_real_adapters_official_headers_env_secret_redaction_and_approval_gates(
    vault: InMemoryVault, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        calls.append((request.method, url, dict(request.headers)))
        if "api.github.com/user/repos" in url:
            return httpx.Response(200, json=[{"full_name": "me/demo", "private": False, "html_url": "https://github.com/me/demo", "description": "ok"}])
        if "api.github.com/user" in url:
            return httpx.Response(200, json={"login": "octocat"})
        if "api.github.com/repos/me/demo/branches" in url:
            return httpx.Response(200, json=[{"name": "main"}])
        if "api.vercel.com/v2/user" in url:
            return httpx.Response(200, json={"user": {"email": "dev@example.com"}})
        if "api.vercel.com/v9/projects/proj1/env" in url:
            return httpx.Response(
                200,
                json={"envs": [{"id": "e1", "key": "API_SECRET", "value": "SUPER_SECRET_VALUE_999", "target": ["production"], "type": "encrypted"}]},
            )
        if "api.cloudflare.com/client/v4/user/tokens/verify" in url:
            return httpx.Response(200, json={"success": True, "result": {"status": "active"}})
        if "api.cloudflare.com/client/v4/accounts" in url:
            return httpx.Response(200, json={"success": True, "result": [{"id": "acc1", "name": "Student"}]})
        if "youtube/v3/channels" in url:
            return httpx.Response(200, json={"items": [{"snippet": {"title": "My Channel"}}]})
        if "docs.googleapis.com/v1/documents/doc1" in url:
            return httpx.Response(
                200,
                json={"documentId": "doc1", "title": "Script", "body": {"content": [{"paragraph": {"elements": [{"textRun": {"content": "Hello Stickman\n"}}]}}]}},
            )
        if "tasks.googleapis.com/tasks/v1/users/@me/lists" in url:
            return httpx.Response(200, json={"items": [{"id": "l1", "title": "College"}]})
        if "gmail.googleapis.com/gmail/v1/users/me/messages/m1" in url:
            return httpx.Response(
                200,
                json={"payload": {"parts": [{"filename": "resume.pdf", "mimeType": "application/pdf", "body": {"attachmentId": "att1", "size": 4200}}]}},
            )
        if "api.telegram.org" in url:
            return httpx.Response(200, json={"ok": True, "result": {"username": "my_bot"}})
        if "api.notion.com" in url:
            return httpx.Response(200, json={"name": "OmniMCP Bot"})
        if "slack.com/api/auth.test" in url:
            return httpx.Response(200, json={"ok": True, "team": "Dev", "user": "bot"})
        return httpx.Response(200, json={"emailAddress": "me@gmail.com"})

    real_async_client = httpx.AsyncClient

    def mock_client(*args: object, **kwargs: object) -> httpx.AsyncClient:
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_async_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", mock_client)

    cid = "conn_real_1"
    vault.put(build_credential_ref(cid), {"secret": "unit-test-token-12345"})

    gh = RealGitHubAdapter()
    assert any(t.raw_name == "create_issue" and t.requires_approval for t in gh.discover_tools())
    assert any(t.raw_name == "create_branch" and t.requires_approval for t in gh.discover_tools())
    assert any(t.raw_name == "create_pull_request" and t.requires_approval for t in gh.discover_tools())
    res = await gh.health_check(connection_id=cid, account_alias="a", account_identity="", auth_state="pending", has_credential=True)
    assert res.healthy is True and "@octocat" in res.message
    repos = await gh.execute_tool(connection_id=cid, account_alias="a", account_identity="", tool_name="list_repositories", arguments={})
    assert repos["repositories"][0]["full_name"] == "me/demo"

    # Vercel MUST strip env var secret values completely!
    vercel = RealVercelAdapter()
    assert any(t.raw_name == "redeploy_production" and t.requires_approval for t in vercel.discover_tools())
    assert any(t.raw_name == "delete_deployment" and t.requires_approval for t in vercel.discover_tools())
    assert (await vercel.health_check(connection_id=cid, account_alias="v", account_identity="", auth_state="pending", has_credential=True)).healthy
    envs = await vercel.execute_tool(connection_id=cid, account_alias="v", account_identity="", tool_name="list_project_env_names", arguments={"project_id": "proj1"})
    assert "SUPER_SECRET_VALUE_999" not in str(envs)
    assert envs["env_vars"][0]["key"] == "API_SECRET"

    # Cloudflare approval gates & account listing
    cf = RealCloudflareAdapter()
    assert any(t.raw_name == "create_dns_record" and t.requires_approval for t in cf.discover_tools())
    assert any(t.raw_name == "delete_dns_record" and t.requires_approval for t in cf.discover_tools())
    assert (await cf.health_check(connection_id=cid, account_alias="c", account_identity="", auth_state="pending", has_credential=True)).healthy
    accs = await cf.execute_tool(connection_id=cid, account_alias="c", account_identity="", tool_name="list_accounts", arguments={})
    assert accs["result"][0]["name"] == "Student"

    # YouTube draft-only local prep + approval-gated mutations
    yt = RealYouTubeAdapter()
    assert any(t.raw_name == "update_video_metadata" and t.requires_approval for t in yt.discover_tools())
    assert any(t.raw_name == "post_comment" and t.requires_approval for t in yt.discover_tools())
    draft = await yt.execute_tool(connection_id=cid, account_alias="y", account_identity="", tool_name="prepare_video_metadata", arguments={"title": "Ep 1", "tags": ["stickman"]})
    assert draft["draft_only"] is True
    assert (await yt.health_check(connection_id=cid, account_alias="y", account_identity="", auth_state="pending", has_credential=True)).healthy

    # Google Docs / Tasks / Gmail attachments / Drive / Sheets / Calendar
    docs = RealGoogleDocsAdapter()
    doc_out = await docs.execute_tool(connection_id=cid, account_alias="d", account_identity="", tool_name="get_document", arguments={"document_id": "doc1"})
    assert "Hello Stickman" in doc_out["text"]

    tasks = RealGoogleTasksAdapter()
    assert (await tasks.health_check(connection_id=cid, account_alias="t", account_identity="", auth_state="pending", has_credential=True)).healthy

    gmail = RealGmailAdapter()
    atts = await gmail.execute_tool(connection_id=cid, account_alias="g", account_identity="", tool_name="list_attachments", arguments={"message_id": "m1"})
    assert atts["attachments"][0]["filename"] == "resume.pdf"
    assert any(t.raw_name == "send_email" and t.requires_approval for t in gmail.discover_tools())

    assert any(t.raw_name == "export_google_doc" for t in RealGoogleDriveAdapter().discover_tools())
    assert any(t.raw_name == "update_range" and t.requires_approval for t in RealGoogleSheetsAdapter().discover_tools())
    assert any(t.raw_name == "create_event" and t.requires_approval for t in RealGoogleCalendarAdapter().discover_tools())

    assert (await RealTelegramAdapter().health_check(connection_id=cid, account_alias="a", account_identity="", auth_state="pending", has_credential=True)).healthy
    assert (await RealNotionAdapter().health_check(connection_id=cid, account_alias="a", account_identity="", auth_state="pending", has_credential=True)).healthy
    assert (await RealSlackAdapter().health_check(connection_id=cid, account_alias="a", account_identity="", auth_state="pending", has_credential=True)).healthy

    assert any(hdrs.get("authorization", "").lower() == "bearer unit-test-token-12345" for _, _, hdrs in calls)
    assert any(hdrs.get("notion-version") == "2022-06-28" for _, _, hdrs in calls)


async def test_google_oauth_pkce_and_auto_refresh(
    vault: InMemoryVault, monkeypatch: pytest.MonkeyPatch
) -> None:
    mgr = OAuthManager()
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    assert mgr.phase2_readiness()["google_oauth_enabled"] is False
    with pytest.raises(ValidationError):
        mgr.build_google_auth_url(connection_id="c1", provider_id="gmail")

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    assert mgr.phase2_readiness()["google_oauth_enabled"] is True
    assert mgr.phase2_readiness()["refresh_supported"] is True
    out = mgr.build_google_auth_url(connection_id="c1", provider_id="youtube")
    assert "accounts.google.com/o/oauth2/v2/auth" in out["authorization_url"]
    assert "youtube.readonly" in out["authorization_url"]
    assert "code_challenge_method=S256" in out["authorization_url"]

    def handler(request: httpx.Request) -> httpx.Response:
        if "oauth2.googleapis.com/token" in str(request.url):
            return httpx.Response(200, json={"access_token": "fresh-tok-999", "expires_in": 3600})
        assert request.headers.get("authorization") == "Bearer fresh-tok-999"
        return httpx.Response(200, json={"emailAddress": "refreshed@gmail.com"})

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *a, **kw: real_async_client(*a, **{**kw, "transport": httpx.MockTransport(handler)}),
    )

    cid = "conn_refresh_1"
    vault.put(
        build_credential_ref(cid),
        {"access_token": "old-expired", "refresh_token": "rt-abc", "expires_at": time.time() - 10},
    )
    prof = await RealGmailAdapter().execute_tool(
        connection_id=cid, account_alias="r", account_identity="", tool_name="get_profile", arguments={}
    )
    assert prof["emailAddress"] == "refreshed@gmail.com"
    stored = vault.get(build_credential_ref(cid))
    assert stored is not None and stored["access_token"] == "fresh-tok-999"


def test_four_ai_client_configs_and_workflows_endpoint(db_session_factory: object) -> None:
    setup = ConfigurationManager().get_mcp_setup_info()
    assert setup["server_name"] == "OmniMCP"
    client_ids = {c["id"] for c in setup["clients"]}
    assert client_ids == {"antigravity", "claude_code", "claude_desktop", "codex"}
    codex = next(c for c in setup["clients"] if c["id"] == "codex")
    assert "[mcp_servers.omnimcp]" in codex["stdio_config"]

    app = create_app(seed_demo=False, enable_mcp_http=False)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        wf = client.get("/api/workflows")
        assert wf.status_code == 200
        tags = wf.json()["activity_tags"]
        assert "Stickman" in tags and "Affiliate Marketing" in tags
        presets = client.get("/api/mcp/presets")
        assert presets.status_code == 200
        assert presets.json()["vercel_mcp"] == "https://mcp.vercel.com"


def test_one_click_ai_client_install_preserves_existing_and_backs_up(
    tmp_path: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    from pathlib import Path

    from app.core.errors import PermissionDeniedError
    from app.services.mcp_client_manager import build_mcp_auth_headers

    assert isinstance(tmp_path, Path)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData" / "Roaming"))

    # Seed an existing Antigravity config with another server
    ag_path = tmp_path / ".gemini" / "config" / "mcp_config.json"
    ag_path.parent.mkdir(parents=True, exist_ok=True)
    ag_path.write_text(json.dumps({"mcpServers": {"other_tool": {"command": "echo"}}}), encoding="utf-8")

    mgr = ConfigurationManager()
    with pytest.raises(PermissionDeniedError):
        mgr.install_client_config("antigravity", confirm=False)

    res = mgr.install_client_config("antigravity", mode="stdio", confirm=True)
    assert res["installed"] is True and res["backup_path"] is not None
    merged = json.loads(ag_path.read_text(encoding="utf-8"))
    assert "other_tool" in merged["mcpServers"]
    assert "omnimcp" in merged["mcpServers"]
    assert Path(res["backup_path"]).is_file()

    # Codex TOML idempotent append
    c_res = mgr.install_client_config("codex", mode="stdio", confirm=True)
    assert c_res["installed"] is True and c_res["already_configured"] is False
    c_res2 = mgr.install_client_config("codex", mode="stdio", confirm=True)
    assert c_res2["already_configured"] is True

    # Verify vault auth header builder ignores missing refs safely
    assert build_mcp_auth_headers(None) == {}


async def test_primary_default_exclusivity_routing_and_workflow_fallback(db: Session) -> None:
    from app.core.errors import AmbiguousAccountError
    from app.services.tool_router import ToolRouter

    ws = WorkspaceManager().create_workspace(db, WorkspaceCreate(name="Default"))
    reg = ConnectionRegistry()
    g1 = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="github",
            workspace_id=ws.id,
            display_name="Primary GitHub",
            account_alias="main",
            account_identity="main@example.com",
            is_primary=True,
        ),
    )
    g2 = await reg.create_connection(
        db,
        ConnectionCreate(
            provider_id="github",
            workspace_id=ws.id,
            display_name="Alt GitHub",
            account_alias="alt",
            account_identity="alt@example.com",
        ),
    )
    router = ToolRouter()
    # Explicitly designated Primary resolves provider ambiguity safely!
    conn_resolved, _ = router.resolve_target(db, tool_name="list_repositories")
    assert conn_resolved.id == g1.id

    # Marking g2 Primary automatically clears g1
    reg.update_connection(db, g2.id, ConnectionUpdate(is_primary=True))
    assert reg.get_connection(db, g1.id).config_json.get("is_primary") is False
    conn_resolved2, _ = router.resolve_target(db, tool_name="list_repositories")
    assert conn_resolved2.id == g2.id

    # Unsetting Primary restores strict ambiguity refusal
    reg.update_connection(db, g2.id, ConnectionUpdate(is_primary=False))
    with pytest.raises(AmbiguousAccountError):
        router.resolve_target(db, tool_name="list_repositories")

    # Workflows surface Primary fallback when tagged_connections is empty
    reg.update_connection(db, g1.id, ConnectionUpdate(is_primary=True))
    wf = build_workflows_status(db)
    college = next(w for w in wf if w["id"] == "college")
    assert college["primary_fallbacks"]
    assert college["primary_fallbacks"][0]["id"] == g1.id


