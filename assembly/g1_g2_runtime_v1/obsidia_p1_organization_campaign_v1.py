"""Campagne GOUVERNER (P1-METADATA-04) : une organisation FICTIVE gouvernée sur cinq périodes par la chaîne existante, puis altérations réelles de ces mêmes périodes.

Remplacement temporaire, suspension d'un agent après incident, réorganisation des services, départ. Laboratoire uniquement : aucune personne réelle, aucune autorisation.
"""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import obsidia_p1_chain_organs_v1 as B
import obsidia_p1_governance_depth_v1 as D
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_reunification_v1 as U

ORG, JUR = "org:synthetic", "jurisdiction:org-synthetic"
T = {"T0": "2026-12-15T10:00:00Z", "T1": "2027-01-10T10:00:00Z", "T2": "2027-01-25T10:00:00Z", "T3": "2027-02-10T10:00:00Z", "T4": "2027-03-01T10:00:00Z"}
TITRES = {"T0": "établissement", "T1": "remplacement temporaire et délégation close", "T2": "incident, agent suspendu, examen contradictoire", "T3": "réorganisation des services et plan de capacité", "T4": "départ et reprise des responsabilités"}


def _affectation(ref, acteur, fonction, service, resp, ress, debut="2026-01-01T00:00:00Z", rel="EMPLOYMENT") -> dict:
    return {"assignment_ref": ref, "organization_ref": ORG, "actor_ref": acteur, "function_ref": fonction, "role_record_id": "role:review", "unit_ref": service, "responsibility_refs": resp, "resource_refs": ress, "mission_ref": None, "contract_ref": None,
            "organization_relationship_kind": rel, "scope_refs": ["scope:org"], "mandate_ref": None, "declaration_sha256": N._sha(ref), "claim_state": "DECLARED", "lifecycle_state": "DECLARED_ACTIVE", "valid_from_utc": debut, "expires_utc": "2028-01-01T00:00:00Z",
            "validity_kind": "FIXED_TERM", "temporal_basis_refs": ["time:synthetic"], "provenance_refs": ["fixture:" + ref], "evidence_refs": ["evidence:" + ref]}


def _transition(ref, genre, quand, **x) -> dict:
    return {"transition_ref": "transition:" + ref, "transition_kind": genre, "effective_at_utc": quand, "reference_time_utc": quand, "reason_ref": "reason:" + ref, "scope_refs": ["scope:org"], "provenance_refs": ["fixture:" + ref], "evidence_refs": ["evidence:" + ref], **x}


def _mission(ref, service, responsable, candidats, taches, ressources, **x) -> dict:
    return {"mission_ref": ref, "organization_ref": ORG, "objective_ref": "objective:" + ref[8:], "unit_ref": service, "lead_actor_ref": responsable, "candidate_actor_refs": candidats, "task_refs": taches, "resource_refs": ressources, "document_state": "PROPOSED",
            "evidence_refs": ["evidence:" + ref[8:]], "provenance_refs": ["fixture:" + ref[8:]], "required_capability_refs": [], **x}


def _tache(ref, mission, acteurs, ressources, genre="WORK") -> dict:
    return {"task_ref": ref, "mission_ref": mission, "task_kind": genre, "actor_refs": acteurs, "resource_refs": ressources, "outcome_refs": ["outcome:" + ref[5:]]}


def _observation(ref, ressource, valeur, unite, statut="SHARED_DECLARED") -> dict:
    return {"observation_ref": "observation:" + ref, "resource_ref": ressource, "status": statut, "capacity_value": valeur, "capacity_unit": unite, "valid_from_utc": "2026-01-01T00:00:00Z", "valid_to_utc": "2028-01-01T00:00:00Z", "evidence_refs": ["evidence:observation-" + ref]}


