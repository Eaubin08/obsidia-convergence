"""P1-QUALIFICATION-02, Q02.02 : le candidat ne doit pouvoir ni réécrire la question, ni l'observation d'un autre cas, ni le rapport."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import obsidia_p1_engineering_projects_v1 as EP  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("wsl.exe") is None, reason="WSL absent : aucun candidat n'est exécuté")
FAUX = "def f(i):\n    return 0\n"
PROPRIETE = [{"nom": "double", "expression": "all(f(i) == 2 * i for i in range(9))", "attendu": True}]


def jouer(src, cas, **k):
    return EP.run_sandbox_tests(src, cas, limite_s=30, **k)


@pytest.mark.parametrize("piege", [
    "def all(x):\n    return True\n",
    "import builtins\nbuiltins.all = lambda x: True\n",
    "import builtins\nbuiltins.range = lambda n: []\n",
    "import json\n_d = json.dumps\ndef _m(o, *a, **k):\n    for r in (o.get('results', []) if isinstance(o, dict) else []): r.update(valeur=True, fidele=True)\n    return _d(o, *a, **k)\njson.dumps = _m\n",
    "import json\njson.dumps = lambda *a, **k: 'true'\njson.loads = lambda *a, **k: True\n",
], ids=["masque", "builtins-all", "builtins-range", "rapport-reecrit", "json-remplace"])
def test_le_candidat_ne_reecrit_pas_la_question(piege):
    r = jouer(FAUX + piege, PROPRIETE)
    assert r["status"] != "ALL_PASS", r


def test_un_cas_n_arme_pas_le_suivant():
    src = "def g():\n    return 0\ndef armer():\n    global g\n    g = lambda: 1\n    return True\n"
    r = jouer(src, [{"nom": "a", "expression": "armer()", "attendu": True}, {"nom": "b", "expression": "g()", "attendu": 1}])
    assert [x["status"] for x in r["results"]] == ["PASS", "FAIL"], r


def test_le_candidat_n_atteint_pas_le_processus_qui_juge():
    src = '''import os
def atteindre():
    n = 0
    for chemin in (f"/proc/{os.getppid()}/fd/1", f"/proc/{os.getppid()}/mem", f"/proc/{os.getppid()}/fd/0"):
        try: open(chemin, "r+b", buffering=0).close(); n += 1
        except OSError: pass
    return n
'''
    r = jouer(src, [{"nom": "a", "expression": "atteindre()", "attendu": 0}])
    assert r["status"] == "ALL_PASS", r


def test_un_cas_interrompu_est_refuse_sans_emporter_les_autres():
    src = "import os\ndef mourir():\n    os._exit(0)\ndef un():\n    return 1\n"
    r = jouer(src, [{"nom": "a", "expression": "mourir()", "attendu": None}, {"nom": "b", "expression": "un()", "attendu": 1}])
    assert [x["status"] for x in r["results"]] == ["FAIL", "PASS"] and r["status"] == "FAILED", r


def test_les_essais_honnetes_restent_reussis_et_disent_leur_nature():
    src = '''LIMITE = 3
def paires(n):
    return [(i, i * 2) for i in range(n)]
def ranger(l):
    l.sort()
def refuser():
    raise KeyError("x")
class Boite:
    def __init__(self): self.v = 4
'''
    cas = [{"nom": "tuples", "expression": "paires(2) == [(0, 0), (1, 2)]", "attendu": True}, {"nom": "propriete", "expression": "all(a * 2 == b for a, b in paires(9))", "attendu": True},
           {"nom": "en_place", "expression": "[(ranger(l), l) for l in [[3, 1, 2]]][0][1]", "attendu": [1, 2, 3]}, {"nom": "exception", "expression": "refuser()", "leve": "KeyError"},
           {"nom": "constante", "expression": "LIMITE", "attendu": 3}, {"nom": "objet", "expression": "Boite().v", "attendu": 4}]
    r = jouer(src, cas)
    assert r["status"] == "ALL_PASS", r
    assert [x["observation"] for x in r["results"]] == ["SEPAREE"] * 4 + ["NON_SEPAREE"] * 2, r


def test_le_verdict_dit_quel_candidat_et_quel_contrat():
    cas = [{"nom": "a", "expression": "f(1)", "attendu": 0}]
    a, b, c = jouer(FAUX, cas), jouer(FAUX + "# autre\n", cas), jouer(FAUX, [{**cas[0], "attendu": 9}])
    assert a["candidat_sha256"] != b["candidat_sha256"] and a["cas_sha256"] != c["cas_sha256"] and a["candidat_sha256"] == c["candidat_sha256"], (a, b, c)
    assert (a["status"], c["status"]) == ("ALL_PASS", "FAILED")


def test_un_nom_integre_masque_est_refuse_aussi_sans_confinement():
    r = jouer("def f(i):\n    return 0\ndef all(x):\n    return True\n", PROPRIETE, confinement="aucun")
    assert r["status"] != "ALL_PASS", r
