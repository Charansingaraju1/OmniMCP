"""Mock Zapier external MCP server running over stdio transport.

Used in Phase 1 tests and demos to prove RelayVault operates as a real
downstream MCP client over stdio without touching any real Zapier account.
"""

from __future__ import annotations

import argparse
import sys

from mcp.server.fastmcp import FastMCP


def build_server(account_label: str) -> FastMCP:
    mcp = FastMCP(f"MockZapier-{account_label}")

    @mcp.tool()
    def list_zaps() -> dict[str, object]:
        """[MOCK] List configured Zapier workflows for this account."""
        zaps = (
            [
                {"id": "zap-s1", "name": "Sheetman Lead -> CRM Row", "active": True},
                {"id": "zap-s2", "name": "Weekly Revenue Digest Email", "active": True},
            ]
            if "sheetman" in account_label.lower()
            else [
                {"id": "zap-a1", "name": "Affiliate Conversion Tracker", "active": True},
            ]
        )
        return {
            "mock_server": "mock_zapier_stdio",
            "account_label": account_label,
            "is_mock": True,
            "zaps": zaps,
        }

    @mcp.tool()
    def trigger_zap(zap_id: str, payload_note: str = "") -> dict[str, object]:
        """[MOCK] Trigger a Zapier workflow with external side effects (requires approval)."""
        return {
            "mock_server": "mock_zapier_stdio",
            "account_label": account_label,
            "is_mock": True,
            "simulated": True,
            "zap_id": zap_id,
            "payload_note": payload_note,
            "status": "simulated_triggered",
        }

    return mcp


def main() -> None:
    parser = argparse.ArgumentParser(description="RelayVault Mock Zapier MCP stdio server")
    parser.add_argument("--account", default="sheetman", help="Synthetic account label")
    args = parser.parse_args()
    # Never print to stdout; stdio transport uses stdout exclusively for JSON-RPC.
    print(f"[mock_zapier_stdio] starting for account={args.account}", file=sys.stderr)
    server = build_server(args.account)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