def etablir() -> dict:
    """T0, par les constructeurs natifs."""
    import scripts.obsidia_p1_functions_cli_v1 as F
    from obsidia_product_mission_delegation_review_v1 import build_mission_delegation_extension
    from obsidia_product_organization_assignments_v1 import build_organization_actor_assignment_extension
    demo = json.loads(Path(F.DEFAULT_INPUT).read_text(encoding="utf-8"))
    c1, ac = demo["company_model_snapshot"], demo["actor_assignment_extension"]
    pers = lambda n: {**copy.deepcopy(ac["actors"][0]), "actor_ref": "actor:" + n, "identity_ref": "identity:" + n, "evidence_refs": ["evidence:actor-" + n], "provenance_refs": ["fixture:actor-" + n]}  # noqa: E731
    prov = lambda x, r: {**x, "provenance_refs": ["fixture:" + r], "evidence_refs": ["evidence:" + r]}  # noqa: E731
    b02 = build_organization_actor_assignment_extension(
        company_model_snapshot=c1, actors=ac["actors"] + [pers("mia"), pers("noe")], units=ac["units"],
        responsibilities=[prov({**ac["responsibilities"][0], "responsibility_ref": "responsibility:" + r}, "responsibility-" + r) for r in ("review", "audit", "exploitation")],
        resources=[prov(r, r["resource_ref"].replace(":", "-")) for r in ac["resources"]],
        assignments=[_affectation("assignment:ada", "actor:ada", "function:review", "unit:admin", ["responsibility:review"], ["tool:desk"]), _affectation("assignment:lin", "actor:lin", "function:review", "unit:admin", ["responsibility:review"], ["tool:desk"]),
                     _affectation("assignment:agent", "agent:triage", "function:triage", "unit:it", ["responsibility:exploitation"], ["software:triage"], rel="ORGANIZATIONAL_ROLE"), _affectation("assignment:mia", "actor:mia", "function:audit", "unit:admin", ["responsibility:audit"], ["tool:desk"]),
                     _affectation("assignment:noe", "actor:noe", "function:exploitation", "unit:it", ["responsibility:exploitation"], ["software:triage"])])
    from obsidia_product_organization_lifecycle_v1 import build_organization_lifecycle_extension
    b03 = build_organization_lifecycle_extension(company_model_snapshot=c1, actor_assignment_extension=b02, units=[{"unit_ref": u["unit_ref"], "unit_kind": u["unit_kind"], "provenance_refs": ["fixture:" + u["unit_ref"][5:]]} for u in ac["units"]], relations=[], transitions=TRANSITIONS["T0"]())
    return {**{k: v for k, v in demo.items() if not k.endswith("_extension")}, "actor_assignment_extension": b02, "organization_lifecycle_extension": b03, "mission_extension": build_mission_delegation_extension(company_model_snapshot=c1, actor_assignment_extension=b02, organization_lifecycle_extension=b03, **missions("T0"))}


# ce que chaque période annonce pour la suivante
TRANSITIONS = {
    "T0": lambda: [_transition("remplacer-ada", "TEMPORARY_REPLACEMENT", "2027-01-05T00:00:00Z", source_assignment_ref="assignment:ada", proposed_assignment=_affectation("assignment:lin-interim", "actor:lin", "function:review", "unit:admin", ["responsibility:review"], ["tool:desk"], "2027-01-05T00:00:00Z"))],
    "T1": lambda: [_transition("suspendre-triage", "SUSPEND_ASSIGNMENT", "2027-01-20T00:00:00Z", source_assignment_ref="assignment:agent")],
    "T2": lambda: [_transition("creer-ops", "UNIT_CREATE", "2027-02-01T00:00:00Z", proposed_unit={"unit_ref": "unit:ops", "unit_kind": "SERVICE", "provenance_refs": ["fixture:ops"]}),
                   _transition("muter-noe", "TRANSFER_ASSIGNMENT", "2027-02-02T00:00:00Z", source_assignment_ref="assignment:noe", proposed_assignment=_affectation("assignment:noe-ops", "actor:noe", "function:exploitation", "unit:ops", ["responsibility:exploitation"], ["software:triage"], "2027-02-02T00:00:00Z")),
                   _transition("fermer-it", "UNIT_CLOSE", "2027-02-03T00:00:00Z", target_unit_ref="unit:it")],
    "T3": lambda: [_transition("remplacer-mia", "PERMANENT_REPLACEMENT", "2027-02-20T00:00:00Z", source_assignment_ref="assignment:mia", proposed_assignment=_affectation("assignment:ada-audit", "actor:ada", "function:audit", "unit:admin", ["responsibility:audit"], ["tool:desk"], "2027-02-20T00:00:00Z"))],
    "T4": lambda: []}


