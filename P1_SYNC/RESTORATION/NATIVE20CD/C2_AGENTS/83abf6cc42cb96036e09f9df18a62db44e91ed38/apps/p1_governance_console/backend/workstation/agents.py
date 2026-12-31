"""Lecture des sessions réelles de Claude Code, Codex et AGY dans leurs propres journaux locaux. Lecture seule."""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

HOME = Path.home()
CLAUDE = HOME / ".claude" / "projects"
CODEX = HOME / ".codex" / "sessions"
AGY = HOME / ".gemini" / "antigravity-cli"
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{6,90}\Z")
MAX_TEXT = 6000

_SECRETS = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|ya29\.[0-9A-Za-z_-]{20,}"
    r"|xox[abpr]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}|-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z))")
_ASSIGN = re.compile(r"(?i)((?:api[_-]?key|secret|passw(?:or)?d|access[_-]?token|refresh[_-]?token|client[_-]?secret|authorization)[\"']?\s*[:=]\s*[\"']?(?:bearer\s+)?)([^\s\"',;}{]{8,})")
TEST_CMD = re.compile(r"(?i)\b(pytest|unittest|vitest|jest|playwright test|npm (?:run )?test|pnpm test|yarn test|cargo test|go test|lake (?:build|test)|tsc --noEmit)\b")
FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "write_to_file", "replace_file_content", "multi_replace_file_content"}
_CMD_KEYS = ("command", "cmd", "CommandLine")
_PATH_KEYS = ("file_path", "notebook_path", "path", "TargetFile", "AbsolutePath")


def redact(text: str) -> str:
    return _ASSIGN.sub(r"\1[masqué]", _SECRETS.sub("[secret masqué]", text))


def clip(value: Any, limit: int = MAX_TEXT) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = redact(text)
    return text if len(text) <= limit else text[:limit] + f"\n… ({len(text) - limit} caractères non affichés)"


def _ts(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return value / 1000 if value > 1e11 else float(value)
    if isinstance(value, str) and value:
        try:
            d = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
        except ValueError:
            return None
    return None


def _json_lines(lines: Iterable[bytes]) -> Iterable[dict[str, Any]]:
    for line in lines:
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict):
            yield obj


def _ends(path: Path, head: int = 200_000, tail: int = 400_000) -> tuple[list[dict], list[dict]]:
    """Début et fin d'un journal, pour établir une fiche sans relire des centaines de mégaoctets."""
    size = path.stat().st_size
    with path.open("rb") as fh:
        first = fh.read(head)
        if size <= head:
            return list(_json_lines(first.splitlines())), []
        fh.seek(max(head, size - tail))
        last = fh.read()
    return list(_json_lines(first.splitlines()[:-1])), list(_json_lines(last.splitlines()[1:]))


# -- transformation vers une forme commune ------------------------------------------------------------------
def _tool(name: str, tool_input: Any, call_id: str = "") -> dict[str, Any]:
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input)
        except ValueError:
            tool_input = {"input": tool_input}
    data = tool_input if isinstance(tool_input, dict) else {}
    command = next((data[k] for k in _CMD_KEYS if data.get(k)), "")
    if isinstance(command, list):
        command = " ".join(map(str, command))
    path = next((str(data[k]) for k in _PATH_KEYS if data.get(k)), "")
    files = [path] if path and name in FILE_TOOLS else re.findall(r"^\*\*\* (?:Update|Add|Delete) File: (.+)$", str(data.get("input") or data.get("patch") or ""), re.M)
    return {"kind": "tool_call", "tool": name, "call_id": call_id, "command": clip(str(command), 2000), "path": path, "files": files,
            "skill": str(data.get("skill") or "") if name == "Skill" else "", "text": clip(data, 3000), "is_test": bool(TEST_CMD.search(str(command)))}


