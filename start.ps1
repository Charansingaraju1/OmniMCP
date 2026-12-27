# Starts RelayVault backend (127.0.0.1:8000) and Vite dev dashboard (127.0.0.1:5174)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Error "Backend virtualenv not found at $Python. Create it with: py -3.13 -m venv backend\.venv"
}

Write-Host "Applying SQLite migrations..." -ForegroundColor Cyan
Push-Location $Backend
& $Python -m alembic upgrade head
Pop-Location

Write-Host "Starting RelayVault backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $Python -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000" -WorkingDirectory $Backend -PassThru

Write-Host "Starting RelayVault dashboard on http://127.0.0.1:5174 ..." -ForegroundColor Green
$FrontendProc = Start-Process -FilePath "npm.cmd" -ArgumentList "run","dev","--","--host","127.0.0.1","--port","5174" -WorkingDirectory $Frontend -PassThru

Write-Host "`nRelayVault is running!" -ForegroundColor Cyan
Write-Host "  Dashboard : http://127.0.0.1:5174"
Write-Host "  API       : http://127.0.0.1:8000/api/overview"
Write-Host "  MCP HTTP  : http://127.0.0.1:8000/mcp"
Write-Host "`nPress Ctrl+C to stop both processes."

try {
    Wait-Process -Id $BackendProc.Id, $FrontendProc.Id
} finally {
    if ($BackendProc -and -not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force }
    if ($FrontendProc -and -not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force }
}
