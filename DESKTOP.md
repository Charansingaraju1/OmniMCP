# RelayVault Desktop Architecture & Packaging Guide

## 1. Tauri 2 Evaluation (Verified on This Windows Machine)

| Option | Installer Size | Memory Overhead | Native Tray + Multi-Window Floating Launcher | Reuses React + FastAPI? | Ready on This Machine Today? |
| --- | --- | --- | --- | --- | --- |
| **Tauri 2** *(Preferred for final installer)* | ~8–15 MB (+ Python sidecar) | Low (~60–120 MB via OS WebView2) | Native (`TrayIconBuilder`, frameless transparent `alwaysOnTop` window) | **Yes** (unchanged React `dist/` + PyInstaller sidecar) | **Needs Rust (`rustup`/`cargo`) + `pyinstaller`** |
| **Edge/Chrome `--app=` + `tkinter` Floating Launcher** *(Working today)* | 0 MB extra | Low (reuses installed Edge/Chrome + stdlib `tkinter`) | Working floating draggable pill, right-click menu, standalone window | **Yes** (runs directly against live `127.0.0.1:8000`) | **Yes — ready now** |
| **Electron** | ~150+ MB | High (~250–400 MB bundled Chromium) | Native | Yes | Not recommended (bloats size & RAM vs Tauri 2 + WebView2) |

### Detected Machine Prerequisites (2026-12-22)
- **WebView2 Runtime:** Installed (`159.0.4402.72`)
- **MSVC C++ Build Tools:** Installed (`Visual Studio 18 BuildTools` with `VC.Tools.x86.x64`)
- **Edge & Chrome:** Installed (supports `--app=` standalone window today)
- **Python `tkinter`:** Installed (`8.6`)
- **Rust / Cargo / `rustup`:** **Not installed** (required before compiling `src-tauri/`)
- **PyInstaller:** **Not installed** (required before bundling `relayvault-backend-x86_64-pc-windows-msvc.exe` sidecar)

### Decision
- Keep **Tauri 2** as the target packaging shell (`src-tauri/` blueprint scaffolded, **not yet compiled**).
- Keep the **working zero-dependency companion** (`desktop/relayvault-ctl.ps1` + `desktop/floating_launcher.py`) for immediate local desktop use with ₹0 extra installs.

## 2. Lifecycle Matrix — What Happens When You Close, Quit, or Shut Down?

| Action | Dashboard Window | Local FastAPI (`127.0.0.1:8000`) | Antigravity `app.mcp_stdio` | Credentials & SQLite Data |
| --- | --- | --- | --- | --- |
| **Hide / Close Dashboard Window** | Hidden (closed) | **Stays running** (background) | **Unaffected** (continues working) | Persisted |
| **Click `Hide Launcher`** | Unchanged | **Stays running** | **Unaffected** | Persisted |
| **Click `Quit RelayVault` (Tray / Menu / `relayvault-ctl.ps1 -Action Stop`)** | Closed | **Gracefully stopped** via `POST /api/desktop/shutdown` | Antigravity can still launch `app.mcp_stdio` on demand | Persisted |
| **Shut Down Windows** | Closed | Stopped by OS | Stopped by OS | Persisted (re-starts opt-in if Startup enabled) |

## 3. Running RelayVault Like a Desktop App Today

```powershell
# Start background backend + open standalone resizable app window (no address bar)
.\desktop\relayvault-ctl.ps1 -Action OpenDashboard

# Launch the compact draggable floating RV launcher orb
.\desktop\relayvault-ctl.ps1 -Action LaunchWidget

# Inspect whether port 8000 is free, running RelayVault, or conflicted
.\desktop\relayvault-ctl.ps1 -Action Status

# Gracefully stop the owned backend (refuses to touch unrelated processes)
.\desktop\relayvault-ctl.ps1 -Action Stop

# Opt-in Windows Startup (NEVER enabled automatically)
.\desktop\relayvault-ctl.ps1 -Action InstallStartup
# Remove Windows Startup entry anytime
.\desktop\relayvault-ctl.ps1 -Action UninstallStartup
```

## 4. Antigravity Automatic Startup & Concurrency

- In `stdio` mode (`command: python.exe`, `args: ["-m", "app.mcp_stdio"]`), **Antigravity spawns RelayVault automatically** — you do **not** need the dashboard or FastAPI server running first.
- SQLite runs in **WAL mode** with `busy_timeout=5000` and `PRAGMA foreign_keys=ON`, allowing multiple concurrent `app.mcp_stdio` sessions and the FastAPI dashboard to read/write safely without corrupting the database (verified in `tests/test_desktop_and_concurrency.py`).
- Secrets always live in **Windows Credential Manager** (`WinVaultKeyring`), isolated per connection.

## 5. Future Tauri 2 + Windows Installer Steps (Once Rust & PyInstaller Are Approved)

1. Install Rust via `winget install Rustlang.Rustup` (user approval required).
2. Install PyInstaller inside `backend/.venv`: `pip install pyinstaller`.
3. Build backend sidecar: `pyinstaller --onefile --name relayvault-backend-x86_64-pc-windows-msvc backend/app/main.py` (excluding `backend/data/`, `.env`, and personal tokens!).
4. Place binary in `src-tauri/binaries/`.
5. Run `npx @tauri-apps/cli@2 build` to emit NSIS/MSI installer.
6. Verify clean upgrade preserves `%APPDATA%/RelayVault/relayvault.db` and uninstall asks explicitly before removing credentials.
7. Publish installers via **GitHub Releases** (₹0 hosting; never commit private DBs, tokens, or OAuth client secrets!).