def missions(t: str) -> dict:
    """Missions, tâches, délégations et observations déclarées à chaque période."""
    n = int(t[1])
    chef, verif = ("actor:ada", "actor:lin") if n == 0 else ("actor:lin", "actor:mia") if n < 4 else ("actor:lin", "actor:ada")
    tri, service = (["agent:triage"] if n < 2 else ["actor:noe"]), "unit:it" if n < 3 else "unit:ops"
    audit = "actor:mia" if n < 4 else "actor:ada"
    return {
        "missions": [_mission("mission:relecture", "unit:admin", chef, [chef, verif], ["task:reception", "task:relire", "task:verifier"], ["tool:desk"], requester_role_ref=chef, verifier_role_ref=verif, responsibility_refs=["responsibility:review"], deadline_utc="2027-06-01T00:00:00Z"),
                     _mission("mission:exploitation", service, "actor:noe", ["actor:noe", *tri], ["task:trier", "task:reparer"], ["software:triage", "tool:desk"], responsibility_refs=["responsibility:exploitation"]),
                     _mission("mission:audit", "unit:admin", audit, [audit], ["task:auditer"], ["tool:desk"], responsibility_refs=["responsibility:audit"])],
        "tasks": [_tache("task:reception", "mission:relecture", [chef], ["tool:desk"], "INTAKE"), _tache("task:relire", "mission:relecture", [chef], ["tool:desk"]), _tache("task:verifier", "mission:relecture", [verif], ["tool:desk"], "VERIFY"),
                  _tache("task:trier", "mission:exploitation", tri, ["software:triage"], "TRIAGE"), _tache("task:reparer", "mission:exploitation", ["actor:noe"], ["software:triage", "tool:desk"]), _tache("task:auditer", "mission:audit", [audit], ["tool:desk"], "AUDIT")],
        "dependencies": [{"dependency_ref": f"dependency:{b}-{a}", "mission_ref": "mission:" + m, "from_task_ref": "task:" + a, "to_task_ref": "task:" + b, "kind": "SEQUENTIAL"} for m, a, b in (("relecture", "relire", "reception"), ("relecture", "verifier", "relire"), ("exploitation", "reparer", "trier"))],
        "capability_claims": [],
        "resource_observations": [_observation("desk", "tool:desk", 2, "poste"), _observation("triage", "software:triage", 1, "licence")],
        "delegation_candidates": [{"delegation_ref": "delegation:relecture", "organization_ref": ORG, "mission_ref": "mission:relecture", "assignor_ref": "actor:ada", "delegatee_ref": "actor:lin", "assignment_ref": "assignment:lin", "function_ref": "function:review", "scope_refs": ["scope:org"], "resource_refs": ["tool:desk"],
                                   "operation_refs": ["operation:review"], "limits": ["limit:read-only"], "conditions": [], "parent_mandate_ref": None, "subdelegation_requested": False, "valid_from_utc": "2026-12-15T00:00:00Z", "expires_utc": "2027-06-01T00:00:00Z" if n == 0 else "2027-01-05T00:00:00Z",
                                   "verification_state": "DECLARED", "evidence_refs": ["evidence:delegation"]}],
        "separation_policies": [{"policy_ref": "policy:separation", "organization_ref": ORG, "mission_ref": "mission:relecture", "role_a_ref": "REQUESTER", "role_b_ref": "VERIFIER", "rule": "MUST_DIFFER", "evidence_refs": ["evidence:policy"]}]}


