"""Zero-dependency Windows floating RelayVault launcher using Python stdlib tkinter.

Runs alongside the local RelayVault backend (127.0.0.1:8000) without adding heavy
runtime dependencies. Remembers position and settings via /api/desktop/preferences.
Clicking opens RelayVault in a standalone Edge/Chrome --app window (or hides it).
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_BASE = "http://127.0.0.1:8000"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CTL_SCRIPT = PROJECT_ROOT / "desktop" / "relayvault-ctl.ps1"
WIDGET_SIZE = 54


def clamp_position(
    x: int,
    y: int,
    *,
    widget_w: int = WIDGET_SIZE,
    widget_h: int = WIDGET_SIZE,
    screen_w: int = 1920,
    screen_h: int = 1080,
    margin: int = 8,
) -> tuple[int, int]:
    """Clamp floating widget coordinates cleanly inside screen bounds."""
    clamped_x = max(margin, min(x, max(margin, screen_w - widget_w - margin)))
    clamped_y = max(margin, min(y, max(margin, screen_h - widget_h - margin)))
    return clamped_x, clamped_y


def snap_to_edge(
    x: int,
    y: int,
    *,
    edge: str = "right",
    widget_w: int = WIDGET_SIZE,
    widget_h: int = WIDGET_SIZE,
    screen_w: int = 1920,
    screen_h: int = 1080,
    margin: int = 16,
) -> tuple[int, int]:
    """Snap floating widget near a requested screen edge."""
    cx, cy = clamp_position(
        x, y, widget_w=widget_w, widget_h=widget_h, screen_w=screen_w, screen_h=screen_h, margin=margin
    )
    if edge == "left":
        return margin, cy
    if edge == "right":
        return max(margin, screen_w - widget_w - margin), cy
    if edge == "top":
        return cx, margin
    if edge == "bottom":
        return cx, max(margin, screen_h - widget_h - margin)
    return cx, cy


def _http_json(method: str, path: str, body: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> dict[str, Any] | None:
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{API_BASE}{path}", data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
            return parsed if isinstance(parsed, dict) else None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def _run_ctl(action: str) -> None:
    if not CTL_SCRIPT.exists():
        return
    subprocess.Popen(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-WindowStyle",
            "Hidden",
            "-File",
            str(CTL_SCRIPT),
            "-Action",
            action,
        ],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main() -> None:
    import tkinter as tk

    prefs = _http_json("GET", "/api/desktop/preferences") or {}
    if prefs.get("launcher_enabled") is False:
        print("[RelayVault Launcher] disabled in Settings; exiting.", file=sys.stderr)
        return

    root = tk.Tk()
    root.title("RelayVault Launcher")
    root.overrideredirect(True)
    always_on_top = bool(prefs.get("launcher_always_on_top", True))
    root.attributes("-topmost", always_on_top)
    root.configure(bg="#090d16")

    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    default_x = screen_w - WIDGET_SIZE - 24
    default_y = screen_h - WIDGET_SIZE - 96
    start_x = int(prefs["launcher_x"]) if isinstance(prefs.get("launcher_x"), int) else default_x
    start_y = int(prefs["launcher_y"]) if isinstance(prefs.get("launcher_y"), int) else default_y
    start_x, start_y = clamp_position(start_x, start_y, screen_w=screen_w, screen_h=screen_h)
    root.geometry(f"{WIDGET_SIZE}x{WIDGET_SIZE}+{start_x}+{start_y}")

    canvas = tk.Canvas(
        root,
        width=WIDGET_SIZE,
        height=WIDGET_SIZE,
        bg="#090d16",
        highlightthickness=0,
        cursor="hand2",
    )
    canvas.pack()

    ring = canvas.create_oval(3, 3, WIDGET_SIZE - 3, WIDGET_SIZE - 3, fill="#0f172a", outline="#38bdf8", width=1.6)
    canvas.create_text(WIDGET_SIZE // 2, WIDGET_SIZE // 2, text="RV", fill="#f8fafc", font=("Segoe UI", 12, "bold"))
    status_dot = canvas.create_oval(WIDGET_SIZE - 16, WIDGET_SIZE - 16, WIDGET_SIZE - 6, WIDGET_SIZE - 6, fill="#64748b", outline="#090d16", width=1.5)

    drag = {"x": 0, "y": 0, "moved": False}

    def save_position(x: int, y: int) -> None:
        _http_json("PATCH", "/api/desktop/preferences", {"launcher_x": x, "launcher_y": y})

    def on_press(event: tk.Event[Any]) -> None:
        drag["x"] = event.x
        drag["y"] = event.y
        drag["moved"] = False

    def on_motion(event: tk.Event[Any]) -> None:
        nx = root.winfo_x() + (event.x - drag["x"])
        ny = root.winfo_y() + (event.y - drag["y"])
        if abs(event.x - drag["x"]) > 2 or abs(event.y - drag["y"]) > 2:
            drag["moved"] = True
        cx, cy = clamp_position(nx, ny, screen_w=screen_w, screen_h=screen_h)
        root.geometry(f"+{cx}+{cy}")

    def on_release(_event: tk.Event[Any]) -> None:
        if drag["moved"]:
            save_position(root.winfo_x(), root.winfo_y())
        else:
            _run_ctl("OpenDashboard")

    def on_enter(_event: tk.Event[Any]) -> None:
        canvas.itemconfig(ring, outline="#7dd3fc", width=2.2)

    def on_leave(_event: tk.Event[Any]) -> None:
        canvas.itemconfig(ring, outline="#38bdf8", width=1.6)

    def toggle_topmost() -> None:
        nonlocal always_on_top
        always_on_top = not always_on_top
        root.attributes("-topmost", always_on_top)
        _http_json("PATCH", "/api/desktop/preferences", {"launcher_always_on_top": always_on_top})

    def do_snap(edge: str) -> None:
        sx, sy = snap_to_edge(root.winfo_x(), root.winfo_y(), edge=edge, screen_w=screen_w, screen_h=screen_h)
        root.geometry(f"+{sx}+{sy}")
        save_position(sx, sy)

    def quit_all() -> None:
        _http_json("POST", "/api/desktop/shutdown", {}, {"X-RelayVault-Confirm-Quit": "true"})
        root.destroy()

    menu = tk.Menu(root, tearoff=0)
    menu.add_command(label="Open RelayVault", command=lambda: _run_ctl("OpenDashboard"))
    menu.add_command(label="Toggle Always on Top", command=toggle_topmost)
    menu.add_command(label="Snap Right", command=lambda: do_snap("right"))
    menu.add_command(label="Snap Left", command=lambda: do_snap("left"))
    menu.add_separator()
    menu.add_command(label="Hide Launcher", command=root.destroy)
    menu.add_command(label="Quit RelayVault (Stop Gateway)", command=quit_all)

    def show_menu(event: tk.Event[Any]) -> None:
        menu.tk_popup(event.x_root, event.y_root)

    canvas.bind("<ButtonPress-1>", on_press)
    canvas.bind("<B1-Motion>", on_motion)
    canvas.bind("<ButtonRelease-1>", on_release)
    canvas.bind("<Enter>", on_enter)
    canvas.bind("<Leave>", on_leave)
    canvas.bind("<Button-3>", show_menu)

    def poll_health() -> None:
        overview = _http_json("GET", "/api/overview")
        if overview is None:
            canvas.itemconfig(status_dot, fill="#f87171")
        elif int(overview.get("attention_connections", 0)) > 0:
            canvas.itemconfig(status_dot, fill="#fbbf24")
        else:
            canvas.itemconfig(status_dot, fill="#34d399")
        root.after(5000, poll_health)

    poll_health()
    root.mainloop()


if __name__ == "__main__":
    main()
