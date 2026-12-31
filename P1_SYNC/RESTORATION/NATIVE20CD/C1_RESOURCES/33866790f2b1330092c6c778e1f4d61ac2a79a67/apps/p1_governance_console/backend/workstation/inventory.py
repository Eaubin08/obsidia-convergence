"""Ressources réelles, projets et interventions : lecture croisée des registres et des outils existants, sans nouvelle base."""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from . import agents, gitinfo, machine

HOME = Path.home()
CLIS = [  # (identifiant, nom, fournisseur, exécutable, argument de version, famille, mode d'authentification déclaré par l'outil)
    ("claude", "Claude Code", "Anthropic", "claude", "--version", "agent", "Session de l’outil"), ("codex", "Codex", "OpenAI", "codex", "--version", "agent", "Session de l’outil"), ("agy", "AGY", "Google", "agy", "--version", "agent", "Session de l’outil"),
    ("gemini", "Gemini CLI", "Google", "gemini", "--version", "agent", "Session de l’outil"), ("opencode", "OpenCode", "OpenCode", "opencode", "--version", "agent", "Configuration de l’outil"), ("hermes", "Hermes", "", "hermes", "--version", "agent", "Inconnu"),
    ("ollama", "Ollama", "Ollama", "ollama", "--version", "runtime", "Aucune (local)"), ("git", "Git", "Git", "git", "--version", "cli", "Selon le dépôt distant"), ("gh", "GitHub CLI", "GitHub", "gh", "--version", "cli", "Session de l’outil"),
    ("docker", "Docker", "Docker", "docker", "--version", "runtime", "Aucune (local)"), ("node", "Node.js", "OpenJS", "node", "--version", "runtime", "Aucune"), ("python", "Python", "PSF", "python", "--version", "runtime", "Aucune"), ("lean", "Lean", "Lean FRO", "lean", "--version", "runtime", "Aucune"),
    ("ssh", "OpenSSH", "OpenSSH", "ssh", "-V", "cli", "Clés de la personne, non lues ici"), ("wsl", "WSL", "Microsoft", "wsl", "", "runtime", "Aucune (local)"), ("code", "Visual Studio Code", "Microsoft", "code", "--version", "application", "Compte facultatif"),
    ("ffmpeg", "FFmpeg", "FFmpeg", "ffmpeg", "-version", "cli", "Aucune"), ("winget", "WinGet", "Microsoft", "winget", "--version", "cli", "Aucune"),
]
AGENT_SUPPORT = {
    "claude": {"transport": "Terminal intégré (ConPTY), journal local, événements officiels (hooks)", "terminal": True, "history": True, "resume": True, "attach": True, "subagents": True, "tools": True, "usage": "Jetons inscrits au journal", "quota": "Non exposé par la commande ; /usage dans la session", "waiting": "Événement officiel"},
    "codex": {"transport": "Terminal intégré (ConPTY), journal local", "terminal": True, "history": True, "resume": True, "attach": False, "subagents": True, "tools": True, "usage": "Jetons inscrits au journal", "quota": "Affiché si le journal contient rate_limits", "waiting": "Question reconnue à l’écran ; à défaut, lire le terminal"},
    "agy": {"transport": "Terminal intégré (ConPTY), journal local", "terminal": True, "history": True, "resume": True, "attach": False, "subagents": True, "tools": True, "usage": "Jetons inscrits au journal", "quota": "Commande « agy usage », à la demande", "waiting": "Question reconnue à l’écran ; à défaut, lire le terminal"},
    "gemini": {"transport": "Terminal intégré (ConPTY)", "terminal": True, "history": False, "resume": False, "attach": False, "subagents": False, "tools": False, "usage": "Inconnu", "quota": "Inconnu", "waiting": "Question reconnue à l’écran du terminal"},
    "opencode": {"transport": "Terminal intégré (ConPTY)", "terminal": True, "history": False, "resume": False, "attach": False, "subagents": False, "tools": False, "usage": "Inconnu", "quota": "Inconnu", "waiting": "Question reconnue à l’écran du terminal"},
    "hermes": {"transport": "Aucun : exécutable introuvable", "terminal": False, "history": False, "resume": False, "attach": False, "subagents": False, "tools": False, "usage": "Inconnu", "quota": "Inconnu", "waiting": "Inconnu"},
    "ollama": {"transport": "Terminal intégré et HTTP local en flux", "terminal": True, "history": True, "resume": False, "attach": False, "subagents": False, "tools": False, "usage": "Jetons rendus par Ollama", "quota": "Sans objet (local)", "waiting": "Sans objet"},
}