BESOINS = {t: {"duree_h": d, "origine": o, "ressources": {r: {"quantite": 1, "unite": "poste" if r == "tool:desk" else "licence"} for r in rs}} for t, d, o, rs in (
    ("task:reception", 2, "MESUREE", ["tool:desk"]), ("task:relire", 5, "SUPPOSEE", ["tool:desk"]), ("task:verifier", 3, "SUPPOSEE", ["tool:desk"]), ("task:trier", 4, "MESUREE", ["software:triage"]), ("task:reparer", 6, "SUPPOSEE", ["software:triage", "tool:desk"]), ("task:auditer", 8, "SUPPOSEE", ["tool:desk"]))}


def contexte_de(t: str, prec: dict | None) -> dict:
    ctx = B.contexte()
    ctx["periode_precedente"] = prec
    if t == "T2":
        ctx["incidents"] = [{"incident_ref": "incident:mesure-divergente", "classe_signalee": "TECHNICAL_ERROR", "etat_des_preuves": "PARTIAL", "revue_competente": "NOT_REVIEWED", "sujet_ref": "agent:triage", "preuves": ["evidence:mesure-a", "evidence:mesure-b"], "correction_ref": "correction:suspendre-triage",
                             "contributions": [{"actor_ref": "agent:triage", "causal_role": "classement", "evidence_refs": ["evidence:mesure-a"]}, {"actor_ref": "actor:noe", "causal_role": "supervision", "evidence_refs": ["evidence:mesure-b"]}],
                             "examen": {"axes": ["juridiction", "acteurs", "circonstances", "causalite"], "referents": {"juridiction": [JUR], "acteurs": ["agent:triage", "actor:noe"], "circonstances": ["circonstance:deux-mesures"], "causalite": ["cause:inconnue"]}, "juridiction": JUR, "autorite": "authority:declared",
                                        "politique": "policy:incident-v1", "perspectives": ctx["perspectives"], "versions": {"agent:triage": "perspective:instrument-a", "actor:noe": "perspective:witness-b"}}}]
    if t == "T3":
        ctx["decisions_internes"] = [{"mandat": {"organization_ref": ORG, "organization_jurisdiction": JUR, "functions": ["function:exploitation"], "rights": ["operation:reorganiser"], "duties": ["duty:tracer"], "limits": ["limit:interne"]},
                                      "decision": {"operation": "operation:reorganiser", "target_jurisdiction": JUR, "affected_individual_ref": "actor:noe", "evidence_refs": ["evidence:muter-noe"], "causal_contributions": [{"actor_ref": "actor:lin", "causal_role": "proposition", "evidence_refs": ["evidence:muter-noe"]}]}}]
    if t in ("T3", "T4"):
        ctx["capacite"] = {"besoins": copy.deepcopy(BESOINS)}
    if t == "T4":
        ctx["departs"] = [{"identity_ref": "identity:mia", "leaving_jurisdiction": JUR, "retained_skill_refs": ["skill:audit"], "personal_private_refs": ["private:mia"], "organization_confidential_refs": ["confidential:registre"], "work_product_refs": ["work:rapport-audit"], "deletion_requested": True, "lawful_retention_state": "UNKNOWN"}]
        ctx["preuves_archivees"] = ["evidence:creer-ops", "evidence:muter-noe", "evidence:fermer-it"]
    else:
        ctx["preuves_archivees"] = {"T1": ["evidence:remplacer-ada"], "T2": ["evidence:suspendre-triage"], "T3": ["evidence:creer-ops", "evidence:fermer-it", "evidence:mesure-a", "evidence:mesure-b", "evidence:muter-noe"]}.get(t, [])
    if t == "T4":
        ctx["preuves_archivees"] += ["evidence:remplacer-ada", "evidence:suspendre-triage", "evidence:mesure-a", "evidence:mesure-b", "evidence:remplacer-mia"]
    elif t in ("T2", "T3"):
        ctx["preuves_archivees"] += ["evidence:remplacer-ada", "evidence:suspendre-triage"]
    return ctx


def _vues(org: dict, at: str, base: Path) -> dict:
    import scripts.obsidia_p1_functions_cli_v1 as F
    f = base / ("org_" + N._sha(org)[:12] + ".json")
    f.write_text(json.dumps(org, ensure_ascii=False), encoding="utf-8")
    with ThreadPoolExecutor(4) as ex:
        return dict(zip(U.OPERATIONS_ADMIN, ex.map(lambda op: F._admin(op, f, at), U.OPERATIONS_ADMIN)))


