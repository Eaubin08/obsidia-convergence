//! `obsidia-compute` : ressource de calcul CPU/GPU d'Obsidia. Processus séparé : une panne de pilote n'atteint ni les terminaux ni P1.
//! Aucune autorité, aucun réseau. Une demande JSON par ligne sur l'entrée standard, une réponse JSON par ligne.
mod cpu; mod gpu; mod ops;
use ops::*;
use serde_json::{json, Value};
use std::{io::{BufRead, Write}, path::PathBuf, sync::Arc, time::Instant};

struct Engine { cpu: cpu::Cpu, gpu: Option<Result<gpu::Gpu, String>>, want: String, book: Value, path: Option<PathBuf>, corpus: Option<(String, usize, Arc<Vec<f32>>)>, missed: std::collections::HashMap<&'static str, f64> }
impl Engine {
    fn new() -> Self { let path = std::env::var("OBSIDIA_COMPUTE_PROFILE").ok().map(PathBuf::from); let book = path.as_ref().and_then(|p| std::fs::read(p).ok()).and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or(json!({})); Engine { cpu: cpu::Cpu::new(), gpu: None, want: std::env::var("OBSIDIA_COMPUTE_DEVICE").unwrap_or_default(), book, path, corpus: None, missed: Default::default() } }
    fn gpu(&mut self) -> Result<&mut gpu::Gpu, String> { let w = self.want.clone(); self.gpu.get_or_insert_with(|| gpu::Gpu::open(&w)).as_mut().map_err(|e| e.clone()) }
    fn note(&mut self, op: &str, dev: &str, j: &Job, ms: f64) { let l = &mut self.book[op][dev]; if !l.is_array() { *l = json!([]); } let l = l.as_array_mut().unwrap(); l.push(json!([j.work(), j.bytes(), ms])); if l.len() > 24 { l.remove(0); } if let Some(p) = &self.path { let _ = std::fs::write(p, self.book.to_string()); } }
    /// Durée attendue d'après les mesures faites sur cette machine : volume le plus proche, mis à l'échelle. Aucune mesure = aucune prévision.
    fn guess(&self, op: &str, dev: &str, j: &Job) -> Option<f64> { let w = j.work(); let near = self.book[op][dev].as_array()?.iter().filter_map(|m| Some((m[0].as_f64()?, m[2].as_f64()?))).fold(None::<(f64, Vec<f64>)>, |b, (x, ms)| { let e = (x / w).ln().abs(); match b { Some((d, mut v)) if (e - d).abs() < 0.05 => { v.push(ms * (w / x).max(0.25)); Some((d, v)) } Some((d, v)) if d < e => Some((d, v)), _ => Some((e, vec![ms * (w / x).max(0.25)])) } }); near.map(|(_, mut v)| { v.sort_by(f64::total_cmp); v[v.len() / 2] }) }

