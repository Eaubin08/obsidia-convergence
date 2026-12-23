"""Raccordement des moteurs Obsidia existants au calcul commun, avec comparaison à leur propre résultat.
Usage : python raccordements.py <graphe|brody|physique> <sortie.json> [profil.json]. Bases ouvertes en lecture seule ; modules natifs importés tels quels."""
import json, os, sqlite3, sys, threading, time
from pathlib import Path
import numpy as np, psutil
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).parent)); from obsidia_compute import Compute
H = Path.home(); UWG = H / "Desktop/universal-world-graph"; CAP = H / "OBSIDIA_UNIFIED/capabilities"

def timed(fn, n=5):
    l = []; r = None
    for _ in range(n): t = time.perf_counter(); r = fn(); l.append((time.perf_counter() - t) * 1e3)
    return r, round(sorted(l)[n // 2], 2)
def modes(call, prof, n=9):
    """Médiane de n appels par mode. Les modes alternent à chaque tour : ils subissent ainsi la même charge machine. Le premier appel (ouverture du GPU) est relevé à part."""
    C = {m: Compute(m, profile=prof) for m in ("CPU", "GPU", "HYBRID", "AUTO")}; P = {m: psutil.Process(c.p.pid) for m, c in C.items()}; first, infos, cpu, res = {}, {m: [] for m in C}, dict.fromkeys(C, 0.0), {}
    try:
        for m, c in C.items(): t = time.perf_counter(); call(c); first[m] = (time.perf_counter() - t) * 1e3
        for _ in range(n):
            for m, c in C.items(): a = sum(P[m].cpu_times()[:2]); res[m], i = call(c); cpu[m] += sum(P[m].cpu_times()[:2]) - a; infos[m].append(i)
        out = {}
        for m, l in infos.items():
            s = sorted(l, key=lambda i: i["ms"]); i = s[n // 2]; g = [x["gpu_ms"] for x in l if x["gpu_ms"]]
            out[m] = {"peripherique": i["device"], "raison": i["reason"], "calcul_ms": round(i["ms"], 1), "calcul_ms_min_max": [round(s[0]["ms"], 1), round(s[-1]["ms"], 1)], "mesure_par_le_gpu_ms": round(sorted(g)[len(g) // 2], 2) if g else None, "appel_complet_ms": round(sorted(x["total_ms"] for x in l)[n // 2], 1), "premier_appel_ms": round(first[m]), "temps_cpu_par_appel_ms": round(cpu[m] / n * 1e3, 1), "ram_mo": round(P[m].memory_info().rss / 2**20), "memoire_gpu_mo": round(i["gpu_memory_bytes"] / 2**20, 1), "ecart_controle": i["check_error"], "repli": i["fallback"], "appels_sur_gpu": sum(x["gpu_ms"] is not None for x in l)}
    finally:
        for c in C.values(): c.__exit__()
    return out, res

def graphe(prof):
    """World Graph : la projection native (simple, non orientée, boucles retirées) sur TOUTES les relations, alors que l'analyse native se limite à 120 nœuds."""
    c = sqlite3.connect(f"file:{(UWG / 'data/canonical/worldgraph.sqlite3').as_posix()}?mode=ro", uri=True, timeout=10); t = time.perf_counter(); rows = c.execute("select source, target from edges where source <> target").fetchall(); c.close(); read = time.perf_counter() - t
    names, inv = np.unique(np.array(rows).ravel(), return_inverse=True); e = inv.reshape(-1, 2); n = len(names); e = np.unique(np.sort(e, axis=1), axis=0); s = np.concatenate([e[:, 0], e[:, 1]]); d = np.concatenate([e[:, 1], e[:, 0]]); o = np.lexsort((d, s)); col = d[o]; ptr = np.concatenate([[0], np.cumsum(np.bincount(s, minlength=n))])
    from scipy.sparse import csr_matrix
    deg = np.diff(ptr); A = csr_matrix((1.0 / deg[col], col, ptr), shape=(n, n)); it = 60
    def ref(t=np.float64):
        x = np.full(n, 1 / n, t); M = A.astype(t)
        for _ in range(it): x = (.15 / n + .85 * (M @ x)).astype(t)
        return x
    r64, s64 = timed(ref, 3); out, res = modes(lambda k: k.rank(ptr, col, it), prof); order = np.argsort(-r64)[:100]
    return {"calcul": "rang de diffusion, 60 itérations", "noeuds": n, "relations": len(e), "lecture_base_s": round(read, 1), "reference": "SciPy, double précision", "reference_ms": s64, "modes": out,
            "equivalence": {m: {"ecart_relatif_max": float(np.max(np.abs(v - r64) / r64)), "cent_premiers_communs": len(set(np.argsort(-v)[:100]) & set(order))} for m, v in res.items()}, "limite": "Candidat d'analyse : aucun résultat n'est écrit dans le graphe."}

def brody(prof):
    """Brody : `cosine_similarity` et `shazam` natifs. Les activations réelles de 34 arbres sont calculées sur des textes du graphe, puis comparées par lots."""
    sys.path.insert(0, str(next(CAP.glob("CAP-MEM-04_*")))); from brody.cognition.shazam import cosine_similarity, shazam
    c = sqlite3.connect(f"file:{(UWG / 'data/canonical/worldgraph.sqlite3').as_posix()}?mode=ro", uri=True, timeout=10); txt = [r[0] or "" for r in c.execute("select c2 from nodes_fts_content limit 30000")]; c.close(); t = time.perf_counter()
    V = np.array([[*(a := shazam(x[:1500])["tree_activation"]).values()] for x in txt]); prep = time.perf_counter() - t; Q = V[::469][:64]; k = 400; L = V.tolist(); ql = Q.tolist()
    t = time.perf_counter(); nat = np.array([[cosine_similarity(q, v) for v in L[:k]] for q in ql]); per = (time.perf_counter() - t) / nat.size
    N = V / np.linalg.norm(V, axis=1, keepdims=True); NQ = Q / np.linalg.norm(Q, axis=1, keepdims=True); N32, Q32 = N.astype("f4"), NQ.astype("f4"); _, blas = timed(lambda: Q32 @ N32.T); r64 = NQ @ N.T
    out, res = modes(lambda c: c.scores(Q, V, normalise=True), prof)
    def resident(c):
        first = not hasattr(c, "charge"); c.charge = True; return c.scores(Q, V if first else None, normalise=True, keep="arbres")
    out2, res2 = modes(resident, prof); out.update({m + " (corpus gardé en mémoire)": v for m, v in out2.items()}); res.update({m + " (corpus gardé en mémoire)": v for m, v in res2.items()})
    return {"calcul": "similarité cosinus par lots", "requetes": len(Q), "vecteurs": len(V), "dimensions": V.shape[1], "preparation_native_s": round(prep, 1), "reference": "fonction Python native, extrapolée depuis 25 600 paires", "reference_ms": round(per * r64.size * 1e3), "numpy_blas_ms": blas, "modes": out,
            "equivalence": {m: {"ecart_max_avec_la_fonction_native": float(np.abs(v[:, :k] - nat).max()), "ecart_max_double": float(np.abs(v - r64).max())} for m, v in res.items()}}

def physique(prof):
    """World Physique : `detect_orange_ball` natif sur des images de synthèse (balle orange mobile), en 1280×720."""
    sys.path.insert(0, str(next(CAP.glob("CAP-BW-01_*")))); from brody_world_physique.auto_ball_demo_v0 import detect_orange_ball
    from PIL import Image, ImageDraw
    F = []; rng = np.random.default_rng(3)
    for i in range(24):
        im = Image.fromarray(rng.integers(0, 90, (720, 1280, 3), dtype="u1")); x, y = 60 + i * 45, 120 + i * i; ImageDraw.Draw(im).ellipse((x, y, x + 60, y + 60), fill=(240, 120, 20)); F.append(im)
    nat, ref = timed(lambda: [detect_orange_ball(f) for f in F]); A = np.stack([np.asarray(f.convert("RGBA")) for f in F]); out, res = modes(lambda c: (lambda i: (i["frames"], i))(c.mask(A)), prof)
    # Toutes les couleurs possibles (16,7 millions) : le masque doit être celui de Pillow, au bit près.
    v = np.arange(1 << 24, dtype="<u4"); C = np.stack([v & 255, v >> 8 & 255, v >> 16], -1).astype("u1").reshape(4096, 4096, 3); h, s, val = Image.fromarray(C).convert("HSV").split(); m = (np.asarray(h) <= 35) & (np.asarray(s) >= 105) & (np.asarray(val) >= 130)
    grid = np.concatenate([C, np.zeros((4096, 4096, 1), "u1")], -1).reshape(4096, 64, 64, 4); want = m.reshape(4096, -1).sum(1)
    exh = {}
    for d in ("CPU", "GPU"):
        with Compute(d) as c: i = c.mask(grid); exh[d] = {"peripherique": i["device"], "couleurs_en_desaccord_par_blocs": int(np.abs(np.array([x[4] for x in i["frames"]]) - want).sum())}
    return {"calcul": "détection de la balle", "images": len(F), "taille": "1280×720", "donnees": "synthétiques", "reference": "fonction native (Pillow)", "reference_ms": ref, "modes": out, "equivalence": {k: {"boites_et_pixels_identiques": all(tuple(c[:4]) == b.bbox and c[4] == b.orange_pixels for c, b in zip(r, nat))} for k, r in res.items()}, "toutes_les_couleurs": exh}

if __name__ == "__main__":
    k = sys.argv[1]; r = {"graphe": graphe, "brody": brody, "physique": physique}[k](sys.argv[3] if len(sys.argv) > 3 else None); r["charge_machine"] = {"cpu": psutil.cpu_percent(1), "ram": psutil.virtual_memory().percent}
    Path(sys.argv[2]).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(r, ensure_ascii=False, indent=1))
