"""F9 : projets de construction/réparation (contrat BUILD09 natif + Obsidure natif) pilotés depuis la CLI. Tout est candidat, rien n'est appliqué."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import obsidia_p1_functions_cli_v1 as F  # noqa: E402
import obsidia_p1_engineering_projects_v1 as EP  # noqa: E402

MANDAT = {"mandate_id": "m", "allowed_operations": ["CONSTRUCT", "REPAIR"], "allowed_formats": ["PYTHON_SOURCE"], "rights": ["READ", "BUILD_CANDIDATE"],
          "expires_at": "2099-01-01T00:00:00+00:00"}
CIBLE = "periphery/agents/p1_lab_resume.py"


def run(base, *a):
    return F.main(["--base", str(base), *a])


def _projet(tmp_path, nom="p"):
    assert run(tmp_path, "projet", "creer", nom, "--objectif", "Construire", "--operation", "CONSTRUCT", "--sources", CIBLE, "--protegees", "sigma/guard.py", "--fonctions", "resume") == 0


def test_f9_create_revise_compare_lineage_and_forbidden_effect_refused(tmp_path):
    _projet(tmp_path)
    assert run(tmp_path, "projet", "creer", "p", "--objectif", "x", "--operation", "CONSTRUCT", "--sources", CIBLE) == 2          # existe déjà
    assert run(tmp_path, "projet", "modifier", "p", "--objectif", "Construire borné", "--ajouter-source", "periphery/agents/autre.py") == 0
    assert run(tmp_path, "projet", "modifier", "p") == 2                                                                           # rien à modifier
    assert run(tmp_path, "projet", "modifier", "p", "--ajouter-effet", "AUTO_APPLY") == 2                                          # effet interdit : échec fermé natif
    assert run(tmp_path, "projet", "modifier", "p", "--operation", "NOUVELLE_OP") == 2                                             # opération inconnue
    assert run(tmp_path, "projet", "comparer", "p", "--v1", "1", "--v2", "2") == 0
    assert run(tmp_path, "projet", "comparer", "p", "--v1", "1", "--v2", "9") == 2
    assert run(tmp_path, "projet", "voir", "p", "--version", "1") == 0
    c1, c2 = EP.load(tmp_path, "p", 1), EP.load(tmp_path, "p", 2)
    assert c2["parent_contract_sha256"] == c1["contract_sha256"] and c2["revision"] == 2


def test_f9_assignment_is_candidate_bound_to_version_and_never_authorizes(tmp_path):
    _projet(tmp_path)
    org = tmp_path / "org.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    assert run(tmp_path, "projet", "affecter", "p", "--executant", "actor:inconnu", "--organisation", str(org)) == 2
    assert run(tmp_path, "projet", "affecter", "p", "--executant", "actor:lin", "--organisation", str(org)) == 0
    assert EP.assignments(tmp_path, "p")[0]["valide_pour_version_courante"] is True
    assert run(tmp_path, "projet", "modifier", "p", "--objectif", "Changé") == 0
    a = EP.assignments(tmp_path, "p")[0]
    assert a["valide_pour_version_courante"] is False and a["statut"] == "CANDIDAT_DECLARE_NON_AUTORISANT"      # à revalider
    r = EP.assign(tmp_path, "p", executant="actor:lin", organisation=json.loads(org.read_text(encoding="utf-8")))
    assert r["execution_authorized"] is False and r["action_ticket_issued"] is False


def test_f9_mandate_and_capability_checks_refuse_and_preconditions_stay_hold(tmp_path, capsys):
    _projet(tmp_path)
    m = tmp_path / "m.json"
    assert run(tmp_path, "projet", "verifier", "p") == 2                                                                           # mandat absent
    for patch, motif in (({"expires_at": "2000-01-01T00:00:00+00:00"}, "MANDAT_EXPIRE"), ({"allowed_operations": ["REPAIR"]}, "OPERATION_HORS_MANDAT"),
                         ({"allowed_formats": []}, "CAPACITE"), ({"rights": ["READ"]}, "DROITS_INSUFFISANTS")):
        m.write_text(json.dumps({**MANDAT, **patch}), encoding="utf-8")
        capsys.readouterr()
        assert run(tmp_path, "projet", "verifier", "p", "--mandat", str(m)) == 2
        assert motif in capsys.readouterr().out
    m.write_text(json.dumps(MANDAT), encoding="utf-8")
    capsys.readouterr()
    assert run(tmp_path, "projet", "verifier", "p", "--mandat", str(m)) == 0
    sortie = capsys.readouterr().out
    assert "HOLD_MEASUREMENT_NOT_AUTHENTICATED" in sortie and "HOLD_EXACT_AUTHORIZATION_ABSENT" in sortie and "HOLD_CANONICAL_RECEIPT_ABSENT" in sortie
    v = EP.verify(tmp_path, "p", MANDAT)
    assert v["execution_authorized"] is False and v["authority"] == "NON_SOVEREIGN"


def test_f9_prepare_uses_native_obsidure_in_memory_and_refuses_out_of_scope(tmp_path):
    _projet(tmp_path)
    ok = tmp_path / "ok.py"
    ok.write_text("def resume(items):\n    return {'n': len(items)}\n", encoding="utf-8")
    assert run(tmp_path, "projet", "preparer", "p", "--cible", CIBLE, "--source-fichier", str(ok)) == 0
    prep = json.loads((tmp_path / "projets" / "p" / "preparation_001.json").read_text(encoding="utf-8"))
    assert prep["applied"] is False and prep["execution_authorized"] is False and prep["patch_check"]["applied"] is False
    assert prep["obsidure_proposal_status"] == "REPAIR_PROPOSAL_READY" and prep["qualification"]["independent_validation"] == "NOT_DEMONSTRATED"
    assert not (ROOT.parents[1] / CIBLE).exists()                                                       # rien n'a été écrit dans le dépôt
    assert run(tmp_path, "projet", "preparer", "p", "--cible", "periphery/agents/autre.py", "--source-fichier", str(ok)) == 2    # hors sources autorisées
    bad = tmp_path / "bad.py"
    bad.write_text("def resume(:\n", encoding="utf-8")
    assert run(tmp_path, "projet", "preparer", "p", "--cible", CIBLE, "--source-fichier", str(bad)) == 2          # syntaxe invalide
    assert run(tmp_path, "projet", "creer", "q", "--objectif", "x", "--operation", "CONSTRUCT", "--sources", "sigma/guard.py") == 0
    assert run(tmp_path, "projet", "preparer", "q", "--cible", "sigma/guard.py", "--source-fichier", str(ok)) == 2    # préfixe interdit (moteur souverain)
    assert run(tmp_path, "projet", "creer", "r", "--objectif", "x", "--operation", "CONSTRUCT", "--sources", CIBLE, "--protegees", CIBLE) == 0
    assert run(tmp_path, "projet", "preparer", "r", "--cible", CIBLE, "--source-fichier", str(ok)) == 2               # cible protégée


def test_f9_conservation_loss_is_a_technical_hold(tmp_path):
    assert run(tmp_path, "projet", "creer", "c", "--objectif", "x", "--operation", "REPAIR", "--sources", CIBLE, "--preserver", "fonction_historique") == 0
    src = tmp_path / "s.py"
    src.write_text("def autre():\n    return 1\n", encoding="utf-8")
    r = EP.prepare(tmp_path, "c", cible=CIBLE, source=src.read_text(encoding="utf-8"))
    assert r["qualification"] == "TECHNICAL_HOLD" and "CONSERVATION_NOT_PASSED" in r["reasons"]       # fonction à préserver absente : refus


def test_f9_history_tampering_is_detected(tmp_path):
    _projet(tmp_path)
    assert run(tmp_path, "projet", "modifier", "p", "--objectif", "v2") == 0
    assert EP.verify_history(tmp_path, "p") == [] and run(tmp_path, "projet", "resultats", "p") == 0
    f = tmp_path / "projets" / "p" / "contrat_v001.json"
    d = json.loads(f.read_text(encoding="utf-8")); d["objective"] = "falsifié"
    f.write_text(json.dumps(d), encoding="utf-8")
    assert EP.verify_history(tmp_path, "p") != [] and run(tmp_path, "projet", "resultats", "p") == 2


# ── Achèvement : tests FONCTIONNELS d'un candidat dans un bac à sable isolé (BUILD09 : les cas étaient exécutés par un script de démonstration) ──
def _src(tmp_path, nom, texte):
    p = tmp_path / nom
    p.write_text(texte, encoding="utf-8")
    return str(p)


def _cas(tmp_path, cas):
    p = tmp_path / "cas.json"
    p.write_text(json.dumps(cas), encoding="utf-8")
    return str(p)


def test_sandbox_functional_tests_qualify_a_created_candidate_and_a_failing_case_holds_it(tmp_path):
    _projet(tmp_path)
    src = _src(tmp_path, "s.py", "def resume(items):\n    return {'count': len(items)}\n")
    bons = _cas(tmp_path, [{"nom": "vide", "expression": "resume([])", "attendu": {"count": 0}}, {"nom": "deux", "expression": "resume([1,2])", "attendu": {"count": 2}},
                           {"nom": "erreur", "expression": "resume(None)", "leve": "TypeError"}])
    assert run(tmp_path, "projet", "preparer", "p", "--cible", CIBLE, "--source-fichier", src, "--tests", bons) == 0
    r = EP.results(tmp_path, "p")
    assert r["derniere_qualification"] == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW"
    mauvais = _cas(tmp_path, [{"nom": "faux", "expression": "resume([1])", "attendu": {"count": 2}}])
    assert run(tmp_path, "projet", "preparer", "p", "--cible", CIBLE, "--source-fichier", src, "--tests", mauvais) == 2
    assert EP.results(tmp_path, "p")["derniere_qualification"] == "TECHNICAL_HOLD"
    d = next((tmp_path / "projets" / "p").glob("preparation_002.json")) if (tmp_path / "projets" / "p").exists() else None
    assert run(tmp_path, "projet", "preparer", "p", "--cible", CIBLE, "--source-fichier", src) == 0           # sans cas : seule la syntaxe est qualifiée, et c'est annoncé


def test_sandbox_adaptation_and_repair_use_the_native_executor_and_preserve_protected_functions(tmp_path):
    assert run(tmp_path, "projet", "creer", "r", "--objectif", "Réparer", "--operation", "REPAIR", "--sources", CIBLE, "--protegees", "sigma/guard.py", "--fonctions", "clamp,stable_identity") == 0
    actuelle = _src(tmp_path, "a.py", "def clamp(v):\n    return max(0, v - 1)\n\ndef stable_identity(x):\n    return x\n")
    frag = _src(tmp_path, "f.py", "def clamp(v):\n    return max(0, v)\n")
    cas = _cas(tmp_path, [{"nom": "off_by_one", "expression": "clamp(2)", "attendu": 2}, {"nom": "negatif", "expression": "clamp(-3)", "attendu": 0},
                          {"nom": "identite", "expression": "stable_identity('x')", "attendu": "x"}])
    assert run(tmp_path, "projet", "preparer", "r", "--cible", CIBLE, "--source-fichier", frag, "--operation", "modifier-fonction", "--fonction", "clamp", "--source-actuelle", actuelle, "--tests", cas) == 0
    assert EP.results(tmp_path, "r")["derniere_qualification"] == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW"
    assert "def clamp(v):\n    return max(0, v - 1)" in Path(actuelle).read_text(encoding="utf-8")                       # la source d'origine n'est pas modifiée
    ajout = _src(tmp_path, "g.py", "def label(v):\n    return f'item:{v}'\n")
    assert run(tmp_path, "projet", "preparer", "r", "--cible", CIBLE, "--source-fichier", ajout, "--operation", "ajouter-fonction", "--source-actuelle", actuelle,
               "--tests", _cas(tmp_path, [{"nom": "label", "expression": "label('a')", "attendu": "item:a"}, {"nom": "ancien", "expression": "stable_identity(1)", "attendu": 1}])) == 0
    assert run(tmp_path, "projet", "preparer", "r", "--cible", CIBLE, "--source-fichier", frag, "--operation", "modifier-fonction", "--source-actuelle", actuelle) == 2    # fonction requise
    assert run(tmp_path, "projet", "preparer", "r", "--cible", CIBLE, "--source-fichier", frag, "--operation", "ajouter-fonction") == 2                                  # source actuelle requise


def test_sandbox_is_confined_by_default_hides_windows_drives_and_network_and_refuses_without_confinement(tmp_path, monkeypatch):
    """Un candidat n'est JAMAIS exécuté sans confinement par défaut. Confinement = mécanisme déjà présent (unshare utilisateur/montage/PID/réseau + prlimit sous WSL) + /mnt vidé."""
    import shutil
    code = ("def mnt():\n    import os\n    return os.listdir('/mnt')\n"
            "def net():\n    import socket\n    s = socket.socket(); s.settimeout(2)\n    try:\n        s.connect(('1.1.1.1', 80)); return 'CONNECTE'\n    except OSError:\n        return 'REFUSE'\n"
            "def pid():\n    import os\n    return os.getpid()\n")
    r = EP.run_sandbox_tests(code, [{"nom": "mnt_vide", "expression": "mnt()", "attendu": []}, {"nom": "reseau_coupe", "expression": "net()", "attendu": "REFUSE"}, {"nom": "pid_isole", "expression": "pid() < 10", "attendu": True}])
    assert r["status"] == "ALL_PASS", r
    assert "PAS un confinement complet" in r["isolation"]                                                       # la limite est annoncée
    boucle = EP.run_sandbox_tests("while True:\n    pass\n", [{"nom": "x", "expression": "1", "attendu": 1}], limite_s=2)
    assert boucle["status"] in ("SANDBOX_TIME_LIMIT", "SANDBOX_NO_RESULT")
    assert EP.run_sandbox_tests("def f(:\n", [{"nom": "x", "expression": "1", "attendu": 1}])["status"] in ("FAILED", "SANDBOX_NO_RESULT")
    assert EP.run_sandbox_tests("x=1", [{"nom": "mal formé"}])["status"] == "CASES_INVALID"
    monkeypatch.setattr(shutil, "which", lambda *_a, **_k: None)                                                 # WSL absent : refus, jamais d'exécution
    assert EP.run_sandbox_tests("def f():\n    return 1\n", [{"nom": "x", "expression": "f()", "attendu": 1}])["status"] == "REFUSED_NO_CONFINEMENT"