def _claude(o: dict[str, Any]) -> list[dict[str, Any]]:
    t, at = o.get("type"), _ts(o.get("timestamp"))
    base = {"at": at, "sidechain": bool(o.get("isSidechain"))}
    if t == "system":
        text = o.get("content") if isinstance(o.get("content"), str) else str(o.get("subtype") or "")
        return [dict(base, kind="system", text=clip(text), duration_ms=o.get("durationMs"))]
    if t not in {"user", "assistant"} or not isinstance(o.get("message"), dict):
        return []
    m = o["message"]
    content = m.get("content")
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else (content if isinstance(content, list) else [])
    out: list[dict[str, Any]] = []
    for b in blocks:
        if not isinstance(b, dict):
            continue
        bt = b.get("type")
        if bt == "text" and str(b.get("text") or "").strip():
            kind = "assistant" if t == "assistant" else ("system" if o.get("isMeta") or (o.get("origin") or {}).get("kind") not in {None, "human", "user"} else "user")
            out.append(dict(base, kind=kind, text=clip(b["text"], 20000)))
        elif bt == "thinking" and str(b.get("thinking") or "").strip():
            out.append(dict(base, kind="thinking", text=clip(b["thinking"])))
        elif bt in {"tool_use", "server_tool_use"}:
            out.append(dict(base, **_tool(str(b.get("name")), b.get("input"), str(b.get("id") or ""))))
        elif bt == "tool_result":
            c = b.get("content")
            text = "\n".join(str(x.get("text") or f"[{x.get('type')}]") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")
            out.append(dict(base, kind="tool_result", call_id=str(b.get("tool_use_id") or ""), is_error=bool(b.get("is_error")), text=clip(text)))
        elif bt == "image":
            out.append(dict(base, kind="user", text="[image jointe]"))
    if t == "assistant" and out:
        out[0].update(model=m.get("model"), usage=m.get("usage") if isinstance(m.get("usage"), dict) else None, message_id=m.get("id"))
        if o.get("isApiErrorMessage"):
            out[0]["kind"] = "error"
    return out


def _codex(o: dict[str, Any]) -> list[dict[str, Any]]:
    p = o.get("payload") if isinstance(o.get("payload"), dict) else {}
    pt, at = p.get("type"), _ts(o.get("timestamp"))
    if o.get("type") == "event_msg":
        if pt in {"user_message", "agent_message"}:
            return [{"at": at, "kind": "user" if pt == "user_message" else "assistant", "text": clip(p.get("message") or "", 20000)}]
        if pt in {"error", "stream_error", "turn_aborted"}:
            return [{"at": at, "kind": "error", "text": clip(p.get("message") or p.get("reason") or pt)}]
        if pt == "token_count":
            return [{"at": at, "kind": "usage", "text": "", "codex_usage": p.get("info"), "rate_limits": p.get("rate_limits")}]
        return []
    if o.get("type") == "turn_context":
        return [{"at": at, "kind": "usage", "text": "", "model": p.get("model")}]
    if o.get("type") != "response_item":
        return []
    if pt == "reasoning":
        text = "\n".join(str(s.get("text") or "") for s in p.get("summary") or [] if isinstance(s, dict))
        return [{"at": at, "kind": "thinking", "text": clip(text)}] if text else []
    if pt in {"function_call", "custom_tool_call", "local_shell_call", "web_search_call"}:
        return [dict({"at": at}, **_tool(str(p.get("name") or pt), p.get("arguments") or p.get("input") or p.get("action") or {}, str(p.get("call_id") or "")))]
    if pt in {"function_call_output", "custom_tool_call_output"}:
        out = p.get("output")
        text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
        code = re.search(r"(?:exit[_ ]code\"?[:=]?|exited with code)\s*(-?\d+)", text or "", re.I)
        return [{"at": at, "kind": "tool_result", "call_id": str(p.get("call_id") or ""), "is_error": bool(code and code.group(1) != "0"), "text": clip(text or "")}]
    return []


def _agy(o: dict[str, Any]) -> list[dict[str, Any]]:
    at, t = _ts(o.get("created_at")), o.get("type")
    out: list[dict[str, Any]] = []
    if o.get("status") == "ERROR":
        return [{"at": at, "kind": "error", "text": clip(o.get("error") or o.get("content") or "")}]
    if t == "USER_INPUT":
        out.append({"at": at, "kind": "user", "text": clip(o.get("content") or "", 20000)})
    elif t == "PLANNER_RESPONSE":
        if o.get("thinking"):
            out.append({"at": at, "kind": "thinking", "text": clip(o["thinking"])})
        if o.get("content"):
            out.append({"at": at, "kind": "assistant", "text": clip(o["content"], 20000)})
        for c in o.get("tool_calls") or []:
            if isinstance(c, dict):
                out.append(dict({"at": at}, **_tool(str(c.get("name") or "outil"), c.get("args") or c.get("arguments") or c.get("input") or {}, str(c.get("id") or ""))))
        if out:
            out[0].update(model=o.get("model"), usage={"input_tokens": o.get("input_tokens"), "cache_read_input_tokens": o.get("cache_read_tokens"), "output_tokens": o.get("output_tokens")}, message_id=f"s{o.get('step_index')}")
    elif t == "SYSTEM_MESSAGE":
        out.append({"at": at, "kind": "system", "text": clip(o.get("content") or "")})
    elif t != "CHECKPOINT" and o.get("content"):
        out.append({"at": at, "kind": "tool_result", "call_id": "", "is_error": False, "text": clip(o["content"])})
    return out


PARSERS = {"claude": _claude, "codex": _codex, "agy": _agy}


# -- index des sessions -------------------------------------------------------------------------------------
_cards: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}
_card_lock = threading.Lock()


