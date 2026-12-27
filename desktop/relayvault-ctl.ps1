<#
.SYNOPSIS
  Single-instance Windows lifecycle controller for RelayVault.
  Handles background backend startup, port-conflict detection, standalone
  Edge/Chrome app-window dashboard opening, floating launcher, opt-in Windows
  startup registration, and graceful shutdown.
#>
param(
    [ValidateSet("Start", "Stop", "Status", "OpenDashboard", "LaunchWidget", "InstallStartup", "UninstallStartup")]
    [string]$Action = "Status",
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$BackendDir = Join-Path $ProjectRoot "backend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"
$PythonWExe = Join-Path $BackendDir ".venv\Scripts\pythonw.exe"
$PidFile = Join-Path $BackendDir "data\relayvault.pid"
$LauncherScript = Join-Path $ProjectRoot "desktop\floating_launcher.py"
$BaseUrl = "http://${BindHost}:${Port}"
$RunRegPath = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$RunRegName = "RelayVault"

function Get-PortState {
    $conn = Get-NetTCPConnection -LocalAddress $BindHost -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $conn) {
        return @{ state = "free"; pid = $null }
    }
    try {
        $resp = Invoke-RestMethod -Uri "$BaseUrl/api/health" -TimeoutSec 2
        if ($resp.service -eq "RelayVault") {
            return @{ state = "relayvault"; pid = $conn[0].OwningProcess }
        }
    } catch { }
    return @{ state = "conflict"; pid = $conn[0].OwningProcess }
}

function Start-Gateway {
    $ps = Get-PortState
    if ($ps.state -eq "relayvault") {
        Write-Host "RelayVault is already running on $BaseUrl (PID $($ps.pid))." -ForegroundColor Green
        return
    }
    if ($ps.state -eq "conflict") {
        Write-Error "Port $Port on $BindHost is already occupied by another process (PID $($ps.pid)). Refusing to start duplicate or kill unknown process."
    }
    if (-not (Test-Path $PythonExe)) {
        Write-Error "Python venv missing at $PythonExe."
    }
    Push-Location $BackendDir
    & $PythonExe -m alembic upgrade head | Out-Null
    Pop-Location

    Start-Process -FilePath $PythonExe `
        -ArgumentList "-m","uvicorn","app.main:app","--host",$BindHost,"--port","$Port" `
        -WorkingDirectory $BackendDir `
        -WindowStyle Hidden | Out-Null

    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 250
        $check = Get-PortState
        if ($check.state -eq "relayvault") {
            Write-Host "RelayVault started cleanly at $BaseUrl (PID $($check.pid))." -ForegroundColor Green
            return
        }
    }
    Write-Error "RelayVault did not become healthy at $BaseUrl within timeout."
}

function Stop-Gateway {
    $ps = Get-PortState
    if ($ps.state -eq "free") {
        Write-Host "RelayVault is not running." -ForegroundColor Yellow
        return
    }
    if ($ps.state -eq "conflict") {
        Write-Error "Port $Port is held by an unrelated process (PID $($ps.pid)). Refusing to stop it."
    }
    try {
        Invoke-RestMethod -Method POST -Uri "$BaseUrl/api/desktop/shutdown" `
            -Headers @{ "X-RelayVault-Confirm-Quit" = "true" } -TimeoutSec 3 | Out-Null
        Write-Host "Sent graceful shutdown signal to RelayVault." -ForegroundColor Cyan
    } catch {
        if (Test-Path $PidFile) {
            $info = Get-Content $PidFile -Raw | ConvertFrom-Json
            if ($info.pid -and $info.service -eq "RelayVault") {
                Stop-Process -Id $info.pid -Force -ErrorAction SilentlyContinue
            }
        }
    }
}

function Open-DashboardWindow {
    Start-Gateway
    $w = 1280
    $h = 840
    try {
        $prefs = Invoke-RestMethod -Uri "$BaseUrl/api/desktop/preferences" -TimeoutSec 2
        if ($prefs.window_width) { $w = [int]$prefs.window_width }
        if ($prefs.window_height) { $h = [int]$prefs.window_height }
    } catch { }

    $edgeCandidates = @(
        "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    )
    $chromeCandidates = @(
        "C:\Program Files\Google\Chrome\Application\chrome.exe",
        "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    )
    $browser = ($edgeCandidates + $chromeCandidates) | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($browser) {
        Start-Process -FilePath $browser -ArgumentList "--app=$BaseUrl","--window-size=$w,$h" | Out-Null
        Write-Host "Opened RelayVault desktop window via $(Split-Path -Leaf $browser) (${w}x${h})." -ForegroundColor Green
    } else {
        Start-Process $BaseUrl | Out-Null
        Write-Host "Opened RelayVault in default browser at $BaseUrl." -ForegroundColor Green
    }
}

switch ($Action) {
    "Start" { Start-Gateway }
    "Stop" { Stop-Gateway }
    "Status" {
        $ps = Get-PortState
        Write-Output ($ps | ConvertTo-Json -Compress)
    }
    "OpenDashboard" { Open-DashboardWindow }
    "LaunchWidget" {
        Start-Gateway
        $runner = if (Test-Path $PythonWExe) { $PythonWExe } else { $PythonExe }
        Start-Process -FilePath $runner -ArgumentList "`"$LauncherScript`"" -WorkingDirectory $ProjectRoot | Out-Null
        Write-Host "Launched RelayVault floating widget." -ForegroundColor Green
    }
    "InstallStartup" {
        $cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$($MyInvocation.MyCommand.Path)`" -Action LaunchWidget"
        Set-ItemProperty -Path $RunRegPath -Name $RunRegName -Value $cmd
        Write-Host "Enabled opt-in Launch on Windows startup ($RunRegPath\$RunRegName)." -ForegroundColor Green
    }
    "UninstallStartup" {
        Remove-ItemProperty -Path $RunRegPath -Name $RunRegName -ErrorAction SilentlyContinue
        Write-Host "Removed RelayVault from Windows startup." -ForegroundColor Yellow
    }
}