def test_without_confinement_executes_pure_computation_only_and_refuses_any_arbitrary_candidate(tmp_path):
    """--sans-confinement n'ouvre PAS l'exécution de candidats arbitraires : liste blanche de calcul pur, fonctions intégrées restreintes, refus de tout le reste."""
    pur = "def resume(items):\n    return {'count': len(items), 'somme': sum([x * 2 for x in items if x > 0])}\n"
    ok = EP.run_sandbox_tests(pur, [{"nom": "a", "expression": "resume([1, -2, 3])", "attendu": {"count": 3, "somme": 8}}, {"nom": "b", "expression": "resume(None)", "leve": "TypeError"}], confinement="aucun")
    assert ok["status"] == "ALL_PASS" and "code arbitraire REFUSÉ" in ok["isolation"]
    interdits = {"import": "import os\ndef f():\n    return 1\n", "open": "def f():\n    return open('x').read()\n", "dunder": "def f():\n    return ().__class__\n",
                 "while": "def f():\n    while True:\n        pass\n", "classe": "class A:\n    pass\n", "eval": "def f():\n    return eval('1')\n", "getattr": "def f():\n    return getattr(1, 'real')\n",
                 "methode": "def f(x):\n    return x.system('dir')\n", "decorateur": "@property\ndef f():\n    return 1\n", "with": "def f(x):\n    with x:\n        pass\n",
                 "try": "def f():\n    try:\n        return 1\n    except Exception:\n        return 2\n", "global": "def f():\n    global g\n", "souligne": "def _f():\n    return 1\n"}
    for nom, code in interdits.items():
        r = EP.run_sandbox_tests(code, [{"nom": "x", "expression": "1", "attendu": 1}], confinement="aucun")
        assert r["status"] == "REFUSED_STATIC_SCREEN", nom                                                         # refusé AVANT toute exécution
    r = EP.run_sandbox_tests("def f():\n    return 1\n", [{"nom": "x", "expression": "__import__('os').getcwd()", "attendu": 1}], confinement="aucun")
    assert r["status"] == "REFUSED_STATIC_SCREEN"                                                                   # les expressions de test sont filtrées aussi
    assert EP.run_sandbox_tests("x=1", [{"nom": "x", "expression": "1", "attendu": 1}], confinement="inconnu")["status"] == "REFUSED"
    assert not list(Path(__import__("tempfile").gettempdir()).glob("p1sbx_*"))                                    # dossier jetable supprimé


