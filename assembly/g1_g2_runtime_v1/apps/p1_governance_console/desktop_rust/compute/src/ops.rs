//! Contrat commun : un moteur de calcul reçoit des données, exécute, rend un résultat et dit ce qu'il a réellement fait.
//! Aucune décision, aucune arithmétique exacte : tout est en virgule flottante simple, contrôlé ensuite en double.
use std::sync::Arc;

#[derive(Clone)]
pub enum Job {
    /// Produit A(q×d) · B(n×d)ᵀ ; avec `normalise`, similarité cosinus. `kept` : B reste chargé entre deux appels.
    Scores { a: Arc<Vec<f32>>, b: Arc<Vec<f32>>, q: usize, n: usize, d: usize, kept: bool },
    /// Rang de diffusion (PageRank) sur graphe creux simple non orienté, sans nœud isolé.
    Rank { ptr: Arc<Vec<u32>>, col: Arc<Vec<u32>>, iters: usize, damping: f32 },
    /// Masque orange de World Physique (`detect_orange_ball`) : boîte et nombre de pixels par image RGBA.
    Mask { px: Arc<Vec<u32>>, w: usize, h: usize, frames: usize },
}
pub struct Done { pub out: Vec<f32>, pub cells: Vec<u32>, pub device: String, pub gpu_ms: Option<f64>, pub vram: u64 }

pub trait ComputeBackend: Send {
    fn name(&self) -> String;
    /// `Err` si la tâche dépasse les capacités du périphérique : l'appelant se replie alors sur le CPU.
    fn run(&mut self, job: &Job) -> Result<Done, String>;
}
impl Job {
    pub fn op(&self) -> &'static str { match self { Job::Scores { kept: true, .. } => "scores_kept", Job::Scores { .. } => "scores", Job::Rank { .. } => "rank", Job::Mask { .. } => "mask" } }
    /// Nombre d'opérations élémentaires, base de l'estimation de durée.
    pub fn work(&self) -> f64 { match self { Job::Scores { q, n, d, .. } => (*q * *n * *d) as f64, Job::Rank { ptr, col, iters, .. } => ((ptr.len() + col.len()) * iters) as f64, Job::Mask { w, h, frames, .. } => (w * h * frames) as f64 } }
    /// Volume transféré vers et depuis le périphérique, en octets.
    pub fn bytes(&self) -> f64 { 4.0 * match self { Job::Scores { q, n, d, kept, .. } => (q * d + if *kept { 0 } else { n * d } + q * n) as f64, Job::Rank { ptr, col, .. } => (3 * ptr.len() + col.len()) as f64, Job::Mask { px, .. } => px.len() as f64 } }
    pub fn check(&self) -> Result<(), String> {
        let bad = |m: &str| Err(m.to_string());
        match self {
            Job::Scores { a, b, q, n, d, .. } => if *q == 0 || *n == 0 || *d == 0 || a.len() != q * d || b.len() != n * d { bad("DIMENSIONS_INVALIDES") } else { Ok(()) },
            Job::Rank { ptr, col, iters, damping } => { let n = ptr.len().saturating_sub(1);
                if n == 0 || *iters == 0 || *iters > 100_000 || !(0.0..1.0).contains(damping) || ptr[0] != 0 || ptr[n] as usize != col.len() || ptr.windows(2).any(|w| w[0] >= w[1]) || col.iter().any(|&c| c as usize >= n) { bad("GRAPHE_INVALIDE") } else { Ok(()) } }
            Job::Mask { px, w, h, frames } => if w * h == 0 || *frames == 0 || px.len() != w * h * frames { bad("IMAGES_INVALIDES") } else { Ok(()) },
        }
    }
}
/// Identique à Pillow (RGB→HSV sur octets) pour 0 ≤ H ≤ 35, S ≥ 105, V ≥ 130, en arithmétique entière.
pub fn orange(p: u32) -> bool {
    let (r, g, b) = (p & 255, (p >> 8) & 255, (p >> 16) & 255); let v = r.max(g).max(b); let c = v - r.min(g).min(b);
    v >= 130 && c * 255 >= 105 * v && r == v && g >= b && 255 * (g - b) < 216 * c
}
/// Contrôle indépendant, en double précision, sur un échantillon réparti. Rend l'écart maximal constaté.
pub fn verify(job: &Job, r: &Done) -> f64 {
    match job {
        Job::Scores { a, b, q, n, d, .. } => { let t = q * n; let step = (t / 257).max(1); (0..t).step_by(step).map(|k| { let (i, j) = (k / n, k % n); let (mut e, mut m) = (0f64, 0f64); for x in 0..*d { let v = a[i * d + x] as f64 * b[j * d + x] as f64; e += v; m += v.abs(); } let g = r.out[k] as f64; if g.is_finite() { (e - g).abs() / m.max(1e-12) } else { f64::INFINITY } }).fold(0.0, f64::max) }
        Job::Rank { ptr, col, damping, .. } => { let n = ptr.len() - 1; let s: f64 = r.out.iter().map(|&v| v as f64).sum(); if !s.is_finite() || r.out.iter().any(|v| *v < 0.0) { return f64::INFINITY; }
            // Un pas de plus en double : l'écart relatif global donne le résidu du point fixe et l'erreur d'arrondi.
            let mut e = 0f64; for i in 0..n { let mut z = 0f64; for k in ptr[i]..ptr[i + 1] { let j = col[k as usize] as usize; z += r.out[j] as f64 / (ptr[j + 1] - ptr[j]) as f64; } e += ((1.0 - *damping as f64) / n as f64 + *damping as f64 * z - r.out[i] as f64).abs(); } e.max((s - 1.0).abs()) }
        Job::Mask { px, w, h, frames } => { let f = frames / 2; let e = crate::cpu::frame(&px[f * w * h..(f + 1) * w * h], *w); if e[..] == r.cells[f * 5..f * 5 + 5] { 0.0 } else { f64::INFINITY } }
    }
}
pub fn tolerance(job: &Job) -> f64 { match job { Job::Scores { .. } => 2e-5, Job::Rank { .. } => 2e-3, Job::Mask { .. } => 0.0 } }
