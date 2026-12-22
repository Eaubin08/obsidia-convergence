//! Accès au poste. Mêmes règles que la console P1 : une clé locale, un témoin HttpOnly, une origine stricte.
//! Ce module n'autorise aucune opération métier : il sépare seulement les espaces.
use crate::util::{random_hex, Lock};
use axum::http::HeaderMap;
use std::{collections::HashSet, io, path::Path, sync::Mutex};

pub struct Access { key: String, pub cookie: String, open: Mutex<HashSet<String>> }

fn same(a: &str, b: &str) -> bool { a.len() == b.len() && a.bytes().zip(b.bytes()).fold(0u8, |d, (x, y)| d | (x ^ y)) == 0 }
fn head<'a>(h: &'a HeaderMap, k: &str) -> &'a str { h.get(k).and_then(|v| v.to_str().ok()).unwrap_or("") }

impl Access {
    pub fn new(key: &str) -> Self {
        assert!(key.len() >= 32, "clé Fondateur trop courte");
        // Nom stable par clé sans en révéler le contenu (empreinte FNV-1a tronquée).
        let f = key.bytes().fold(0xcbf2_9ce4_8422_2325u64, |h, b| (h ^ b as u64).wrapping_mul(0x100_0000_01b3));
        Self { key: key.into(), cookie: format!("obsidia_host_{:08x}", (f >> 32) as u32 ^ f as u32), open: Mutex::default() }
    }
    pub fn from_file(p: &Path) -> io::Result<Self> {
        if !p.exists() {
            if let Some(d) = p.parent() { std::fs::create_dir_all(d)?; }
            use io::Write;
            std::fs::OpenOptions::new().write(true).create_new(true).open(p)?.write_all(random_hex(32).as_bytes())?;
        }
        Ok(Self::new(std::fs::read_to_string(p)?.trim()))
    }
    pub fn key(&self) -> &str { &self.key }
    pub fn open(&self, key: &str) -> Option<String> { same(key, &self.key).then(|| { let w = random_hex(32); self.open.get().insert(w.clone()); w }) }
    pub fn close(&self, h: &HeaderMap) { self.open.get().remove(&self.witness(h)); }
    fn witness(&self, h: &HeaderMap) -> String {
        head(h, "cookie").split(';').filter_map(|c| c.trim().split_once('=')).find(|(k, _)| *k == self.cookie).map(|(_, v)| v.to_string()).unwrap_or_default()
    }
    pub fn valid(&self, h: &HeaderMap) -> bool { same(head(h, "x-obsidia-founder-key"), &self.key) || self.open.get().contains(&self.witness(h)) }
    /// Le Fondateur est identifié ET la demande n'est pas faite au nom de l'espace Client.
    pub fn founder(&self, h: &HeaderMap) -> bool { self.valid(h) && !head(h, "x-obsidia-environment").trim().eq_ignore_ascii_case("CLIENT") }
}

/// Refuse un nom d'hôte détourné et tout appel venu d'une autre page.
pub fn same_origin(h: &HeaderMap) -> bool {
    let host = head(h, "host").to_ascii_lowercase();
    if !["127.0.0.1", "localhost", "[::1]"].contains(&host.rsplit_once(':').map_or(host.as_str(), |x| x.0)) { return false; }
    let o = head(h, "origin").to_ascii_lowercase();
    o.is_empty() || o.split_once("://").is_some_and(|(_, r)| r == host)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn h(v: &[(&'static str, &str)]) -> HeaderMap { v.iter().map(|(k, x)| (axum::http::HeaderName::from_static(k), x.parse().unwrap())).collect() }
    #[test]
    fn la_cle_ou_le_temoin_sont_exiges_et_le_client_reste_client() {
        let a = Access::new(&"cle-synthetique-".repeat(3));
        assert!(a.open("fausse").is_none() && !a.valid(&h(&[])));
        let w = a.open(&"cle-synthetique-".repeat(3)).unwrap();
        let c = format!("autre=1; {}={w}", a.cookie);
        assert!(a.founder(&h(&[("cookie", &c)])));
        assert!(!a.founder(&h(&[("cookie", &c), ("x-obsidia-environment", "client")])));
        a.close(&h(&[("cookie", &c)]));
        assert!(!a.valid(&h(&[("cookie", &c)])));
    }
    #[test]
    fn origine() {
        assert!(same_origin(&h(&[("host", "127.0.0.1:8440")])) && same_origin(&h(&[("host", "127.0.0.1:8440"), ("origin", "http://127.0.0.1:8440")])));
        for (host, o) in [("exemple.invalid", ""), ("127.0.0.1:8440", "http://127.0.0.1:9999"), ("127.0.0.1:8440", "https://exemple.invalid"), ("127.0.0.1:8440", "null")] { assert!(!same_origin(&h(&[("host", host), ("origin", o)])) || o.is_empty() && host.starts_with("127")); }
    }
}