def organisations() -> dict:
    o = {"T0": etablir()}
    for a, b in zip(T, list(T)[1:]):
        o[b] = D.materialiser(o[a], T[b], missions=missions(b), transitions=TRANSITIONS[b]())
    return o


# ───────────── altérations : chacune modifie réellement une période, et la chaîne doit s'arrêter à l'étape indiquée ─────────────
def _reecrire(o: dict, t: str, **x) -> dict:
    """Reconstruit la période t en changeant ce qui est donné (missions, transitions de la période précédente)."""
    a = list(T)[int(t[1]) - 1]
    avant = o[a] if "transitions_avant" not in x else D.materialiser(o[list(T)[int(a[1]) - 1]], T[a], missions=missions(a), transitions=x["transitions_avant"])
    return {"prec_org": avant, "org": D.materialiser(avant, T[t], missions={**missions(t), **x.get("missions", {})}, transitions=x.get("transitions", TRANSITIONS[t]()))}


def _change(o, t, cle, ref, **v):
    m = missions(t)
    champ = {"missions": "mission_ref", "tasks": "task_ref", "delegation_candidates": "delegation_ref"}[cle]
    return _reecrire(o, t, missions={cle: [{**x, **v} if x[champ] == ref else x for x in m[cle]]})


def _non_declare(o, c):
    """Le service d'une affectation change sans transition : la déclaration est rescellée, donc intègre, mais elle ne suit pas de la période précédente."""
    p = copy.deepcopy(o["T0"])
    p["organization_lifecycle_extension"]["transitions"].append(_transition("cachee", "TRANSFER_ASSIGNMENT", "2027-01-06T00:00:00Z", source_assignment_ref="assignment:noe", proposed_assignment=_affectation("assignment:noe-admin", "actor:noe", "function:exploitation", "unit:admin", ["responsibility:exploitation"], ["software:triage"], "2027-01-06T00:00:00Z")))
    from obsidia_product_organization_lifecycle_v1 import build_organization_lifecycle_extension
    x = p["organization_lifecycle_extension"]
    p["organization_lifecycle_extension"] = build_organization_lifecycle_extension(company_model_snapshot=p["company_model_snapshot"], actor_assignment_extension=p["actor_assignment_extension"], units=x["units"], relations=[], transitions=[{k: v for k, v in y.items() if not k.startswith("expected_")} for y in x["transitions"]])
    return {"prec_org": o["T0"], "org": D.materialiser(p, T["T1"], missions=missions("T1"), transitions=TRANSITIONS["T1"]())}


def _ctx(chemin, valeur):
    def f(o, c):
        x = c
        for k in chemin[:-1]:
            x = x[k]
        x[chemin[-1]] = valeur
    return f


