"""Contrôles HTTP et WebSocket de l'hôte, sur une instance de labo. Ne montre ni la clé ni les contenus."""
import asyncio, http.client, json, os, sys, tempfile, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
port, key = int(os.environ["BENCH_PORT"]), Path(os.environ["BENCH_KEY"]).read_text().strip()
bad = 0
def rq(m, p, body=None, k=True, h=None, t=40):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=t); hd = {"X-Obsidia-Environment": "FOUNDER", **({"X-Obsidia-Founder-Key": key} if k else {}), **(h or {})}
    if body is not None: hd["Content-Type"] = "application/json"
    c.request(m, p, json.dumps(body) if body is not None else None, hd); r = c.getresponse(); b = r.read()
    try: return r.status, json.loads(b)
    except ValueError: return r.status, b
def ok(name, cond, info=""):
    global bad; bad += not cond; print("OK  " if cond else "ÉCHEC", name, info if not cond else "")
from urllib.parse import quote as q
s, b = rq("GET", "/api/host/health", k=False); ok("santé publique", s == 200, s)
for p in ("/api/ws/live", "/api/ws/files/roots", "/api/ws/sessions", "/api/ws/marks", "/api/ws/system/processes", "/api/ws/host"):
    s, b = rq("GET", p, k=False); ok(f"refus sans clé {p}", s in (401, 403), s)
s, b = rq("GET", "/api/ws/files/roots", h={"X-Obsidia-Environment": "CLIENT"}, k=False); ok("refus espace Client", s in (401, 403), s)
s, b = rq("POST", "/api/ws/files/create", {"dir": "C:/", "name": "x", "folder": True}, h={"Origin": "http://exemple.invalid"}); ok("refus origine étrangère", s == 403, s)
s, b = rq("GET", "/api/ws/files/roots"); ok("racines", s == 200 and len(b) > 0, s)
for f in (Path.home() / ".ssh", Path.home() / ".claude" / ".credentials.json"):
    s, b = rq("GET", ("/api/ws/files/list" if f.suffix != ".json" else "/api/ws/files/text") + "?path=" + q(str(f))); ok(f"emplacement protégé {f.name}", s in (403, 404), s)
with tempfile.TemporaryDirectory(prefix="obsidia_smoke_") as d:
    s, b = rq("POST", "/api/ws/files/create", {"dir": d, "name": "Dossier é", "folder": True}); ok("créer dossier", s == 200, (s, b)); s, b = rq("POST", "/api/ws/files/create", {"dir": d, "name": "note.txt", "folder": False}); ok("créer fichier", s == 200, (s, b))
    s, b = rq("POST", "/api/ws/files/create", {"dir": d, "name": "..\\x", "folder": True}); ok("nom invalide refusé", s >= 400, s)
    s, b = rq("POST", "/api/ws/files/rename", {"path": str(Path(d) / "note.txt"), "name": "note2.txt"}); ok("renommer", s == 200 and (Path(d) / "note2.txt").is_file(), (s, b))
    s, b = rq("POST", "/api/ws/files/transfer", {"paths": [str(Path(d) / "note2.txt")], "dest": str(Path(d) / "Dossier é"), "move": False, "job": "essai1"}); time.sleep(1); ok("copier", s == 200 and (Path(d) / "Dossier é" / "note2.txt").is_file() and (Path(d) / "note2.txt").is_file(), (s, b))
    s, b = rq("GET", "/api/ws/files/search/stream?q=note2&root=" + q(d)); ok("recherche en flux", s == 200 and "note2.txt" in str(b), (s, str(b)[:200]))
    async def term():
        import websockets
        s, k = rq("POST", "/api/ws/sessions", {"kind": "powershell", "cwd": d}); print("   création", s, sorted(k)[:6] if isinstance(k, dict) else k)
        if s != 200: return False
        async with websockets.connect(f"ws://127.0.0.1:{port}/api/ws/terminal/{k['id']}", additional_headers={"X-Obsidia-Founder-Key": key, "Origin": f"http://127.0.0.1:{port}"}) as w:
            await asyncio.sleep(3); await w.send(json.dumps({"t": "i", "d": "(Get-Location).Path; 'ok'+'-42'\r"})); out = ""; end = time.time() + 25
            while time.time() < end and "ok-42" not in out:
                try: out += str(await asyncio.wait_for(w.recv(), 2))
                except asyncio.TimeoutError: pass
        rq("POST", f"/api/ws/sessions/here/{k['id']}/stop", {}); time.sleep(1); s2, k2 = rq("GET", f"/api/ws/sessions/here/{k['id']}")
        return "ok-42" in out and Path(d).name in out and not k2["alive"]
    ok("terminal réel : dossier, saisie, arrêt", asyncio.run(term()))
t = time.time(); s, b = rq("GET", "/api/ws/projects?frais=1"); ok("relais P1 à la demande", s == 200, (s, str(b)[:200])); print(f"   premier appel P1 {time.time() - t:.1f} s")
s, b = rq("GET", "/api/ws/host"); ok("service P1 vu en marche", b["p1"]["state"] == "RUNNING", b["p1"])
print("échecs", bad); sys.exit(bool(bad))
