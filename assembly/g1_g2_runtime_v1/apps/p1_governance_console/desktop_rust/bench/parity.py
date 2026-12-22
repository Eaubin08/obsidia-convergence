"""Parité Rust / Python sur les données réelles de ce poste. N'affiche que des nombres et des noms de champs, jamais les contenus."""
import http.client, json, os, sys, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3])); sys.stdout.reconfigure(encoding="utf-8")
from p1_governance_console.backend.workstation import agents, files, gitinfo
port, key = int(os.environ["BENCH_PORT"]), Path(os.environ["BENCH_KEY"]).read_text().strip()
def get(p):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60); c.request("GET", p, headers={"X-Obsidia-Founder-Key": key}); r = c.getresponse(); return r.status, json.loads(r.read())
def diff(a, b, path=""):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool): return [] if abs(a - b) < 1e-2 else [path]
    if isinstance(a, dict) and isinstance(b, dict): return [x for k in a for x in (diff(a[k], b[k], f"{path}.{k}") if k in b else ([] if a[k] in (None, "") else [f"{path}.{k} absent"]))]
    if isinstance(a, list) and isinstance(b, list): return [f"{path} longueur {len(a)}/{len(b)}"] if len(a) != len(b) else [x for i, (u, v) in enumerate(zip(a, b)) for x in diff(u, v, f"{path}[]")]
    return [] if a == b else [path]
seen: dict = {}; n = {"fiches": 0, "journaux": 0, "bilans": 0, "sous-agents": 0, "dossiers": 0, "textes": 0}
def note(kind, d):
    n[kind] += 1
    for x in set(d): seen[f"{kind}{x}"] = seen.get(f"{kind}{x}", 0) + 1
q = urllib.parse.quote; cards = agents.list_sessions(); rust = {(c["tool"], c["id"]): c for c in get("/api/ws/sessions")[1]["observed"]}
volatile = {"live", "live_known", "live_kind", "live_state", "live_id", "pid"}; import time; quiet = [c for c in cards if (c["updated_at"] or 0) < time.time() - 300]
print("fiches Python", len(cards), "| Rust", len(rust))
for c in quiet: note("fiches", diff({k: v for k, v in c.items() if k not in volatile}, rust.get((c["tool"], c["id"]), {})))
pick = [c for t in ("claude", "codex", "agy") for c in [x for x in quiet if x["tool"] == t and x["path"] and x["size"] < 30e6][:14]]
for c in pick:
    base = f"/api/ws/sessions/native/{c['tool']}/{c['id']}"; ev = agents.session_log(c); r = get(base + "/log?limit=300")[1]; note("journaux", diff({"total": len(ev), "items": ev[-300:]}, r)); note("bilans", diff(agents.digest(ev), get(base + "/digest")[1])); note("sous-agents", diff(agents.subagents(c), get(base + "/subagents")[1]["items"]))
for d in [Path.home(), Path.home() / "Desktop", Path("C:/"), Path(__file__).parents[2], Path(__file__).parents[2] / "backend"]:
    a = files.listing(str(d)); a["repo"] = str(gitinfo.repo_of(a["path"]) or "") or None; s, b = get("/api/ws/files/list?path=" + q(str(d))); a["items"].sort(key=lambda x: x["name"]); b["items"].sort(key=lambda x: x["name"]); note("dossiers", diff({k: a[k] for k in ("path", "parent", "repo", "items")}, b))
for f in sorted((Path(__file__).parents[2] / "backend").glob("*.py"))[:20]: note("textes", diff(files.text(str(f)), get("/api/ws/files/text?path=" + q(str(f)))[1]))
print("comparés", n); print("écarts", json.dumps(seen, ensure_ascii=False, indent=1) if seen else "aucun")