def test_cli_refuses_an_unconfined_run_unless_the_user_asks_for_it_explicitly(tmp_path, monkeypatch):
    import shutil
    _projet(tmp_path)
    src = _src(tmp_path, "s.py", "def resume(items):\n    return {'count': len(items)}\n")
    cas = _cas(tmp_path, [{"nom": "vide", "expression": "resume([])", "attendu": {"count": 0}}])
    monkeypatch.setattr(shutil, "which", lambda *_a, **_k: None)
    assert run(tmp_path, "projet", "preparer", "p", "--cible", CIBLE, "--source-fichier", src, "--tests", cas) == 2           # pas de WSL : rien n'est exécuté
    assert EP.results(tmp_path, "p")["derniere_qualification"] == "TECHNICAL_HOLD"
    assert run(tmp_path, "projet", "preparer", "p", "--cible", CIBLE, "--source-fichier", src, "--tests", cas, "--sans-confinement") == 0   # choix explicite de l'utilisateur


def test_confined_candidate_cannot_persist_files_in_the_linux_side(tmp_path):
    """Sonde réelle du 24/12 : sans tmpfs, une écriture dans /tmp WSL survivait au confinement. Désormais /tmp, /var/tmp, /home, /root et /mnt sont des tmpfs."""
    import shutil, subprocess
    wsl = shutil.which("wsl.exe")
    code = "def ecrire():\n    open('/tmp/p1_probe_test.txt', 'w').write('x')\n    open('/var/tmp/p1_probe_test2.txt', 'w').write('x')\n    return True\n"
    r = EP.run_sandbox_tests(code, [{"nom": "ecrit", "expression": "ecrire()", "attendu": True}])
    assert r["status"] == "ALL_PASS", r
    ls = subprocess.run([wsl, "--exec", "sh", "-c", "ls /tmp/p1_probe_test.txt /var/tmp/p1_probe_test2.txt 2>&1 | grep -c 'No such file'"], capture_output=True, text=True).stdout.strip()
    assert ls == "2"                                                                                          # aucune des deux écritures n'a survécu
