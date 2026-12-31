"""Observation réelle de la machine locale : matériel, processus, programmes, stockage, réseau, conteneurs. Lecture seule."""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import psutil

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(argv: list[str], timeout: float = 12, cwd: str | None = None, env: dict[str, str] | None = None) -> tuple[int | None, str, str]:
    exe = shutil.which(argv[0])
    if not exe:
        return None, "", "EXECUTABLE_NOT_FOUND"
    try:
        r = subprocess.run([exe, *argv[1:]], capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, cwd=cwd, env=env)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return None, "", "TIMEOUT"
    except OSError as exc:
        return None, "", type(exc).__name__


class _Gpu:
    """Compteurs de performance Windows (le même relevé que le Gestionnaire des tâches)."""

    def __init__(self) -> None:
        self.lock, self.ready, self.query, self.at, self.value = threading.Lock(), None, None, 0.0, None

    def read(self) -> dict[str, Any]:
        with self.lock:
            if time.time() - self.at < 1.5:
                return {"observable": self.value is not None, "percent": self.value}
            try:
                import win32pdh
                if self.query is None:
                    self.query = win32pdh.OpenQuery()
                    self.counter = win32pdh.AddEnglishCounter(self.query, r"\GPU Engine(*)\Utilization Percentage")
                    win32pdh.CollectQueryData(self.query)
                    time.sleep(0.2)
                win32pdh.CollectQueryData(self.query)
                per: dict[str, float] = {}
                for name, v in win32pdh.GetFormattedCounterArray(self.counter, win32pdh.PDH_FMT_DOUBLE).items():
                    engine = re.sub(r"^pid_\d+_", "", name)
                    per[engine] = per.get(engine, 0.0) + v
                self.value = round(min(100.0, max(per.values(), default=0.0)), 1)
            except Exception:  # noqa: BLE001 - compteur absent : la valeur reste inconnue
                self.value = None
            self.at = time.time()
            return {"observable": self.value is not None, "percent": self.value}


GPU = _Gpu()
psutil.cpu_percent(None)
_cpu: dict[str, Any] = {"at": 0.0, "value": None, "times": None}
_cpu_lock = threading.Lock()


def telemetry() -> dict[str, Any]:
    # Écart calculé ici : psutil.cpu_percent(None) garde une référence par fil et rend un faux 0 à chaque nouveau fil du serveur.
    with _cpu_lock:
        if time.time() - _cpu["at"] > 0.9:
            t = psutil.cpu_times()
            total, idle = t.user + t.system + t.idle, t.idle
            if _cpu["times"] and total > _cpu["times"][0]:
                _cpu["value"] = round(max(0.0, min(100.0, 100 * (1 - (idle - _cpu["times"][1]) / (total - _cpu["times"][0])))), 1)
            _cpu.update(times=(total, idle), at=time.time())
    mem = psutil.virtual_memory()
    return {"at": time.time(), "cpu_percent": _cpu["value"], "memory": {"percent": mem.percent, "used": mem.total - mem.available, "total": mem.total}, "gpu": GPU.read()}


def disks() -> list[dict[str, Any]]:
    out = []
    for p in psutil.disk_partitions(all=True):
        kind = "remote" if "remote" in p.opts else ("removable" if "removable" in p.opts else ("cdrom" if "cdrom" in p.opts else "fixed"))
        item: dict[str, Any] = {"mount": p.mountpoint, "fstype": p.fstype, "kind": kind, "observable": False}
        if kind != "cdrom":
            try:
                u = psutil.disk_usage(p.mountpoint)
                item.update(observable=True, total=u.total, used=u.used, free=u.free, percent=u.percent)
            except OSError:
                pass
        out.append(item)
    return out


def _registry(path: str, name: str) -> str:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            return str(winreg.QueryValueEx(k, name)[0]).strip()
    except OSError:
        return ""


def _gpus() -> list[str]:
    names = []
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    for i in range(8):
        n = _registry(f"{base}\\{i:04d}", "DriverDesc")
        if n and n not in names:
            names.append(n)
    return names