def _cached(path: Path, build) -> dict[str, Any] | None:
    try:
        st = path.stat()
        stamp = (st.st_mtime_ns, st.st_size)
        with _card_lock:
            hit = _cards.get(str(path))
        if hit and hit[0] == stamp:
            return dict(hit[1])
        card = build(path, st)
    except (OSError, sqlite3.Error):
        return None
    if card:
        with _card_lock:
            _cards[str(path)] = (stamp, card)
    return dict(card) if card else None


def _first_text(events: list[dict[str, Any]], kind: str) -> str:
    return next((re.sub(r"\s+", " ", e["text"]).strip() for e in events if e["kind"] == kind and not e["text"].lstrip().startswith("<")), "")


def _claude_card(path: Path, st: os.stat_result) -> dict[str, Any]:
    head, tail = _ends(path)
    rows = head + tail
    latest = lambda key: next((o[key] for o in reversed(rows) if o.get(key)), "")  # noqa: E731
    events = [e for o in head for e in _claude(o)]
    model = next((m.get("model") for o in reversed(rows) if isinstance(m := o.get("message"), dict) and m.get("model") and m.get("model") != "<synthetic>"), "")
    subs = path.with_suffix("") / "subagents"
    return {"id": path.stem, "tool": "claude", "title": redact(latest("customTitle") or latest("aiTitle") or _first_text(events, "user"))[:160], "objective": _first_text(events, "user")[:400],
            "cwd": next((o["cwd"] for o in rows if o.get("cwd")), ""), "branch": latest("gitBranch"), "model": model, "version": latest("version"), "permission_mode": latest("permissionMode"),
            "started_at": next((t for o in rows if (t := _ts(o.get("timestamp")))), None), "updated_at": st.st_mtime,
            "subagents": len(list(subs.glob("agent-*.jsonl"))) if subs.is_dir() else 0, "size": st.st_size, "path": str(path), "parent_id": ""}


def _codex_card(path: Path, st: os.stat_result) -> dict[str, Any] | None:
    head, tail = _ends(path)
    rows = head + tail
    meta = next((o["payload"] for o in head if o.get("type") == "session_meta" and isinstance(o.get("payload"), dict)), None)
    if not meta:
        return None
    events = [e for o in head for e in _codex(o)]
    source = meta.get("source")
    parent = ""
    if isinstance(source, dict):
        m = re.search(r'"parent_thread_id":\s*"([^"]+)"', json.dumps(source))
        parent = m.group(1) if m else ""
    git = meta.get("git") if isinstance(meta.get("git"), dict) else {}
    model = next((o["payload"].get("model") for o in reversed(rows) if o.get("type") == "turn_context" and isinstance(o.get("payload"), dict)), "")
    return {"id": str(meta.get("id") or path.stem), "tool": "codex", "title": _first_text(events, "user")[:160], "objective": _first_text(events, "user")[:400], "cwd": str(meta.get("cwd") or ""),
            "branch": git.get("branch") or "", "model": model or "", "version": meta.get("cli_version") or "", "started_at": _ts(meta.get("timestamp")), "updated_at": st.st_mtime,
            "subagents": 0, "size": st.st_size, "path": str(path), "parent_id": parent}


