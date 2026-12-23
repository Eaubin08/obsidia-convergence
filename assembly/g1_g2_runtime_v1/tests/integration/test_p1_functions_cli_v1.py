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
    # --ecriture est une DEMANDE : sans droit WRITE dans le mandat, ou sans capacité d'écriture installée, c'est un refus
    assert run(tmp_path, "capacites", "resoudre", "--format", "CSV_BYTES", "--mandat", str(mandat), "--ecriture") == 2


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


def _resolve(**kw):
    import obsidia_p1_capability_resolver_v1 as R
    return R.resolve_capability(**kw)


def test_f10_every_refusal_is_explicit_and_never_authorizes():
    ok = {**MANDAT, "rights": ["READ"], "resources": ["tool:desk"]}
    cases = {
        "MANDATE_REQUIRED_NO_SELECTION_WITHOUT_MANDATE": dict(source_format="CSV_BYTES", mandate=None),
        "MANDATE_EXPIRED": dict(source_format="CSV_BYTES", mandate={**ok, "expires_at": "2000-01-01T00:00:00+00:00"}),
        "DOMAIN_OUTSIDE_MANDATE": dict(source_format="CSV_BYTES", mandate=ok, domain="autre"),
        "FORMAT_OUTSIDE_MANDATE": dict(source_format="PDF_BYTES", mandate=ok),
        "INSUFFICIENT_RIGHTS_READ_REQUIRED": dict(source_format="CSV_BYTES", mandate={**ok, "rights": ["WRITE"]}),
        "INSUFFICIENT_RIGHTS_WRITE_NOT_GRANTED_BY_MANDATE": dict(source_format="CSV_BYTES", mandate=ok, requested_write=True),
        "NO_WRITE_CAPABILITY_INSTALLED_FOR_FORMAT": dict(source_format="CSV_BYTES", mandate={**ok, "rights": ["READ", "WRITE"]}, requested_write=True),
        "RESOURCE_UNAVAILABLE_OR_NOT_COVERED_BY_MANDATE": dict(source_format="CSV_BYTES", mandate=ok, required_resources=["tool:absent"]),
        "RESTRICTION_BYPASS_REFUSED_READ_ONLY_CANNOT_BE_RELAXED": dict(source_format="CSV_BYTES", mandate=ok, restrictions={"read_only": False}),
        "ADAPTER_EXCLUDED_BY_RESTRICTION": dict(source_format="CSV_BYTES", mandate=ok, restrictions={"allowed_adapters": ["AUTRE"]}),
    }
    for reason, kw in cases.items():
        r = _resolve(**kw)
        assert r["status"] == "HOLD" and r["reason"] == reason, (reason, r)
        assert r["execution_authorized"] is False and r["action_ticket_issued"] is False and r["executor_invoked"] is False


def test_f10_missing_installation_is_refused(monkeypatch):
    import importlib.util
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a, **k: None if name == "pandas" else real(name, *a, **k))
    r = _resolve(source_format="CSV_BYTES", mandate={**MANDAT})
    assert r["status"] == "HOLD" and r["reason"] == "CAPABILITY_NOT_INSTALLED_OR_UNHEALTHY" and "pandas" in r["health"]["missing"]


def test_f10_selection_never_grants_write_and_is_not_authority():
    r = _resolve(source_format="CSV_BYTES", mandate={**MANDAT})
    assert r["status"] == "CAPABILITY_SELECTION_CANDIDATE" and r["write_granted"] is False
    assert r["execution_authorized"] is False and r["authority"] == "NON_SOVEREIGN" and r["executor_invoked"] is False


def test_f6_mission_declaration_requires_known_actors_and_is_non_authorizing(tmp_path):
    org = tmp_path / "org.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    assert run(tmp_path, "mission", "declarer", "mission:t1", "--objectif", "Inspecter", "--responsable", "actor:inconnu", "--entree", str(org)) == 2
    assert run(tmp_path, "organisation", "ajouter", "acteur", "actor:t-exec", "--entree", str(org)) == 0
    assert run(tmp_path, "mission", "declarer", "mission:t1", "--objectif", "Inspecter", "--responsable", "actor:ada", "--candidats", "actor:t-exec",
               "--ressources", "tool:desk", "--entree", str(org)) == 0
    assert run(tmp_path, "mission", "declarer", "mission:t1", "--objectif", "x", "--responsable", "actor:ada", "--entree", str(org)) == 2   # doublon
    r = F._admin("mission", org, "2026-12-15T10:00:00Z", ["--mission", "mission:t1"])
    assert r["operation_status"] == "READ_ONLY_RESULT" and r["permission_granted"] is False and r["delegation_activated"] is False