def identity() -> dict[str, Any]:
    v = platform.version()
    battery = psutil.sensors_battery()
    return {"id": "local", "name": socket.gethostname(), "local": True, "observable": True, "os": f"{platform.system()} {platform.release()} ({v})", "arch": platform.machine(),
            "cpu": _registry(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString") or platform.processor(), "cores": psutil.cpu_count(False), "threads": psutil.cpu_count(),
            "gpus": _gpus(), "boot_at": psutil.boot_time(), "battery": {"percent": battery.percent, "plugged": battery.power_plugged} if battery else None, "disks": disks(), **telemetry()}


_proc: dict[str, Any] = {"at": 0.0, "times": {}}
_proc_lock = threading.Lock()


def _proc_sample() -> tuple[float, dict[int, tuple]]:
    """Un seul appel Windows (NtQuerySystemInformation) pour tous les processus, sans ouvrir chacun d'eux."""
    import ctypes
    import struct
    ntdll, size = ctypes.WinDLL("ntdll"), 1 << 20
    while True:
        buf, need = ctypes.create_string_buffer(size), ctypes.c_ulong()
        status = ntdll.NtQuerySystemInformation(5, buf, size, ctypes.byref(need)) & 0xFFFFFFFF
        if status != 0xC0000004:
            break
        size = need.value + (1 << 16)
    if status:
        raise OSError("NtQuerySystemInformation")
    raw, base, off, rows = buf.raw, ctypes.addressof(buf), 0, {}
    while True:
        nxt, _threads = struct.unpack_from("<II", raw, off)
        created, user, kernel = struct.unpack_from("<qqq", raw, off + 32)
        length, _max, name_ptr = struct.unpack_from("<HH4xQ", raw, off + 56)
        pid, ppid = struct.unpack_from("<QQ", raw, off + 80)
        wset = struct.unpack_from("<Q", raw, off + 144)[0]
        start = name_ptr - base
        name = raw[start:start + length].decode("utf-16-le", "replace") if name_ptr and 0 <= start < len(raw) else ""
        rows[pid] = ((user + kernel) / 1e7, wset, created / 1e7 - 11644473600 if created else None, ppid, name)
        if not nxt:
            return time.time(), rows
        off += nxt


def processes(limit: int = 80) -> dict[str, Any]:
    n = psutil.cpu_count() or 1
    with _proc_lock:
        try:
            before_at, before = (_proc["at"], _proc["times"]) if 1 < time.time() - _proc["at"] < 30 else (None, None)
            if before is None:
                before_at, before = _proc_sample()
                time.sleep(0.6)
            now, rows = _proc_sample()
            _proc.update(at=now, times=rows)
        except (OSError, ValueError):
            return {"total": None, "items": [], "observable": False}
    items = []
    for pid, (cpu, mem, created, ppid, name) in rows.items():
        if pid == 0:
            continue
        old = before.get(pid)
        items.append({"pid": pid, "ppid": ppid, "name": name, "cpu_percent": round(max(0.0, cpu - old[0]) / max(0.05, now - before_at) / n * 100, 1) if old else None, "memory_bytes": mem, "started_at": created or None})
    items.sort(key=lambda r: (-(r["cpu_percent"] or 0), -(r["memory_bytes"] or 0)))
    return {"total": len(items), "items": items[:limit]}


def programs() -> list[dict[str, Any]]:
    import winreg
    seen: dict[str, dict[str, Any]] = {}
    for hive, path in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"), (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")):
        try:
            root = winreg.OpenKey(hive, path)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                    def val(name: str) -> Any:
                        try:
                            return winreg.QueryValueEx(k, name)[0]
                        except OSError:
                            return None
                    name = val("DisplayName")
                    if name and not val("SystemComponent"):
                        seen[f"{name}|{val('DisplayVersion')}"] = {"name": str(name), "version": str(val("DisplayVersion") or ""), "publisher": str(val("Publisher") or ""), "size_bytes": int(val("EstimatedSize") or 0) * 1024 or None}
            except (OSError, ValueError):
                continue
    return sorted(seen.values(), key=lambda p: p["name"].lower())


def services() -> list[dict[str, Any]]:
    out = []
    for s in psutil.win_service_iter():
        try:
            out.append({"name": s.name(), "label": s.display_name(), "state": s.status(), "start": s.start_type(), "pid": s.pid()})
        except (psutil.Error, OSError):
            continue
    return sorted(out, key=lambda s: (s["state"] != "running", s["label"].lower()))


