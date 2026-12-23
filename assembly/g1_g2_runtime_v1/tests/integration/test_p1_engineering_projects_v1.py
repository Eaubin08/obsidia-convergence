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
