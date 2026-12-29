"""P1-RECEPTION-ET-TRANSITION-01 : essais différentiels du lot R02 (NON_SEPAREE, reprise propre des places de session, limite TasksMax bornée)."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import obsidia_p1_engineering_projects_v1 as EP  # noqa: E402
from test_p1_functional01_service_v1 import A, L, S, b  # noqa: F401


@pytest.mark.skipif(shutil.which("wsl.exe") is None, reason="WSL absent : aucun candidat n'est exécuté")
def test_candidat_inconnu_refuse_sur_non_separee():
    src = "LIMITE = 3\ndef f(x):\n    return x + 1\n"
    r_mix = EP.run_sandbox_tests(
        src,
        [{"nom": "fn", "expression": "f(2)", "attendu": 3}, {"nom": "const", "expression": "LIMITE", "attendu": 3}],
        limite_s=30,
        exiger_separee=True,
    )
    assert r_mix["status"] == "QUALIFICATION_LIMITEE_NON_SEPAREE", r_mix
    assert r_mix["observation_separee_uniquement"] is False
    assert r_mix["cas_non_separes"] == ["const"]

    r_sep = EP.run_sandbox_tests(src, [{"nom": "fn", "expression": "f(2)", "attendu": 3}], limite_s=30, exiger_separee=True)
    assert r_sep["status"] == "ALL_PASS", r_sep
    assert r_sep["observation_separee_uniquement"] is True
    assert r_sep["cas_non_separes"] == []


def test_fermeture_propre_libere_places_session_sans_toucher_autres_instances(b):
    b.s.fixer_quotas(A, sessions=2)
    lab = L.Laboratoire(b.s)
    s1 = lab.session(A, "actor:ada")
    autre = S.Service(b.s.dossier, magasin=b.s.magasin.chemin, horloge=b.s.horloge)
    s2 = autre.ouvrir_session(lab.preuve(A, "actor:ada", autre.defi()["defi"]))["session"]
    with pytest.raises(S.Refus) as exc:
        lab.session(A, "actor:ada")
    assert exc.value.code == "QUOTA_DEPASSE:sessions"

    # L'arrêt propre de b.s libère s1, sans toucher s2 (détenue par autre) ni perdre le journal
    avant_journal = b.s.espace(A, "actor:ada").longueur_journal()
    assert b.s.fermer() == 1
    assert b.s.espace(A, "actor:ada").longueur_journal() == avant_journal
    # autre détient encore 1 place : une seule nouvelle session est possible, pas deux
    redemarre = S.Service(b.s.dossier, magasin=b.s.magasin.chemin, horloge=b.s.horloge)
    assert redemarre.ouvrir_session(lab.preuve(A, "actor:ada", redemarre.defi()["defi"]))["session"]
    with pytest.raises(S.Refus) as exc2:
        redemarre.ouvrir_session(lab.preuve(A, "actor:ada", redemarre.defi()["defi"]))
    assert exc2.value.code == "QUOTA_DEPASSE:sessions"
    assert autre.appelant(s2).acteur == "actor:ada"


@pytest.mark.skipif(shutil.which("wsl.exe") is None, reason="WSL absent : aucun candidat n'est exécuté")
def test_limite_taches_cgroup_est_eprouvee_avec_charge_faible():
    src = """import os, time
def essaimer():
    enfants = []
    for _ in range(120):
        try:
            p = os.fork()
        except OSError:
            break
        if p == 0:
            time.sleep(0.4)
            os._exit(0)
        enfants.append(p)
    for p in enfants:
        try:
            os.waitpid(p, 0)
        except OSError:
            pass
    return len(enfants)
"""
    r = EP.run_sandbox_tests(src, [{"nom": "taches", "expression": "essaimer() < 96", "attendu": True}], limite_s=20)
    assert r["status"] == "ALL_PASS", r
