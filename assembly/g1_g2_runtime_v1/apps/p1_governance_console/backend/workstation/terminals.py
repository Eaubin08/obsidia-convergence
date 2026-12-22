"""Terminaux réels (ConPTY). La session appartient au serveur : fermer un onglet ne ferme pas le processus."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Callable

import psutil

try:
    from winpty import PtyProcess
except ImportError:  # composant de terminal non installé : la fonction est déclarée indisponible, jamais simulée
    PtyProcess = None

BUFFER_CHARS = 2_000_000
STATE_KEY = "ws_sessions"

KINDS: dict[str, dict[str, Any]] = {
    "claude": {"label": "Claude Code", "exe": "claude", "agent": True, "interrupt": "\x1b", "resume": lambda i: ["--resume", i], "modes": ["default", "plan", "acceptEdits"], "mode_flag": "--permission-mode"},
    "codex": {"label": "Codex", "exe": "codex", "agent": True, "interrupt": "\x1b", "resume": lambda i: ["resume", i], "modes": ["read-only", "workspace-write"], "mode_flag": "--sandbox"},
    "agy": {"label": "AGY", "exe": "agy", "agent": True, "interrupt": "\x1b", "resume": lambda i: ["--conversation", i], "modes": ["plan", "accept-edits"], "mode_flag": "--mode"},
    "gemini": {"label": "Gemini CLI", "exe": "gemini", "agent": True, "interrupt": "\x1b", "modes": []},
    "opencode": {"label": "OpenCode", "exe": "opencode", "agent": True, "interrupt": "\x1b", "modes": []},
    "hermes": {"label": "Hermes", "exe": "hermes", "agent": True, "interrupt": "\x03", "modes": []},
    "ollama": {"label": "Ollama", "exe": "ollama", "agent": True, "interrupt": "\x03", "modes": []},
    "powershell": {"label": "PowerShell", "exe": "powershell", "agent": False, "interrupt": "\x03", "modes": []},
    "cmd": {"label": "Invite de commandes", "exe": "cmd", "agent": False, "interrupt": "\x03", "modes": []},
    "wsl": {"label": "WSL", "exe": "wsl", "agent": False, "interrupt": "\x03", "modes": []},
    "python": {"label": "Python", "exe": "python", "agent": False, "interrupt": "\x03", "modes": []},
    "ssh": {"label": "SSH", "exe": "ssh", "agent": False, "interrupt": "\x03", "modes": []},
}
NATIVE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{5,80}\Z")
SSH_DEST = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(@[A-Za-z0-9][A-Za-z0-9._-]*)?\Z")
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/\[\]-]{0,80}\Z")


class SessionError(Exception):
    def __init__(self, reason: str, status: int = 422):
        super().__init__(reason)
        self.reason, self.status = reason, status


def available() -> bool:
    return PtyProcess is not None


def child_env() -> dict[str, str]:
    """Environnement transmis : sans la clé Fondateur ni les variables d'une session Claude parente."""
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("OBSIDIA_FOUNDER", "CLAUDECODE", "CLAUDE_CODE_"))}
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor"})
    return env


# Questions posées à l'écran par les agents avant ou hors de leurs événements officiels.
_SCREEN_ASK = re.compile(r"(trust (this|the files in this) folder|do you trust|enter to confirm|press enter to continue|do you want to (proceed|allow|make this edit|run)|allow (this )?command|\[y/n\]|\(y/n\)|yes, (proceed|allow))[^\n]*", re.I)


def plain(text: str) -> str:
    """Texte lisible d'une sortie de terminal : les déplacements horizontaux deviennent des espaces."""
    text = re.sub(r"\x1b\][^\x07\x1b]*(\x07|\x1b\\)", "", text)
    text = re.sub(r"\x1b\[\d*[CG]", " ", text)
    text = re.sub(r"\x1b\[\d*(;\d*)?[Hf]", "\n", text)
    return re.sub(r"\x1b(\[[0-?]*[ -/]*[@-~]|[@-Z\\-_=>78]|\(.)|[\x00-\x08\x0b-\x1f]", "", text)


