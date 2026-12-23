//! Moteur CPU : tous les cœurs, AVX2 et FMA quand le processeur les offre.
use crate::ops::*;
pub struct Cpu { pub threads: usize }
impl Cpu { pub fn new() -> Self { Cpu { threads: std::thread::available_parallelism().map(|n| n.get()).unwrap_or(4) } } }

fn dot(a: &[f32], b: &[f32]) -> f32 { a.iter().zip(b).map(|(x, y)| x * y).sum() }
#[target_feature(enable = "avx2,fma")]
unsafe fn dot4_avx(a: [&[f32]; 4], b: &[f32]) -> [f32; 4] {
    use std::arch::x86_64::*; let n = b.len() / 8 * 8; let mut s = [_mm256_setzero_ps(); 4]; let mut k = 0;
    while k < n { let v = _mm256_loadu_ps(b.as_ptr().add(k)); for j in 0..4 { s[j] = _mm256_fmadd_ps(_mm256_loadu_ps(a[j].as_ptr().add(k)), v, s[j]); } k += 8; }
    let mut o = [0f32; 4]; for j in 0..4 { let mut t = [0f32; 8]; _mm256_storeu_ps(t.as_mut_ptr(), s[j]); o[j] = t.iter().sum::<f32>() + dot(&a[j][n..], &b[n..]); } o
}
pub fn frame(px: &[u32], w: usize) -> [u32; 5] {
    let mut r = [u32::MAX, u32::MAX, 0, 0, 0];
    for (y, row) in px.chunks_exact(w).enumerate() { for (x, &p) in row.iter().enumerate() { if orange(p) { let (x, y) = (x as u32, y as u32); r = [r[0].min(x), r[1].min(y), r[2].max(x + 1), r[3].max(y + 1), r[4] + 1]; } } } r
}
impl ComputeBackend for Cpu {
    fn name(&self) -> String { format!("CPU ({} fils)", self.threads) }
    fn run(&mut self, job: &Job) -> Result<Done, String> {
        // Un fil par tranche de travail utile : lancer des fils pour un petit calcul coûterait plus que le calcul.
        let per = match job { Job::Rank { iters, .. } => job.work() / *iters as f64 / 150_000.0, Job::Scores { .. } => job.work() / 4_000_000.0, Job::Mask { .. } => job.work() / 400_000.0 }; let t = (per.ceil() as usize).clamp(1, self.threads); let mut out = vec![]; let mut cells = vec![];
        match job {
            Job::Scores { a, b, q, n, d, .. } => { out = vec![0f32; q * n]; let (q, n, d) = (*q, *n, *d); let avx = is_x86_feature_detected!("avx2") && is_x86_feature_detected!("fma");
                // Blocs de 4 requêtes et de lignes tenant en cache ; les fils prennent les blocs au fur et à mesure (cœurs inégaux).
                let rows = (128 * 1024 / (d * 4)).clamp(8, 4096); let p = Ptr(out.as_mut_ptr()); let next = std::sync::atomic::AtomicUsize::new(0); let blocks = n.div_ceil(rows);
                std::thread::scope(|s| for _ in 0..t.min(blocks) { s.spawn(|| { let p = &p; loop { let k = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed); if k >= blocks { break; } let (j0, j1) = (k * rows, ((k + 1) * rows).min(n)); let mut i = 0;
                    while i < q { let m = (q - i).min(4); for j in j0..j1 { let bj = &b[j * d..(j + 1) * d]; if m == 4 && avx { let r = unsafe { dot4_avx([&a[i * d..(i + 1) * d], &a[(i + 1) * d..(i + 2) * d], &a[(i + 2) * d..(i + 3) * d], &a[(i + 3) * d..(i + 4) * d]], bj) }; for (x, v) in r.iter().enumerate() { unsafe { *p.0.add((i + x) * n + j) = *v } } }
                        else { for x in 0..m { let ax = &a[(i + x) * d..(i + x + 1) * d]; let v = if avx { unsafe { dot4_avx([ax, ax, ax, ax], bj)[0] } } else { dot(ax, bj) }; unsafe { *p.0.add((i + x) * n + j) = v } } } } i += m; } } }); }); }
            Job::Rank { ptr, col, iters, damping } => { let n = ptr.len() - 1; let inv: Vec<f32> = ptr.windows(2).map(|w| 1.0 / (w[1] - w[0]) as f32).collect(); let mut x = vec![1.0 / n as f32; n]; let mut y = vec![0f32; n]; let base = (1.0 - damping) / n as f32; let part = n.div_ceil(t);
                // Fils lancés une seule fois, resynchronisés à chaque itération.
                let step = |i: usize, x: &[f32]| { let mut z = 0f32; for &j in &col[ptr[i] as usize..ptr[i + 1] as usize] { z += x[j as usize] * inv[j as usize]; } base + damping * z };
                if t == 1 { for _ in 0..*iters { for i in 0..n { y[i] = step(i, &x); } std::mem::swap(&mut x, &mut y); } }
                else { let b = std::sync::Barrier::new(t); let (px, py) = (Ptr(x.as_mut_ptr()), Ptr(y.as_mut_ptr())); std::thread::scope(|s| for c in 0..t { let (b, px, py, step) = (&b, &px, &py, &step); s.spawn(move || for k in 0..*iters { let (r, w) = if k % 2 == 0 { (px.0, py.0) } else { (py.0, px.0) };
                    // Chaque fil écrit sa seule tranche de `w`; `r` n'est que lu jusqu'à la barrière.
                    unsafe { let r = std::slice::from_raw_parts(r, n); for i in c * part..((c + 1) * part).min(n) { *w.add(i) = step(i, r); } } b.wait(); }); }); if iters % 2 == 1 { std::mem::swap(&mut x, &mut y); } } out = x; }
            Job::Mask { px, w, h, frames } => { let (w, s) = (*w, w * h); cells = vec![0; frames * 5]; let part = frames.div_ceil(t); std::thread::scope(|sc| for (c, o) in cells.chunks_mut(part * 5).enumerate() { sc.spawn(move || for (k, v) in o.chunks_exact_mut(5).enumerate() { let f = c * part + k; v.copy_from_slice(&frame(&px[f * s..(f + 1) * s], w)); }); }); }
        }
        Ok(Done { out, cells, device: self.name(), gpu_ms: None, vram: 0 })
    }
}
struct Ptr(*mut f32); unsafe impl Sync for Ptr {} unsafe impl Send for Ptr {}
