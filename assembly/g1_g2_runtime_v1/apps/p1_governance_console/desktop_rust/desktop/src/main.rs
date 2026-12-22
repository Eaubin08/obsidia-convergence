//! Fenêtre Windows d'Obsidia. Elle affiche la page servie par l'hôte local et ne détient ni terminal, ni décision, ni clé enregistrée.
//! Aucune commande native n'est exposée à la page (aucune « capability » Tauri).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use obsidia_host::launch;
use tauri::{webview::NewWindowResponse, Manager, Url, WebviewUrl, WebviewWindowBuilder};
use windows_sys::Win32::UI::{Shell::ShellExecuteW, WindowsAndMessaging::{MessageBoxW, MB_ICONERROR, SW_SHOWNORMAL}};

fn wide(t: &str) -> Vec<u16> { t.encode_utf16().chain([0]).collect() }
fn failed(t: &str) { let (t, n) = (wide(t), wide("Obsidia")); unsafe { MessageBoxW(std::ptr::null_mut(), t.as_ptr(), n.as_ptr(), MB_ICONERROR); } }
/// Une adresse extérieure s'ouvre dans le navigateur habituel, jamais dans la fenêtre d'Obsidia.
fn outside(u: &Url) { if matches!(u.scheme(), "http" | "https") { let (v, u) = (wide("open"), wide(u.as_str())); unsafe { ShellExecuteW(std::ptr::null_mut(), v.as_ptr(), u.as_ptr(), std::ptr::null(), std::ptr::null(), SW_SHOWNORMAL); } } }

fn main() {
    let ready = match launch::ensure() { Ok(r) => r, Err(e) => return failed(&e) };
    let ours = move |u: &Url| u.scheme() == "http" && u.host_str() == Some("127.0.0.1") && u.port() == Some(ready.port);
    let start: Url = format!("http://127.0.0.1:{}/product/#acces={}", ready.port, ready.key).parse().expect("adresse locale");
    let r = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| if let Some(w) = app.get_webview_window("main") { let _ = w.unminimize(); let _ = w.set_focus(); }))
        .plugin(tauri_plugin_window_state::Builder::default().build())
        .setup(move |app| {
            WebviewWindowBuilder::new(app, "main", WebviewUrl::External(start)).title("Obsidia").inner_size(1440.0, 900.0).min_inner_size(720.0, 480.0)
                // Le glisser-déposer entre panneaux est celui de la page.
                .disable_drag_drop_handler()
                .on_navigation(move |u| { let ok = ours(u) || u.scheme() == "about" || u.scheme() == "blob"; if !ok { outside(u); } ok })
                .on_new_window(move |u, _| if ours(&u) || u.as_str() == "about:blank" { NewWindowResponse::Allow } else { outside(&u); NewWindowResponse::Deny })
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!());
    if let Err(e) = r { failed(&format!("La fenêtre n'a pas pu s'ouvrir : {e}")); }
}
