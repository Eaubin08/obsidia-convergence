//! Moteur GPU par wgpu : Vulkan ou DirectX 12, donc Intel, NVIDIA et AMD avec le même code. Les adaptateurs logiciels sont refusés.
use crate::ops::*;
use std::collections::HashMap;
use wgpu::*;

const SCORES: &str = r#"
struct P { q: u32, n: u32, d4: u32, q0: u32, n0: u32, rows: u32 }
@group(0) @binding(0) var<uniform> p: P;
@group(0) @binding(1) var<storage, read> a: array<vec4<f32>>;
@group(0) @binding(2) var<storage, read> b: array<vec4<f32>>;
@group(0) @binding(3) var<storage, read_write> o: array<f32>;
@compute @workgroup_size(64) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= p.rows) { return; } let j = p.n0 + g.x; let q0 = p.q0 + g.y * 8u; if (q0 >= p.q) { return; }
  var s: array<f32, 8>; let m = min(8u, p.q - q0); let bj = j * p.d4;
  for (var k = 0u; k < p.d4; k++) { let v = b[bj + k]; for (var i = 0u; i < m; i++) { s[i] += dot(a[(q0 + i) * p.d4 + k], v); } }
  for (var i = 0u; i < m; i++) { o[(q0 + i) * p.n + j] = s[i]; }
}"#;
const RANK: &str = r#"
struct P { n: u32, base: f32, damping: f32, pad: u32 }
@group(0) @binding(0) var<uniform> p: P;
@group(0) @binding(1) var<storage, read> ptr_: array<u32>;
@group(0) @binding(2) var<storage, read> col: array<u32>;
@group(0) @binding(3) var<storage, read> inv: array<f32>;
@group(0) @binding(4) var<storage, read> x: array<f32>;
@group(0) @binding(5) var<storage, read_write> y: array<f32>;
@compute @workgroup_size(64) fn main(@builtin(global_invocation_id) g: vec3<u32>, @builtin(num_workgroups) w: vec3<u32>) {
  let i = g.x + g.y * w.x * 64u; if (i >= p.n) { return; } var z = 0.0;
  for (var k = ptr_[i]; k < ptr_[i + 1u]; k++) { let j = col[k]; z += x[j] * inv[j]; } y[i] = p.base + p.damping * z;
}"#;
const MASK: &str = r#"
struct P { w: u32, h: u32, f0: u32, frames: u32 }
@group(0) @binding(0) var<uniform> p: P;
@group(0) @binding(1) var<storage, read> px: array<u32>;
@group(0) @binding(2) var<storage, read_write> o: array<atomic<u32>>;
@compute @workgroup_size(8, 8) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= p.w || g.y >= p.h || g.z >= p.frames) { return; } let f = p.f0 + g.z; let c = px[f * p.w * p.h + g.y * p.w + g.x];
  let r = c & 255u; let gr = (c >> 8u) & 255u; let b = (c >> 16u) & 255u; let v = max(r, max(gr, b)); let d = v - min(r, min(gr, b));
  if (v >= 130u && d * 255u >= 105u * v && r == v && gr >= b && 255u * (gr - b) < 216u * d) {
    let k = f * 5u; atomicMin(&o[k], g.x); atomicMin(&o[k + 1u], g.y); atomicMax(&o[k + 2u], g.x + 1u); atomicMax(&o[k + 3u], g.y + 1u); atomicAdd(&o[k + 4u], 1u); }
}"#;