class Live:
    def __init__(self, record: dict[str, Any], pty: Any):
        self.record, self.pty = record, pty
        self.chunks: deque[str] = deque()
        self.size = 0
        self.lock = threading.Lock()
        self.listeners: set[Callable[[str | None], None]] = set()
        self.last_output = time.time()
        self.last_input = 0.0
        self.stopped_by_user = False
        self.paused = False

    def feed(self, data: str) -> None:
        with self.lock:
            self.chunks.append(data)
            self.size += len(data)
            while self.size > BUFFER_CHARS and len(self.chunks) > 1:
                self.size -= len(self.chunks.popleft())
            listeners = list(self.listeners)
            self.last_output = time.time()
        for listener in listeners:
            listener(data)

    def subscribe(self, listener: Callable[[str | None], None]) -> str:
        with self.lock:
            self.listeners.add(listener)
            return "".join(self.chunks)

    def unsubscribe(self, listener: Callable[[str | None], None]) -> None:
        with self.lock:
            self.listeners.discard(listener)


class TerminalManager:
    def __init__(self, load: Callable[[], list], save: Callable[[list], Any], folder: Path):
        self._load, self._save, self.folder = load, save, folder
        self.live: dict[str, Live] = {}
        self.lock = threading.RLock()
        self.records: dict[str, dict[str, Any]] = {r["id"]: r for r in (load() or []) if isinstance(r, dict) and r.get("id")}
        for r in self.records.values():
            if r.get("state") == "RUNNING":  # le serveur précédent s'est arrêté : le terminal n'existe plus
                r.update(state="INTERRUPTED", ended_at=r.get("ended_at") or time.time(), end_reason="SERVER_STOPPED")
        self._persist()
        if os.name == "nt":  # un parent peut transmettre « ignorer Ctrl+C » : on rétablit le comportement normal pour les terminaux lancés ici
            import ctypes
            ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)

    def _persist(self) -> None:
        with self.lock:
            items = sorted(self.records.values(), key=lambda r: r["created_at"], reverse=True)[:400]
            self._save(items)

    # -- création ---------------------------------------------------------------------------------------
    def _argv(self, kind: str, body: dict[str, Any], record: dict[str, Any]) -> list[str]:
        spec = KINDS[kind]
        exe = shutil.which(spec["exe"])
        if not exe:
            raise SessionError("EXECUTABLE_NOT_FOUND", 409)
        argv = [exe]
        resume = str(body.get("resume") or "").strip()
        attach = str(body.get("attach") or "").strip()
        model = str(body.get("model") or "").strip()
        mode = str(body.get("mode") or "").strip()
        prompt = str(body.get("prompt") or "").strip()[:8000]
        if model and not MODEL.match(model):
            raise SessionError("MODEL_NAME_INVALID")
        if mode and mode not in spec["modes"]:
            raise SessionError("SESSION_MODE_NOT_SUPPORTED")
        if (resume or attach) and not NATIVE_ID.match(resume or attach):
            raise SessionError("NATIVE_SESSION_ID_INVALID")
        if attach:
            if kind != "claude":
                raise SessionError("ATTACH_NOT_SUPPORTED_BY_THIS_TOOL", 409)
            record["native_id"], record["attached"] = str(body.get("native_id") or ""), True
            return argv + ["attach", attach]
        if resume:
            if "resume" not in spec:
                raise SessionError("RESUME_NOT_SUPPORTED_BY_THIS_TOOL", 409)
            argv += spec["resume"](resume)
            if body.get("fork"):
                if kind != "claude":
                    raise SessionError("FORK_NOT_SUPPORTED_HERE", 409)
                argv += ["--fork-session"]
            else:
                record["native_id"] = resume
        elif kind == "claude":
            record["native_id"] = str(uuid.uuid4())
            argv += ["--session-id", record["native_id"]]
        if kind == "claude":
            argv += ["--settings", str(self._claude_settings(record["id"]))]
        if model and kind in {"claude", "codex", "agy", "gemini"}:
            argv += ["--model", model]
        if mode and mode != "default":
            argv += [spec["mode_flag"], mode]
        if kind == "ollama":
            if not model:
                raise SessionError("OLLAMA_MODEL_REQUIRED")
            argv += ["run", model]
        elif kind == "powershell":
            argv += ["-NoLogo"]
            if prompt:  # commande montrée puis lancée par la personne ; la fenêtre reste ouverte avec sa sortie
                argv += ["-NoExit", "-Command", prompt]
        elif kind == "ssh":
            dest = str(body.get("destination") or "").strip()
            if not SSH_DEST.match(dest):
                raise SessionError("SSH_DESTINATION_INVALID")
            argv += [dest]
        elif prompt:
            if kind in {"claude", "codex"}:
                argv += ["--", prompt]
            elif kind == "agy":
                argv += ["--prompt-interactive", prompt]
        return argv

    def _claude_settings(self, sid: str) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        relay = Path(__file__).with_name("hook_relay.py")
        spool = self.spool(sid)
        command = " ".join(f'"{str(p).replace(chr(92), "/")}"' if i != 1 else p for i, p in enumerate((sys.executable, "-I -S", relay, spool)))
        entry = [{"hooks": [{"type": "command", "command": command, "timeout": 5}]}]
        events = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "PermissionRequest",
                  "Notification", "SubagentStart", "SubagentStop", "Stop", "SessionEnd")
        path = self.folder / f"{sid}.settings.json"
        path.write_text(json.dumps({"hooks": {e: entry for e in events}}, ensure_ascii=False), encoding="utf-8")
        return path

    def spool(self, sid: str) -> Path:
        return self.folder / f"{sid}.events.jsonl"

    def create(self, body: dict[str, Any]) -> dict[str, Any]:
        if PtyProcess is None:
            raise SessionError("TERMINAL_COMPONENT_NOT_INSTALLED", 503)
        kind = str(body.get("kind") or "")
        if kind not in KINDS:
            raise SessionError("SESSION_KIND_UNKNOWN")
        cwd = Path(str(body.get("cwd") or Path.home())).expanduser()
        if not cwd.is_absolute() or not cwd.is_dir():
            raise SessionError("WORKING_DIRECTORY_NOT_FOUND")
        resume = str(body.get("resume") or "")
        if resume and not body.get("fork"):
            for r in self.records.values():
                if r.get("native_id") == resume and r["id"] in self.live:
                    raise SessionError("SESSION_ALREADY_OPEN_HERE", 409)
        sid = uuid.uuid4().hex[:12]
        cols, rows = self._dims(body.get("cols"), body.get("rows"))
        record: dict[str, Any] = {
            "id": sid, "kind": kind, "agent": KINDS[kind]["agent"], "label": KINDS[kind]["label"],
            "title": str(body.get("title") or "").strip()[:160] or KINDS[kind]["label"],
            "project_id": str(body.get("project_id") or "")[:200], "mission_id": str(body.get("mission_id") or "")[:80],
            "objective": str(body.get("prompt") or "").strip()[:500], "model": str(body.get("model") or ""),
            "mode": str(body.get("mode") or ""), "cwd": str(cwd), "created_at": time.time(), "ended_at": None,
            "exit_code": None, "state": "RUNNING", "native_id": "", "resumed_from": resume, "machine": os.environ.get("COMPUTERNAME", ""),
        }
        argv = self._argv(kind, body, record)
        try:
            pty = PtyProcess.spawn(argv, cwd=str(cwd), env=child_env(), dimensions=(rows, cols))
        except Exception as exc:  # noqa: BLE001 - l'échec réel de lancement est rapporté
            raise SessionError(f"SPAWN_FAILED: {type(exc).__name__}", 502) from exc
        record["pid"] = pty.pid
        live = Live(record, pty)
        with self.lock:
            self.records[sid], self.live[sid] = record, live
        threading.Thread(target=self._pump, args=(live,), name=f"pty-{sid}", daemon=True).start()
        self._persist()
        return self.describe(sid)

    @staticmethod
    def _dims(cols: Any, rows: Any) -> tuple[int, int]:
        try:
            return max(20, min(int(cols or 120), 500)), max(5, min(int(rows or 32), 200))
        except (TypeError, ValueError):
            return 120, 32

    def _pump(self, live: Live) -> None:
        while True:
            try:
                data = live.pty.read(65536)
            except (EOFError, OSError):
                break
            if data:
                live.feed(data)
            elif not live.pty.isalive():
                break
        try:
            code = live.pty.wait()
        except Exception:  # noqa: BLE001
            code = live.pty.exitstatus
        r = live.record
        r.update(ended_at=time.time(), exit_code=code,
                 state="STOPPED" if live.stopped_by_user else ("COMPLETED" if code == 0 else "FAILED"))
        self._save_tail(live)
        with self.lock:
            self.live.pop(r["id"], None)
        with live.lock:
            listeners = list(live.listeners)
        for listener in listeners:
            listener(None)
        self._persist()

    def _save_tail(self, live: Live) -> None:
        """Conserve la dernière sortie réelle pour qu'un onglet rouvert après la fin reste lisible."""
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / f"{live.record['id']}.out").write_text("".join(live.chunks)[-400_000:], encoding="utf-8", newline="")
        except OSError:
            pass

    def tail(self, sid: str) -> str:
        path = self.folder / f"{sid}.out"
        return path.read_bytes().decode("utf-8", "replace") if path.exists() else ""

    # -- lecture ----------------------------------------------------------------------------------------
    def events(self, sid: str, limit: int = 4000) -> list[dict[str, Any]]:
        path = self.spool(sid)
        if not path.exists():
            return []
        out = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out

    def activity(self, sid: str) -> dict[str, Any]:
        """Activité observée. Pour Claude Code : événements officiels ; pour les autres : sortie du terminal."""
        live = self.live.get(sid)
        if not live:
            return {"activity": "ENDED", "waiting": None, "basis": "process"}
        if live.paused:
            return {"activity": "PAUSED", "waiting": None, "basis": "process"}
        quiet = time.time() - max(live.last_output, 0)
        events = self.events(sid, 60) if live.record["kind"] == "claude" else []
        if events:
            last = events[-1]
            name = last.get("hook_event_name")
            for event in reversed(events):
                n = event.get("hook_event_name")
                if n == "PermissionRequest" or (n == "Notification" and event.get("notification_type") in {"permission_prompt", "elicitation_dialog"}):
                    if event["at"] >= live.last_input:
                        return {"activity": "WAITING", "basis": "hook", "waiting": {"kind": "PERMISSION", "at": event["at"], "tool": event.get("tool_name", ""), "subject": event.get("subject", ""), "message": event.get("message", "")}}
                    break
                if n in {"PostToolUse", "PostToolUseFailure", "UserPromptSubmit", "Stop", "SessionStart"}:
                    break
            if name in {"Stop", "SessionStart"} or (name == "Notification" and last.get("notification_type") == "idle_prompt"):
                return {"activity": "IDLE", "basis": "hook", "waiting": {"kind": "MESSAGE", "at": last["at"]} if name != "SessionStart" else None}
            return {"activity": "WORKING", "basis": "hook", "waiting": None}
        if live.record.get("agent") and quiet > 1.5 and live.last_output >= live.last_input:
            with live.lock:
                recent = "".join(list(live.chunks)[-40:])[-6000:]
            asks = list(_SCREEN_ASK.finditer(plain(recent)))
            if asks:
                return {"activity": "WAITING", "basis": "screen", "waiting": {"kind": "PERMISSION", "at": live.last_output, "tool": "", "subject": "", "message": re.sub(r"\s+", " ", asks[0].group(0)).strip()[:200]}}
        return {"activity": "WORKING" if quiet < 4 else "QUIET", "basis": "output", "waiting": None}

    def describe(self, sid: str) -> dict[str, Any]:
        record = self.records.get(sid)
        if not record:
            raise SessionError("SESSION_NOT_FOUND", 404)
        live = self.live.get(sid)
        alive = live is not None
        spec = KINDS.get(record["kind"], {})
        out = dict(record, alive=alive, origin="OBSIDIA", last_output_at=live.last_output if live else record.get("ended_at"), **self.activity(sid))
        out["can"] = {"type": alive, "interrupt": alive, "pause": alive and not live.paused, "resume_process": bool(alive and live.paused), "stop": alive,
                      "resume": not alive and bool(record.get("native_id")) and "resume" in spec,
                      "handoff": bool(record.get("native_id")) and "resume" in spec, "attach_file": alive and bool(spec.get("agent")) and record["kind"] != "ollama"}
        return out

    def list(self) -> list[dict[str, Any]]:
        host = os.environ.get("OBSIDIA_HOST_SESSIONS")
        if host:  # terminaux tenus par l'hôte local : ses fiches sont lues, rien n'est dupliqué ici
            try:
                rows = json.loads(Path(host).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                rows = []
            return [dict(r, alive=r.get("state") == "RUNNING", waiting=None) for r in rows if isinstance(r, dict)]
        return [self.describe(s) for s in sorted(list(self.records), key=lambda s: self.records[s]["created_at"], reverse=True)]

    def resources(self, sid: str) -> dict[str, Any]:
        live = self.live.get(sid)
        if not live:
            return {"observable": False, "reason": "PROCESS_ENDED"}
        procs = []
        try:
            root = psutil.Process(live.pty.pid)
            tree = [root, *root.children(recursive=True)]
            for p in tree:
                try:
                    p.cpu_percent(None)
                except psutil.Error:
                    pass
            time.sleep(0.25)
            for p in tree:
                try:
                    procs.append({"pid": p.pid, "name": p.name(), "cpu_percent": round(p.cpu_percent(None) / (psutil.cpu_count() or 1), 1), "memory_bytes": p.memory_info().rss})
                except psutil.Error:
                    continue
        except psutil.Error:
            return {"observable": False, "reason": "PROCESS_NOT_READABLE"}
        return {"observable": True, "processes": procs, "cpu_percent": round(sum(p["cpu_percent"] for p in procs), 1), "memory_bytes": sum(p["memory_bytes"] for p in procs)}

    # -- actions ----------------------------------------------------------------------------------------
    def _need(self, sid: str) -> Live:
        live = self.live.get(sid)
        if not live:
            raise SessionError("SESSION_NOT_RUNNING", 409)
        return live

    def write(self, sid: str, data: str) -> None:
        live = self._need(sid)
        live.last_input = time.time()
        live.pty.write(data)

    def resize(self, sid: str, cols: Any, rows: Any) -> None:
        c, r = self._dims(cols, rows)
        self._need(sid).pty.setwinsize(r, c)

    def interrupt(self, sid: str) -> None:
        self.write(sid, KINDS[self._need(sid).record["kind"]]["interrupt"])

    def _tree(self, live: Live) -> list[psutil.Process]:
        try:
            root = psutil.Process(live.pty.pid)
            return [root, *root.children(recursive=True)]
        except psutil.Error:
            return []

    def pause(self, sid: str, paused: bool) -> None:
        live = self._need(sid)
        for p in self._tree(live):
            try:
                p.suspend() if paused else p.resume()
            except psutil.Error:
                continue
        live.paused = paused

    def stop(self, sid: str, wait: float = 6.0) -> None:
        """Arrête uniquement l'arbre de processus créé par cette session."""
        live = self._need(sid)
        live.stopped_by_user = True
        if live.paused:
            self.pause(sid, False)
        tree = self._tree(live)
        for p in reversed(tree):
            try:
                p.terminate()
            except psutil.Error:
                continue
        psutil.wait_procs(tree, timeout=wait)
        end = time.time() + 3
        while sid in self.live and time.time() < end:
            time.sleep(0.05)

    def rename(self, sid: str, body: dict[str, Any]) -> dict[str, Any]:
        self.describe(sid)
        for key, limit in (("title", 160), ("project_id", 200), ("mission_id", 80)):
            if key in body:
                self.records[sid][key] = str(body[key] or "").strip()[:limit]
        self._persist()
        return self.describe(sid)

    def set_native(self, sid: str, native_id: str) -> None:
        self.records[sid]["native_id"] = native_id
        self._persist()

    def handoff(self, sid: str) -> dict[str, Any]:
        """Rend la conversation à un terminal externe : le processus intégré est d'abord arrêté, jamais dupliqué."""
        d = self.describe(sid)
        if not d["can"]["handoff"]:
            raise SessionError("HANDOFF_REQUIRES_NATIVE_SESSION_ID", 409)
        spec = KINDS[d["kind"]]
        exe = shutil.which(spec["exe"])
        if not exe:
            raise SessionError("EXECUTABLE_NOT_FOUND", 409)
        if sid in self.live:
            self.stop(sid)
            if sid in self.live:
                raise SessionError("SESSION_STILL_RUNNING", 409)
        proc = subprocess.Popen([exe, *spec["resume"](d["native_id"])], cwd=d["cwd"], env=child_env(),
                                creationflags=subprocess.CREATE_NEW_CONSOLE)
        self.records[sid].update(state="HANDED_OFF", external_pid=proc.pid)
        self._persist()
        return self.describe(sid)

    def close_all(self) -> None:
        for sid in list(self.live):
            try:
                self.stop(sid, 2)
            except SessionError:
                continue