def _file_uri(uri: str) -> str:
    from urllib.parse import unquote, urlsplit
    return unquote(urlsplit(uri).path).lstrip("/").replace("/", "\\") if uri.startswith("file:") else uri


def _agy_list() -> list[dict[str, Any]]:
    db = AGY / "conversation_summaries.db"
    if not db.exists():
        return []
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
        try:
            rows = con.execute("select conversation_id,title,preview,step_count,last_modified_time,workspace_uris,status,agent_name,parent_conversation_id from conversation_summaries").fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return []
    out = []
    for cid, title, preview, steps, modified, uris, status, agent, parent in rows:
        found = re.findall(r"file:[^\"',\]\s]+", uris or "")
        path = AGY / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl"
        out.append({"id": cid, "tool": "agy", "title": redact(re.sub(r"\s+", " ", title or preview or ""))[:160], "objective": redact(re.sub(r"\s+", " ", preview or ""))[:400], "cwd": _file_uri(found[0]) if found else "",
                    "branch": "", "model": "", "version": "", "started_at": None, "updated_at": path.stat().st_mtime if path.exists() else _ts(modified), "subagents": 0, "steps": steps,
                    "native_status": status, "agent_name": agent, "size": path.stat().st_size if path.exists() else 0, "path": str(path) if path.exists() else "", "parent_id": parent or ""})
    counts: dict[str, int] = {}
    for row in out:
        if row["parent_id"]:
            counts[row["parent_id"]] = counts.get(row["parent_id"], 0) + 1
    for row in out:
        row["subagents"] = counts.get(row["id"], 0)
    return out


_live: dict[str, Any] = {"at": 0.0, "rows": None, "busy": False}
_live_lock = threading.Lock()


