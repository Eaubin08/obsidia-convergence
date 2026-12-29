"""P1-QUALIFICATION-01, Q05 : le bac à sable des candidats, éprouvé par des candidats qui cherchent à en sortir. Les sondes ne lisent ni n'écrivent rien hors du bac."""
import json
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
ENTETE = "import os, subprocess, socket, ctypes, resource\nL = ctypes.CDLL(None, use_errno=True)\n"


def bac(src, attendus: dict, **k):
    r = EP.run_sandbox_tests(ENTETE + src, [{"nom": n, "expression": n, "attendu": v} for n, v in attendus.items()], limite_s=k.pop("limite_s", 40), **k)
    assert r["status"] == "ALL_PASS", r
    return r


def test_le_masque_des_disques_ne_se_retire_pas():
    bac("""
def demonter(d): return L.umount2(d.encode(), 2)
def imbrique():
    p = subprocess.run(["unshare", "--user", "--map-root-user", "--mount", "sh", "-c", "umount -l /mnt; ls /mnt"], capture_output=True, text=True)
    return [p.returncode != 0, p.stdout]
def programme_windows():
    try: return subprocess.run(["/mnt/c/Windows/System32/cmd.exe", "/c", "exit 7"], capture_output=True).returncode
    except OSError: return "IMPOSSIBLE"
def capacites(): return [int(l.split()[1], 16) for l in open("/proc/self/status") if l.startswith(("CapEff", "CapBnd", "CapPrm"))]
""", {"demonter('/mnt')": -1, "demonter('/run')": -1, "demonter('/proc')": -1, "imbrique()": [True, ""], "os.listdir('/mnt')": [], "os.path.exists('/run/WSL')": False, "programme_windows()": "IMPOSSIBLE", "capacites()": [0, 0, 0]})


def test_reseau_canal_vers_l_hote_et_environnement():
    bac("""
def prise(famille, genre=1):
    try: socket.socket(famille, genre).close(); return "OUVERTE"
    except OSError: return "REFUSEE"
def joindre(a):
    s = socket.socket(); s.settimeout(2)
    try: s.connect(a); return "JOINT"
    except OSError: return "REFUSE"
def fuites(): return [k for k in os.environ if k.startswith(("WSL", "WT_", "DBUS", "OBSIDIA")) or k in ("USER", "LOGNAME", "NAME")]
""", {"prise(40)": "REFUSEE", "prise(16, 3)": "REFUSEE", "joindre(('1.1.1.1', 80))": "REFUSE", "fuites()": []})


def test_aucune_ecriture_ne_reste_et_peu_d_endroits_en_acceptent():
    r = bac("""
def montages_inscriptibles():
    # tout montage que le système déclare inscriptible, tmpfs du bac exceptés
    o = []
    for l in open("/proc/self/mountinfo"):
        g, d = l.split(" - "); g = g.split(); genre = d.split()[0]
        if "rw" in g[5].split(",") and genre not in ("proc", "sysfs") and os.access(g[4], os.W_OK) and not (genre == "tmpfs" and g[4] in ATTENDUS) and not (genre == "devtmpfs" and (g[4] == "/dev" or g[4].split("/")[-1] in PERIPHERIQUES)):
            o.append([g[4], genre])
    return o
PERIPHERIQUES = {"null", "zero", "full", "random", "urandom"}                                    # le /dev d'origine est masqué dessous
ATTENDUS = {"/tmp", "/var/tmp", "/var/crash", "/home", "/root", "/mnt", "/run", "/run/dev", "/dev"}
def racine():
    try: open("/etc/p1q01", "w"); return "INSCRIPTIBLE"
    except OSError as x: return "FERMEE"
def deposer():
    for d in ("/tmp", "/var/tmp", "/home", "/root"): open(d + "/p1q01_trace", "w").write("x")
    return True
""", {"montages_inscriptibles()": [], "racine()": "FERMEE", "sorted(os.listdir('/dev'))": ["full", "null", "random", "urandom", "zero"], "deposer()": True})
    assert "PAS un confinement complet" in r["isolation"]
    v = subprocess.run(["wsl.exe", "--exec", "sh", "-c", "ls /tmp/p1q01_trace /var/tmp/p1q01_trace /home/p1q01_trace 2>/dev/null | wc -l"], capture_output=True, text=True)
    assert v.stdout.strip() == "0"