    fn warm(&self, j: &Job) -> bool { matches!(&self.gpu, Some(Ok(g)) if g.ready(j)) }
    fn run(&mut self, j: &Job, mode: &str) -> Result<(Done, Value), String> {
        j.check()?; let op = j.op(); let (gc, gg) = (self.guess(op, "cpu", j), self.guess(op, "gpu", j));
        let (pick, why) = match mode { "CPU" => ("CPU", "demandé".to_string()), "GPU" => ("GPU", "demandé".into()), "HYBRID" => ("HYBRID", "demandé".into()),
            // Ouvrir le GPU et compiler son programme coûte bien plus qu'un calcul : on ne paie ce prix que s'il est couvert par ce calcul ou par le temps déjà perdu sur CPU.
            "AUTO" => match (gc, gg) { (Some(c), Some(g)) if g < c * 0.9 => { let cold = if self.warm(j) { 0.0 } else { self.book["ouverture_gpu_ms"].as_f64().unwrap_or(1500.0) }; let lost = self.missed.entry(op).or_default(); if *lost + c - g > cold { ("GPU", format!("mesures : {g:.1} ms prévues contre {c:.1} ms sur CPU")) } else { *lost += c - g; ("CPU", format!("GPU plus rapide ({g:.1} ms contre {c:.1}) mais pas encore ouvert : {cold:.0} ms à amortir")) } }
                (Some(c), Some(g)) => ("CPU", format!("mesures : {c:.1} ms prévues contre {g:.1} ms sur GPU")), _ => ("CPU", "aucune mesure comparable : étalonnage à faire".into()) }, _ => return Err("MODE_INCONNU".into()) };
        let t = Instant::now(); let mut fallback = Value::Null; let mut done = None;
        let warm = self.warm(j); if pick == "GPU" { match self.gpu().and_then(|g| g.run(j)) { Ok(d) => { let ms = t.elapsed().as_secs_f64() * 1e3; let e = verify(j, &d); if e <= tolerance(j) { if warm { self.note(op, "gpu", j, ms); } else { self.book["ouverture_gpu_ms"] = json!((ms - gg.unwrap_or(0.0)).max(0.0)); } done = Some((d, ms, e)); } else { fallback = json!(format!("RESULTAT_GPU_REFUSE (écart {e:.2e})")); } } Err(e) => fallback = json!(e) } }
        if pick == "HYBRID" { match self.hybrid(j, gc, gg) { Ok(d) => { let ms = t.elapsed().as_secs_f64() * 1e3; let e = verify(j, &d); if e <= tolerance(j) { done = Some((d, ms, e)); } else { fallback = json!(format!("RESULTAT_HYBRIDE_REFUSE (écart {e:.2e})")); } } Err(e) => fallback = json!(e) } }
        let (d, ms, e) = match done { Some(x) => x, None => { let t = Instant::now(); let d = self.cpu.run(j)?; let ms = t.elapsed().as_secs_f64() * 1e3; self.note(op, "cpu", j, ms); let e = verify(j, &d); if e > tolerance(j) { return Err(format!("RESULTAT_CPU_REFUSE (écart {e:.2e})")); } (d, ms, e) } };
        let info = json!({"op": op, "mode": mode, "device": d.device, "reason": why, "fallback": fallback, "ms": ms, "gpu_ms": d.gpu_ms, "first_use": pick != "CPU" && !warm, "gpu_memory_bytes": d.vram, "check_error": e, "tolerance": tolerance(j), "precision": if op == "mask" { "entière" } else { "simple, contrôlée en double" }, "authority": "NONE"}); Ok((d, info))
    }
    /// Partage selon les vitesses mesurées ; seulement pour les calculs découpables.
    fn hybrid(&mut self, j: &Job, c: Option<f64>, g: Option<f64>) -> Result<Done, String> {
        let r = match (c, g) { (Some(c), Some(g)) => (c / (c + g)).clamp(0.1, 0.9), _ => 0.5 }; let cut = |t: usize| ((t as f64 * r) as usize).clamp(1, t - 1);
        let (jg, jc) = match j { Job::Scores { a, b, q, n, d, kept } if *q > 1 => { let k = cut(*q); (Job::Scores { a: Arc::new(a[..k * d].to_vec()), b: b.clone(), q: k, n: *n, d: *d, kept: *kept }, Job::Scores { a: Arc::new(a[k * d..].to_vec()), b: b.clone(), q: q - k, n: *n, d: *d, kept: *kept }) }
            Job::Mask { px, w, h, frames } if *frames > 1 => { let k = cut(*frames); let s = w * h; (Job::Mask { px: Arc::new(px[..k * s].to_vec()), w: *w, h: *h, frames: k }, Job::Mask { px: Arc::new(px[k * s..].to_vec()), w: *w, h: *h, frames: frames - k }) } _ => return Err("CALCUL_NON_PARTAGEABLE".into()) };
        self.gpu()?; let Engine { cpu, gpu, .. } = self; let g = gpu.as_mut().unwrap().as_mut().map_err(|e| e.clone())?; let (x, y) = std::thread::scope(|s| { let h = s.spawn(|| g.run(&jg)); let y = cpu.run(&jc); (h.join().map_err(|_| "GPU_ARRETE".to_string()), y) }); let (mut x, y) = (x??, y?); x.out.extend(y.out); x.cells.extend(y.cells); x.device = format!("{} {:.0} % + {} {:.0} %", x.device, r * 100.0, y.device, (1.0 - r) * 100.0); Ok(x)
    }
    fn handle(&mut self, r: &Value) -> Result<Value, String> {
        if r["exact"] == true { return Err("ARITHMETIQUE_EXACTE_NON_DELEGUEE : utiliser le moteur certifié d'origine".into()); }
        let floats = |k: &str| -> Result<Vec<f32>, String> { let b = std::fs::read(r[k].as_str().ok_or(format!("CHAMP_ABSENT {k}"))?).map_err(|e| format!("{k} : {e}"))?; if b.len() % 4 != 0 { return Err(format!("TAILLE_INVALIDE {k}")); } Ok(bytemuck::pod_collect_to_vec(&b)) }; let ints = |k: &str| floats(k).map(|v| v.into_iter().map(f32::to_bits).collect::<Vec<u32>>()); let u = |k: &str| r[k].as_u64().unwrap_or(0) as usize; let mode = r["mode"].as_str().unwrap_or("AUTO");
        match r["op"].as_str().unwrap_or("") {
            "devices" => Ok(devices()), "calibrate" => self.calibrate(), "profile" => Ok(self.book.clone()),
            "scores" => { let (mut a, d) = (floats("a")?, u("d")); if d == 0 { return Err("DIMENSIONS_INVALIDES".into()); } let norm = r["normalise"] == true;
                // Même convention que `cosine_similarity` de Brody : un vecteur nul donne 0.
                let unit = |m: &mut Vec<f32>| if norm { for v in m.chunks_exact_mut(d) { let l = v.iter().map(|x| *x as f64 * *x as f64).sum::<f64>().sqrt(); if l > 0.0 { for x in v { *x = (*x as f64 / l) as f32; } } } }; unit(&mut a);
                // `keep` nomme un corpus : envoyé une fois avec `b`, il est réutilisé ensuite sans nouveau transfert.
                let keep = r["keep"].as_str().map(|k| format!("{k}|{d}|{norm}")); let b = if r["b"].is_string() { let mut b = floats("b")?; unit(&mut b); let b = Arc::new(b); if let Some(k) = &keep { self.corpus = Some((k.clone(), d, b.clone())); } b } else { match &self.corpus { Some((k, _, b)) if Some(k) == keep.as_ref() => b.clone(), _ => return Err("CORPUS_NON_CHARGE".into()) } };
                let (q, n) = (a.len() / d, b.len() / d); let (x, mut i) = self.run(&Job::Scores { a: Arc::new(a), b, q, n, d, kept: keep.is_some() }, mode)?; let k = u("top"); if k > 0 { let rows: Vec<Value> = x.out.chunks_exact(n).map(|s| { let mut o: Vec<usize> = (0..n).collect(); let f = |p: &usize, q: &usize| s[*q].total_cmp(&s[*p]).then(p.cmp(q)); let k = k.min(n); if k < n { o.select_nth_unstable_by(k, f); } o.truncate(k); o.sort_by(f); json!(o.iter().map(|&p| json!([p, s[p]])).collect::<Vec<_>>()) }).collect(); i["top"] = json!(rows); } save(r, bytemuck::cast_slice(&x.out))?; Ok(i) }
            "rank" => { let (x, i) = self.run(&Job::Rank { ptr: Arc::new(ints("ptr")?), col: Arc::new(ints("col")?), iters: u("iters"), damping: r["damping"].as_f64().unwrap_or(0.85) as f32 }, mode)?; save(r, bytemuck::cast_slice(&x.out))?; Ok(i) }
            "mask" => { let (x, mut i) = self.run(&Job::Mask { px: Arc::new(ints("px")?), w: u("w"), h: u("h"), frames: u("frames") }, mode)?; i["frames"] = json!(x.cells.chunks_exact(5).map(|c| c.to_vec()).collect::<Vec<_>>()); Ok(i) }
            _ => Err("CALCUL_INCONNU".into()),
        }
    }
    /// Mesure courte de chaque calcul, à plusieurs tailles, sur les deux périphériques. Données synthétiques, résultats jetés.
    fn calibrate(&mut self) -> Result<Value, String> {
        let mut s = 7u32; let mut rnd = move || { s ^= s << 13; s ^= s >> 17; s ^= s << 5; s }; let mut out = vec![]; let mut jobs = vec![];
        for (q, n, d) in [(1, 2_000, 64), (8, 20_000, 128), (64, 50_000, 128), (256, 50_000, 256)] { let mut m = |k: usize| Arc::new((0..k).map(|_| rnd() as f32 / u32::MAX as f32 - 0.5).collect::<Vec<f32>>()); let (a, b) = (m(q * d), m(n * d)); for kept in [false, true] { jobs.push(Job::Scores { a: a.clone(), b: b.clone(), q, n, d, kept }); } }
        for (n, g, iters) in [(2_000usize, 4usize, 20), (50_000, 4, 50), (200_000, 8, 50)] { let mut ptr = vec![0u32]; let mut col = vec![]; for _ in 0..n { for _ in 0..g { col.push(rnd() % n as u32); } ptr.push(col.len() as u32); } jobs.push(Job::Rank { ptr: Arc::new(ptr), col: Arc::new(col), iters, damping: 0.85 }); }
        for (w, h, f) in [(320, 240, 4), (1280, 720, 8), (1920, 1080, 24)] { jobs.push(Job::Mask { px: Arc::new((0..w * h * f).map(|_| rnd()).collect()), w, h, frames: f }); }
        for j in &jobs { let mut row = json!({"op": j.op(), "work": j.work()}); for dev in ["cpu", "gpu"] { let mut l = vec![]; for k in 0..4 { let t = Instant::now(); let r = if dev == "cpu" { self.cpu.run(j) } else { self.gpu().and_then(|g| g.run(j)) }; let ms = t.elapsed().as_secs_f64() * 1e3; match r { Ok(_) if k > 0 => l.push(ms), Ok(_) => {} Err(e) => { row[format!("{dev}_error")] = json!(e); break; } } } if !l.is_empty() { l.sort_by(f64::total_cmp); let m = l[l.len() / 2]; self.note(j.op(), dev, j, m); row[format!("{dev}_ms")] = json!(m); } } out.push(row); } Ok(json!({"mesures": out}))
    }
}
fn save(r: &Value, b: &[u8]) -> Result<(), String> { if let Some(p) = r["out"].as_str() { std::fs::write(p, b).map_err(|e| e.to_string())?; } Ok(()) }
fn devices() -> Value { json!({"cpu": {"threads": cpu::Cpu::new().threads, "avx2": is_x86_feature_detected!("avx2")}, "gpus": gpu::adapters().iter().map(|a| { let (i, l) = (a.get_info(), a.limits()); json!({"name": i.name, "type": format!("{:?}", i.device_type), "api": format!("{:?}", i.backend), "driver": format!("{} {}", i.driver, i.driver_info), "max_buffer_mb": l.max_storage_buffer_binding_size as u64 >> 20, "gpu_timer": a.features().contains(wgpu::Features::TIMESTAMP_QUERY), "usable": matches!(i.device_type, wgpu::DeviceType::DiscreteGpu | wgpu::DeviceType::IntegratedGpu)}) }).collect::<Vec<_>>()}) }
fn main() {
    let mut e = Engine::new(); if let Some(op) = std::env::args().nth(1) { let r = e.handle(&json!({"op": op})); println!("{}", serde_json::to_string_pretty(&r.unwrap_or_else(|e| json!({"error": e}))).unwrap()); return; }
    for l in std::io::stdin().lock().lines() { let Ok(l) = l else { break }; if l.trim().is_empty() { continue; } let r = serde_json::from_str::<Value>(&l).map_err(|e| e.to_string()).and_then(|r| { let t = Instant::now(); e.handle(&r).map(|mut v| { v["total_ms"] = json!(t.elapsed().as_secs_f64() * 1e3); v }) }); println!("{}", match r { Ok(v) => json!({"ok": true, "result": v}), Err(e) => json!({"ok": false, "error": e}) }); let _ = std::io::stdout().flush(); }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn sample() -> Vec<Job> { let mut s = 3u32; let mut r = move || { s ^= s << 13; s ^= s >> 17; s ^= s << 5; s }; let (q, n, d) = (13, 777, 37); let mut m = |k: usize| Arc::new((0..k).map(|_| r() as f32 / u32::MAX as f32 - 0.5).collect::<Vec<f32>>()); let a = Job::Scores { a: m(q * d), b: m(n * d), q, n, d, kept: true };
        let ring = Job::Rank { ptr: Arc::new((0..=500).map(|i| i * 2).collect()), col: Arc::new((0..500u32).flat_map(|i| [(i + 1) % 500, (i + 499) % 500]).collect()), iters: 31, damping: 0.85 }; let px = (0..64 * 48 * 3u32).map(|i| i.wrapping_mul(2654435761)).collect(); vec![a, ring, Job::Mask { px: Arc::new(px), w: 64, h: 48, frames: 3 }] }
    #[test] fn cpu_conforme_au_controle_en_double() { for j in sample() { let r = cpu::Cpu::new().run(&j).unwrap(); assert!(verify(&j, &r) <= tolerance(&j), "{}", j.op()); } }
    #[test] fn gpu_equivalent_au_cpu_si_present() { let mut g = match gpu::Gpu::open("") { Ok(g) => g, Err(e) => { eprintln!("GPU non testé : {e}"); return; } }; for j in sample() { let (c, r) = (cpu::Cpu::new().run(&j).unwrap(), g.run(&j).unwrap()); assert_eq!(c.cells, r.cells); for (x, y) in c.out.iter().zip(&r.out) { assert!((x - y).abs() < 2e-5, "{} {x} {y}", j.op()); } assert!(r.gpu_ms.unwrap_or(1.0) > 0.0); let again = g.run(&j).unwrap(); assert_eq!((again.out, again.cells), (r.out, r.cells), "second appel"); } }
    #[test] fn exact_refuse_et_entrees_invalides() { let mut e = Engine::new(); assert!(e.handle(&json!({"op": "scores", "exact": true})).is_err()); assert!(Job::Scores { a: Arc::new(vec![1.0]), b: Arc::new(vec![1.0]), q: 1, n: 2, d: 1, kept: false }.check().is_err()); assert!(Job::Rank { ptr: Arc::new(vec![0, 0]), col: Arc::new(vec![]), iters: 1, damping: 0.85 }.check().is_err()); }
    #[test] fn resultat_corrompu_detecte() { for j in sample() { let mut r = cpu::Cpu::new().run(&j).unwrap(); r.out.iter_mut().for_each(|v| *v = *v * 1.5 + 0.1); r.cells.iter_mut().for_each(|v| *v ^= 1); assert!(verify(&j, &r) > tolerance(&j)); } }
}