pub struct Gpu { dev: Device, queue: Queue, info: AdapterInfo, limits: Limits, stamps: bool, pipes: HashMap<&'static str, ComputePipeline>, kept: Option<(std::sync::Arc<Vec<f32>>, Buffer)>, lost: std::sync::Arc<std::sync::Mutex<Option<String>>> }
pub fn instance() -> Instance { let mut d = InstanceDescriptor::new_without_display_handle(); d.backends = Backends::VULKAN | Backends::DX12; Instance::new(d) }
pub fn adapters() -> Vec<Adapter> { pollster::block_on(instance().enumerate_adapters(Backends::VULKAN | Backends::DX12)) }

impl Gpu {
    /// Carte dédiée d'abord, puis intégrée ; Vulkan avant DirectX. `want` filtre par nom ou par interface.
    pub fn open(want: &str) -> Result<Gpu, String> {
        let w = want.to_lowercase(); let mut l: Vec<Adapter> = adapters().into_iter().filter(|a| { let i = a.get_info(); matches!(i.device_type, DeviceType::DiscreteGpu | DeviceType::IntegratedGpu) && (w.is_empty() || format!("{} {:?}", i.name, i.backend).to_lowercase().contains(&w)) }).collect();
        l.sort_by_key(|a| { let i = a.get_info(); ((i.device_type != DeviceType::DiscreteGpu) as u8, (i.backend != Backend::Vulkan) as u8) }); let a = l.into_iter().next().ok_or("AUCUN_GPU_UTILISABLE")?;
        let stamps = a.features().contains(Features::TIMESTAMP_QUERY); let limits = a.limits();
        let (dev, queue) = pollster::block_on(a.request_device(&DeviceDescriptor { label: None, required_features: if stamps { Features::TIMESTAMP_QUERY } else { Features::empty() }, required_limits: limits.clone(), ..Default::default() })).map_err(|e| e.to_string())?;
        let lost = std::sync::Arc::new(std::sync::Mutex::new(None)); let l2 = lost.clone(); dev.on_uncaptured_error(std::sync::Arc::new(move |e: wgpu::Error| { *l2.lock().unwrap() = Some(e.to_string()); }));
        Ok(Gpu { dev, queue, info: a.get_info(), limits, stamps, pipes: HashMap::new(), kept: None, lost })
    }
    pub fn ready(&self, j: &Job) -> bool { self.pipes.contains_key(j.op().trim_end_matches("_kept")) }
    fn pipe(&mut self, k: &'static str, src: &'static str) -> ComputePipeline {
        let d = &self.dev; self.pipes.entry(k).or_insert_with(|| { let m = d.create_shader_module(ShaderModuleDescriptor { label: Some(k), source: ShaderSource::Wgsl(src.into()) }); d.create_compute_pipeline(&ComputePipelineDescriptor { label: Some(k), layout: None, module: &m, entry_point: Some("main"), compilation_options: Default::default(), cache: None }) }).clone()
    }
    fn buf(&self, bytes: &[u8], usage: BufferUsages) -> Buffer { let b = self.dev.create_buffer(&BufferDescriptor { label: None, size: (bytes.len() as u64).max(16).next_multiple_of(4), usage: usage | BufferUsages::COPY_DST, mapped_at_creation: false }); self.queue.write_buffer(&b, 0, bytes); b }
    fn empty(&self, size: u64) -> Buffer { self.dev.create_buffer(&BufferDescriptor { label: None, size: size.max(16), usage: BufferUsages::STORAGE | BufferUsages::COPY_SRC | BufferUsages::COPY_DST, mapped_at_creation: false }) }
    fn bind(&self, p: &ComputePipeline, b: &[&Buffer]) -> BindGroup { let e: Vec<BindGroupEntry> = b.iter().enumerate().map(|(i, b)| BindGroupEntry { binding: i as u32, resource: b.as_entire_binding() }).collect(); self.dev.create_bind_group(&BindGroupDescriptor { label: None, layout: &p.get_bind_group_layout(0), entries: &e }) }
    fn fits(&self, size: u64) -> Result<(), String> { if size > self.limits.max_storage_buffer_binding_size as u64 || size > self.limits.max_buffer_size { Err(format!("MEMOIRE_GPU_INSUFFISANTE ({} Mo demandés)", size >> 20)) } else { Ok(()) } }
    fn wait(&self) -> Result<(), String> { self.dev.poll(PollType::Wait { submission_index: None, timeout: Some(std::time::Duration::from_secs(20)) }).map_err(|e| format!("GPU : {e}"))?; match self.lost.lock().unwrap().take() { Some(e) => Err(format!("GPU : {e}")), None => Ok(()) } }
    /// Envoie des passes courtes (Windows coupe un GPU occupé plus de deux secondes) et rend le temps mesuré par le GPU lui-même.
    fn passes(&self, p: &ComputePipeline, list: &[(BindGroup, [u32; 3])]) -> Result<f64, String> {
        let mut ns = 0f64; for group in list.chunks(16) {
            let qs = self.stamps.then(|| self.dev.create_query_set(&QuerySetDescriptor { label: None, ty: QueryType::Timestamp, count: 2 })); let mut e = self.dev.create_command_encoder(&Default::default());
            { let mut c = e.begin_compute_pass(&ComputePassDescriptor { label: None, timestamp_writes: qs.as_ref().map(|q| ComputePassTimestampWrites { query_set: q, beginning_of_pass_write_index: Some(0), end_of_pass_write_index: Some(1) }) }); c.set_pipeline(p); for (b, d) in group { c.set_bind_group(0, b, &[]); c.dispatch_workgroups(d[0], d[1], d[2]); } }
            let r = qs.as_ref().map(|q| { let r = self.dev.create_buffer(&BufferDescriptor { label: None, size: 16, usage: BufferUsages::QUERY_RESOLVE | BufferUsages::COPY_SRC, mapped_at_creation: false }); e.resolve_query_set(q, 0..2, &r, 0); r });
            self.queue.submit([e.finish()]); if let Some(r) = r { let t = self.read(&r, 16)?; let t: &[u64] = bytemuck::cast_slice(&t); ns += t[1].wrapping_sub(t[0]) as f64 * self.queue.get_timestamp_period() as f64; } else { self.wait()?; }
        } Ok(ns / 1e6)
    }
    fn read(&self, b: &Buffer, size: u64) -> Result<Vec<u8>, String> {
        let r = self.dev.create_buffer(&BufferDescriptor { label: None, size, usage: BufferUsages::MAP_READ | BufferUsages::COPY_DST, mapped_at_creation: false }); let mut e = self.dev.create_command_encoder(&Default::default()); e.copy_buffer_to_buffer(b, 0, &r, 0, size); self.queue.submit([e.finish()]);
        let (tx, rx) = std::sync::mpsc::channel(); r.map_async(MapMode::Read, .., move |x| { let _ = tx.send(x.is_ok()); }); self.wait()?; if !rx.recv().unwrap_or(false) { return Err("LECTURE_GPU_IMPOSSIBLE".into()); } let v = r.get_mapped_range(..).map_err(|e| e.to_string())?.to_vec(); Ok(v)
    }
}
impl ComputeBackend for Gpu {
    fn name(&self) -> String { format!("GPU {} ({:?})", self.info.name, self.info.backend) }
    fn run(&mut self, job: &Job) -> Result<Done, String> {
        let (u, s) = (BufferUsages::UNIFORM, BufferUsages::STORAGE); let mut r = Done { out: vec![], cells: vec![], device: self.name(), gpu_ms: None, vram: 0 }; let ms;
        match job {
            Job::Scores { a, b, q, n, d, kept } => { let d4 = d.div_ceil(4); for t in [q * n, n * d4 * 4, q * d4 * 4] { self.fits(t as u64 * 4)?; }
                let pad = |v: &[f32]| -> Vec<f32> { v.chunks_exact(*d).flat_map(|r| r.iter().copied().chain(std::iter::repeat_n(0.0, d4 * 4 - d))).collect() }; let raw = d % 4 == 0; let pa = if raw { vec![] } else { pad(a) };
                // Un seul corpus conservé à la fois ; l'`Arc` gardé ici garantit que c'est bien le même.
                let have = self.kept.as_ref().filter(|(k, _)| *kept && std::sync::Arc::ptr_eq(k, b)).map(|(_, b)| b.clone()); let bb = match have { Some(b) => b, None => { self.kept = None; let pb = if raw { vec![] } else { pad(b) }; self.buf(bytemuck::cast_slice(if raw { &b[..] } else { &pb }), s) } }; if *kept { self.kept = Some((b.clone(), bb.clone())); } let p = self.pipe("scores", SCORES);
                let (ba, bo) = (self.buf(bytemuck::cast_slice(if raw { &a[..] } else { &pa }), s), self.empty((q * n * 4) as u64)); r.vram = ba.size() + bb.size() + bo.size();
                let rows = (n.div_ceil(64) * 64).min(65535 * 64); let per = (100_000_000 / (rows * d).max(1)).clamp(1, 4096) / 8; let per = per.max(1) * 8; let mut l = vec![];
                for n0 in (0..*n).step_by(rows) { let m = rows.min(n - n0); for q0 in (0..*q).step_by(per) { let c = self.buf(bytemuck::cast_slice(&[(q0 + per).min(*q) as u32, *n as u32, d4 as u32, q0 as u32, n0 as u32, m as u32, 0, 0]), u); l.push((self.bind(&p, &[&c, &ba, &bb, &bo]), [m.div_ceil(64) as u32, per.min(q - q0).div_ceil(8) as u32, 1])); } }
                ms = self.passes(&p, &l)?; r.out = bytemuck::pod_collect_to_vec(&self.read(&bo, (q * n * 4) as u64)?); }
            Job::Rank { ptr, col, iters, damping } => { let n = ptr.len() - 1; self.fits(col.len() as u64 * 4)?; self.fits(ptr.len() as u64 * 4)?; let inv: Vec<f32> = ptr.windows(2).map(|w| 1.0 / (w[1] - w[0]) as f32).collect(); let x = vec![1.0 / n as f32; n]; let p = self.pipe("rank", RANK);
                let c = self.buf(bytemuck::cast_slice(&[n as u32, ((1.0 - damping) / n as f32).to_bits(), damping.to_bits(), 0]), u); let (bp, bc, bi, bx, by) = (self.buf(bytemuck::cast_slice(&ptr[..]), s), self.buf(bytemuck::cast_slice(&col[..]), s), self.buf(bytemuck::cast_slice(&inv), s), self.buf(bytemuck::cast_slice(&x), s | BufferUsages::COPY_SRC), self.empty(n as u64 * 4)); r.vram = bp.size() + bc.size() + bi.size() + bx.size() + by.size();
                let (g1, g2) = (self.bind(&p, &[&c, &bp, &bc, &bi, &bx, &by]), self.bind(&p, &[&c, &bp, &bc, &bi, &by, &bx])); let g = n.div_ceil(64); let gx = g.min(65535); let l: Vec<_> = (0..*iters).map(|i| (if i % 2 == 0 { g1.clone() } else { g2.clone() }, [gx as u32, g.div_ceil(gx) as u32, 1])).collect();
                ms = self.passes(&p, &l)?; r.out = bytemuck::pod_collect_to_vec(&self.read(if iters % 2 == 0 { &bx } else { &by }, n as u64 * 4)?); }
            Job::Mask { px, w, h, frames } => { let p = self.pipe("mask", MASK); self.fits(px.len() as u64 * 4)?; let bx = self.buf(bytemuck::cast_slice(&px[..]), s); let init: Vec<u32> = (0..*frames).flat_map(|_| [u32::MAX, u32::MAX, 0, 0, 0]).collect(); let o = self.buf(bytemuck::cast_slice(&init), s | BufferUsages::COPY_SRC); r.vram = bx.size() + o.size(); let per = (50_000_000 / (w * h)).clamp(1, 1024);
                let l: Vec<_> = (0..*frames).step_by(per).map(|f| { let m = per.min(frames - f); let c = self.buf(bytemuck::cast_slice(&[*w as u32, *h as u32, f as u32, m as u32]), u); (self.bind(&p, &[&c, &bx, &o]), [w.div_ceil(8) as u32, h.div_ceil(8) as u32, m as u32]) }).collect(); ms = self.passes(&p, &l)?; r.cells = bytemuck::pod_collect_to_vec(&self.read(&o, (frames * 20) as u64)?); }
        }
        if self.stamps { if ms <= 0.0 { return Err("AUCUN_TEMPS_GPU_MESURE".into()); } r.gpu_ms = Some(ms); } Ok(r)
    }
}
