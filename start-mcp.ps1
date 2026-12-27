# Launches RelayVault as a standalone stdio MCP server (for Antigravity or MCP Inspector)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root "backend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"
$env:PYTHONPATH = $Backend
$env:PYTHONUNBUFFERED = "1"
& $Python -m app.mcp_stdio