VPN_HINT = re.compile(r"(?i)vpn|wireguard|tailscale|zerotier|openvpn|tap-|wintun|nord|proton|ppp")


def network() -> dict[str, Any]:
    stats, addrs = psutil.net_if_stats(), psutil.net_if_addrs()
    io = psutil.net_io_counters(pernic=True)
    rows = [{"name": n, "up": st.isup, "speed_mbps": st.speed or None, "addresses": [a.address for a in addrs.get(n, []) if a.family in (socket.AF_INET, socket.AF_INET6)], "sent": io[n].bytes_sent if n in io else None, "received": io[n].bytes_recv if n in io else None, "vpn_like": bool(VPN_HINT.search(n))} for n, st in stats.items()]
    listening = []
    try:
        names: dict[int, str] = {}
        for c in psutil.net_connections("tcp"):
            if c.status == psutil.CONN_LISTEN:
                if c.pid and c.pid not in names:
                    try:
                        names[c.pid] = psutil.Process(c.pid).name()
                    except psutil.Error:
                        names[c.pid] = ""
                listening.append({"address": c.laddr.ip, "port": c.laddr.port, "pid": c.pid, "process": names.get(c.pid or 0, "")})
    except psutil.Error:
        pass
    return {"interfaces": sorted(rows, key=lambda r: not r["up"]), "listening": sorted(listening, key=lambda r: r["port"])}


def vpn() -> dict[str, Any]:
    code, out, err = run(["powershell", "-NoProfile", "-Command", "@(Get-VpnConnection | Select-Object Name,ConnectionStatus,TunnelType) | ConvertTo-Json -Compress"], 15)
    declared: list[Any] | None = None
    if code == 0:
        try:
            data = json.loads(out) if out.strip() else []
            declared = data if isinstance(data, list) else [data]
        except ValueError:
            declared = None
    return {"declared": declared, "interfaces": [i for i in network()["interfaces"] if i["vpn_like"]], "clients": [{"name": n, "present": bool(shutil.which(n))} for n in ("tailscale", "wg", "wireguard", "openvpn")]}


def _docker_rows(args: list[str]) -> list[dict[str, Any]] | None:
    code, out, _ = run(["docker", *args, "--format", "{{json .}}"], 10)
    if code != 0:
        return None
    rows = []
    for line in out.splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def docker() -> dict[str, Any]:
    if not shutil.which("docker"):
        return {"installed": False, "running": False, "reason": "DOCKER_NOT_INSTALLED"}
    code, out, err = run(["docker", "version", "--format", "{{.Server.Version}}"], 10)
    if code != 0:
        return {"installed": True, "running": False, "reason": "DOCKER_ENGINE_NOT_RUNNING"}
    return {"installed": True, "running": True, "version": out.strip(), "containers": _docker_rows(["ps", "-a"]), "images": _docker_rows(["images"]), "volumes": _docker_rows(["volume", "ls"]), "networks": _docker_rows(["network", "ls"])}