def test_f13_mission_hold_decision_resume_checkpoint_and_restart(tmp_path):
    import subprocess
    assert run(tmp_path, "mission", "creer", "m1", "--objectif", "Inspecter", "--chemins", "notes.txt", "--mandat-ref", "fondateur:lab",
               "--responsable", "actor:ada", "--executant", "actor:lin") == 0
    assert run(tmp_path, "mission", "etat", "m1") == 0
    assert run(tmp_path, "mission", "reprendre", "m1") == 2                        # pas de HOLD ni de décision : refus constitutionnel
    assert run(tmp_path, "mission", "suspendre", "m1", "--raison", "à confirmer", "--question", "Confirmer ?", "--option", "CONFIRMER", "--option", "MAINTAIN_HOLD") == 0
    assert run(tmp_path, "mission", "reprendre", "m1") == 2                        # HOLD sans décision humaine : refus
    assert run(tmp_path, "mission", "decision", "m1", "--option", "HORS_BORNES", "--ref-humaine", "h:1") == 2   # option hors des bornes du HOLD
    assert run(tmp_path, "mission", "decision", "m1", "--option", "CONFIRMER", "--ref-humaine", "fondateur:lab-1") == 0
    # un dépôt sale (dérive) interdit la reprise
    wt = tmp_path / "missions" / "m1" / "worktree-labo"
    (wt / "intrus.txt").write_text("dérive", encoding="utf-8")
    assert run(tmp_path, "mission", "reprendre", "m1") == 2
    (wt / "intrus.txt").unlink()
    assert run(tmp_path, "mission", "reprendre", "m1") == 0                        # reprise effective, checkpoint persisté
    assert (tmp_path / "missions" / "m1" / "reprise.json").is_file()
    # redémarrage réel du processus : le checkpoint est revalidé par un nouvel interpréteur
    cli = ROOT / "obsidia_p1_cli_v1.py"
    p = subprocess.run([sys.executable, "-X", "utf8", str(cli), "fonctions", "--base", str(tmp_path), "mission", "verifier-reprise", "m1"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert p.returncode == 0 and '"resumable": true' in p.stdout
    (wt / "intrus.txt").write_text("dérive après reprise", encoding="utf-8")
    p = subprocess.run([sys.executable, "-X", "utf8", str(cli), "fonctions", "--base", str(tmp_path), "mission", "verifier-reprise", "m1"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert p.returncode == 2                                                         # dérive détectée après redémarrage : refus


def test_c22_offer_structure_invents_nothing_and_refuses_unauthorized_commercial_fields(tmp_path):
    f = tmp_path / "offre.json"
    assert run(tmp_path, "offres", "modele", "--segment", "B2B", "--sortie", str(f)) == 0
    assert run(tmp_path, "offres", "verifier", str(f)) == 0
    o = json.loads(f.read_text(encoding="utf-8"))
    assert o["prix"] is None and o["validee"] is False and o["statut"] == "NON_DEFINIE"
    o["prix"] = 100                                    # prix saisi sans décision du Fondateur : refus
    f.write_text(json.dumps(o), encoding="utf-8")
    assert run(tmp_path, "offres", "verifier", str(f)) == 2
    o["decision_fondateur_ref"] = "fondateur:decision-X"; o["validee"] = True   # la CLI ne porte pas la validation commerciale
    f.write_text(json.dumps(o), encoding="utf-8")
    assert run(tmp_path, "offres", "verifier", str(f)) == 2


def test_organisation_modele_creates_missing_destination_folder(tmp_path):
    assert run(tmp_path, "organisation", "modele", "--sortie", str(tmp_path / "nouveau" / "dossier" / "org.json")) == 0
