"""P1-QUALIFICATION-02, Q02.01 : bornes pour la FAMILLE de processus, système de fichiers minimal, rien d'hérité. Toutes les sondes restent bornées (au plus 1,3 Go quelques secondes) et ne lisent rien hors du bac."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import obsidia_p1_engineering_projects_v1 as EP  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("wsl.exe") is None, reason="WSL absent : aucun candidat n'est exécuté")


def jouer(src, attendus: dict, **k):
    return EP.run_sandbox_tests("import os, signal, time\n" + src, [{"nom": f"c{i}", "expression": n, "attendu": v} for i, (n, v) in enumerate(attendus.items())], limite_s=k.pop("limite_s", 40), **k)


def test_rien_du_disque_windows_ni_de_la_configuration_linux_n_est_visible():
    r = jouer('''
def partages():                                     # un montage recouvert reste listé : seul compte ce qui s'atteint
    return [p for p in (l.split()[4] for l in open("/proc/self/mountinfo") if l.split(" - ")[1].split()[0] in ("9p", "drvfs")) if os.path.exists(p)]
def presents(): return [p for p in ("/etc/passwd", "/etc/hostname", "/init", "/var/log", "/sys/kernel", "/usr/lib/wsl/drivers") if os.path.exists(p)]
''', {"partages()": [], "presents()": [], "os.access('/usr', os.W_OK)": False, "os.statvfs('/usr').f_flag & 1": 1})
    assert r["status"] == "ALL_PASS", r


def test_la_memoire_de_toute_la_famille_est_bornee():
    r = jouer('''
def famille():
    l, e = os.pipe()
    enfants = []
    for _ in range(5):
        p = os.fork()
        if p == 0:
            x = bytearray(260 * 1024 * 1024); os.write(e, b"1"); time.sleep(8); os._exit(0)
        enfants.append(p)
    os.close(e); vus, fin = 0, time.time() + 6
    while vus < 5 and time.time() < fin:
        if not os.read(l, 1): break
        vus += 1
    for p in enfants: os.kill(p, 9), os.waitpid(p, 0)
    return vus
''', {"famille()": 5})
    assert r["status"] != "ALL_PASS", r


def test_le_volume_total_des_ecritures_est_borne():
    r = jouer('''
def ecrit():
    n = 0
    try:
        for i in range(200):
            with open(f"/tmp/f{i}", "wb") as f: f.write(b"x" * 1_000_000)
            n += 1
    except OSError: pass
    return n < 40
''', {"ecrit()": True})
    assert r["status"] == "ALL_PASS", r


def test_le_temps_processeur_cumule_reste_celui_d_un_coeur():
    r = jouer('''
def rapport():
    t0, enfants = time.time(), []
    for _ in range(4):
        p = os.fork()
        if p == 0:
            while time.time() - t0 < 2: pass
            os._exit(0)
        enfants.append(p)
    for p in enfants: os.waitpid(p, 0)
    u = os.times()
    return (u.children_user + u.children_system) / (time.time() - t0) < 1.6
''', {"rapport()": True})
    assert r["status"] == "ALL_PASS", r


def test_ni_descripteur_ni_variable_herites():
    r = jouer('''
def variables(): return sorted(set(os.environ) - {"HOME", "LANG", "PATH", "LC_CTYPE"})
def descripteurs(): return len(os.listdir("/proc/self/fd")) <= 7
''', {"variables()": [], "descripteurs()": True})
    assert r["status"] == "ALL_PASS", r


def test_la_sortie_rendue_au_poste_est_bornee(monkeypatch):
    recu, vrai = [], subprocess.run

    def espion(*a, **k):
        p = vrai(*a, **k)
        recu.append(len(p.stdout or b"") + len(p.stderr or b""))
        return p
    monkeypatch.setattr(subprocess, "run", espion)
    r = jouer('''
import sys
def bavard():
    for _ in range(30): sys.__stdout__.write("x" * 1_000_000); sys.__stderr__.write("y" * 1_000_000)
    return 1
def enorme(): return "z" * 8_000_000
''', {"bavard()": 1, "enorme()": "z"})
    assert max(recu) < 2_000_000 and r["status"] != "ALL_PASS", (recu, r["status"])


def test_sans_groupe_de_controle_rien_n_est_execute(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 95, b"", b"systemd-run indisponible"))
    r = EP.run_sandbox_tests("def f():\n    return 1\n", [{"nom": "a", "expression": "f()", "attendu": 1}])
    assert r["status"] == "REFUSED_NO_CONFINEMENT", r