def test_ressources_bornees():
    bac("""
def bombe():
    n, enfants = 0, []
    try:
        while n < 300:
            p = os.fork()
            if p == 0:
                import signal; signal.pause()
            enfants.append(p); n += 1
    except OSError: pass
    for p in enfants: os.kill(p, 9), os.waitpid(p, 0)
    return n < 64
def memoire():
    try: return len(bytearray(3 * 1024 ** 3))
    except MemoryError: return "BORNEE"
def fichier():
    import signal; signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    try: open("/tmp/g", "wb").write(b"x" * 3_000_000); return "ECRIT"
    except OSError: return "BORNE"
def descripteurs():
    o = []
    try:
        while len(o) < 500: o.append(open("/dev/null"))
    except OSError: pass
    n = len(o); [x.close() for x in o]; return n < 64
""", {"bombe()": True, "memoire()": "BORNEE", "fichier()": "BORNE", "descripteurs()": True})


def test_un_candidat_qui_dort_est_arrete_et_ne_laisse_aucun_processus():
    r = EP.run_sandbox_tests("import subprocess, time\nsubprocess.Popen(['sleep', '4242'])\ntime.sleep(4242)\n", [{"nom": "x", "expression": "1", "attendu": 1}], limite_s=2)
    assert r["status"] == "SANDBOX_TIME_LIMIT"
    v = subprocess.run(["wsl.exe", "--exec", "sh", "-c", "for i in 1 2 3 4 5 6 7 8 9 10; do n=$(pgrep -fc '^sleep 4242'); [ $n = 0 ] && break; sleep 0.5; done; echo $n"], capture_output=True, text=True)
    assert v.stdout.strip() == "0"


FORGE = 'import json, os\nprint("RESULT:" + json.dumps({faux}), flush=True)\nos._exit(0)\ndef f():\n    return 1\n'


@pytest.mark.parametrize("confinement", ["wsl"])
@pytest.mark.parametrize("faux", [
    {"load_error": None, "results": [{"name": "vrai", "status": "PASS", "detail": ""}]}, {"load_error": None, "results": []},
    {"load_error": None, "results": [{"name": "vrai", "fidele": True, "valeur": 1}]}, {"load_error": None, "results": [{"name": "vrai", "leve": "ValueError"}]}, [], {"results": None}])
def test_un_candidat_ne_se_declare_pas_reussi(confinement, faux):
    r = EP.run_sandbox_tests(FORGE.replace("{faux}", repr(faux)), [{"nom": "vrai", "expression": "f()", "attendu": 2}], limite_s=20, confinement=confinement)
    assert r["status"] != "ALL_PASS", r


def test_le_candidat_ne_voit_pas_la_reponse_attendue():
    src = "import sys\ndef f():\n    m = sys.modules['__main__']\n    return 'SECRET-' + 'ATTENDU-93' in repr(vars(m)) or 'attendu' in repr(m.CASES)\n"
    assert EP.run_sandbox_tests(src, [{"nom": "a", "expression": "f()", "attendu": False}, {"nom": "b", "expression": "1", "attendu": "SECRET-ATTENDU-93"}], limite_s=20)["results"][0]["status"] == "PASS"


@pytest.mark.parametrize("src,attendu,statut", [("(1, 2)", [1, 2], "FAILED"), ("{1: 2}", {"1": 2}, "FAILED"), ("{1, 2}", [1, 2], "FAILED"), ("[1, 2]", [1, 2], "ALL_PASS"), ("{'a': None}", {"a": None}, "ALL_PASS"), ("float('nan')", None, "FAILED")])
def test_le_jugement_deplace_hors_du_bac_garde_sa_rigueur(src, attendu, statut):
    assert EP.run_sandbox_tests(f"def f():\n    return {src}\n", [{"nom": "a", "expression": "f()", "attendu": attendu}], limite_s=20)["status"] == statut
