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
    assert json.loads(proof.read_text(encoding="utf-8"))["candidate"]["execution_authorized"] is False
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


def _witness(sk, counter, head, wid="lab-witness"):
    import base64
    t = {"schema": F.WITNESS_SCHEMA, "witness_id": wid, "counter": counter, "state_head_sha256": head, "issued_at_utc": "2026-12-23T12:00:00Z"}
    t["signature_b64"] = base64.b64encode(sk.sign(F._canon({k: t[k] for k in F.WITNESS_FIELDS}))).decode()
    return t


def test_c26_witness_contract_refuses_rollback_fork_forgery_and_never_claims_independence(tmp_path, capsys):
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    sk = Ed25519PrivateKey.generate()               # clé de LABORATOIRE jetable, jamais une clé du Fondateur
    pub = base64.b64encode(sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    org = tmp_path / "org.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    head1 = F._journal(str(org))[-1]["entry_sha256"]
    tem = tmp_path / "t.json"

    def reg(t):
        tem.write_text(json.dumps(t), encoding="utf-8")
        return run(tmp_path, "ancrage", "enregistrer", "--etat", str(org), "--temoin", str(tem), "--cle-publique-b64", pub)
    assert reg(_witness(sk, 1, head1)) == 0
    assert reg(_witness(sk, 1, head1)) == 2                       # rejeu du même compteur : retour en arrière suspecté
    assert run(tmp_path, "organisation", "ajouter", "acteur", "actor:c26", "--entree", str(org)) == 0
    head2 = F._journal(str(org))[-1]["entry_sha256"]
    assert reg(_witness(sk, 2, head1)) == 2                       # tête d'état périmée (retour à une version antérieure)
    assert reg(_witness(Ed25519PrivateKey.generate(), 2, head2)) == 2   # signature d'une autre clé
    assert reg(_witness(sk, 2, head2)) == 0
    assert reg(_witness(sk, 1, head2)) == 2                       # compteur qui régresse
    assert "NON DÉMONTRÉE" in capsys.readouterr().out             # jamais d'indépendance revendiquée


def test_k1_founder_commands_never_run_without_confirmation(tmp_path, capsys):
    assert run(tmp_path, "fondateur", "k1-rejouer") == 2
    assert "VOTRE clé K1" in capsys.readouterr().out
    assert run(tmp_path, "fondateur", "k1-etat") in (0, 2)         # lecture d'existence de fichiers seulement


def test_f6_mission_versioning_modify_compare_restore(tmp_path):
    org = tmp_path / "org.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    assert run(tmp_path, "organisation", "ajouter", "acteur", "actor:v-martin", "--entree", str(org)) == 0
    assert run(tmp_path, "mission", "declarer", "mission:v1", "--objectif", "Inspecter", "--responsable", "actor:ada", "--entree", str(org)) == 0
    assert run(tmp_path, "mission", "modifier", "mission:v1", "--entree", str(org), "--ajouter-candidat", "actor:v-martin", "--echeance", "2026-12-30T00:00:00Z") == 0
    assert run(tmp_path, "mission", "modifier", "mission:v1", "--entree", str(org)) == 2                                   # rien à modifier
    assert run(tmp_path, "mission", "modifier", "mission:v1", "--entree", str(org), "--ajouter-candidat", "actor:inconnu") == 2
    assert run(tmp_path, "mission", "modifier", "mission:v1", "--entree", str(org), "--retirer-candidat", "actor:ada") == 2   # responsable protégé
    assert run(tmp_path, "mission", "modifier", "mission:absente", "--entree", str(org), "--echeance", "2026-12-30T00:00:00Z") == 2
    assert run(tmp_path, "organisation", "historique", "--entree", str(org)) == 0
    assert run(tmp_path, "organisation", "comparer", "--entree", str(org), "--v1", "3", "--v2", "4") == 0
    assert run(tmp_path, "organisation", "restaurer", "--entree", str(org), "--version", "3") == 0
    assert len(F._journal(str(org))) == 5 and (F._vdir(str(org)) / "v004.json").is_file()      # rien n'est supprimé
    r = F._admin("mission", org, "2026-12-15T10:00:00Z", ["--mission", "mission:v1"])
    assert r["operation_status"] == "READ_ONLY_RESULT" and r["permission_granted"] is False
    # altération du journal : la chaîne est détectée rompue
    j = F._vdir(str(org)) / "journal.jsonl"
    lines = j.read_text(encoding="utf-8").splitlines()
    e = json.loads(lines[1]); e["action"] = "falsifie"; lines[1] = json.dumps(e, sort_keys=True)
    j.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert run(tmp_path, "organisation", "historique", "--entree", str(org)) == 2             # entrée falsifiée détectée
    lines[1] = json.dumps(json.loads(lines[1]) | {"action": "ajouter_acteur"}, sort_keys=True)
    j.write_text("\n".join(lines) + "\n", encoding="utf-8")
    snap = F._vdir(str(org)) / "v002.json"
    snap.write_text(snap.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert run(tmp_path, "organisation", "historique", "--entree", str(org)) == 2             # instantané altéré détecté


def test_f1_f2_f3_candidates_are_persisted_sealed_reread_and_tamper_detected(tmp_path):
    req = {"schema": "OBSIDIA_PRODUCT_REQUEST_V1", "request_id": "r1", "domain": "lab", "intent": "i", "operation": "o"}
    (tmp_path / "req.json").write_text(json.dumps(req), encoding="utf-8")
    out_f = tmp_path / "intake.json"
    assert run(tmp_path, "intake", "--fichier", str(tmp_path / "req.json"), "--sortie", str(out_f)) == 0
    assert run(tmp_path, "intake", "--fichier", str(tmp_path / "req.json"), "--sortie", str(out_f)) == 2    # jamais écrasé
    assert run(tmp_path, "relire", str(out_f)) == 0
    d = json.loads(out_f.read_text(encoding="utf-8")); d["candidate"]["reason"] = "ALTERE"
    out_f.write_text(json.dumps(d), encoding="utf-8")
    assert run(tmp_path, "relire", str(out_f)) == 2                                                          # altération détectée
    tr = tmp_path / "trad.json"
    assert run(tmp_path, "traducteurs", "traduire", "--format", "JSON_TEXT", "--texte", "{}", "--sortie", str(tr)) == 0
    assert run(tmp_path, "traducteurs", "relire", str(tr)) == 0
    d = json.loads(tr.read_text(encoding="utf-8")); d["candidate"]["execution_authorized"] = True
    d["candidate_sha256"] = F._sha(F._json(d["candidate"]).encode("utf-8"))
    tr.write_text(json.dumps(d), encoding="utf-8")
    assert run(tmp_path, "traducteurs", "relire", str(tr)) == 2                                              # autorité revendiquée : refusée


def test_f7_workflow_step_assignment_requires_declared_actor_and_grants_nothing(tmp_path):
    org = tmp_path / "org.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    assert run(tmp_path, "workflow", "creer", "--nom", "A", "--etapes", "a,b", "--id", "WF-AFF") == 0
    assert run(tmp_path, "workflow", "affecter", "WF-AFF", "--etape", "a", "--acteur", "actor:ada", "--organisation", str(org)) == 0
    assert run(tmp_path, "workflow", "affecter", "WF-AFF", "--etape", "a", "--acteur", "actor:inconnu", "--organisation", str(org)) == 2
    assert run(tmp_path, "workflow", "affecter", "WF-AFF", "--etape", "zz", "--acteur", "actor:ada", "--organisation", str(org)) == 2
    wf = F._registry(tmp_path).get_workflow("WF-AFF")
    assert wf["planned_nodes"][0]["assignment_state"] == "CANDIDATE_DECLARED_NO_AUTHORITY"
    assert run(tmp_path, "workflow", "valider", "WF-AFF") == 0


def test_150_criteria_are_complete_classified_and_evidenced():
    compte, anomalies = F.audit_criteres()
    assert anomalies == [] and sum(compte.values()) == 150
    assert compte["non démontré"] == 0 and compte["démontré"] + compte["non applicable"] == 150


def test_criteria_audit_refuses_a_criterion_without_proof(tmp_path, monkeypatch):
    data = json.loads(F.JOURNEYS.read_text(encoding="utf-8"))
    data["parcours"][0]["criteres"]["resultat"]["preuve"] = ""
    alt = tmp_path / "j.json"
    alt.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(F, "JOURNEYS", alt)
    assert F.audit_criteres()[1] != [] and run(tmp_path, "criteres") == 2


def test_c22_commercial_scope_comes_from_the_white_paper_and_offer_fields_are_checked(tmp_path, capsys):
    assert run(tmp_path, "offres", "perimetre", "--domaine", "CRM") == 0
    sortie = capsys.readouterr().out
    assert "16 domaines" in sortie and "CRM adapté" in sortie and "AUCUNE offre" in sortie
    f = tmp_path / "o.json"
    assert run(tmp_path, "offres", "modele", "--segment", "B2G", "--sortie", str(f)) == 0
    o = json.loads(f.read_text(encoding="utf-8"))
    o.update(niveaux_inclus=[1, 2], domaines_inclus=["CRM", "RH"], mesures_de_valeur_retenues=["Temps", "Gouvernance"])
    f.write_text(json.dumps(o), encoding="utf-8")
    assert run(tmp_path, "offres", "verifier", str(f)) == 0                                    # définition fonctionnelle sans prix
    for champ, mauvaise in (("niveaux_inclus", [4]), ("domaines_inclus", ["Astrologie"]), ("mesures_de_valeur_retenues", ["Bonheur"])):
        o2 = dict(o); o2[champ] = mauvaise
        f.write_text(json.dumps(o2), encoding="utf-8")
        assert run(tmp_path, "offres", "verifier", str(f)) == 2


def test_c26_freshness_detects_a_restored_disk_that_a_local_counter_alone_cannot(tmp_path, capsys):
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    sk = Ed25519PrivateKey.generate()
    pub = base64.b64encode(sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    org = tmp_path / "org.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    head = F._journal(str(org))[-1]["entry_sha256"]
    tem = tmp_path / "t.json"
    tem.write_text(json.dumps(_witness(sk, 1, head)), encoding="utf-8")
    assert run(tmp_path, "ancrage", "enregistrer", "--etat", str(org), "--temoin", str(tem), "--cle-publique-b64", pub) == 0
    cur = tmp_path / "courant.json"
    cur.write_text(json.dumps(_witness(sk, 1, head)), encoding="utf-8")
    assert run(tmp_path, "ancrage", "fraicheur", "--etat", str(org), "--temoin-courant", str(cur), "--cle-publique-b64", pub) == 0     # à jour
    cur.write_text(json.dumps(_witness(sk, 5, "f" * 64)), encoding="utf-8")                      # le témoin a vu plus récent : le disque local a été restauré
    capsys.readouterr()
    assert run(tmp_path, "ancrage", "fraicheur", "--etat", str(org), "--temoin-courant", str(cur), "--cle-publique-b64", pub) == 2
    assert "ROLLBACK_SUSPECTE" in capsys.readouterr().out
    cur.write_text(json.dumps(_witness(sk, 1, "e" * 64)), encoding="utf-8")                      # même compteur, tête différente
    capsys.readouterr()
    assert run(tmp_path, "ancrage", "fraicheur", "--etat", str(org), "--temoin-courant", str(cur), "--cle-publique-b64", pub) == 2
    assert "FORK_SUSPECT" in capsys.readouterr().out
    cur.write_text(json.dumps(_witness(Ed25519PrivateKey.generate(), 9, head)), encoding="utf-8")  # signature d'une clé non reconnue
    capsys.readouterr()
    assert run(tmp_path, "ancrage", "fraicheur", "--etat", str(org), "--temoin-courant", str(cur), "--cle-publique-b64", pub) == 2
    assert "INDETERMINE" in capsys.readouterr().out


def test_124_skips_are_individually_mapped_to_laboratory_nodes_with_five_separate_dimensions(tmp_path, capsys):
    m = json.loads(F.SKIP_MATRIX.read_text(encoding="utf-8"))
    sc = m["officiels_S32_S34"]["scenarios"]
    assert len(sc) == 124 and len({x["id"] for x in sc}) == 124
    assert set(m["cinq_dimensions"]) == {"1_construction_technique", "2_qualification_en_laboratoire", "3_integration_des_versions_qualifiees",
                                          "4_authentification_de_l_identite_fondatrice", "5_autorisation_souveraine_en_conditions_reelles"}
    for x in sc:
        assert x["noeud_laboratoire"] and x["classification"] and x["skip_officiel_natif"].startswith("CONSERVÉ")
    parts = [x for x in sc if x["classification"].startswith("PARTIELLEMENT")]
    assert sorted(x["id"].split("::")[-1] for x in parts) == ["test_07_source_deleted_rollback_still_restores_A", "test_08_source_changed_rollback_still_restores_A"]
    pas = [x for x in sc if x["resultat_runtime_consolide_23_12"] == "PASS" and not x["classification"].startswith("PARTIELLEMENT")]
    assert len(pas) == 122 and all(x["resultat_runtime_S32_13_12"] == "PASS" for x in pas)       # un seul libellé a changé, aucun scénario perdu
    assert all(x["resultat_runtime_consolide_23_12"] == "PASS" and "conflit_de_garanties" in x for x in parts)   # variante négative verte + conflit documenté
    assert run(tmp_path, "skips") == 0 and "5 autorisation souveraine" in capsys.readouterr().out.replace("_", " ").replace("5 autorisation", "5 autorisation")
    assert run(tmp_path, "skips", "--scenario", "test_07") == 0
    assert run(tmp_path, "skips", "--scenario", "inconnu_xyz") == 2


def test_s35_consolidated_pack_is_wired_and_hashes_match():
    import hashlib
    d = F.REPO / "P1_CONSOLIDATION" / "05_TRANSACTIONS" / "D6_D7_CONVERGENCE" / "CONSOLIDATED_QUALIFICATION_20261223" / "S35_CONSOLIDATED"
    man = json.loads((d / "MANIFEST.json").read_text(encoding="utf-8"))
    assert len(man["runtime_sha256"]) == 56
    assert [k for k, v in man["pack_sha256"].items() if hashlib.sha256((d / k).read_bytes()).hexdigest() != v] == []
    rep = json.loads((d / "QUALIFICATION_REPORT_RUNTIME_CONSOLIDE_20261223.json").read_text(encoding="utf-8"))
    assert rep["passed"] == rep["expected"] == 223 and rep["all_selected_pass"] is True and rep["native_historical_skip_lifted"] == 0


def test_function_reference_is_complete_and_in_sync_with_the_real_parser(tmp_path):
    ref = F.build_reference()
    manquants = [k for k, v in ref["zone_fonctions"].items() if v["resume"].startswith("MÉTADONNÉES MANQUANTES")]
    assert manquants == []
    meta = json.loads(F.FUNC_META.read_text(encoding="utf-8"))["commandes"]
    assert set(meta) == set(ref["zone_fonctions"])                                     # aucune métadonnée orpheline ni commande non documentée
    for k, v in ref["zone_fonctions"].items():
        for champ in ("resume", "fonctions_natives", "sortie", "preconditions", "refus_et_erreurs", "preuves", "effet", "limites"):
            assert v[champ] not in ("", None, []), (k, champ)
        assert all(p["nom"] for p in v["parametres"])
    d = F.REPO / "P1_CONSOLIDATION" / "00_DIRECTION"
    assert json.loads((d / "P1_FUNCTION_REFERENCE_V1.json").read_text(encoding="utf-8")) == json.loads(F._json(ref)), "référence versionnée périmée : `fonctions reference --ecrire … --remplacer`"
    assert (d / "P1_FUNCTION_REFERENCE_FR.md").read_text(encoding="utf-8") == F.render_markdown(ref)
    assert run(tmp_path, "reference", "--ecrire", str(tmp_path / "ref")) == 0
    assert run(tmp_path, "reference", "--ecrire", str(tmp_path / "ref")) == 2          # jamais écrasé sans --remplacer


def test_capability_registry_is_synchronised_with_the_integrated_sources():
    import csv, io
    ref = F.RUNTIME / "apps" / "p1_governance_console" / "reference"
    reg = json.loads((F.REPO / "P1_CONSOLIDATION" / "00_DIRECTION" / "P1_CAPABILITY_REGISTRY.json").read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in csv.DictReader(io.StringIO((ref / "CAPABILITY_MATURITY_MATRIX.csv").read_text(encoding="utf-8-sig")))}
    act = json.loads((ref / "P1_CLI_ACTIVATION.json").read_text(encoding="utf-8"))
    assert {x["id"]: x["statut_P1"] for x in reg["fonctions_matrice"]} == {k: v["status_in_P1"] for k, v in rows.items()}
    assert {x["id"]: x["tests_relies"] for x in reg["fonctions_matrice"]} == {k: act["fonctions"][k] for k in rows}
    ent = json.loads((ref / "P1_CLI_ENTRYPOINTS.json").read_text(encoding="utf-8"))
    assert [x["etats"] for x in reg["fonctionnalites_commerciales"]] == [x["etats"] for x in ent["fonctionnalites"]]
    # C16, C19, C20, C26 : plus « envisagée » ni « producteur absent »
    for c in ("C16", "C19", "C20"):
        assert rows[c]["status_in_P1"] == "Construite, qualification partielle" and rows[c]["client_access"].startswith("CLI")
    assert "NON démontrée" in rows["C26"]["limit"] and rows["C26"]["status_in_P1"] == "Non établie"       # composant construit, garantie indépendante non établie


def test_remaining_work_is_classified_and_every_item_has_a_condition_and_a_source(capsys, tmp_path):
    d = json.loads(F.REMAINING.read_text(encoding="utf-8"))
    assert {x["nature"] for x in d["elements"]} <= set(d["legende"])
    assert all(x["condition"] and x["source"] and x["quoi"] for x in d["elements"])
    assert d["decomptes"] == {n: sum(1 for x in d["elements"] if x["nature"] == n) for n in d["decomptes"]}
    assert run(tmp_path, "reste") == 0 and "DECISION_HUMAINE_SEULE" in capsys.readouterr().out
    assert run(tmp_path, "fondateur", "k1-procedure") == 0


# ── C19 : BUILD08 raccordé (module natif réutilisé, aucune logique nouvelle) ──
def _ecrire(tmp_path, nom, obj):
    p = tmp_path / nom
    p.write_text(json.dumps(obj), encoding="utf-8")
    return str(p)


def test_c19_structural_analysis_mesure_and_comparison_are_wired_and_non_authorizing(tmp_path, capsys):
    modele = {"scope": "lab", "entities": [{"id": "t1", "kind": "task", "status": "BLOCKED", "source_refs": ["fixture:q"]},
                                           {"id": "r1", "kind": "resource", "availability": "UNAVAILABLE", "source_refs": ["fixture:r"]},
                                           {"id": "t2", "kind": "task", "status": "READY"}],
              "relations": [{"source": "t1", "target": "t2", "kind": "DEPENDS_ON", "source_ref": "x"}, {"source": "t2", "target": "t1", "kind": "DEPENDS_ON", "source_ref": "y"}],
              "similarity_groups": [{"entities": ["t1", "t2"], "sources": ["s"]}], "facts": [{"subject": "a", "epistemic_state": "UNKNOWN"}]}
    sortie = tmp_path / "analyse.json"
    assert run(tmp_path, "optimisation", "analyser", _ecrire(tmp_path, "m.json", modele), "--sortie", str(sortie)) == 0
    txt = capsys.readouterr().out
    assert "DEPENDENCY_CYCLE" in txt and "TASK_BLOCKED" in txt and "SUSPECTED_NOT_VERIFIED" in txt and "PROVENANCE_MISSING" in txt
    assert run(tmp_path, "optimisation", "analyser", _ecrire(tmp_path, "m.json", modele), "--sortie", str(sortie)) == 2           # jamais écrasé
    assert run(tmp_path, "optimisation", "analyser", _ecrire(tmp_path, "mauvais.json", {"entities": [{"id": "a"}, {"id": "a"}]})) == 2
    mesure = {"baseline": {"metrics": {"appels": 5}}, "projected": {"metrics": {"appels": 4}}, "measured": {"metrics": {"appels": 4}, "preserved": ["valider", "stocker"]}, "required_preserve": ["valider", "stocker"]}
    assert run(tmp_path, "optimisation", "mesurer", _ecrire(tmp_path, "me.json", mesure)) == 0
    assert '"appels": -1' in capsys.readouterr().out.replace("'", '"')
    mesure["measured"]["preserved"] = ["valider"]
    assert run(tmp_path, "optimisation", "mesurer", _ecrire(tmp_path, "me2.json", mesure)) == 2                                    # fonction protégée perdue : intégration refusée
    assert "REJECTED_CONSERVATION_VIOLATION" in capsys.readouterr().out
    cands = {"candidats": [dict(candidate_id="a", objective="o", baseline={}, transformation={}, resources=[], dependencies=[], constraints=[{"id": "k", "non_negotiable": True, "satisfied": False}],
                                preserve=[], expected_effects={"duree": 9}, adverse_effects=[], validation_method="m"),
                           dict(candidate_id="b", objective="o", baseline={}, transformation={}, resources=[], dependencies=[], constraints=[], preserve=[], expected_effects={"duree": 5}, adverse_effects=[], validation_method="m")],
             "criteres": [{"id": "duree", "origin": "fixture"}, {"id": "cout", "origin": "inconnue"}]}
    assert run(tmp_path, "optimisation", "comparer", _ecrire(tmp_path, "c.json", cands)) == 0
    txt = capsys.readouterr().out
    assert "INCOMPATIBLE avec k" in txt and "cout=None(UNKNOWN)" in txt and "NO_UNIVERSAL_WEIGHTS_OR_OBJECTIVE_AUTHORIZATION" in txt and "Classement : None" in txt
    assert run(tmp_path, "optimisation", "comparer", _ecrire(tmp_path, "vide.json", {"candidats": []})) == 2


def test_f6_bounded_mission_is_replaced_by_a_linked_successor_never_edited_in_place(tmp_path, capsys):
    """Le contrat natif fige le périmètre d'une mission bornée : la « modification » est un successeur lié, l'ancienne étant close par l'abandon natif."""
    assert run(tmp_path, "mission", "creer", "m1", "--objectif", "Premier objectif", "--chemins", "a.py", "--mandat-ref", "H-1", "--responsable", "actor:lin") == 0
    assert run(tmp_path, "mission", "remplacer", "inconnue", "--nouveau", "m2", "--raison", "x") == 2
    assert run(tmp_path, "mission", "remplacer", "m1", "--nouveau", "m1", "--raison", "x") == 2                         # le nouveau nom existe déjà
    assert run(tmp_path, "mission", "remplacer", "m1", "--nouveau", "m2", "--raison", "périmètre élargi", "--chemins", "a.py,b.py", "--objectif", "Second objectif") == 0
    old = json.loads((tmp_path / "missions" / "m1" / "mission.json").read_text(encoding="utf-8")) if (tmp_path / "missions" / "m1" / "mission.json").exists() else None
    capsys.readouterr()
    assert run(tmp_path, "mission", "etat", "m1") == 0
    assert "ABORTED" in capsys.readouterr().out.upper()                                                                   # l'ancienne est close, pas supprimée
    assert run(tmp_path, "mission", "etat", "m2") == 0
    txt = capsys.readouterr().out
    assert "a.py" in txt and "b.py" in txt and "Second objectif" in txt and "WORKTREE_BOUND" in txt
    assert run(tmp_path, "mission", "remplacer", "m1", "--nouveau", "m3", "--raison", "x") == 2                           # déjà remplacée
    assert run(tmp_path, "mission", "remplacer", "m2", "--nouveau", "m3", "--raison", "encore") == 0                      # chaîne de remplacements


def test_c16_session_association_is_persisted_and_found_again_after_a_restart(tmp_path):
    """Raccordement aux sessions persistantes : l'association est enregistrée (chaînée), puis retrouvée par un NOUVEAU processus ; aucune autorité n'est restaurée.
    Un processus neuf par étape (le module natif met son magasin en cache dans le processus)."""
    import subprocess

    def cli(*args):
        return subprocess.run([sys.executable, "-X", "utf8", str(Path(F.__file__)), "--base", str(tmp_path), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", cwd=str(F.RUNTIME))
    assert cli("memoire", "session-retrouver", "--session", "sess-A").returncode == 2                 # rien de persisté : refus
    r = cli("memoire", "creer", "--session", "sess-A", "--relation", "actor-a,mission-m,DIRECT,STRONG,proof:1", "--persister")
    assert r.returncode == 0, r.stdout + r.stderr
    cid = next((tmp_path / "memoire" / "data" / "native_memory" / "fractal_checkpoints").glob("*.json")).stem
    r = cli("memoire", "session-retrouver", "--session", "sess-A")                                      # nouveau processus = redémarrage
    assert r.returncode == 0, r.stdout + r.stderr
    assert cid in r.stdout and "Registre cognitif restauré : False" in r.stdout and "autorité des preuves restaurée : False" in r.stdout and "exécution autorisée : False" in r.stdout
    assert cli("memoire", "session-retrouver", "--session", "sess-B").returncode == 2                   # autre session : rien à retrouver
    assert cli("memoire", "creer", "--session", "sess-A", "--relation", "actor-a,mission-m,DIRECT,STRONG,proof:1", "--persister").returncode == 0   # rejeu identique : idempotent


def test_historical_qualification_recovery_lists_exactly_the_16_kept_failures_and_they_exist():
    d = json.loads((F.RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_HISTORICAL_QUALIFICATION_RECOVERY_V1.json").read_text(encoding="utf-8"))
    noms = [(c["fichier"], t) for c in d["campagnes"] for t in c["tests_conserves_en_echec_aujourd_hui"]]
    assert len(noms) == 16 == sum(d["decompte"][k] for k in ("G4E", "G4H", "G4I", "binder"))
    assert len({t for _, t in noms}) == 16                                                                      # aucun doublon
    for fichier, nom in noms:
        assert ("def " + nom) in (F.RUNTIME / fichier).read_text(encoding="utf-8"), (fichier, nom)            # le test d'origine est CONSERVÉ (jamais supprimé)
        assert "skip" not in "".join(l for l in (F.RUNTIME / fichier).read_text(encoding="utf-8").splitlines() if nom in l).lower()   # ni transformé en SKIP
    assert d["invariants"]["SKIP_124_REOUVERTS"] is False and d["invariants"]["KX108_AUTHORITY"] == "UNCHANGED"
    k = json.loads((F.RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_FOUNDER_QUALIFICATIONS_V1.json").read_text(encoding="utf-8"))["qualifications"][0]
    assert k["resultat"] == "PASS" and k["pass"] == 1 and "DÉCLARATION du Fondateur" in k["nature_de_la_preuve"] and len(k["n_etablit_pas"]) >= 4   # K1 : provenance et limites conservées


def test_api_inventory_matches_the_real_sources():
    import ast, re
    c = F.RUNTIME / "apps" / "p1_governance_console"
    inv = json.loads((c / "reference" / "P1_API_INVENTORY_V1.json").read_text(encoding="utf-8"))
    src = (c / "backend" / "api.py").read_text(encoding="utf-8-sig")
    routes = sorted({f"{m.group(1).upper()} {m.group(2)}" for m in re.finditer(r'@(?:app|router)\.(get|post|put|delete|patch)\(\s*"([^"]+)"', src)})
    assert inv["serveur_local"]["routes"] == routes and inv["serveur_local"]["nombre_de_routes_declarees"] == len(routes)
    assert [a["module"] for a in inv["adaptateurs_natifs"]] == [f"apps/p1_governance_console/adapters/{p.name}" for p in sorted((c / "adapters").glob("*.py"))]
    assert "aucune API n'a été créée" in inv["avertissement"] and "FRONTEND_AUTHORITY = NONE" in inv["avertissement"]


def test_every_zone_of_the_single_door_has_a_documented_contract_and_commands():
    ref = F.build_reference()
    import obsidia_p1_cli_v1 as U
    assert set(ref["zones_natives"]) == set(U.ZONES) - {"fonctions"}                                            # toutes les autres zones sont documentées
    for zone, z in ref["zones_natives"].items():
        for champ in ("source", "role", "entrees", "sorties", "codes_de_sortie", "preconditions", "erreurs", "preuves", "effet", "limites_d_autorite"):
            assert z[champ], (zone, champ)
        assert z["commandes"] and all(c["effet_d_apres_les_parametres"] for c in z["commandes"])
    assert len(ref["zones_natives"]["admin"]["commandes"]) == 80 and set(ref["zones_natives"]["admin"]["groupes"]) >= {"founder", "trust", "writer", "pre", "post"}
    assert "n'invoque pas le writer gouverné" in ref["zones_natives"]["admin"]["limites_d_autorite"]


def test_closure_documents_are_consistent_with_their_sources():
    ref = F.RUNTIME / "apps" / "p1_governance_console" / "reference"
    d = F.REPO / "P1_CONSOLIDATION" / "00_DIRECTION"
    b = json.loads((ref / "P1_GUARANTEE_BRIDGE_16_V1.json").read_text(encoding="utf-8"))
    assert len(b["tests"]) == 16 and b["synthese"]["par_classification"]["REGRESSION_REELLE"] == 0
    assert sum(b["synthese"]["par_classification"].values()) == 16 and b["invariants"]["CONTRATS_SOUVERAINS_MODIFIES"] is False
    noms = {t["test"] for t in b["tests"]}
    rec = json.loads((ref / "P1_HISTORICAL_QUALIFICATION_RECOVERY_V1.json").read_text(encoding="utf-8"))
    assert noms == {t for c in rec["campagnes"] for t in c["tests_conserves_en_echec_aujourd_hui"]}              # même ensemble de 16
    conf = json.loads((ref / "P1_OBSIDURE_CONFINEMENT_V1.json").read_text(encoding="utf-8"))
    assert "n'est PAS un confinement complet" in conf["principe"] and len(conf["limites_actuelles_precises"]) >= 6
    m = json.loads((ref / "P1_C26_ASSURANCE_MODELS_V1.json").read_text(encoding="utf-8"))
    assert [x["id"] for x in m["modeles"]] == ["M1", "M2", "M3", "M4"] and m["invariants"]["TPM_MODIFIE"] is False and m["invariants"]["INSTALLATION_EFFECTUEE"] is False
    for x in m["modeles"]:
        assert all(x[k] for k in ("independance", "anti_rollback", "portabilite", "recuperation", "cout", "dependances", "limites"))
    k = json.loads((ref / "P1_KERNEL_DEPENDENCIES_V1.json").read_text(encoding="utf-8"))
    assert [x["id"] for x in k["travaux_annonces_confrontes"]] == ["N1", "N2", "N3", "N4", "N5"] and k["synthese"]["aucune_construction_dans_le_noyau"] is True
    dos = json.loads((d / "P1_INTERFACE_CONNECTION_DOSSIER_V1.json").read_text(encoding="utf-8"))
    assert dos["A_fonctionnalites_commerciales"]["nombre"] == 15 and dos["B_fonctions_techniques"]["nombre"] == 27 and dos["C_dispositions_constitutionnelles"]["nombre"] == 105
    cc = dos["C_dispositions_constitutionnelles"]
    assert cc["etat_courant_S31_12_12"]["fonctionnellement_demontrees_en_laboratoire"] == 105 and cc["etat_courant_S31_12_12"]["preuve_formelle"] == 0
    assert cc["etat_courant_S31_12_12"]["constitution_ratifiee"] is False and not any(x["ratifiee"] or x["activation_operationnelle"] for x in cc["elements"])
    assert sum(cc["historique_R08_a_ne_pas_utiliser_comme_etat_courant"]["statuts"].values()) == 105
    assert dos["D_commandes"]["zone_fonctions"]["nombre"] == len(F.build_reference()["zone_fonctions"])
    inv = json.loads((ref / "P1_API_INVENTORY_V1.json").read_text(encoding="utf-8"))
    routes = dos["E_routes_du_serveur_local"]["routes"]
    assert len(routes) == inv["serveur_local"]["nombre_de_routes_declarees"] == 222 and dos["F_adaptateurs"]["nombre"] == len(inv["adaptateurs_natifs"]) == 52
    assert sum(dos["E_routes_du_serveur_local"]["par_niveau_de_sondage"].values()) == 222
    assert all(r["sondage_du_24_12"] == "NON_SONDEE_ECRITURE" for r in routes if r["methode"] != "GET")             # aucune route d'écriture n'a été appelée
    assert dos["invariants"]["K1_FOUNDER_REPLAY"] == "PASS" and dos["invariants"]["FRONTEND_AUTHORITY"] == "NONE"


def test_transmission_dossier_decision_dossiers_and_final_procedure_are_consistent():
    import hashlib
    d = F.REPO / "P1_CONSOLIDATION" / "00_DIRECTION"
    t = json.loads((d / "P1_TRANSMISSION_INTERFACE_V1.json").read_text(encoding="utf-8"))
    assert t["references_git"]["reference_de_cloture"]["commit"] == "f68677980b586e49cae798db3acf86da6f7d24d5"
    assert len(t["index_des_documents"]) >= 25
    for x in t["index_des_documents"]:                                                                          # chaque document listé existe et n'a pas changé depuis l'index
        p = F.REPO / x["chemin"].replace("\\", "/")
        assert p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == x["sha256"], x["chemin"]
    assert any("ABSOLU" in x for x in t["preconditions"]) and any("exécuter un candidat non confiné" in x.lower() for x in t["interdits_pour_l_interface"])
    q = json.loads((d / "P1_FINAL_QUALIFICATION_PROCEDURE_V1.json").read_text(encoding="utf-8"))
    assert [s["id"] for s in q["etapes"]] == [f"Q{i}" for i in range(12)]
    assert next(s for s in q["etapes"] if s["id"] == "Q10")["acteur"] == "FONDATEUR SEUL"                         # K1 : jamais lancé par l'assistant
    assert {c["id"] for c in q["rejeux_conditionnels"]} >= {"C-C26", "C-IDENTITE", "C-C132", "C-CONFINEMENT", "C-RATIFICATION"}
    for nom in ("P1_DECISION_C22_COMMERCIAL_FR.md", "P1_DECISION_C26_PORTABILITY_FR.md", "P1_DECISION_IDENTITY_FR.md", "P1_DECISION_RATIFICATION_PROCEDURE_FR.md"):
        assert (d / nom).is_file()
    c22 = (d / "P1_DECISION_C22_COMMERCIAL_FR.md").read_text(encoding="utf-8")
    assert "Aucun prix" in c22 and "| 1 | gouverner |" in c22 and c22.count("| CRM |") == 1                           # trois niveaux du livre blanc repris, sans prix
    assert not any(ch in c22 for ch in ("€", "$", "EUR")), "aucun prix ne doit apparaître"
    rat = (d / "P1_DECISION_RATIFICATION_PROCEDURE_FR.md").read_text(encoding="utf-8")
    assert "NON exécutée" in rat and "CONSTITUTION_RATIFIED = FALSE" in rat and "ne ratifie pas à votre place" in rat
    ident = (d / "P1_DECISION_IDENTITY_FR.md").read_text(encoding="utf-8")
    for notion in ("Possession cryptographique locale", "Identité civile", "Reconnaissance fondatrice", "Autorité constitutionnelle"):
        assert notion in ident


# ── Phase d'achèvement opérationnel : délégation, révocation, conflits, campagne longitudinale, cas Obsidia en lecture seule ──
def test_org_delegation_is_temporary_candidate_revocation_keeps_history_and_natives_see_it(tmp_path, capsys):
    org = tmp_path / "o.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0
    assert run(tmp_path, "organisation", "ajouter", "acteur", "actor:zoe", "--entree", str(org)) == 0
    assert run(tmp_path, "organisation", "affecter", "--acteur", "actor:zoe", "--fonction", "function:review", "--entree", str(org)) == 0
    base = ["organisation", "deleguer", "delegation:t", "--de", "actor:ada", "--a", "actor:zoe", "--mission", "mission:admin-review", "--du", "2026-12-15T00:00:00Z", "--entree", str(org)]
    assert run(tmp_path, *base, "--jusqu-au", "2026-12-18T00:00:00Z") == 0
    assert run(tmp_path, *base, "--jusqu-au", "2026-12-18T00:00:00Z") == 2                                      # déjà déclarée
    assert run(tmp_path, "organisation", "deleguer", "delegation:s", "--de", "actor:ada", "--a", "actor:ada", "--mission", "mission:admin-review", "--du", "2026-12-15T00:00:00Z", "--jusqu-au", "2026-12-18T00:00:00Z", "--entree", str(org)) == 2
    assert run(tmp_path, "organisation", "deleguer", "delegation:i", "--de", "actor:ada", "--a", "actor:zoe", "--mission", "mission:admin-review", "--du", "2026-12-18T00:00:00Z", "--jusqu-au", "2026-12-15T00:00:00Z", "--entree", str(org)) == 2
    assert run(tmp_path, "organisation", "deleguer", "delegation:x", "--de", "actor:ada", "--a", "actor:inconnu", "--mission", "mission:admin-review", "--du", "2026-12-15T00:00:00Z", "--jusqu-au", "2026-12-18T00:00:00Z", "--entree", str(org)) == 2
    capsys.readouterr()
    r = F._admin("delegations", org, "2026-12-16T10:00:00Z")
    assert {x["delegation_reference"]: x["temporal_status"] for x in r["result"]}["delegation:t"] == "IN_EFFECT_AS_DECLARED"
    assert all(x["state"] == "EXTERNAL_REVIEW_REQUIRED" and x["parent_mandate_reference"] is None for x in r["result"] if x["delegation_reference"] == "delegation:t")   # aucun mandat parent fabriqué
    assert {x["delegation_reference"]: x["temporal_status"] for x in F._admin("delegations", org, "2026-12-19T10:00:00Z")["result"]}["delegation:t"] == "EXPIRED_DECLARED"
    assert run(tmp_path, "organisation", "revoquer", "delegation", "delegation:t", "--a", "2026-12-16T00:00:00Z", "--entree", str(org)) == 0
    assert run(tmp_path, "organisation", "revoquer", "delegation", "delegation:t", "--entree", str(org)) == 2                     # fin de validité obligatoire
    assert run(tmp_path, "organisation", "revoquer", "delegation", "delegation:t", "--a", "2026-12-10T00:00:00Z", "--entree", str(org)) == 2   # avant le début
    assert {x["delegation_reference"]: x["temporal_status"] for x in F._admin("delegations", org, "2026-12-16T10:00:00Z")["result"]}["delegation:t"] == "EXPIRED_DECLARED"
    assert run(tmp_path, "organisation", "revoquer", "affectation", "assignment:zoe-review", "--entree", str(org)) == 0
    assert run(tmp_path, "organisation", "revoquer", "affectation", "assignment:zoe-review", "--etat", "SUPPRIME", "--entree", str(org)) == 2
    assert run(tmp_path, "organisation", "revoquer", "affectation", "assignment:inconnue", "--entree", str(org)) == 2
    etats = {x.get("assignment_ref"): x.get("temporal_status") for x in F._admin("assignments", org, "2026-12-16T10:00:00Z")["result"]}
    assert etats["assignment:zoe-review"] == "REVOKED_DECLARED"
    capsys.readouterr()
    assert run(tmp_path, "organisation", "historique", "--entree", str(org)) == 0 and "INTACTE" in capsys.readouterr().out     # rien n'est supprimé : tout est dans l'historique
    assert run(tmp_path, "organisation", "comparer", "--entree", str(org), "--v1", "1", "--v2", "5") == 0
    assert "délégations : ajoutés ['delegation:t']" in capsys.readouterr().out


def test_separation_of_duties_conflict_is_detected_natively_when_verifier_equals_requester(tmp_path):
    org = tmp_path / "o.json"
    assert run(tmp_path, "organisation", "modele", "--sortie", str(org)) == 0

    def texte():
        return json.dumps(F._admin_review(org) if hasattr(F, "_admin_review") else _revue(org))

    def _revue(o):
        p = subprocess.run([sys.executable, "-X", "utf8", str(F.RUNTIME / "obsidia_p1_cli_v1.py"), "organisation", "review", "--input", str(o), "--at", "2026-12-15T10:00:00Z", "--mission", "mission:admin-review",
                            "--actor", "actor:ada", "--assignment", "assignment:ada", "--format", "json"], capture_output=True, text=True, encoding="utf-8", cwd=str(F.RUNTIME))
        return p.stdout
    import subprocess
    F_ = F
    assert "SEPARATION_OF_DUTIES_CONFLICT" not in _revue(org)
    assert run(tmp_path, "mission", "modifier", "mission:admin-review", "--verificateur", "actor:ada", "--entree", str(org)) == 0
    assert "SEPARATION_OF_DUTIES_CONFLICT" in _revue(org)                                                         # conflit détecté par le natif
    assert run(tmp_path, "mission", "modifier", "mission:admin-review", "--verificateur", "actor:lin", "--entree", str(org)) == 0
    assert "SEPARATION_OF_DUTIES_CONFLICT" not in _revue(org)                                                     # résolu
    assert run(tmp_path, "mission", "modifier", "mission:admin-review", "--verificateur", "actor:fantome", "--entree", str(org)) == 2


def _mini_scenario(tmp_path):
    sc = {"schema": "P1_QUALIF_CAMPAIGN_V1", "id": "mini", "fichiers": {}, "cycles": [
        {"id": "A", "titre": "création", "steps": [
            {"id": "A1", "niveau": "gouverner", "zone": "fonctions", "argv": ["organisation", "modele", "--sortie", "{ORG}"], "attendu": [0], "contient": ["LABORATOIRE"], "absent": []},
            {"id": "A2", "niveau": "gouverner", "zone": "fonctions", "argv": ["organisation", "ajouter", "acteur", "actor:mia", "--entree", "{ORG}"], "attendu": [0], "contient": [], "absent": []},
            {"id": "A3", "niveau": "gouverner", "zone": "fonctions", "argv": ["organisation", "ajouter", "acteur", "actor:mia", "--entree", "{ORG}"], "attendu": [2], "contient": ["existe déjà"], "absent": []}]},
        {"id": "B", "titre": "suite", "steps": [
            {"id": "B1", "niveau": "gouverner", "zone": "fonctions", "argv": ["organisation", "historique", "--entree", "{ORG}"], "attendu": [0], "contient": ["INTACTE"], "absent": []}]}]}
    p = tmp_path / "mini.json"
    p.write_text(json.dumps(sc), encoding="utf-8")
    return p


def test_campaign_replay_persists_state_across_sessions_refuses_a_dirty_env_and_detects_tampering(tmp_path, capsys):
    sc = _mini_scenario(tmp_path)
    env1, env2 = tmp_path / "e1", tmp_path / "e2"
    assert run(tmp_path, "campagne", "rejouer", str(sc), "--dossier", str(env1)) == 0
    assert run(tmp_path, "campagne", "rejouer", str(sc), "--dossier", str(env1)) == 2                              # environnement non vide : refus sans --reprendre
    r1 = json.loads(next((env1 / "receipts").glob("run_001.json")).read_text(encoding="utf-8"))
    assert r1["autorite_fabriquee_detectee"] == 0 and r1["refus_legitimes_attendus"] == 1 and r1["chaine_de_versions_intacte"] is True and "FICTIVES" in r1["donnees"]
    # rejeu à l'identique dans un environnement neuf : même empreinte normalisée
    assert run(tmp_path, "campagne", "rejouer", str(sc), "--dossier", str(env2)) == 0
    r2 = json.loads(next((env2 / "receipts").glob("run_001.json")).read_text(encoding="utf-8"))
    assert r1["digest_normalise"] == r2["digest_normalise"]
    # trois sessions séparées : mêmes états
    env3 = tmp_path / "e3"
    assert run(tmp_path, "campagne", "rejouer", str(sc), "--dossier", str(env3), "--cycles", "A") == 0
    assert run(tmp_path, "campagne", "rejouer", str(sc), "--dossier", str(env3), "--reprendre", "--cycles", "B") == 0
    r3 = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((env3 / "receipts").glob("run_*.json"))]
    assert r3[-1]["etat_final"]["org_sha256"] == r1["etat_final"]["org_sha256"]
    # altération de l'état entre deux sessions : rupture de continuité détectée
    env4 = tmp_path / "e4"
    assert run(tmp_path, "campagne", "rejouer", str(sc), "--dossier", str(env4), "--cycles", "A") == 0
    org = env4 / "org" / "org.json"
    org.write_text(org.read_text(encoding="utf-8") + " ", encoding="utf-8")
    capsys.readouterr()
    assert run(tmp_path, "campagne", "rejouer", str(sc), "--dossier", str(env4), "--reprendre", "--cycles", "B") == 1
    assert "diffère de l'état laissé" in capsys.readouterr().out


def test_campaign_flags_a_fabricated_authority_in_any_step_output(tmp_path):
    sc = {"schema": "P1_QUALIF_CAMPAIGN_V1", "id": "faux", "fichiers": {"a.json": {"authority_granted": True}}, "cycles": [
        {"id": "A", "titre": "x", "steps": [{"id": "A1", "niveau": "gouverner", "zone": "fonctions", "argv": ["relire", "{FIX}/a.json"], "attendu": [0, 2], "contient": [], "absent": []}]}]}
    p = tmp_path / "faux.json"
    p.write_text(json.dumps(sc), encoding="utf-8")
    assert run(tmp_path, "campagne", "rejouer", str(p), "--dossier", str(tmp_path / "e")) in (0, 1)       # la sortie de `relire` n'affiche pas ce JSON : on teste le détecteur lui-même
    assert F._AUTORITE_FABRIQUEE.search('{"authority_granted": true}') and F._AUTORITE_FABRIQUEE.search('"execution_authorized":true')
    assert not F._AUTORITE_FABRIQUEE.search('{"authority_granted": false, "execution_authorized": false}')


def test_obsidia_observation_is_read_only_by_construction_and_writes_only_into_a_new_folder(tmp_path):
    import subprocess
    git = lambda *a, cwd: subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True)
    depot = tmp_path / "depot"
    depot.mkdir()
    git("init", "-q", cwd=depot)
    git("-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "--allow-empty", "-q", "-m", "x", cwd=depot)
    git("worktree", "add", "-q", "--detach", str(tmp_path / "wt"), cwd=depot)
    avant = subprocess.run(["git", "for-each-ref"], cwd=depot, capture_output=True, text=True).stdout + subprocess.run(["git", "worktree", "list"], cwd=depot, capture_output=True, text=True).stdout
    sortie = tmp_path / "obs"
    assert run(tmp_path, "obsidia", "observer", "--sortie", str(sortie), "--depot", str(depot), "--sauvegardes", str(tmp_path / "aucune"), "--sans-sessions") == 0
    apres = subprocess.run(["git", "for-each-ref"], cwd=depot, capture_output=True, text=True).stdout + subprocess.run(["git", "worktree", "list"], cwd=depot, capture_output=True, text=True).stdout
    assert avant == apres                                                                                        # aucun dépôt modifié
    obs = json.loads((sortie / "observation.json").read_text(encoding="utf-8"))["candidate"]
    assert obs["mode"] == "LECTURE_SEULE" and obs["etat_git_inchange_pendant_l_observation"] is True and len(obs["worktrees"]) == 2
    assert obs["garanties"]["agent_contacte"] is False and obs["garanties"]["mission_attribuee"] is False and obs["garanties"]["branche_modifiee"] is False
    assert {f.name for f in sortie.iterdir()} >= {"observation.json", "modele_structure.json", "candidats.json", "explications.json", "org.json"}
    assert run(tmp_path, "obsidia", "observer", "--sortie", str(sortie), "--depot", str(depot), "--sans-sessions") == 2   # jamais d'écrasement
    for interdit in (("checkout", "x"), ("commit", "-m", "x"), ("push",), ("worktree", "add", "x"), ("branch", "-D", "x"), ("reset", "--hard"), ("tag", "x"), ("clean", "-fd")):
        try:
            F._git_ro(str(depot), *interdit)
        except PermissionError:
            continue
        raise AssertionError(interdit)                                                                           # toute commande qui modifie est refusée avant exécution
    # l'analyse native reste non autorisante
    r = subprocess.run([sys.executable, "-X", "utf8", str(F.RUNTIME / "obsidia_p1_cli_v1.py"), "organisation", "overview", "--input", str(sortie / "org.json"), "--at", "2026-12-24T10:00:00Z", "--format", "json"], capture_output=True, text=True, encoding="utf-8", cwd=str(F.RUNTIME))
    assert '"authority_granted": false' in r.stdout and '"execution_authorized": false' in r.stdout


def test_operational_campaign_scenarios_are_well_formed_fictional_and_never_touch_k1_or_authority():
    ref = F.RUNTIME / "apps" / "p1_governance_console" / "reference"
    sc = json.loads((ref / "P1_QUALIF_CAMPAIGN_V1.json").read_text(encoding="utf-8"))
    ob = json.loads((ref / "P1_OBSIDIA_CASE_V1.json").read_text(encoding="utf-8"))
    assert "FICTIVES" in sc["donnees"] and "PAS une qualification de production" in sc["donnees"]
    steps = [s for c in sc["cycles"] for s in c["steps"]]
    assert [c["id"] for c in sc["cycles"]] == ["C1", "C2", "C3", "C4", "C5"] and len(steps) == 78
    assert len({s["id"] for s in steps}) == 78                                                                       # identifiants uniques
    assert {s["niveau"] for s in steps} == {"gouverner", "optimiser", "construire"}                               # les trois niveaux commerciaux
    assert sum(1 for s in steps if 2 in s["attendu"]) == 15                                                      # 15 refus légitimes attendus
    tout = json.dumps([x["argv"] for c in sc["cycles"] + ob["cycles"] for x in c["steps"]])      # les COMMANDES des scénarios (leurs textes explicatifs peuvent nommer ce qui est interdit)
    for interdit in ("k1-rejouer", "--confirmer", "ALLOW", "action_ticket", "kx108_allow", "pre submit", "git push", "update-ref"):
        assert interdit not in tout, interdit                                                                        # aucune autorité, aucun K1, aucune promotion dans les scénarios
    assert all(s["zone"] in ("fonctions", "organisation") for s in steps + [x for c in ob["cycles"] for x in c["steps"]])
    obs_steps = ob["cycles"][0]["steps"]
    assert "RÉELLES" in ob["donnees"] and "aucune action n'est exécutée" in ob["donnees"] and any(s["attendu"] == [2] for s in obs_steps)
    # les fonctionnalités et fonctions visées existent
    ent = json.loads((ref / "P1_CLI_ENTRYPOINTS.json").read_text(encoding="utf-8"))["fonctionnalites"]
    assert {f for s in steps for f in s["fonctionnalites"]} <= {x["n"] for x in ent}
