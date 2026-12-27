"""FastAPI application entry point mounting both REST API and MCP Streamable HTTP."""

from __future__ import annotations

import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import Route
from starlette.types import Receive, Scope, Send

from app.api.routes import router as api_router
from app.core.config import PROJECT_ROOT, get_settings
from app.core.errors import install_error_handlers
from app.core.security import is_allowed_host_header
from app.db.base import SessionLocal
from app.db.seed import ensure_initialized
from app.services.lifecycle import clear_pid_file, write_pid_file
from app.services.mcp_server import create_relayvault_mcp_server


def create_app(*, seed_demo: bool | None = None, enable_mcp_http: bool = True) -> FastAPI:
    settings = get_settings()
    if settings.is_cloud:
        if len(settings.jwt_secret) < 16:
            raise RuntimeError("Cloud mode requires RELAYVAULT_JWT_SECRET (>= 16 chars).")
        if settings.vault_backend != "db_encrypted":
            raise RuntimeError("Cloud mode requires RELAYVAULT_VAULT_BACKEND=db_encrypted.")
        if not settings.master_key.strip():
            raise RuntimeError("Cloud mode requires RELAYVAULT_MASTER_KEY (Fernet key).")
    mcp_server = create_relayvault_mcp_server()
    mcp_allowed_hosts = (
        [f"{h}:*" for h in settings.allowed_hosts] + list(settings.allowed_hosts)
        if settings.is_cloud and settings.allowed_hosts
        else ["127.0.0.1:*", "localhost:*", "[::1]:*", "127.0.0.1", "localhost"]
    )
    session_manager = StreamableHTTPSessionManager(
        app=mcp_server,
        json_response=True,
        stateless=False,
        security_settings=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=mcp_allowed_hosts,
            allowed_origins=settings.allowed_origins,
        ),
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        with SessionLocal() as db:
            await ensure_initialized(db, seed_demo=seed_demo)
        if enable_mcp_http:
            write_pid_file(settings.host, settings.port)
        try:
            if enable_mcp_http:
                async with session_manager.run():
                    yield
            else:
                yield
        finally:
            if enable_mcp_http:
                clear_pid_file()

    app = FastAPI(
        title="OmniMCP Gateway",
        version="0.11.0",
        description="Universal, local-first, multi-account MCP gateway.",
        lifespan=lifespan,
    )

    install_error_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "Mcp-Session-Id",
            "Last-Event-ID",
            "X-RelayVault-Confirm-Quit",
            "X-OmniMCP-Confirm-Quit",
        ],
    )

    @app.middleware("http")
    async def local_security_middleware(request: Request, call_next: Any) -> Any:
        # Guard against DNS rebinding and unauthorized browser origins
        host = request.headers.get("host", "")
        if not is_allowed_host_header(host, allowed_hosts=settings.allowed_hosts, is_cloud=settings.is_cloud):
            return JSONResponse(
                status_code=403,
                content={"error": "forbidden_host", "message": f"Host '{host}' is not allowed."},
            )

        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") not in settings.allowed_origins:
            return JSONResponse(
                status_code=403,
                content={"error": "forbidden_origin", "message": f"Origin '{origin}' is not allowed."},
            )

        # Optional Bearer token check when RELAYVAULT_API_TOKEN is configured
        if (
            settings.api_token
            and (request.url.path.startswith("/api") or request.url.path.startswith("/mcp"))
            and request.url.path != "/api/health"
        ):
            auth = request.headers.get("authorization", "")
            expected = f"Bearer {settings.api_token}"
            if not hmac.compare_digest(auth, expected):
                return JSONResponse(
                    status_code=401,
                    content={"error": "unauthorized", "message": "Valid Bearer token required."},
                )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    app.include_router(api_router)

    if enable_mcp_http:
        class _McpASGIApp:
            async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
                await session_manager.handle_request(scope, receive, send)

        mcp_asgi_app = _McpASGIApp()
        # Register exact /mcp and /mcp/ routes ahead of the GET-only SPA catch-all
        # so Streamable HTTP POST/GET/DELETE requests never hit a 405 or 307 redirect.
        app.router.routes.append(
            Route("/mcp", endpoint=mcp_asgi_app, methods=["GET", "POST", "DELETE"])
        )
        app.router.routes.append(
            Route("/mcp/", endpoint=mcp_asgi_app, methods=["GET", "POST", "DELETE"])
        )

    # Serve built React dashboard when available (single-port local mode)
    dist_dir = PROJECT_ROOT / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str) -> FileResponse:
            target = (dist_dir / full_path).resolve()
            if full_path and target.is_file() and str(target).startswith(str(dist_dir.resolve())):
                return FileResponse(str(target))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
