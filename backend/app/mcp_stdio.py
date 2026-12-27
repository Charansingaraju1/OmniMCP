"""Standalone stdio MCP entrypoint for Antigravity and local MCP clients.

IMPORTANT: stdout carries ONLY JSON-RPC frames. Write all diagnostics to stderr.
"""

from __future__ import annotations

import asyncio
import sys

from mcp.server.stdio import stdio_server

from app.db.base import SessionLocal
from app.db.seed import ensure_initialized
from app.services.mcp_server import create_relayvault_mcp_server


async def _run() -> None:
    with SessionLocal() as db:
        await ensure_initialized(db)
    server = create_relayvault_mcp_server()
    print("[RelayVault MCP stdio] ready — serving unified gateway.", file=sys.stderr)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
