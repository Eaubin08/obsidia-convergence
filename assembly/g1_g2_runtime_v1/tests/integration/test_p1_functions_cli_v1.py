"""Zone « fonctions » de la CLI P1 : F3 traducteurs, F7 workflows, F10 sélection des capacités, C16 mémoire, C19/C20, organisation.
Chaque test appelle les VRAIES fonctions natives dans un dossier de laboratoire jetable ; aucun effet réel."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import obsidia_p1_functions_cli_v1 as F  # noqa: E402

MANDAT = {"mandate_id": "mandat-lab-1", "allowed_formats": ["JSON_TEXT", "CSV_BYTES"], "domains": ["lab-org"],
          "expires_at": "2099-01-01T00:00:00+00:00"}


def run(base, *argv):
    return F.main(["--base", str(base), *argv])


def test_f3_translation_is_structural_readonly_and_persists_proof(tmp_path, capsys):
    proof = tmp_path / "preuve.json"
    assert run(tmp_path, "traducteurs", "traduire", "--format", "JSON_TEXT", "--texte", '{"a": 1}', "--sortie", str(proof)) == 0
    assert json.loads(proof.read_text(encoding="utf-8"))["execution_authorized"] is False
    assert run(tmp_path, "traducteurs", "traduire", "--format", "JSON_TEXT", "--texte", "{}", "--sortie", str(proof)) == 2   # jamais écrasé
    assert run(tmp_path, "traducteurs", "traduire", "--format", "FORMAT_INCONNU", "--texte", "x") == 2                     # refus légitime


def test_f10_selection_requires_mandate_and_respects_scope(tmp_path):
    mandat = tmp_path / "m.json"
    mandat.write_text(json.dumps(MANDAT), encoding="utf-8")
    assert run(tmp_path, "capacites", "resoudre", "--format", "CSV_BYTES", "--mandat", str(mandat), "--domaine", "lab-org") == 0
    assert run(tmp_path, "capacites", "resoudre", "--format", "PDF_BYTES", "--mandat", str(mandat)) == 2     # hors mandat
    assert run(tmp_path, "capacites", "resoudre", "--format", "CSV_BYTES") == 2                              # pas de mandat
    assert run(tmp_path, "capacites", "resoudre", "--format", "CSV_BYTES", "--mandat", str(mandat), "--domaine", "autre") == 2
    # toutes les capacités natives sont en lecture seule : lever la restriction ne les rend pas inscriptibles et ne donne aucune autorisation
    assert run(tmp_path, "capacites", "resoudre", "--format", "CSV_BYTES", "--mandat", str(mandat), "--ecriture") == 0


def test_f10_expired_mandate_is_refused():
    import obsidia_p1_capability_resolver_v1 as R
    r = R.resolve_capability(source_format="JSON_TEXT", mandate={**MANDAT, "expires_at": "2000-01-01T00:00:00+00:00"})
    assert r["status"] == "HOLD" and r["reason"] == "MANDATE_EXPIRED" and r["execution_authorized"] is False


def test_f7_workflow_create_modify_validate_persist_and_execution_hold(tmp_path):
    assert run(tmp_path, "workflow", "creer", "--nom", "Lab", "--etapes", "a,b,c", "--id", "WF-T1") == 0
    assert run(tmp_path, "workflow", "modifier", "WF-T1", "--ajouter", "d", "--apres", "c") == 0
    assert run(tmp_path, "workflow", "valider", "WF-T1") == 0
    reg = F._registry(tmp_path)                                  # reprise : nouvelle instance du registre
    assert len(reg.get_workflow("WF-T1")["planned_nodes"]) == 4
    assert run(tmp_path, "workflow", "executer", "WF-T1") == 2    # HOLD : jamais d'exécution réelle


def test_f7_invalid_graph_is_refused(tmp_path):
    reg = F._registry(tmp_path)
    reg.save_workflow({"workflow_id": "WF-BAD", "planned_nodes": [{"id": "a"}], "planned_edges": [{"from": "a", "to": "zz"}]})
    assert run(tmp_path, "workflow", "valider", "WF-BAD") == 2


def test_c16_checkpoint_create_reload_resume(tmp_path, capsys):
    assert run(tmp_path, "memoire", "creer", "--session", "s1", "--relation", "actor-a,mission-m,DIRECT,STRONG,proof:1") == 0
    d = tmp_path / "memoire" / "data" / "native_memory" / "fractal_checkpoints"
    ids = [p.stem for p in d.glob("*.json")]
    assert len(ids) == 1
    assert run(tmp_path, "memoire", "voir", ids[0]) == 0
    assert run(tmp_path, "memoire", "reprendre", ids[0], "--session", "s2") == 0
    assert run(tmp_path, "memoire", "voir", "0" * 64) == 2        # identifiant inconnu : refus


def test_organisation_authoring_cascade_and_legitimate_refusal(tmp_path, capsys):
    org = tmp_path / "org.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 2           # jamais écrasé
    assert run(tmp_path, "organisation", "ajouter", "acteur", "actor:t-nouveau", "--entree", str(org)) == 0
    assert run(tmp_path, "organisation", "ajouter", "acteur", "actor:t-nouveau", "--entree", str(org)) == 2   # doublon
    assert run(tmp_path, "organisation", "affecter", "--acteur", "actor:t-nouveau", "--fonction", "function:t", "--entree", str(org)) == 0
    assert run(tmp_path, "organisation", "affecter", "--acteur", "actor:inconnu", "--fonction", "function:t", "--entree", str(org)) == 2
    capsys.readouterr()
    r = F._admin("actors", org, "2026-12-15T10:00:00Z")
    assert r["operation_status"] == "READ_ONLY_RESULT" and "actor:t-nouveau" in json.dumps(r)   # empreintes cohérentes : accepté par le natif
    r = F._admin("eligibility", org, "2026-12-15T10:00:00Z", ["--actor", "actor:t-nouveau", "--mission", "mission:admin-review"])
    assert r["execution_authorized"] is False and r["permission_granted"] is False


def test_c19_diagnostic_is_persistent_and_decides_nothing(tmp_path, capsys):
    assert run(tmp_path, "diagnostic") == 0
    assert run(tmp_path, "diagnostic") == 0
    text = capsys.readouterr().out
    assert "réservés au Fondateur" in text and "identique au dernier diagnostic" in text


def test_c20_plan_lists_existing_and_missing_capabilities(tmp_path):
    (tmp_path / "m.json").write_text(json.dumps(MANDAT), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"titre": "t", "domaine": "lab-org", "formats": ["CSV_BYTES", "PDF_BYTES"]}), encoding="utf-8")
    assert run(tmp_path, "construire", "--besoin", str(tmp_path / "b.json"), "--mandat", str(tmp_path / "m.json")) == 2   # un manque reste explicite