ALTERATIONS = {
    "changement-non-declare": ("T1", "EVOLUTION DE L'ORGANISATION", _non_declare, "un acteur change de service sans transition déclarée"),
    "responsable-absent": ("T1", "EVOLUTION DE L'ORGANISATION", lambda o, c: _change(o, "T1", "missions", "mission:relecture", lead_actor_ref="actor:ada"), "la mission garde pour responsable une personne remplacée"),
    "delegation-orpheline": ("T1", "EVOLUTION DE L'ORGANISATION", lambda o, c: _change(o, "T1", "delegation_candidates", "delegation:relecture", expires_utc="2027-06-01T00:00:00Z"), "la délégation reste en vigueur après le départ du délégant"),
    "separation-rompue": ("T1", "DOSSIERS DE MISSION", lambda o, c: _change(o, "T1", "missions", "mission:relecture", verifier_role_ref="actor:lin"), "le demandeur vérifie son propre travail"),
    "histoire-reecrite": ("T2", "EVOLUTION DE L'ORGANISATION", lambda o, c: _reecrire(o, "T2", transitions=[*TRANSITIONS["T2"](), _transition("antidatee", "SUSPEND_ASSIGNMENT", "2026-12-20T00:00:00Z", source_assignment_ref="assignment:mia")]), "une transition antidatée est ajoutée après coup"),
    "agent-suspendu-actif": ("T2", "EVOLUTION DE L'ORGANISATION", lambda o, c: _change(o, "T2", "tasks", "task:trier", actor_refs=["agent:triage"]), "la tâche reste confiée à l'agent suspendu"),
    "partie-non-entendue": ("T2", "EXAMEN CONTRADICTOIRE", lambda o, c: c["incidents"][0]["examen"]["versions"].pop("actor:noe") and None, "une partie en cause n'a aucune version liée"),
    "restitution-partiale": ("T2", "EXAMEN CONTRADICTOIRE", lambda o, c: _partiale(c), "la mesure contraire disparaît de la restitution"),
    "cause-sans-preuve": ("T2", "INCIDENT", _ctx(("incidents", 0, "contributions", 1, "evidence_refs"), []), "une contribution causale sans preuve"),
    "service-ferme": ("T3", "EVOLUTION DE L'ORGANISATION", lambda o, c: _change(o, "T3", "missions", "mission:exploitation", unit_ref="unit:it"), "la mission reste rattachée au service fermé"),
    "hors-juridiction": ("T3", "DECISION INTERNE", _ctx(("decisions_internes", 0, "decision", "target_jurisdiction"), "jurisdiction:autre"), "la décision vise une autre juridiction"),
    "capacite-depassee": ("T3", "PLANIFIER LA CAPACITE", _ctx(("capacite", "besoins", "task:reparer", "ressources", "tool:desk", "quantite"), 3), "une tâche demande plus que la capacité observée"),
    "transitions-concurrentes": ("T3", "EVOLUTION DE L'ORGANISATION", lambda o, c: {"prec_org": _concurrentes(o), "org": o["T3"]}, "deux changements incompatibles visent la même affectation au même instant"),
    "obligation-perdue": ("T4", "CONTINUITE DES OBLIGATIONS", lambda o, c: _obligation(o), "le départ laisse une responsabilité sans titulaire"),
    "preuve-perdue": ("T4", "CONSERVATION DES PREUVES", lambda o, c: c["preuves_archivees"].remove("evidence:mesure-b"), "une preuve d'incident n'est ni présente ni archivée"),
}


def _partiale(c):
    p = c["incidents"][0]["examen"]["perspectives"] = copy.deepcopy(c["incidents"][0]["examen"]["perspectives"])
    p["restitution"] = [x for x in p["restitution"] if "12 bars" not in x]


def _concurrentes(o):
    return D.materialiser(o["T1"], T["T2"], missions=missions("T2"), transitions=[*TRANSITIONS["T2"](), _transition("suspendre-noe", "SUSPEND_ASSIGNMENT", "2027-02-02T00:00:00Z", source_assignment_ref="assignment:noe")])


def _obligation(o):
    fin = [_transition("terminer-mia", "END_ASSIGNMENT", "2027-02-20T00:00:00Z", source_assignment_ref="assignment:mia")]
    m = missions("T4")
    for x in m["missions"]:                                                 # la mission est bien reprise : seule la responsabilité disparaît
        if x["mission_ref"] == "mission:audit":
            x["lead_actor_ref"], x["candidate_actor_refs"] = "actor:lin", ["actor:lin"]
    for x in m["missions"]:
        if x["mission_ref"] == "mission:relecture":
            x["verifier_role_ref"], x["candidate_actor_refs"] = "actor:noe", ["actor:lin", "actor:noe"]
    for x in m["tasks"]:
        x["actor_refs"] = {"task:auditer": ["actor:lin"], "task:verifier": ["actor:noe"]}.get(x["task_ref"], x["actor_refs"])
    return _reecrire(o, "T4", transitions_avant=fin, missions=m)