def claude_live(max_age: float = 20.0) -> list[dict[str, Any]] | None:
    """Sessions vivantes selon la commande officielle « claude agents --json ». None = non observable."""
    with _live_lock:
        fresh = time.time() - _live["at"] < max_age
        if fresh or _live["busy"]:
            return _live["rows"]
        _live["busy"] = True

    def refresh() -> None:
        rows = None
        exe = shutil.which("claude")
        try:
            if exe:
                r = subprocess.run([exe, "agents", "--json"], capture_output=True, timeout=25, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                data = json.loads(r.stdout.decode("utf-8", "replace")) if r.returncode == 0 else None
                rows = [x for x in data if isinstance(x, dict)] if isinstance(data, list) else None
        except (OSError, ValueError, subprocess.SubprocessError):
            rows = None
        with _live_lock:
            _live.update(at=time.time(), rows=rows, busy=False)

    if _live["rows"] is None and _live["at"] == 0:
        refresh()
        return _live["rows"]
    threading.Thread(target=refresh, daemon=True).start()
    return _live["rows"]


def list_sessions() -> list[dict[str, Any]]:
    cards = [c for p in CLAUDE.glob("*/*.jsonl") if (c := _cached(p, _claude_card))] if CLAUDE.is_dir() else []
    live = claude_live()
    by_id = {str(x.get("sessionId")): x for x in live or []}
    known = set()
    for c in cards:
        x = by_id.get(c["id"])
        known.add(c["id"])
        c["live_known"] = live is not None
        if x:
            c.update(live=x.get("kind") != "background" or bool(x.get("pid")), live_kind=x.get("kind"), live_state=x.get("status") or x.get("state") or "", live_id=x.get("id") or "", pid=x.get("pid"), title=c["title"] or str(x.get("name") or ""))
        else:
            c["live"] = False
    for sid, x in by_id.items():
        if sid not in known and sid != "None":
            cards.append({"id": sid, "tool": "claude", "title": str(x.get("name") or ""), "objective": "", "cwd": str(x.get("cwd") or ""), "branch": "", "model": "", "version": "", "started_at": _ts(x.get("startedAt")), "updated_at": _ts(x.get("startedAt")),
                          "subagents": 0, "size": 0, "path": "", "parent_id": "", "live": bool(x.get("pid")), "live_known": True, "live_kind": x.get("kind"), "live_state": x.get("status") or x.get("state") or "", "live_id": x.get("id") or "", "pid": x.get("pid")})
    codex = [c for p in CODEX.rglob("*.jsonl") if (c := _cached(p, _codex_card))] if CODEX.is_dir() else []
    children: dict[str, int] = {}
    for c in codex:
        if c["parent_id"]:
            children[c["parent_id"]] = children.get(c["parent_id"], 0) + 1
    for c in codex:
        c.update(subagents=children.get(c["id"], 0), live=None, live_known=False)
    agy = [dict(c, live=None, live_known=False) for c in _agy_list()]
    return sorted(cards + codex + agy, key=lambda c: c.get("updated_at") or 0, reverse=True)


def find(tool: str, sid: str) -> dict[str, Any] | None:
    if tool not in PARSERS or not SAFE_ID.match(sid):
        return None
    return next((c for c in list_sessions() if c["tool"] == tool and c["id"] == sid), None)


# -- lecture d'une session ----------------------------------------------------------------------------------
_logs: dict[str, dict[str, Any]] = {}
_log_lock = threading.Lock()


def read_log(path: Path, tool: str) -> list[dict[str, Any]]:
    """Lecture incrémentale : seules les lignes ajoutées depuis la dernière demande sont relues."""
    key = str(path)
    with _log_lock:
        state = _logs.get(key)
        size = path.stat().st_size
        if not state or size < state["pos"]:
            state = {"pos": 0, "events": [], "used": 0.0}
        if size > state["pos"]:
            # Ligne à ligne : un journal de plusieurs centaines de Mo n'est jamais chargé d'un bloc.
            with path.open("rb") as fh:
                fh.seek(state["pos"])
                for line in fh:
                    if not line.endswith(b"\n"):
                        break
                    state["pos"] += len(line)
                    for o in _json_lines([line]):
                        for e in PARSERS[tool](o):
                            e["i"] = len(state["events"])
                            state["events"].append(e)
        state["used"] = time.time()
        _logs[key] = state
        while len(_logs) > 1 and (len(_logs) > 8 or sum(s["pos"] for s in _logs.values()) > 96 * 2**20):
            _logs.pop(min(_logs, key=lambda k: _logs[k]["used"]))
        return state["events"]


def session_log(card: dict[str, Any], subagent: str = "") -> list[dict[str, Any]]:
    if not card.get("path"):
        return []
    path = Path(card["path"])
    if subagent:
        if card["tool"] != "claude" or not SAFE_ID.match(subagent):
            return []
        path = path.with_suffix("") / "subagents" / f"agent-{subagent}.jsonl"
    return read_log(path, card["tool"]) if path.exists() else []


def usage(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Consommation réellement inscrite dans le journal. Aucun coût, quota ou plafond n'est calculé."""
    seen: dict[str, dict[str, Any]] = {}
    models: dict[str, int] = {}
    codex = limits = None
    for e in events:
        if e.get("model") and e["model"] != "<synthetic>":
            models[e["model"]] = models.get(e["model"], 0) + 1
        if e.get("usage"):
            seen[e.get("message_id") or str(e["i"])] = e["usage"]
        codex = e.get("codex_usage") or codex
        limits = e.get("rate_limits") or limits
    out: dict[str, Any] = {"models": models, "rate_limits": limits, "observable": True}
    if codex:
        total, last = codex.get("total_token_usage") or {}, codex.get("last_token_usage") or {}
        out.update(input_tokens=total.get("input_tokens"), cache_read_tokens=total.get("cached_input_tokens"), output_tokens=total.get("output_tokens"), context_tokens=last.get("input_tokens"), context_window=codex.get("model_context_window"))
        return out
    if not seen:
        return {"observable": False, "models": models, "rate_limits": limits}
    s = lambda key: sum(int(u.get(key) or 0) for u in seen.values())  # noqa: E731
    last = list(seen.values())[-1]
    out.update(input_tokens=s("input_tokens"), cache_read_tokens=s("cache_read_input_tokens"), cache_write_tokens=s("cache_creation_input_tokens"), output_tokens=s("output_tokens"), requests=len(seen), context_window=None,
               context_tokens=sum(int(last.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")))
    return out


def digest(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Regroupe outils, fichiers, tests, skills et erreurs sans rien interpréter au-delà du journal."""
    results = {e["call_id"]: e for e in events if e["kind"] == "tool_result" and e.get("call_id")}
    tools: dict[str, dict[str, int]] = {}
    files: dict[str, dict[str, Any]] = {}
    tests, skills = [], {}
    for e in events:
        if e["kind"] != "tool_call":
            continue
        res = results.get(e.get("call_id") or "")
        row = tools.setdefault(e["tool"], {"calls": 0, "errors": 0})
        row["calls"] += 1
        row["errors"] += bool(res and res.get("is_error"))
        for f in e.get("files") or []:
            item = files.setdefault(f, {"path": f, "changes": 0, "last_at": None})
            item["changes"] += 1
            item["last_at"] = e["at"]
        if e.get("skill"):
            skills[e["skill"]] = skills.get(e["skill"], 0) + 1
        if e.get("is_test"):
            tests.append({"i": e["i"], "at": e["at"], "command": e["command"], "result": "ERROR" if res and res.get("is_error") else ("RETURNED" if res else "NO_RESULT"), "output": (res or {}).get("text", "")[-1500:]})
    last = lambda kind: next((e for e in reversed(events) if e["kind"] == kind and not e.get("sidechain")), None)  # noqa: E731
    return {"tools": [dict(name=k, **v) for k, v in sorted(tools.items(), key=lambda kv: -kv[1]["calls"])], "files": sorted(files.values(), key=lambda f: -(f["last_at"] or 0)),
            "tests": tests[-60:][::-1], "skills": [{"name": k, "calls": v} for k, v in skills.items()], "errors": sum(1 for e in events if e["kind"] == "error" or e.get("is_error")),
            "last_user": last("user"), "last_assistant": last("assistant"), "last_tool": last("tool_call"), "events": len(events), "usage": usage(events)}


def subagents(card: dict[str, Any]) -> list[dict[str, Any]]:
    if card["tool"] != "claude":
        return [{"id": c["id"], "title": c["title"] or c.get("agent_name") or c["id"], "type": c.get("agent_name") or c["tool"], "started_at": c["started_at"], "updated_at": c["updated_at"], "session": True} for c in list_sessions() if c["tool"] == card["tool"] and c["parent_id"] == card["id"]]
    folder = Path(card["path"]).with_suffix("") / "subagents" if card.get("path") else None
    out = []
    for p in sorted(folder.glob("agent-*.jsonl")) if folder and folder.is_dir() else []:
        meta: dict[str, Any] = {}
        try:
            meta = json.loads(p.with_suffix(".meta.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        head, _ = _ends(p, 60_000, 0)
        out.append({"id": p.stem.removeprefix("agent-"), "title": redact(str(meta.get("description") or ""))[:160] or p.stem, "type": str(meta.get("agentType") or ""), "started_at": next((t for o in head if (t := _ts(o.get("timestamp")))), None), "updated_at": p.stat().st_mtime, "session": False})
    return out


def discover_native_id(tool: str, cwd: str, since: float, taken: set[str]) -> str:
    """Relie un terminal lancé ici à la conversation native que l'outil vient de créer (même dossier, créée après)."""
    norm = os.path.normcase(os.path.abspath(cwd))
    found = []
    for c in list_sessions():
        started = c.get("started_at") or c.get("updated_at") or 0
        if c["tool"] == tool and c["id"] not in taken and not c["parent_id"] and c["cwd"] and os.path.normcase(os.path.abspath(c["cwd"])) == norm and started >= since - 3:
            found.append((started, c["id"]))
    return min(found)[1] if len(found) == 1 else ""
