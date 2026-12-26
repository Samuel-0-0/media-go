use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{Manager, Url};

const DEFAULT_SERVER_URL: &str = "{{SERVER_URL_JSON}}";
const ENABLE_TRAY: bool = {{ENABLE_TRAY_BOOL}};
const ALLOW_RUNTIME_URL_SWITCH: bool = {{ALLOW_RUNTIME_URL_SWITCH_BOOL}};

fn navigate_main(app: &tauri::AppHandle, raw_url: &str) {
    if let Some(window) = app.get_webview_window("main") {
        if let Ok(parsed) = Url::parse(raw_url) {
            let _ = window.navigate(parsed);
        }
        let _ = window.show();
        let _ = window.set_focus();
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            if ENABLE_TRAY {
                let show_i = MenuItem::with_id(app, "show", "显示主窗口", true, None::<&str>)?;
                let home_i = MenuItem::with_id(app, "home", "返回默认主页", true, None::<&str>)?;
                let switch_i = MenuItem::with_id(
                    app,
                    "switch_url",
                    "切换服务地址",
                    ALLOW_RUNTIME_URL_SWITCH,
                    None::<&str>,
                )?;
                let reload_i = MenuItem::with_id(app, "reload", "重新加载", true, None::<&str>)?;
                let quit_i = MenuItem::with_id(app, "quit", "退出", true, None::<&str>)?;

                let menu = if ALLOW_RUNTIME_URL_SWITCH {
                    Menu::with_items(app, &[&show_i, &home_i, &switch_i, &reload_i, &quit_i])?
                } else {
                    Menu::with_items(app, &[&show_i, &home_i, &reload_i, &quit_i])?
                };

                let mut tray_builder = TrayIconBuilder::new()
                    .menu(&menu)
                    .tooltip("{{APP_NAME_JSON}}")
                    .on_menu_event(|app, event| match event.id.as_ref() {
                        "show" => {
                            if let Some(w) = app.get_webview_window("main") {
                                let _ = w.show();
                                let _ = w.set_focus();
                            }
                        }
                        "home" => navigate_main(app, DEFAULT_SERVER_URL),
                        "switch_url" => {
                            if let Some(w) = app.get_webview_window("main") {
                                let _ = w.eval(
                                    "window.location.href = (window.location.protocol === 'tauri:' ? 'tauri://localhost/index.html?configure=1' : 'https://tauri.localhost/index.html?configure=1');",
                                );
                                let _ = w.show();
                                let _ = w.set_focus();
                            }
                        }
                        "reload" => {
                            if let Some(w) = app.get_webview_window("main") {
                                let _ = w.eval("window.location.reload();");
                            }
                        }
                        "quit" => app.exit(0),
                        _ => {}
                    })
                    .on_tray_icon_event(|tray, event| {
                        if let TrayIconEvent::Click {
                            button: MouseButton::Left,
                            button_state: MouseButtonState::Up,
                            ..
                        } = event
                        {
                            if let Some(w) = tray.app_handle().get_webview_window("main") {
                                let _ = w.show();
                                let _ = w.set_focus();
                            }
                        }
                    });

                if let Some(icon) = app.default_window_icon() {
                    tray_builder = tray_builder.icon(icon.clone());
                }
                let _ = tray_builder.build(app)?;
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running MediaGo desktop client");
}