def virtual_machines() -> dict[str, Any]:
    out: dict[str, Any] = {"wsl": None, "hyperv": None}
    exe = shutil.which("wsl")
    if exe:
        try:
            r = subprocess.run([exe, "-l", "-v"], capture_output=True, timeout=12, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
            text = r.stdout.decode("utf-16-le", "replace").replace("\ufeff", "").replace("\x00", "")
            rows = [re.split(r"\s{2,}", line.replace("*", " ").strip()) for line in text.splitlines()[1:] if line.strip()]
            out["wsl"] = [{"name": x[0], "state": x[1], "version": x[2]} for x in rows if len(x) >= 3] if r.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            pass
    code, text, _ = run(["powershell", "-NoProfile", "-Command", "if (Get-Command Get-VM -ErrorAction SilentlyContinue) { @(Get-VM -ErrorAction Stop | Select-Object Name,@{n='State';e={\"$($_.State)\"}}) | ConvertTo-Json -Compress } else { exit 3 }"], 15)
    if code == 0:
        try:
            data = json.loads(text) if text.strip() else []
            out["hyperv"] = data if isinstance(data, list) else [data]
        except ValueError:
            pass
    return out


def updates() -> dict[str, Any]:
    code, out, err = run(["winget", "upgrade", "--disable-interactivity"], 60)
    if code is None:
        return {"observable": False, "reason": err}
    lines = [x.split("\r")[-1].rstrip() for x in out.splitlines()]
    start = next((i for i, x in enumerate(lines) if set(x.strip()) == {"-"}), None)
    if not start:
        return {"observable": False, "reason": "WINGET_OUTPUT_NOT_READABLE"}
    head = lines[start - 1]
    cols = [m.start() for m in re.finditer(r"\S+(?: \S+)*", head)]
    items = []
    for line in lines[start + 1:]:
        if not line.strip() or len(line) < cols[-1]:
            break
        cells = [line[a:b].strip() for a, b in zip(cols, [*cols[1:], None])]
        items.append(dict(zip(("name", "id", "version", "available", "source"), cells)))
    return {"observable": True, "items": items}


def _size(path: Path, deadline: float) -> tuple[int, int, bool]:
    total = count = 0
    stack = [path]
    while stack:
        if time.time() > deadline:
            return total, count, False
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    try:
                        if e.is_symlink() or e.is_junction():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(Path(e.path))
                        else:
                            total += e.stat(follow_symlinks=False).st_size
                            count += 1
                    except OSError:
                        continue
        except OSError:
            continue
    return total, count, True


def storage(path: Path, seconds: float = 12) -> dict[str, Any]:
    """Taille réelle des éléments d'un dossier. Un calcul interrompu par la limite de temps est signalé partiel."""
    end = time.time() + seconds
    children = []
    try:
        entries = list(os.scandir(path))
    except OSError as exc:
        return {"observable": False, "reason": type(exc).__name__}
    dirs = [e for e in entries if not e.is_symlink() and not e.is_junction() and e.is_dir(follow_symlinks=False)]
    files = sum(e.stat(follow_symlinks=False).st_size for e in entries if e.is_file(follow_symlinks=False))
    for i, e in enumerate(dirs):
        budget = time.time() + max(0.3, (end - time.time()) / max(1, len(dirs) - i))
        size, count, complete = _size(Path(e.path), min(end, budget))
        children.append({"name": e.name, "path": e.path, "bytes": size, "files": count, "complete": complete})
    return {"observable": True, "path": str(path), "files_here_bytes": files, "children": sorted(children, key=lambda c: -c["bytes"]), "complete": all(c["complete"] for c in children)}


def recycle_bin() -> dict[str, Any]:
    try:
        import pythoncom
        from win32com.client import Dispatch
        from win32com.shell import shell
        pythoncom.CoInitialize()
        try:
            size, count = shell.SHQueryRecycleBin(None)
            items = [{"name": it.Name, "size": it.Size, "original": it.ExtendedProperty("System.Recycle.DeletedFrom") or "", "deleted_at": str(it.ExtendedProperty("System.Recycle.DateDeleted") or "")[:19]} for i, it in enumerate(Dispatch("Shell.Application").NameSpace(10).Items()) if i < 200]
            return {"observable": True, "bytes": size, "count": count, "items": items}
        finally:
            pythoncom.CoUninitialize()
    except Exception as exc:  # noqa: BLE001
        return {"observable": False, "reason": type(exc).__name__}


def cleanup_candidates() -> dict[str, Any]:
    """Préparation du nettoyage : mesure seulement. Rien n'est supprimé par cette interface."""
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    targets = [("Fichiers temporaires", Path(os.environ.get("TEMP", ""))), ("Cache npm", local / "npm-cache"), ("Cache pip", local / "pip" / "Cache"), ("Rapports de plantage", local / "CrashDumps")]
    end = time.time() + 14
    items = []
    for label, p in targets:
        if str(p) and p.is_dir():
            size, count, complete = _size(p, min(end, time.time() + 5))
            items.append({"label": label, "path": str(p), "bytes": size, "files": count, "complete": complete})
    b = recycle_bin()
    if b["observable"]:
        items.append({"label": "Corbeille", "path": "", "bytes": b["bytes"], "files": b["count"], "complete": True})
    return {"items": items, "deletion_connected": False}


def probe(host: str, port: int, timeout: float = 2.0) -> dict[str, Any]:
    start = time.time()
    try:
        with socket.create_connection((host, port), timeout):
            return {"reachable": True, "ms": round((time.time() - start) * 1000), "at": time.time()}
    except OSError as exc:
        return {"reachable": False, "reason": type(exc).__name__, "at": time.time()}