_versions: dict[str, Any] = {"at": 0.0, "rows": {}, "busy": False}
_vlock = threading.Lock()


def _refresh_versions() -> None:
    from concurrent.futures import ThreadPoolExecutor

    def one(c: tuple) -> tuple[str, str]:
        if not shutil.which(c[3]) or not c[4]:
            return c[0], ""
        code, out, err = machine.run([c[3], c[4]], 20)
        line = next((x.strip() for x in (out or err).splitlines() if x.strip()), "") if code == 0 else ""
        return c[0], line[:120]

    with ThreadPoolExecutor(4) as pool:
        rows = dict(pool.map(one, CLIS))
    with _vlock:
        _versions.update(at=time.time(), rows=rows, busy=False)


def versions() -> dict[str, str]:
    with _vlock:
        if time.time() - _versions["at"] > 600 and not _versions["busy"]:
            _versions["busy"] = True
            threading.Thread(target=_refresh_versions, daemon=True).start()
        return dict(_versions["rows"])


def ollama_models(endpoint: str) -> list[dict[str, Any]] | None:
    try:
        with urllib.request.urlopen(endpoint.rstrip("/") + "/api/tags", timeout=5) as r:  # noqa: S310 - adresse locale contrôlée par l'appelant
            return [m for m in json.loads(r.read()).get("models", []) if isinstance(m, dict)]
    except (OSError, ValueError):
        return None


def _skills() -> list[dict[str, Any]]:
    out = []
    for base, provider in ((HOME / ".claude" / "skills", "Claude Code"), (HOME / ".codex" / "skills", "Codex"), (HOME / ".gemini" / "antigravity-cli" / "builtin" / "skills", "AGY")):
        for f in sorted(base.glob("*/SKILL.md")) if base.is_dir() else []:
            head = f.read_text(encoding="utf-8", errors="replace")[:4000]
            d = re.search(r"^description:\s*[>|]?-?\s*(.+)$", head, re.M)
            out.append({"id": f"skill:{provider}:{f.parent.name}", "name": f.parent.name, "provider": provider, "description": (d.group(1).strip()[:300] if d else ""), "location": str(f)})
    return out


def _hooks() -> list[dict[str, Any]]:
    out = []
    for f in (HOME / ".claude" / "settings.json", HOME / ".claude" / "settings.local.json"):
        try:
            hooks = json.loads(f.read_text(encoding="utf-8")).get("hooks") or {}
        except (OSError, ValueError, AttributeError):
            continue
        for event, groups in hooks.items():
            for g in groups if isinstance(groups, list) else []:
                n = len(g.get("hooks") or []) if isinstance(g, dict) else 0
                out.append({"id": f"hook:{f.name}:{event}:{len(out)}", "name": f"{event} ({(g.get('matcher') or 'tous') if isinstance(g, dict) else ''})", "provider": "Claude Code", "description": f"{n} commande(s) déclarée(s)", "location": str(f)})
    return out


