#![windows_subsystem = "windows"]
use base64::Engine;
use serde_json::{json, Value};
use std::{
    io::{BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    process::{ChildStdin, Command, Stdio},
    sync::Mutex,
};
use tauri::{
    ipc::Channel,
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Manager, WebviewWindow,
};

#[derive(Default)]
struct Service(Mutex<Option<ChildStdin>>);

#[tauri::command]
fn connect(
    window: WebviewWindow,
    pipe: tauri::State<Service>,
    events: Channel<Value>,
) -> Result<(), String> {
    let mut input = pipe.0.lock().unwrap();
    if input.is_some() {
        return Err("Medya servisi zaten bağlı".into());
    }
    let path = std::env::current_exe()
        .map_err(|e| e.to_string())?
        .with_file_name("AuraMedia.exe");
    let mut command = Command::new(path);
    command
        .arg("--service")
        .arg((window.hwnd().map_err(|e| e.to_string())?.0 as usize).to_string());
    if std::env::args().any(|v| v == "--preview") {
        command.arg("--preview");
    }
    let mut child = command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .creation_flags(0x08000000)
        .spawn()
        .map_err(|e| e.to_string())?;
    *input = child.stdin.take();
    let reader = BufReader::new(child.stdout.take().unwrap());
    std::thread::spawn(move || {
        for line in reader.lines().map_while(Result::ok) {
            let Ok(data) = serde_json::from_str::<Value>(&line) else {
                continue;
            };
            if matches!(data[0].as_str(), Some("onTop" | "loadSettings")) {
                if let Some(flag) = data[1]["alwaysOnTop"]
                    .as_bool()
                    .or_else(|| data[1].as_bool())
                {
                    let _ = window.set_always_on_top(flag);
                }
            }
            if events.send(data).is_err() {
                let _ = child.kill();
                break;
            }
        }
        let _ = child.wait();
        let _ = events.send(json!(["offline", null]));
    });
    Ok(())
}

#[tauri::command]
fn media(pipe: tauri::State<Service>, method: String, args: Vec<Value>) -> Result<(), String> {
    if !matches!(
        method.as_str(),
        "media_command"
            | "set_track_offset"
            | "set_global_offset"
            | "save_settings"
            | "desktop_active"
    ) {
        return Err("Geçersiz işlem".into());
    }
    let mut guard = pipe.0.lock().unwrap();
    let stdin = guard.as_mut().ok_or("Servis hazır değil")?;
    writeln!(stdin, "{}", json!([method, args])).map_err(|e| e.to_string())
}

#[tauri::command]
fn desktop(window: WebviewWindow, enabled: bool, top: bool, full: bool) -> tauri::Result<bool> {
    let previous = window.is_fullscreen()?;
    window.set_fullscreen(enabled || full)?;
    window.set_always_on_top(enabled || top)?;
    window.set_ignore_cursor_events(enabled)?;
    Ok(previous)
}

#[tauri::command]
fn fullscreen(window: WebviewWindow) -> tauri::Result<()> {
    window.set_fullscreen(!window.is_fullscreen()?)
}

#[tauri::command]
async fn poster(data: String, name: String) -> Value {
    let Ok(bytes) = base64::engine::general_purpose::STANDARD
        .decode(data.trim_start_matches("data:image/png;base64,"))
    else {
        return json!({"ok":false});
    };
    if !bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        return json!({"ok":false});
    }
    let filename = name.replace(['\\', '/', ':', '*', '?', '"', '<', '>', '|'], "_");
    let Some(file) = rfd::AsyncFileDialog::new()
        .set_file_name(filename)
        .add_filter("PNG", &["png"])
        .save_file()
        .await
    else {
        return json!({"ok":false,"cancelled":true});
    };
    if !file
        .path()
        .extension()
        .is_some_and(|v| v.eq_ignore_ascii_case("png"))
    {
        return json!({"ok":false,"error":"PNG"});
    }
    match std::fs::write(file.path(), bytes) {
        Ok(_) => json!({"ok":true,"path":file.path()}),
        Err(e) => json!({"ok":false,"error":e.to_string()}),
    }
}

fn main() {
    tauri::Builder::default()
        .manage(Service::default())
        .invoke_handler(tauri::generate_handler![
            connect, media, fullscreen, desktop, poster
        ])
        .setup(|app| {
            let open = MenuItem::with_id(app, "open", "AuraLyrics’i aç", true, None::<&str>)?;
            let lyrics = MenuItem::with_id(app, "lyrics", "Sözler", true, None::<&str>)?;
            let album = MenuItem::with_id(app, "album", "Albüm", true, None::<&str>)?;
            let light = MenuItem::with_id(app, "light", "Işık", true, None::<&str>)?;
            let hide = MenuItem::with_id(app, "hide", "Tepsiye küçült", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Çıkış", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &lyrics, &album, &light, &hide, &quit])?;
            TrayIconBuilder::new()
                .icon(app.default_window_icon().unwrap().clone())
                .tooltip("AuraLyrics 11")
                .menu(&menu)
                .on_menu_event(|app, event| {
                    let Some(win) = app.get_webview_window("main") else {
                        return;
                    };
                    if event.id.as_ref() != "quit" {
                        let _ = win.set_ignore_cursor_events(false);
                        let _ = win.eval("window.restoreStudio?.()");
                    }
                    match event.id.as_ref() {
                        "quit" => {
                            app.exit(0);
                            return;
                        }
                        "hide" => {
                            let _ = win.hide();
                            return;
                        }
                        "lyrics" => {
                            let _ = win.eval("window.auraAPI.setMode('focus')");
                        }
                        "album" => {
                            let _ = win.eval("window.auraAPI.setMode('album')");
                        }
                        "light" => {
                            let _ = win.eval("window.auraAPI.setMode('light')");
                        }
                        _ => {}
                    }
                    let _ = win.show();
                    let _ = win.unminimize();
                    let _ = win.set_focus();
                })
                .build(app)?;
            app.get_webview_window("main").unwrap().show()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("AuraLyrics");
}
