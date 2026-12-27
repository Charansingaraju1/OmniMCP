// RelayVault Tauri 2 desktop lifecycle scaffold (uncompiled until Rust + PyInstaller are installed).
// Responsibilities:
// 1. Spawn the bundled Python FastAPI/MCP sidecar once on localhost (127.0.0.1:8000).
// 2. Intercept window Close -> Hide to tray so MCP stays online in the background.
// 3. Expose system tray actions (Open, Show/Hide Floating Launcher, Quit).
// 4. Gracefully terminate the owned sidecar ONLY on explicit Quit RelayVault.

use std::sync::Mutex;
use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Manager, WindowEvent,
};
use tauri_plugin_shell::{process::CommandChild, ShellExt};

struct SidecarState(Mutex<Option<CommandChild>>);

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .manage(SidecarState(Mutex::new(None)))
        .setup(|app| {
            // Spawn Python backend sidecar (binaries/relayvault-backend-<target-triple>.exe)
            if let Ok(cmd) = app.handle().shell().sidecar("relayvault-backend") {
                if let Ok((_rx, child)) = cmd.spawn() {
                    if let Ok(mut slot) = app.state::<SidecarState>().0.lock() {
                        *slot = Some(child);
                    }
                }
            }

            let open_item = MenuItem::with_id(app, "open", "Open RelayVault", true, None::<&str>)?;
            let launcher_item = MenuItem::with_id(app, "launcher", "Toggle Floating Launcher", true, None::<&str>)?;
            let settings_item = MenuItem::with_id(app, "settings", "Settings", true, None::<&str>)?;
            let quit_item = MenuItem::with_id(app, "quit", "Quit RelayVault", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open_item, &launcher_item, &settings_item, &quit_item])?;

            let _tray = TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "open" | "settings" => {
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.show();
                            let _ = win.set_focus();
                        }
                    }
                    "launcher" => {
                        if let Some(w) = app.get_webview_window("launcher") {
                            let visible = w.is_visible().unwrap_or(false);
                            let _ = if visible { w.hide() } else { w.show() };
                        }
                    }
                    "quit" => {
                        if let Ok(mut slot) = app.state::<SidecarState>().0.lock() {
                            if let Some(child) = slot.take() {
                                let _ = child.kill();
                            }
                        }
                        app.exit(0);
                    }
                    _ => {}
                })
                .build(app)?;

            Ok(())
        })
        .on_window_event(|window, event| {
            // Closing the dashboard hides it to tray instead of killing the MCP gateway.
            if window.label() == "main" {
                if let WindowEvent::CloseRequested { api, .. } = event {
                    api.prevent_close();
                    let _ = window.hide();
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running RelayVault desktop shell");
}