def resources(registry: Any, endpoint: str, native: list[dict[str, Any]], sessions: list[dict[str, Any]], machines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Une fiche par ressource, avec la même identité dans toutes les vues. Aucun secret : seulement l'existence d'une référence."""
    ver = versions()
    rows: list[dict[str, Any]] = []

    def add(rid: str, name: str, kind: str, **kw: Any) -> None:
        base = {"id": rid, "name": name, "kind": kind, "provider": "", "version": "", "environment": "FOUNDER", "account": "Inconnu", "auth_mode": "", "secret_reference": None, "connection": "", "transport": "", "location": "", "available": None, "capabilities": [], "contract": "", "qualification": "Non qualifiée", "sessions": 0, "provenance": "", "limits": ""}
        rows.append({**base, **kw})

    count: dict[str, int] = {}
    for s in sessions:
        count[s["tool"]] = count.get(s["tool"], 0) + 1
    for cid, name, provider, exe, _, kind, auth in CLIS:
        path = shutil.which(exe)
        sup = AGENT_SUPPORT.get(cid)
        add(f"cli:{cid}", name, kind, provider=provider, version=ver.get(cid, ""), auth_mode=auth, connection="Processus local", transport=(sup or {}).get("transport", "Ligne de commande"), location=path or "", available=bool(path), support=sup, sessions=count.get(cid, 0), provenance="Recherche dans le PATH de Windows",
            limits="" if path else "Exécutable introuvable sur cette machine")
    models = ollama_models(endpoint)
    for m in models or []:
        d = m.get("details") or {}
        add(f"model:ollama:{m.get('name')}", str(m.get("name")), "model_local", provider="Ollama", version=str(d.get("quantization_level") or ""), auth_mode="Aucune (local)", transport="HTTP local", connection=endpoint, available=True, capabilities=m.get("capabilities") or [], account="Sans objet", provenance="Ollama /api/tags", detail={"taille": m.get("size"), "paramètres": d.get("parameter_size"), "contexte": d.get("context_length")})
    remote: dict[str, str] = {}
    for s in sessions:
        if s.get("model"):
            remote.setdefault(s["model"], s["tool"])
    for model, tool in remote.items():
        add(f"model:remote:{model}", model, "model_remote", provider=tool, auth_mode="Session de l’outil", transport=f"Par {tool}", provenance="Observé dans les journaux de session", limits="Disponibilité actuelle non vérifiée")
    for srv in registry.list_mcp_connections():
        add(f"mcp:{srv.get('server_id')}", srv.get("name") or srv.get("server_id"), "mcp", environment=srv.get("environment", "CLIENT"), auth_mode=srv.get("auth_mode") or "NONE", secret_reference="Coffre DPAPI" if srv.get("has_secret") else None, transport=srv.get("transport", ""), connection=srv.get("status", ""), capabilities=[t.get("name") for t in srv.get("tools") or [] if isinstance(t, dict)], provenance="Registre P1")
    try:
        declared = json.loads((HOME / ".claude.json").read_text(encoding="utf-8")).get("mcpServers") or {}
        for name, cfg in declared.items():
            add(f"mcp:claude:{name}", name, "mcp", provider="Claude Code", transport=str((cfg or {}).get("type") or "stdio"), provenance="Déclaré dans Claude Code", limits="Utilisable depuis Claude Code ; non connecté à la console")
    except (OSError, ValueError, AttributeError):
        pass
    for svc in registry.list_api_connections():
        add(f"api:{svc.get('service_id')}", svc.get("name") or svc.get("service_id"), "api", environment=svc.get("environment", "CLIENT"), auth_mode=svc.get("auth_mode") or "NONE", secret_reference="Coffre DPAPI" if svc.get("has_secret") else None, transport="HTTP", connection=svc.get("observed_status", ""), location=svc.get("base_url", ""), capabilities=[o.get("operation_id") for o in (svc.get("operations") or [])[:50] if isinstance(o, dict)], provenance="Registre P1")
    for item in registry.list_founder_ecosystem_items():
        add(f"declared:{item.get('item_id') or item.get('id') or item.get('name')}", item.get("name", ""), "declared", provider="Déclaration", environment=item.get("environment", ""), connection="Non raccordée", provenance="Saisie dans P1", description=item.get("category", ""), limits="Fiche déclarative, aucune connexion vérifiée")
    for s in _skills():
        add(s["id"], s["name"], "skill", provider=s["provider"], description=s["description"], location=s["location"], available=True, auth_mode="Aucune", provenance="Fichier SKILL.md")
    for h in _hooks():
        add(h["id"], h["name"], "hook", provider=h["provider"], description=h["description"], location=h["location"], available=True, auth_mode="Aucune", provenance="Réglages de Claude Code")
    for c in native:
        add(f"native:{c['id']}", c["name"], "native", provider="Obsidia", version="", auth_mode="Aucune (contrat natif)", transport="Adaptateur P1 en sous-processus" if c.get("usable_in_p1") else "Aucun adaptateur P1", available=bool(c.get("usable_in_p1")), location=c.get("dir", ""), qualification=c.get("status") or "Inconnue",
            contract="adapter_p1.py" if c.get("usable_in_p1") else "", provenance="OBSIDIA_UNIFIED / registry", detail={"tests réussis": c.get("passed"), "tests en échec": c.get("failed"), "mesuré le": c.get("when")}, limits="" if c.get("usable_in_p1") else "Présente dans OBSIDIA_UNIFIED, non appelable depuis P1")
    for m in machines:
        add(f"machine:{m['id']}", m["name"], "machine", provider="Machine locale" if m.get("local") else "Déclarée", connection=m.get("host", ""), available=m.get("available"), account="Sans objet", auth_mode="Session Windows" if m.get("local") else "SSH (clés non lues)", provenance="Mesure locale" if m.get("local") else "Déclaration")
    return rows


# -- collections du patrimoine natif ------------------------------------------------------------------------
HINTS = {"physique": re.compile(r"world.?physi|obsidia_worlds", re.I), "mathematiques": re.compile(r"lean|millennium|proof|scientific", re.I), "corpus": re.compile(r"corpus|historical|recovery|archives", re.I), "brody": re.compile(r"brody", re.I),
         "memoire": re.compile(r"memory|m[ée]moire|cognitive", re.I), "surfaces": re.compile(r"studio|workbench|jarvis|jarjar|console", re.I)}


def collections(declared: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Emplacements déclarés, puis dossiers existants repérés par leur nom (toujours signalés comme simple repérage)."""
    out = [dict(d, provenance="Déclaré", exists=Path(d["path"]).is_dir()) for d in declared]
    known = {os.path.normcase(d["path"]) for d in declared}
    for base in (HOME, HOME / "Desktop"):
        try:
            kids = [e for e in os.scandir(base) if not e.name.startswith(".") and e.is_dir(follow_symlinks=False) and not e.is_junction()]
        except OSError:
            continue
        for e in kids:
            for family, rx in HINTS.items():
                if rx.search(e.name) and os.path.normcase(e.path) not in known:
                    out.append({"id": f"{family}:{e.name}", "family": family, "label": e.name, "path": e.path, "exists": True, "git": (Path(e.path) / ".git").exists(), "provenance": "Repéré par le nom du dossier, à confirmer"})
    return out


# -- projets ------------------------------------------------------------------------------------------------
def inside(path: str, folder: str) -> bool:
    a, b = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return a == b or a.startswith(b.rstrip("\\") + "\\")


def projects(registry: Any, links: dict[str, Any], repos: list[dict[str, Any]], sessions: list[dict[str, Any]], terminals: list[dict[str, Any]], missions: list[dict[str, Any]]) -> dict[str, Any]:
    """Un projet est déclaré ; ses dépôts, dossiers et sessions lui sont rattachés. Les dépôts non rattachés restent des observations."""
    out, attached = [], set()
    by_path = {os.path.normcase(r["path"]): r for r in repos}
    for p in registry.list_projects():
        pid = p["project_id"]
        link = links.get(pid) or {}
        paths = [x for x in [*link.get("repos", []), *link.get("folders", [])] if isinstance(x, str)]
        attached.update(os.path.normcase(x) for x in link.get("repos", []))
        mine = [s for s in sessions if any(s.get("cwd") and inside(s["cwd"], x) for x in paths)]
        terms = [t for t in terminals if t.get("project_id") == pid or any(inside(t["cwd"], x) for x in paths)]
        out.append({"id": pid, "name": p.get("name") or pid, "description": p.get("description") or p.get("objective") or "", "status": p.get("status", ""), "declared": True, "provenance": p.get("provenance_class") or p.get("provenance") or "Registre P1", "tags": link.get("tags", []), "archived": bool(link.get("archived")), "folders": link.get("folders", []),
                    "repos": [by_path.get(os.path.normcase(x), {"path": x, "name": Path(x).name, "observable": False}) for x in link.get("repos", [])], "machines": link.get("machines", []), "launcher": link.get("launcher"), "links": link.get("links", []), "dependencies": link.get("dependencies", []), "notes": link.get("notes", ""),
                    "sessions": len({t.get("native_id") or t["id"] for t in terms} | {s["id"] for s in mine}), "active": len({t.get("native_id") or t["id"] for t in terms if t["alive"]} | {s["id"] for s in mine if s.get("live")}), "missions": sum(1 for m in missions if m.get("project_id") == pid), "last_activity": max([s.get("updated_at") or 0 for s in mine] + [t["created_at"] for t in terms] + [0]) or None})
    loose = [dict(r, sessions=sum(1 for s in sessions if s.get("cwd") and inside(s["cwd"], r["path"]))) for r in repos if os.path.normcase(r["path"]) not in attached]
    return {"items": out, "unattached_repos": loose}


# -- interventions ------------------------------------------------------------------------------------------
def interventions(registry: Any, terminals: list[dict[str, Any]], sessions: list[dict[str, Any]], approvals: list[dict[str, Any]], missions: list[dict[str, Any]], governed: list[dict[str, Any]], machines: list[dict[str, Any]], seen: dict[str, float]) -> list[dict[str, Any]]:
    """File unique, alimentée par les objets réels. Rien n'est décidé ici : chaque entrée renvoie à l'objet d'origine."""
    rows: list[dict[str, Any]] = []

    def add(iid: str, kind: str, level: str, title: str, source: str, at: float | None, target: str, authority: str, **kw: Any) -> None:
        rows.append({"id": iid, "kind": kind, "level": level, "title": title, "source": source, "at": at, "target": target, "authority": authority, "seen": bool(seen.get(iid)), **kw})

    for t in terminals:
        ctx = {"session": t["title"], "project_id": t.get("project_id", ""), "mission_id": t.get("mission_id", ""), "actor": t["label"]}
        w = t.get("waiting")
        if w and w["kind"] == "PERMISSION":
            add(f"term:{t['id']}:perm:{w['at']:.0f}", "PERMISSION_OUTIL", "action", f"{t['label']} demande une permission{(' : ' + w['tool']) if w.get('tool') else ''}", t["label"], w["at"], f"/session/obsidia/{t['id']}", "Permission interne à l’outil. Elle n’est pas une autorisation KX108.", detail=w.get("subject") or w.get("message") or "", **ctx)
        elif w:
            add(f"term:{t['id']}:msg:{w['at']:.0f}", "REPONSE_ATTENDUE", "info", f"{t['label']} a terminé son tour et attend votre message", t["label"], w["at"], f"/session/obsidia/{t['id']}", "Aucune", **ctx)
        if t["state"] == "FAILED" and time.time() - (t["ended_at"] or 0) < 86400:
            add(f"term:{t['id']}:fail", "ECHEC_SESSION", "alert", f"Session terminée en erreur (code {t['exit_code']})", t["label"], t["ended_at"], f"/session/obsidia/{t['id']}", "Aucune", **ctx)
    embedded = {t.get("native_id") for t in terminals if t.get("alive")}
    for s in sessions:
        if s["tool"] == "claude" and s["id"] not in embedded and s.get("live_state") in {"blocked", "waiting", "needs_input"}:
            add(f"claude:{s['id']}:{s['live_state']}", "AGENT_EN_ATTENTE", "action", "Session Claude Code en attente d’une réponse", "Claude Code", s.get("updated_at"), f"/session/claude/{s['id']}", "Permission interne à l’outil. Elle n’est pas une autorisation KX108.", session=s["title"], actor="Claude Code", detail=f"État rendu par l’outil : {s['live_state']}", cwd=s.get("cwd", ""))
    for a in approvals:
        if a.get("status") == "PENDING":
            add(f"approval:{a['id']}", "APPROBATION", "action", a.get("subject", ""), "Approbations P1", agents._ts(a.get("created_at")), "/approvals", "Confirmation humaine au terminal, sans signature. Elle n’autorise rien côté KX108.", detail=a.get("details", ""), actor="Fondateur", expires_at=a.get("expires_at"))
    for m in missions:
        if m.get("status") == "REVIEW":
            add(f"mission:{m['id']}", "MISSION_A_CONTROLER", "action", m.get("title", ""), "Missions", agents._ts(m.get("updated_at")), "/projects", "Contrôle humain déclaratif", detail=m.get("details", ""), actor=m.get("owner", ""), mission_id=m["id"])
    for g in governed[:20]:
        verdict = str(g.get("decision") or g.get("verdict") or g.get("status") or "")
        if verdict.upper() == "HOLD":
            add(f"governed:{g.get('id') or g.get('at')}", "OPERATION_HOLD", "info", str(g.get("subject") or g.get("intent") or "Opération présentée à KX108"), "KX108", agents._ts(g.get("at")), "/hub?t=piloter", "KX108. HOLD est une décision, pas une panne.")
    for s in registry.list_mcp_connections("FOUNDER"):
        if str(s.get("status", "")).upper() in {"ERROR", "FAILED", "DISCONNECTED"}:
            add(f"mcp:{s['server_id']}", "CONNEXION", "alert", f"Connexion MCP à vérifier : {s.get('name')}", "Connexions", None, "/connections", "Aucune", actor=s.get("name"))
    try:
        cache = json.loads((HOME / ".claude" / "mcp-needs-auth-cache.json").read_text(encoding="utf-8"))
        for name in cache if isinstance(cache, dict) else []:
            add(f"auth:{name}", "AUTHENTIFICATION", "info", f"Connexion à refaire dans Claude Code : {name}", "Claude Code", None, "/ressources?kind=mcp", "Aucune", actor=name)
    except (OSError, ValueError):
        pass
    for m in machines:
        if not m.get("local") and m.get("available") is False:
            add(f"machine:{m['id']}", "MACHINE_INDISPONIBLE", "info", f"Machine injoignable : {m['name']}", "Infrastructure", m.get("checked_at"), "/infra/machines", "Aucune", detail="Les autres travaux ne sont pas concernés.")
    for d in machine.disks():
        if d["observable"] and d["kind"] == "fixed" and d["percent"] >= 95:
            add(f"disk:{d['mount']}", "STOCKAGE", "alert", f"Disque {d['mount']} occupé à {str(d['percent']).replace('.', ',')} %", "Machine locale", None, "/systeme/stockage", "Aucune")
    order = {"action": 0, "alert": 1, "info": 2}
    return sorted(rows, key=lambda r: (r["seen"], order[r["level"]], -(r["at"] or 0)))


def observed_adapters(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remplace les états codés d'AGY, de Codex, de Claude et de Python par ce qui est constaté sur la machine."""
    sessions = agents.list_sessions()
    exe = {"agent-agy": "agy", "agent-codex-parallel": "codex", "agent-claude": "claude", "agent-hermes": "hermes"}
    out = []
    for row in rows:
        row, aid = dict(row), str(row.get("agent_id"))
        if aid in exe:
            tool = exe[aid]
            present = bool(shutil.which(tool))
            mine = [s for s in sessions if s["tool"] == tool]
            alive = sum(1 for s in mine if s.get("live")) if any(s.get("live_known") for s in mine) else None
            row.update(state="INSTALLE" if present else "INTROUVABLE", mandate="Aucun mandat déclaré", mandate_provenance="NON_DECLARE", assigned_mission="Aucune", habilitations=[], qualification="NON_QUALIFIE", provenance_class="OBSERVE_SUR_LA_MACHINE",
                       last_checkpoint=f"{len(mine)} session(s) dans les journaux locaux", observed_sessions=len(mine), live_sessions=alive,
                       lifecycle={"recense": True, "installe": present, "joignable": present, "raccorde": present, "qualifie": False, "habilite": False, "en_execution": bool(alive) if alive is not None else None})
        elif aid == "agent-python-local":
            row.update(state="INSTALLE", provenance_class="OBSERVE_SUR_LA_MACHINE", last_checkpoint="Interpréteur du serveur en cours")
        out.append(row)
    return out
