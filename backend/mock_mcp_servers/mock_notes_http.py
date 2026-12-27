"""Mock external MCP server running over Streamable HTTP transport.

Used in Phase 1 integration tests and local demos to prove RelayVault connects
to remote Streamable HTTP MCP servers cleanly.
"""

from __future__ import annotations

import argparse

import uvicorn
from mcp.server.fastmcp import FastMCP


def build_server() -> FastMCP:
    mcp = FastMCP("MockNotesHTTP", stateless_http=True)

    @mcp.tool()
    def list_notes(topic: str = "") -> dict[str, object]:
        """[MOCK] Search synthetic study/research notes over Streamable HTTP."""
        notes = [
            {"id": "note-1", "topic": "mcp", "title": "JSON-RPC framing over stdio"},
            {"id": "note-2", "topic": "security", "title": "Bound approval hashes prevent replay"},
            {"id": "note-3", "topic": "college", "title": "DBMS 3NF normalization checklist"},
        ]
        q = topic.strip().lower()
        filtered = [n for n in notes if not q or q in n["topic"] or q in n["title"].lower()]
        return {"mock_server": "mock_notes_http", "is_mock": True, "notes": filtered}

    return mcp


def main() -> None:
    parser = argparse.ArgumentParser(description="RelayVault Mock Notes Streamable HTTP MCP server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8091)
    args = parser.parse_args()
    app = build_server().streamable_http_app()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
