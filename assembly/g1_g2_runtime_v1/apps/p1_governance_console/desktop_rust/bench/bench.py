"""Banc commun R02 (serveur Python) / R03 (hôte Rust) : mêmes adresses, mêmes données, mêmes mesures.
Usage : python bench.py <r02|r03> <sortie.json> -- <commande serveur…>   (variables d'environnement déjà posées)
"""
import http.client, json, os, statistics, subprocess, sys, tempfile, time, urllib.parse
from pathlib import Path
import psutil

name, out = sys.argv[1], Path(sys.argv[2]); cmd = sys.argv[sys.argv.index("--") + 1:]
port, key = int(os.environ["BENCH_PORT"]), Path(os.environ["BENCH_KEY"])
R: dict = {"nom": name, "le": time.strftime("%Y-%m-%d %H:%M:%S"), "machine_cpu_avant": psutil.cpu_percent(1), "ram_machine_avant": psutil.virtual_memory().percent}

def call(path, method="GET", body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    t = time.perf_counter()
    c.request(method, path, json.dumps(body) if body is not None else None, {"X-Obsidia-Environment": "FOUNDER", "X-Obsidia-Founder-Key": key.read_text().strip() if key.exists() else "", "Content-Type": "application/json"})
    r = c.getresponse(); data = r.read(); ms = (time.perf_counter() - t) * 1000; c.close()
    return r.status, data, ms

def med(path, n=11):
    v = [call(path) for _ in range(n)]
    return {"statut": v[-1][0], "premier_ms": round(v[0][2], 1), "mediane_ms": round(statistics.median(x[2] for x in v[1:]), 1), "octets": len(v[-1][1])}

def tree(p):
    out = []
    for q in [p, *p.children(recursive=True)]:
        try: out.append((q.name(), q.memory_info().rss, q.memory_info().private, sum(q.cpu_times()[:2])))
        except psutil.Error: pass
    return out

def mem(p, server_only=True):
    rows = tree(p)
    return {"processus": len(rows), "rss_mo": round(sum(r[1] for r in rows) / 2**20, 1), "prive_mo": round(sum(r[2] for r in rows) / 2**20, 1), "noms": sorted({r[0] for r in rows})}

t = time.perf_counter(); proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
while True:
    try:
        if call("/api/health")[0] == 200: break
    except OSError: time.sleep(0.01)
    if time.perf_counter() - t > 60: raise SystemExit("serveur muet")
R["demarrage_s"] = round(time.perf_counter() - t, 3)
me = psutil.Process(proc.pid)
try:
    time.sleep(4); R["repos"] = mem(me)
    c0 = sum(r[3] for r in tree(me)); time.sleep(8); R["cpu_repos_pct_un_coeur"] = round((sum(r[3] for r in tree(me)) - c0) / 8 * 100, 2)
    lab = Path(tempfile.gettempdir()) / "obsidia_bench"; big = lab / "gros"; deep = lab / "profond"
    if not (lab / "pret").exists():
        big.mkdir(parents=True, exist_ok=True)
        for i in range(5000): (big / f"document_{i:05d}.txt").write_text("x")
        for a in range(40):
            for b in range(10):
                d = deep / f"d{a}" / f"s{b}"; d.mkdir(parents=True, exist_ok=True)
                for c in range(25): (d / f"fichier_{a}_{b}_{c}.txt").write_text("x")
        (deep / "d39" / "s9" / "aiguille_unique.txt").write_text("x"); (lab / "pret").write_text("")
    q = urllib.parse.quote
    R["dossier_5000"] = med("/api/ws/files/list?path=" + q(str(big))); R["dossier_40"] = med("/api/ws/files/list?path=" + q(str(deep)))
    R["recherche_10000_fichiers"] = med(f"/api/ws/files/search?root={q(str(deep))}&q=aiguille", 5); R["releve_continu"] = med("/api/ws/live", 7)
    s, data, ms = call("/api/ws/sessions"); R["liste_sessions_froid_ms"] = round(ms, 1); R["liste_sessions"] = med("/api/ws/sessions", 5)
    logs = [x for x in json.loads(data)["observed"] if x["tool"] in ("codex", "claude")]; g = max(logs, key=lambda x: x["size"])
    if os.environ.get("BENCH_LOG"): g = next((x for x in logs if x["id"] == os.environ["BENCH_LOG"]), g)
    R["journal"] = {"outil": g["tool"], "id": g["id"], "mo": round(g["size"] / 2**20, 1), "lecture": med(f"/api/ws/sessions/native/{g['tool']}/{g['id']}/log?limit=150", 4), "bilan": med(f"/api/ws/sessions/native/{g['tool']}/{g['id']}/digest", 3)}
    R["apres_journal"] = mem(me)
    ids = [json.loads(call("/api/ws/sessions", "POST", {"kind": "powershell", "cwd": str(lab)})[1])["id"] for _ in range(3)]
    time.sleep(5); R["trois_terminaux"] = mem(me)
    for i in ids: call(f"/api/ws/sessions/here/{i}/stop", "POST", {})
    # R03 laisse dormir le service P1 : mesure honnête une fois qu'il est réveillé.
    call("/api/ws/projects?frais=1"); time.sleep(4); R["service_p1_reveille"] = mem(me)
finally:
    for q in reversed([me, *me.children(recursive=True)]):
        try: q.kill()
        except psutil.Error: pass
R["machine_cpu_apres"] = psutil.cpu_percent(1)
out.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(R, ensure_ascii=False))