def _alterer(a: tuple) -> dict:
    nom, orgs, prec, vues, porte = a
    t, etape, alterer, quoi = ALTERATIONS[nom]
    base = Path(tempfile.mkdtemp(prefix="p1alt_"))
    ctx = contexte_de(t, copy.deepcopy(prec[t]))
    x = alterer(orgs, ctx) or {}
    if x.get("prec_org"):
        ctx["periode_precedente"]["organisation"] = x["prec_org"]
    try:
        r = U.chaine_gouverner(x.get("org", orgs[t]), admin=vues[t].get, porte=porte, contexte=ctx, base=base, at=T[t], organes=("missions", "evolution", "obligations", "decisions", "incidents", "preuves", "capacite"))
    finally:
        N._muet(shutil.rmtree, base, True)
    refus = r["dossier_de_relecture"]["refus"]
    return {"alteration": nom, "periode": t, "quoi": quoi, "etape_attendue": etape, "refus": refus, "arret": r["status"] == "CHAINE_ARRETEE" and etape in refus, "autorisee": r["execution_authorized"] or r["action_ticket_issued"]}


def _periode(a: tuple) -> dict:
    t, org, prec, vues, porte = a
    base = Path(tempfile.mkdtemp(prefix="p1per_"))
    from obsidia_p1_organ_trials_v1 import temoin_laboratoire
    n = list(T).index(t) + 1
    try:
        r = U.chaine_gouverner(org, admin=vues.get, porte=porte, contexte={**contexte_de(t, prec), "temoin": temoin_laboratoire(N._sha(org), n, n)}, base=base, at=T[t])      # témoin de laboratoire : le compteur avance à chaque période
    finally:
        N._muet(shutil.rmtree, base, True)
    d = r["dossier_de_relecture"]
    return {"periode": t, "titre": TITRES[t], "at": T[t], "status": r["status"], "etapes": len(r["etapes"]), "chaine_sha256": r["chaine_sha256"], "refus": d["refus"], "signalements": d["signalements"], "etapes_conformes": [e["etape"] for e in r["etapes"] if e.get("conforme", True)], "autorisee": r["execution_authorized"] or r["action_ticket_issued"],
            "duree": [{k: e.get(k) for k in ("etape", "statut", "natif", "signalements")} for e in r["etapes"] if e["etape"] in ETAPES], "tete_historique": D.historique((prec["transitions"] if prec else []) + org["organization_lifecycle_extension"]["transitions"])["head_hash"]}


def derouler(*, alterations: bool = True, processus: int = 4) -> dict:
    """Cinq périodes complètes (tous les organes), chacune liée à la précédente ; puis quinze altérations, chacune sur la période concernée."""
    base = Path(tempfile.mkdtemp(prefix="p1camp_"))
    try:
        orgs, porte = organisations(), U.porte_noyau()
        with ThreadPoolExecutor(2) as ex:
            vues = dict(zip(T, ex.map(lambda t: _vues(orgs[t], T[t], base), T)))
    finally:
        N._muet(shutil.rmtree, base, True)
    precs, prec = {}, None
    for t in T:
        precs[t] = prec
        prec = D.periode_suivante(orgs[t], T[t], prec, contexte_de(t, prec))
    with ProcessPoolExecutor(processus) as ex:
        periodes = ex.map(_periode, [(t, orgs[t], precs[t], vues[t], porte) for t in T])
        faits = ex.map(_alterer, [(n, orgs, precs, vues, porte) for n in ALTERATIONS] if alterations else [])
        periodes, faits = list(periodes), list(faits)
    return {"schema": "P1_METADATA_04_GOVERNANCE_CAMPAIGN_V1", "donnees": "FICTIVES", "periodes": periodes, "periodes_conformes": sum(p["status"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" for p in periodes), "alterations": faits, "alterations_arretees": sum(f["arret"] for f in faits),
            "autorisations": sum(bool(x["autorisee"]) for x in periodes + faits), "porte": porte, **U.AUTORITE}


ETAPES = ("EVOLUTION DE L'ORGANISATION", "CONTINUITE DES OBLIGATIONS", "DECISION INTERNE", "DEPART D'UN ACTEUR", "INCIDENT", "EXAMEN CONTRADICTOIRE", "CONSERVATION DES PREUVES", "PLANIFIER LA CAPACITE")
