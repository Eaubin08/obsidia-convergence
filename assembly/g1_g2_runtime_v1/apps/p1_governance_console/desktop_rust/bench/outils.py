"""Lance chaque outil présent par l'hôte, dans un dossier non enregistré, sans envoyer de consigne à un agent ; vérifie le dossier du processus, l'écran et l'arrêt.
Usage : python outils.py <port> <fichier clé> <sortie.json>"""
import asyncio, os, http.client, json, re, sys, tempfile, time
from pathlib import Path
import psutil, websockets
port, key = int(sys.argv[1]), Path(sys.argv[2]).read_text().strip()
H = {"X-Obsidia-Environment": "FOUNDER", "X-Obsidia-Founder-Key": key, "Content-Type": "application/json"}
def rq(m, p, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30); c.request(m, p, json.dumps(body) if body is not None else None, H); r = c.getresponse(); b = r.read()
    try: return r.status, json.loads(b)
    except ValueError: return r.status, b[:200].decode(errors="replace")
SAISIE = {"powershell": "(Get-Location).Path\r", "cmd": "cd\r", "gitbash": "pwd\r", "wsl": "pwd\r", "python": "import os; print(os.getcwd())\r"}
def plain(s): return re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[()][A-Z0-9]|[\x00-\x08\x0b-\x1f]", " ", s)
async def one(t, d):
    k, r = t["id"], {"outil": t["label"], "executable": t.get("path")}
    s, c = await asyncio.to_thread(rq, "POST", "/api/ws/sessions", {"kind": k, "cwd": d, **({"model": "qwen2.5-coder:3b"} if k == "ollama" else {})})
    if s != 200: return {**r, "resultat": "REFUSÉ", "detail": str(c)[:160]}
    out = ""; cwd = None
    try:
        async with websockets.connect(f"ws://127.0.0.1:{port}/api/ws/terminal/{c['id']}", additional_headers={"X-Obsidia-Founder-Key": key, "Origin": f"http://127.0.0.1:{port}"}, max_size=None) as w:
            t0 = time.time(); sent = False
            while time.time() - t0 < (34 if k in SAISIE else float(os.environ.get("OUTILS_S", 22))):
                try:
                    m = json.loads(await asyncio.wait_for(w.recv(), 1)); out += m.get("d", "") if isinstance(m.get("d"), str) else ""
                except asyncio.TimeoutError: pass
                if not sent and k in SAISIE and time.time() - t0 > 12: await w.send(json.dumps({"t": "i", "d": SAISIE[k]})); sent = True
                if sent and time.time() - t0 > 14 and plain(out).count(Path(d).name) >= 2 and time.time() - t0 > 20: break
        try: cwd = psutil.Process(c["pid"]).cwd()
        except (psutil.Error, KeyError, OSError): pass
    finally: await asyncio.to_thread(rq, "POST", f"/api/ws/sessions/here/{c['id']}/stop", {})
    await asyncio.sleep(1.5); s2, c2 = await asyncio.to_thread(rq, "GET", f"/api/ws/sessions/here/{c['id']}"); txt = " ".join(plain(out).split())
    return {**r, "dossier_du_processus": cwd == d if cwd else None, "dossier_a_l_ecran": Path(d).name in txt, "ecran": txt[-260:], "arrete": c2.get("alive") is False if isinstance(c2, dict) else None, "resultat": "OUVERT" if len(txt) > 5 else "ÉCRAN VIDE"}
async def main():
    s, b = rq("GET", "/api/ws/tools"); tools = [t for t in (b["kinds"]) if t.get("present", t.get("path"))]; only = sys.argv[4].split(",") if len(sys.argv) > 4 else None; res = []
    with tempfile.TemporaryDirectory(prefix="obsidia_outils_", ignore_cleanup_errors=True) as d:
        d = str(Path(d).resolve()); tools = [t for t in tools if not only or t["id"] in only]
        for i in range(0, len(tools), 4): res += await asyncio.gather(*(one(t, d) for t in tools[i:i + 4]))
    Path(sys.argv[3]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in res: print(r["outil"], "|", r["resultat"], "| processus", r.get("dossier_du_processus"), "| écran", r.get("dossier_a_l_ecran"), "| arrêté", r.get("arrete"), "|", (r.get("ecran") or r.get("detail"))[-110:])
asyncio.run(main())
