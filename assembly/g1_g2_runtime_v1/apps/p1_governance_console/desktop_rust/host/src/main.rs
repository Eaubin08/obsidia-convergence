use obsidia_host::{access::Access, api, launch, p1::P1, term, util::read_json};
use serde_json::Value;
use std::{path::Path, sync::Arc};

fn state(db: &Path, key: &str) -> Value {
    let read = || -> rusqlite::Result<String> { rusqlite::Connection::open_with_flags(db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?.query_row("select payload_json from product_states where state_key=?1", [key], |r| r.get(0)) };
    read().ok().and_then(|t| serde_json::from_str(&t).ok()).unwrap_or(Value::Null)
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.first().map(String::as_str).unwrap_or("serve") {
        "hook" => { if let Some(p) = a.get(1) { term::hook(p); } }
        "serve" => serve(),
        "start" => match launch::ensure() { Ok(h) => println!("Obsidia est prêt : http://127.0.0.1:{}/product/", h.port), Err(e) => { eprintln!("{e}"); std::process::exit(1) } },
        "status" => println!("{}", launch::status()),
        "stop" => match launch::stop(a.iter().any(|x| x == "--force")) { Ok(m) => println!("{m}"), Err(e) => { eprintln!("{e}"); std::process::exit(1) } },
        _ => { eprintln!("Usage : obsidia-host [serve | start | status | stop [--force]]"); std::process::exit(2) }
    }
}
fn serve() {
    let c = launch::config(); if let Err(e) = launch::designee(&c) { eprintln!("Démarrage refusé. {e}"); std::process::exit(4); } std::fs::create_dir_all(&c.data).expect("dossier de données"); if std::env::args().any(|a| a == "--detached") { launch::log_to_file(&c); } launch::first_run(&c);
    // Une seule instance : le port est pris avant toute lecture des fiches.
    let l = std::net::TcpListener::bind(("127.0.0.1", c.port)).unwrap_or_else(|e| { eprintln!("Port {} indisponible : {e}", c.port); std::process::exit(3) }); l.set_nonblocking(true).unwrap();
    let access = Access::from_file(&c.key).expect("clé locale"); let relay = std::env::current_exe().unwrap_or_default(); let terms = term::Manager::new(&c.data, relay, state(&c.db, "ws_sessions"));
    if !c.data.join("marks.json").exists() { let m = state(&c.db, "ws_marks_FOUNDER"); if m.is_array() { let _ = std::fs::write(c.data.join("marks.json"), m.to_string()); } }
    let p1 = Arc::new(P1::new(c.root.clone(), c.python.clone(), c.data.clone(), c.db.clone(), c.key.clone(), Arc::new(obsidia_host::socle::Socle::new(c.socle.clone(), c.commit.clone(), c.python.clone(), &c.data)))); let host = api::Host::new(access, terms.clone(), p1.clone(), c.data.clone(), c.dist.clone(), c.port, &c.identite); launch::register(&c, &host.moi); host.warm();
    let rt = tokio::runtime::Builder::new_multi_thread().worker_threads(3).max_blocking_threads(48).thread_keep_alive(std::time::Duration::from_secs(5)).enable_all().build().expect("moteur asynchrone");
    rt.block_on(async { let l = tokio::net::TcpListener::from_std(l).unwrap(); let h = host.clone(); tokio::select! { r = axum::serve(l, api::router(host)) => { if let Err(e) = r { eprintln!("{e}"); } } _ = h.quit.notified() => {} } });
    terms.close_all(); p1.socle.close(); p1.stop(); let _ = std::fs::remove_file(c.data.join("host.json")); let _ = read_json; rt.shutdown_background();
}
