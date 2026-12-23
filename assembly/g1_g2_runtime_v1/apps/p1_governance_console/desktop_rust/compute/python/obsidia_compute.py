"""Contrat ComputeBackend côté Python : même appel pour tous les chantiers, CPU ou GPU. Aucune autorité ; rien n'est écrit dans les sources natives.

    with Compute() as c:
        scores, info = c.scores(requetes, corpus, normalise=True)      # info["device"], info["gpu_ms"], info["fallback"]...
"""
from __future__ import annotations
import json, os, subprocess, tempfile
from pathlib import Path
import numpy as np

EXE = Path(os.environ.get("OBSIDIA_COMPUTE_EXE") or Path(__file__).resolve().parents[1] / "target" / "release" / "obsidia-compute.exe")

class Compute:
    def __init__(self, mode: str = "AUTO", device: str = "", profile: str | None = None):
        self.mode = mode; self.dir = tempfile.TemporaryDirectory(prefix="obsidia_calcul_"); env = {**os.environ, "OBSIDIA_COMPUTE_DEVICE": device}
        if profile: env["OBSIDIA_COMPUTE_PROFILE"] = str(profile)
        self.p = subprocess.Popen([str(EXE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    def __enter__(self): return self
    def __exit__(self, *_): self.p.stdin.close(); self.p.wait(10); self.p.stdout.close(); self.dir.cleanup()
    def call(self, op: str, **k):
        self.p.stdin.write(json.dumps({"op": op, "mode": self.mode, **k}) + "\n"); self.p.stdin.flush(); line = self.p.stdout.readline()
        if not line: raise RuntimeError("MOTEUR_DE_CALCUL_ARRETE")
        r = json.loads(line)
        if not r["ok"]: raise RuntimeError(r["error"])
        return r["result"]
    def _put(self, name, a, t): f = os.path.join(self.dir.name, name); np.ascontiguousarray(a, dtype=t).tofile(f); return f
    def scores(self, a, b, normalise=False, top=0, keep=None, **k):
        """`keep="nom"` : le corpus `b` reste chargé ; aux appels suivants, passer b=None."""
        a = np.atleast_2d(a); b = None if b is None else np.atleast_2d(b); k.update({"keep": keep} if keep else {}); out = os.path.join(self.dir.name, "out")
        if b is not None and a.shape[1] != b.shape[1]: raise ValueError("DIMENSIONS_INVALIDES")
        i = self.call("scores", a=self._put("a", a, "<f4"), **({"b": self._put("b", b, "<f4")} if b is not None else {}), d=int(a.shape[1]), normalise=normalise, top=top, out=out, **k)
        return np.fromfile(out, "<f4").reshape(len(a), -1), i
    def rank(self, ptr, col, iters=60, damping=.85, **k):
        out = os.path.join(self.dir.name, "out"); i = self.call("rank", ptr=self._put("p", ptr, "<u4"), col=self._put("c", col, "<u4"), iters=iters, damping=damping, out=out, **k); return np.fromfile(out, "<f4"), i
    def mask(self, frames, **k):
        """`frames` : images RGBA (f, h, l, 4) en octets."""
        f, h, w, _ = frames.shape; return self.call("mask", px=self._put("m", frames, "u1"), w=w, h=h, frames=f, **k)
