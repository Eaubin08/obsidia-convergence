"""Organes natifs dormants raccordés aux trois chaînes P1 (P1-METADATA-03).

Chaque fonction appelle un organe EXISTANT avec ses entrées réelles et rapporte son résultat. Aucun organe n'est réécrit, aucune réponse n'est simulée.
Une étape porte `conforme` (son refus arrête-t-il la chaîne ?) et `influence` :
  BLOQUANTE    : un refus arrête la chaîne ;
  CONSULTATIVE : l'avis est conservé et modifie le dossier de relecture, jamais l'autorité (Sigma).
NON SOUVERAIN : aucune approbation, aucun ticket, aucun PRE ALLOW n'est produit ici. Un refus natif attendu (HOLD) est un résultat, pas une panne.
"""
from __future__ import annotations

import hashlib
import io
import threading
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

RUNTIME = Path(__file__).resolve().parent
REPO = RUNTIME.parents[1]
for _p in (str(RUNTIME), str(RUNTIME / "scripts"), str(REPO)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

VALIDATION = REPO / "P1_CONSOLIDATION" / "07_VALIDATION"
DISPOSITIONS = VALIDATION / "P1_PRODUCT_BUILD10" / "CONSTITUTION_COVERAGE_MATRIX.json"
CONTEXTE = RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_REUNIFICATION_EXAMPLES_V1" / "CONTEXTE.json"


def _sha(v: Any) -> str:
    b = v if isinstance(v, bytes) else json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(b).hexdigest()


def _e(etape: str, statut: Any, organe: str, natif: str, conforme: bool, influence: str = "BLOQUANTE", **plus: Any) -> dict:
    return {"etape": etape, "statut": str(statut), "organe": organe, "natif": natif, "conforme": bool(conforme), "influence": influence, **plus}


_SOURDINE = {"verrou": threading.Lock(), "n": 0, "avant": None}


def _muet(f, *a, **k):
    """Les organes natifs écrivent des traces de diagnostic : elles ne doivent pas salir la sortie."""
    with _SOURDINE["verrou"]:                                                 # compté : deux fils qui se chevauchent ne doivent pas laisser la sortie détournée
        if not _SOURDINE["n"]:
            _SOURDINE["avant"], sys.stdout, sys.stderr = (sys.stdout, sys.stderr), io.StringIO(), io.StringIO()
        _SOURDINE["n"] += 1
    try:
        return f(*a, **k)
    finally:
        with _SOURDINE["verrou"]:
            _SOURDINE["n"] -= 1
            if not _SOURDINE["n"]:
                sys.stdout, sys.stderr = _SOURDINE["avant"]


# ───────────── workflows (fonction 7) ─────────────
def workflow(nom: str, noeuds: list[dict], aretes: list[tuple[str, str]], base: Path) -> dict:
    """Graphe candidat → registre natif persistant → relecture → validateur natif (références, cycles)."""
    import scripts.obsidia_p1_functions_cli_v1 as F
    reg = F._registry(base)
    wf = reg.save_workflow({"name": nom, "workflow_id": "p1-" + _sha([nom, noeuds, aretes])[:12], "planned_nodes": noeuds,
                            "planned_edges": [{"from": a, "to": b} for a, b in aretes]}, actor_id="p1:chaine")
    lu = reg.get_workflow(wf["workflow_id"])
    v = F._validate(lu)
    ok = v["valid"] and lu["fingerprint_sha256"] == wf["fingerprint_sha256"]
    return _e("WORKFLOW", f"{v['node_count']} étape(s), {v['edge_count']} liaison(s) : " + ("COHERENT" if ok else ",".join(sorted({x["code"] for x in v["errors"]})) or "RELECTURE_DIVERGENTE"),
              "workflows gouvernés", "ConsoleRegistry.save_workflow/get_workflow + validate_candidate_workflow_graph", ok, workflow_id=wf["workflow_id"], raisons=[x["detail"] for x in v["errors"]])


def workflow_organisation(org: dict, base: Path) -> dict:
    m = org["mission_extension"]
    return workflow("missions:" + str(m["organization_id"]), [{"id": t["task_ref"], "label": t["task_ref"], "actor_ref": (t["actor_refs"] or [None])[0], "assignment_state": "DECLARED"} for t in m["tasks"]],
                    [(d["to_task_ref"], d["from_task_ref"]) for d in m["dependencies"]], base)                      # la tâche dont on dépend passe avant


# ───────────── missions, contrats, ressources (BUILD04, 07, 11) ─────────────
def dossiers_missions(org: dict, at: str) -> tuple[dict, dict]:
    import obsidia_product_mission_delegation_review_v1 as M
    p = M.build_mission_delegation_review_profile(company_model_snapshot=org["company_model_snapshot"], actor_assignment_extension=org["actor_assignment_extension"],
                                                  organization_lifecycle_extension=org["organization_lifecycle_extension"], mission_extension=org["mission_extension"], reference_time_utc=at)
    dossiers = [M.build_governed_review_dossier(p, m["mission_ref"]) for m in p["missions"]]
    bloquees = {m["mission_ref"]: [t.get("task_reference") or t.get("task_ref") for t in M.blocking_tasks(p, m["mission_ref"])] for m in p["missions"]}
    erreurs = sorted({d["code"] for d in p["diagnostics"] if d["category"] == "ERROR"})
    ok = p["status"] == "BOUND_DECLARATIVE_REVIEW" and not erreurs and all(d["status"] == "REVIEW_PREPARATION_ONLY" for d in dossiers)
    return _e("DOSSIERS DE MISSION", p["status"] if ok else "REFUS:" + (",".join(erreurs) or p["status"]), "agents et délégations (BUILD04)",
              "build_mission_delegation_review_profile + build_governed_review_dossier + blocking_tasks", ok, dossiers=len(dossiers), acteurs_candidats={d["mission"]["mission_ref"]: len(d["actor_candidates"]) for d in dossiers if "mission" in d},
              taches_bloquees={k: v for k, v in bloquees.items() if v}, delegations=len(p["delegation_reviews"]), raisons=erreurs), p


def contrat_mission(ref: str, objectif: str, perimetre: list[str], ressources: list[str], sources: list[str], agent: str = "p1:candidat", politique: str = "NO_CLIENT_REAL_EFFECT") -> dict:
    return {"mission_id": ref, "objective": objectif, "scope": perimetre, "agent": agent, "tools": [], "skills": [], "resources": ressources, "environment": "laboratoire-isole",
            "source_refs": sources, "effect_policy": politique}


def contrats_et_ressources(contrats: list[dict], indisponibles: list[str], demandes: dict[str, list[str]]) -> list[dict]:
    """Contrats BUILD07 préparés, puis chaque ressource DEMANDÉE par le travail est présentée au contrôle BUILD11."""
    import obsidia_product_governed_execution_v1 as B7
    from obsidia_product_resource_admission_v1 import evaluate_resource_request
    prep = {c["mission_id"]: B7.evaluate_operation("PREPARE", contract=c) for c in contrats}
    interdits = {c["mission_id"]: B7.evaluate_operation("CLIENT_WRITE", contract=c)["status"] for c in contrats}
    ok = bool(contrats) and all(p["status"] == "PREPARED" for p in prep.values()) and set(interdits.values()) == {"REJECTED"}
    etapes = [_e("CONTRATS DE MISSION", "PREPARES" if ok else "REFUS:" + ",".join(f"{k}={p.get('reason') or p['status']}" for k, p in prep.items() if p["status"] != "PREPARED"), "exécution gouvernée (BUILD07)",
                 "validate_mission_contract + evaluate_operation", ok, contrats=len(contrats), ecriture_client=sorted(set(interdits.values())))]
    rs = {f"{c['mission_id']}→{r}": evaluate_resource_request(c, r, restricted_resources=indisponibles) for c in contrats for r in demandes.get(c["mission_id"], [])}
    rejets = {k: v["reason"] for k, v in rs.items() if v["status"] == "REJECTED"}
    etapes.append(_e("RESSOURCES", "REFUS" if rejets else f"{len(rs)} demande(s) en HOLD (mandat natif non vérifié)" if rs else "AUCUNE_DEMANDE", "admission des ressources (BUILD11)", "evaluate_resource_request", not rejets,
                     raisons=[f"{k} : {v}" for k, v in rejets.items()], motifs_hold=sorted({v["reason"] for v in rs.values() if v["status"] == "HOLD"})))
    return etapes


# ───────────── juridiction, séparation des pouvoirs, familles d'autorité (C02, C03, C10) ─────────────
def pouvoirs(ctx: dict, organisation: dict | None = None) -> list[dict]:
    from scripts import obsidia_constitutional_jurisdiction_v1 as J
    from scripts import obsidia_doctrine_authority_boundary_v1 as D
    from scripts import obsidia_founder_genesis_candidate_v1 as G
    from scripts import obsidia_p1_authority_registry_extension_v1 as X
    from scripts import obsidia_p1_vertical_convergence_v1 as V
    cc, op = ctx["contexte_constitutionnel"], ctx["contexte_constitutionnel"]["requested_action_ref"]
    hats = [J.Hat(h["function_ref"], h["jurisdiction_ref"], tuple(h["rights"]), tuple(h["duties"])) for h in ctx["casquettes"]]
    hat = J.select_hat(identity_ref=cc["declared_identity_ref"], hats=hats, function_ref=cc["function_ref"], jurisdiction_ref=cc["jurisdiction_ref"], operation=op)
    flux = [J.evaluate_information_flow(**f) for f in ctx.get("flux", [])]
    vert = V.resolve_vertical_authority(context_input=cc, required_scope="scope:review", mandate=None, operation=op)
    ok = hat["status"] == "CANDIDATE_HAT_MATCH" and all(f["status"] == "CANDIDATE_FLOW_WITHIN_SCOPE" for f in flux) and vert["context"]["status"] == "CONTEXT_STRUCTURE_VALID_UNQUALIFIED"
    et = [_e("JURIDICTION", hat["status"] if ok else "REFUS", "juridictions et contexte", "select_hat + evaluate_information_flow + resolve_vertical_authority", ok, flux=[f["status"] for f in flux],
             raisons=[x["reason"] for x in [hat, *flux] if x.get("reason")], mandat_actif=vert["status"], mandat_motifs=[b for b in vert["blockers"] if b])]
    roles = {r["actor_id"] + ":" + r["requested_action"]: D.evaluate_doctrine_boundary(D.ActorRequest(**r)) for r in ctx.get("demandes_acteurs", [])}
    art33 = V.qualify_article33_power(c875_resolution={}, requested_power="RESOURCES_AND_ADMINISTRATION", operation=op, jurisdiction=cc["jurisdiction_ref"])
    refus = {k: v["reason"] for k, v in roles.items() if not D.doctrine_candidate_is_admissible(v)}
    et.append(_e("SEPARATION DES POUVOIRS", "RESPECTEE" if roles and not refus else "REFUS" if refus else "NON_FOURNIE", "bornes d'autorité (article 33)", "evaluate_doctrine_boundary + qualify_article33_power", not refus,
                 demandes=len(roles), raisons=[f"{k} : {v}" for k, v in refus.items()], article_33=art33["status"] + ":" + str(art33.get("reason"))))
    familles, mauvais = {}, []
    for a in (organisation or {}).get("actor_assignment_extension", {}).get("actors", []):
        fam = ctx.get("familles", {}).get(a["actor_kind"])
        if not fam:
            mauvais.append(a["actor_ref"] + " : FAMILLE_NON_DECLAREE:" + a["actor_kind"])
            continue
        m = G.prepare_authority_mandate(mandate_id="candidat:" + a["actor_ref"], holder_id=a["actor_ref"], function=cc["function_ref"], jurisdiction=cc["jurisdiction_ref"], rights=[op], duties=["record_reason"],
                                        limits=["no_execution"], origin_authority_ref=cc["competent_authority_ref"], source_declaration_sha256=_sha(a), provenance_refs=a.get("provenance_refs") or ["p1:organisation"],
                                        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z", authority_family=fam[0], principal_kind=fam[1])
        v = X.validate_candidate_mandate(m)
        familles[a["actor_ref"]] = fam[0]
        if not v["valid"] or m["authorizing"] is not False:
            mauvais.append(a["actor_ref"] + " : MANDAT_CANDIDAT_INVALIDE")
    et.append(_e("FAMILLES D'AUTORITE", f"{len(familles)} acteur(s) classé(s)" if not mauvais else "REFUS", "relations d'autorité (article 53)", "prepare_authority_mandate + validate_candidate_mandate", not mauvais, familles=familles, raisons=mauvais,
                 limite="étiquettes descriptives : aucun droit n'en découle"))
    return et


def constitution(ctx: dict, operation: str) -> dict:
    """Références constitutionnelles déclarées → registre conservé des 105 dispositions (BUILD10). Ne juge jamais l'applicabilité."""
    from obsidia_product_constitutional_convergence_v1 import link_operation, validate_evidence_index
    d = json.loads(DISPOSITIONS.read_text(encoding="utf-8-sig"))
    lignes = [{"canonical_id": e["canonical_id"], "status": e["status"], "source_refs": e["source_refs"]} for e in d["entries"]]
    v = validate_evidence_index(lignes)
    r = link_operation(operation={"operation_id": operation, "declared_constitutional_refs": ctx.get("dispositions", [])}, dispositions=lignes, product_capabilities=[])
    perdues = [x["canonical_id"] for x in r.get("links", []) if x["linkage_status"] != "EXPLICIT_REFERENCE_FOUND"]
    return _e("CONSTITUTION", f"{len(r.get('links', []))} disposition(s) liée(s) sur {v['count']}" if v["valid"] and not perdues else "REFUS", "constitution (BUILD10)", "validate_evidence_index + link_operation", v["valid"] and not perdues,
              raisons=["REFERENCE_INCONNUE:" + x for x in perdues] + [x["reason"] for x in v["errors"]], applicabilite=r.get("constitutional_applicability"))


# ───────────── OS0 à OS4 (C17) ─────────────
def couches_os(ctx: dict) -> dict:
    """Interfaces natives observées, contexte lié à chaque couche, puis mesure de domaine traduite par OS4 jusqu'à Sigma."""
    from obsidia_os4_registry_sigma_bridge_v1 import evaluate_os4_registry_sigma_readonly
    from scripts import obsidia_os_authority_bindings_v1 as B
    inv = B.inspect_native_bindings(RUNTIME)
    liees = {b["os_id"]: B.bind_native_layer_context(os_id=b["os_id"], context_input=ctx["contexte_constitutionnel"], required_scope="scope:review") for b in inv["bindings"]}
    manque = [b["os_id"] for b in inv["bindings"] if not b["symbols_present"]] + [k for k, v in liees.items() if v["status"] != "OS_CONTEXT_BOUND_NOT_AUTHORIZING"]
    o = _muet(evaluate_os4_registry_sigma_readonly, ctx["observation_os4"], ctx["registre_os4"])
    ok = not manque and o["status"] == "CANDIDATE_ONLY" and o["kx108_gate"] == "HOLD"
    mesure = (o.get("registry_binding") or {}).get("canonical_measure") or {}
    return _e("COUCHES OS0-OS4", "5 couches liées, mesure traduite" if ok else "REFUS", "couches OS et pont OS4 → Sigma", "inspect_native_bindings + bind_native_layer_context + evaluate_os4_registry_sigma_readonly", ok,
              mesure=f"{mesure.get('canonical_value')} {mesure.get('canonical_unit')}", porte=o["kx108_gate"], raisons=sorted(set(manque)) + ([o["reason"]] if o.get("reason") and o["status"] == "HOLD" else []), os3="producteur distant non reconnu : HOLD")


# ───────────── remontées externes et neutralité (C21, C15) ─────────────
def remontee_externe(ctx: dict) -> dict:
    from scripts import obsidia_constitutional_jurisdiction_v1 as J
    r = J.receive_external_report(**ctx["remontee_externe"])
    if r["status"] != "PASSIVE_REVIEW_REQUIRED":
        return _e("REMONTEE EXTERNE", "REFUS", "remontées externes", "receive_external_report", False, raisons=[r.get("reason")])
    s = J.external_report_to_passive_signal(r)
    avis = J.route_passive_signal_to_sigma(s)
    ok = J.verify_external_report_history(r) and s["status"] == "PASSIVE_REVIEW_REQUIRED" and s["instruction_authority"] is False
    return _e("REMONTEE EXTERNE", s["status"] if ok else "REFUS", "remontées externes (articles 55 quater et quinquies)", "receive_external_report + external_report_to_passive_signal + route_passive_signal_to_sigma", ok, "CONSULTATIVE" if ok else "BLOQUANTE",
              signalements=list(avis.get("contradictions") or []), sigma=avis.get("status") or avis.get("schema"), signal=s.get("external_report_sha256"))


def neutralite(ctx: dict) -> dict:
    """Restitution confrontée à toutes les perspectives liées, par la revue native Brody / SENS / ReviewJoin."""
    from scripts import obsidia_constitutional_jurisdiction_v1 as J
    p = ctx["perspectives"]
    c = J.prepare_article11_multi_perspective_candidate(analysis_ref=p["analysis_ref"], purpose_ref=p["purpose_ref"], scope_ref=p["scope_ref"], perspective_records=p["perspective_records"], semantic_basis=p["semantic_basis"])
    r = _muet(J.review_article11_multi_perspective_candidate, candidate=c, produced_content="\n".join(p["restitution"]))
    ok = r.get("status") == "ARTICLE11_SCOPED_SEMANTIC_REVIEW_COMPLETE" and r.get("semantic_balance_verified") is True
    return _e("NEUTRALITE DE LA RESTITUTION", r.get("status") if ok else "REFUS", "Brody (article 11)", "prepare_ + review_article11_multi_perspective_candidate", ok, raisons=[] if ok else [str(r.get("reason") or r.get("status"))],
              conflits_conserves=r.get("conflicts_count"), verite_etablie=r.get("truth_verified"))


def responsabilites(contributions: list[dict]) -> dict:
    from scripts import obsidia_constitutional_jurisdiction_v1 as J
    r = J.evaluate_causal_responsibility(contributions=contributions)
    ok = r["status"] == "CAUSAL_CHAIN_REPRESENTED_CANDIDATE"
    return _e("RESPONSABILITES CAUSALES", r["status"] if ok else "REFUS", "responsabilité causale", "evaluate_causal_responsibility", ok, contributions=len(contributions), raisons=[] if ok else [r.get("reason")], faute_attribuee=False)


# ───────────── Sigma consultatif (fonction 8, C06) ─────────────
def sigma_consultatif(etat: dict) -> dict:
    """Les QUATRE agents natifs observent l'état réel de la chaîne ; l'avis passe par le garde natif. Il n'arrête ni n'autorise rien : il entre dans le dossier."""
    from obsidia_governance_runtime_v1 import get_runtime
    from sigma.contracts import ToolingBuildState
    from sigma.domains.tooling_build_agents import build_tooling_build_agents
    st = _muet(ToolingBuildState, **etat)
    votes = _muet(lambda: [a.evaluate(st) for a in build_tooling_build_agents()])
    r = _muet(get_runtime().evaluate_tooling_build_advisory, votes)
    a = r.get("advisory", {})
    return _e("AVIS SIGMA", a.get("market_verdict") or r["status"], "Sigma (4 agents tooling_build)", "build_tooling_build_agents + evaluate_tooling_build_advisory", r["status"] == "SIGMA_ADVISORY_ONLY" and r["execution_authorized"] is False, "CONSULTATIVE",
              signalements=sorted({*a.get("contradictions", []), *a.get("unknowns", []), *a.get("risk_flags", [])}), votes={v.agent_id: v.proposed_verdict for v in votes}, garde=a.get("guard_gate_observed"))


def etat_sigma(*, session: str, objectif: str, manifeste: str, perimetre: list[str], touches: list[str], tests: str, portes: str, travail: dict | None, manques: list[str] = ()) -> dict:
    """Faits observés seulement. PENDING = le dossier attend une décision humaine, qui n'est jamais supposée. L'isolation vient des preuves Git, sinon elle est absente."""
    iso = (travail or {}).get("isolation") or {}
    return {"session_id": session, "objective": objectif, "base_sha": (travail or {}).get("base_sha", ""), "manifest_hash": manifeste, "approved_scope": perimetre, "actual_touched_files": touches,
            "protected_scope_status": "CLEAN", "human_approval_status": "PENDING", "worktree_isolated": iso.get("worktree_isolated") is True, "branch_isolated": iso.get("branch_isolated") is True,
            "tests_results": tests, "gates_results": portes, "commit_status": "NOT_COMMITTED", "push_status": "NOT_PUSHED", "merge_status": "NOT_MERGED", "unknowns": list(manques)}


# ───────────── unité de travail, suspension et reprise (fonction 13) ─────────────
def unite_de_travail(base: Path, nom: str, objectif: str, cible: str, contenu: str) -> dict:
    """Dépôt Git de LABORATOIRE + worktree isolé, créés par l'organe natif ; isolation dérivée des faits Git, jamais déclarée."""
    from scripts import obsidia_pre_execution_context as PEC
    from scripts import obsidia_bounded_mission_v0 as M
    WU = M._WU                                                       # même instance de module que la mission bornée : la poignée est typée
    d = Path(base) / "travail" / nom
    depot, wt = d / "depot", d / "worktree"
    (depot / cible).parent.mkdir(parents=True, exist_ok=True)
    (depot / cible).write_bytes(contenu.encode("utf-8"))

    def g(*x: str) -> str:
        return subprocess.run(["git", "-c", "core.autocrlf=false", *x], capture_output=True, text=True, check=True).stdout.strip()

    g("init", str(depot))
    g("-C", str(depot), "add", "--", cible)
    g("-C", str(depot), "-c", "user.name=Lab", "-c", "user.email=lab@example.invalid", "commit", "-m", "depot de laboratoire")
    g("-C", str(depot), "config", "core.autocrlf", "false")
    sha, branche = g("-C", str(depot), "rev-parse", "HEAD"), "p1-" + nom
    w = WU.create_isolated_work_unit(repo_root=depot, base_sha=sha, branch_name=branche, worktree_path=wt, work_unit_id=branche, main_worktree_path=depot)
    pre = _sha(contenu.encode("utf-8"))
    iso = PEC.derive_isolation_evidence(wt, branche, sha, cible, pre, depot) if w["status"] == WU.WORK_UNIT_CREATED else {"status": w["status"], "reason": w.get("reason")}
    return {"dossier": d, "depot": depot, "worktree": wt, "branche": branche, "base_sha": sha, "cible": cible, "cible_sha256": pre, "unite": w.get("work_unit"), "isolation": iso, "objectif": objectif}


def suspendre_et_reprendre(travail: dict, question: str, preuves: list[str]) -> dict:
    """Mission bornée → HOLD natif ouvert → reprise demandée SANS décision humaine : l'organe doit la refuser et rester suspendu."""
    from scripts import obsidia_bounded_mission_v0 as M
    d = travail["dossier"]
    st = {"mission_store_dir": d / "missions"}
    c = M.create_bounded_mission(objective=travail["objectif"], repository_identity="depot-labo", canonical_base_sha=travail["base_sha"], branch_name=travail["branche"], worktree_path=travail["worktree"], main_worktree_path=travail["depot"],
                                 scope={"allowed_operation_shapes": ["APPLY_CANDIDATE_PATCH"], "allowed_target_paths": [travail["cible"]], "max_actions": 1, "max_retries_per_action": 0}, human_mandate_reference="aucun-mandat:laboratoire", created_by="LAB_FIXTURE", **st)
    if c["status"] != M.STATUS_MISSION_CREATED:
        return _e("ATTENTE ET REPRISE", "REFUS", "missions bornées", "create_bounded_mission", False, raisons=[str(c.get("reason") or c["status"])])
    b = M.bind_work_unit(mission_id=c["mission_id"], work_unit=travail["unite"], **st)
    h = M.open_mission_hold(mission_id=c["mission_id"], hold_type="INSUFFICIENT_EVIDENCE", reason="Décision humaine et autorisation native absentes", question_for_human=question, evidence_refs=preuves,
                            bounded_options=["MAINTAIN_HOLD", "REQUEST_MORE_EVIDENCE"], hold_store_dir=d / "holds", **st)
    r = M.resolve_mission_hold(mission_id=c["mission_id"], hold_id=h.get("hold_id") or "", human_mission_decision_id="", work_unit=travail["unite"], hold_store_dir=d / "holds", decision_store_dir=d / "decisions", **st)
    p = M.project_mission(mission_id=c["mission_id"], hold_store_dir=d / "holds", **st)
    ok = h.get("status") == M.STATUS_HOLD_OPENED and r.get("status") != M.STATUS_HOLD_RESOLVED and p.get("current_state") == M.S_HELD
    return _e("ATTENTE ET REPRISE", "SUSPENDUE, reprise refusée sans décision humaine" if ok else "REFUS", "missions bornées (suspension, reprise)", "create_bounded_mission + open_mission_hold + resolve_mission_hold + project_mission", ok,
              hold=h.get("status"), reprise=str(r.get("reason") or r.get("status")), etat=p.get("current_state"), raisons=[] if ok else [str(x) for x in (b.get("reason"), h.get("reason") or h.get("status")) if x])


def point_de_reprise(contrat: dict, etat: Any, source: Any, base: Path, precedent: dict | None = None) -> dict:
    """Checkpoint BUILD07 persisté ; une source modifiée depuis rend la reprise impossible."""
    import obsidia_product_governed_execution_v1 as B7
    if precedent is not None:
        v = B7.verify_checkpoint(precedent, expected_source_sha256=_sha(source))
        r = B7.evaluate_operation("RESUME", contract=contrat, approval={"checkpoint_sha256": precedent.get("checkpoint_sha256"), "source_sha256": precedent.get("source_sha256")} if v["valid"] else None)
        return _e("CONTINUITE (point de reprise)", r["status"] if v["valid"] else "REFUS", "exécution gouvernée (BUILD07)", "verify_checkpoint + evaluate_operation(RESUME)", v["valid"], raisons=[x for x in (v["reason"], r.get("reason")) if x], checkpoint=precedent)
    c = B7.make_checkpoint(mission_id=contrat["mission_id"], source_sha256=_sha(source), state=etat)
    f = Path(base) / "points_de_reprise" / (c["checkpoint_sha256"][:16] + ".json")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    lu = json.loads(f.read_text(encoding="utf-8"))
    v, sans = B7.verify_checkpoint(lu, expected_source_sha256=_sha(source)), B7.evaluate_operation("RESUME", contract=contrat)
    ok = v["valid"] and sans["status"] == "HOLD"
    return _e("CONTINUITE (point de reprise)", "PERSISTE_ET_RELU" if ok else "REFUS", "exécution gouvernée (BUILD07)", "make_checkpoint + verify_checkpoint + evaluate_operation(RESUME)", ok, reprise_sans_preuve=sans["reason"], raisons=[v["reason"]] if v["reason"] else [], checkpoint=lu)


# ───────────── mémoire fractale (C16) ─────────────
def memoire_fractale(session: str, relations: list[str], base: Path, entre=None) -> dict:
    """Persistance par sauvegarde explicite, puis relecture par un NOUVEAU processus : la continuité ne dépend pas de la mémoire vive."""
    def cli(*x: str):
        return subprocess.run([sys.executable, "-X", "utf8", str(RUNTIME / "scripts" / "obsidia_p1_functions_cli_v1.py"), "--base", str(base), "memoire", *x], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(RUNTIME))
    p = cli("creer", "--session", session, *[a for r in relations for a in ("--relation", r)], "--persister")
    if entre and p.returncode == 0:
        entre(Path(base) / "memoire")                                       # contre-épreuve : altération des fichiers persistés
    q = cli("session-retrouver", "--session", session) if p.returncode == 0 else p
    lignes = [x for x in (q.stdout or q.stderr).splitlines() if x.strip()]
    stockes = []
    for f in (Path(base) / "memoire" / "data" / "native_memory" / "fractal_checkpoints").glob("*.json"):
        if q.returncode == 0 and any(f.stem in x for x in lignes):
            stockes = [(x["source"], x["target"], x["evidence"]) for x in json.loads(f.read_text(encoding="utf-8"))["body"]["links"]]
    ecartees = [r for r in relations if tuple(r.split(",")[i].strip() for i in (0, 1, 4)) not in stockes]        # l'organe écarte sans erreur un lien hors de son vocabulaire
    ok = p.returncode == 0 and q.returncode == 0 and bool(relations) and not ecartees
    return _e("MEMOIRE FRACTALE", f"{len(relations)} lien(s) persisté(s) et retrouvé(s) par un nouveau processus" if ok else "REFUS", "mémoire fractale (X138/X144)", "persist_session_checkpoint_association + rehydrate_session_checkpoint_reference", ok, relations=len(relations),
              trace=lignes[0][:200] if lignes else "", raisons=[] if ok else lignes[-1:] + ["LIEN_NON_CONSERVE:" + x for x in ecartees], admission_de_connaissance=False)


# ───────────── binder, PRE, C132, reçu, journal d'intention (fonction 11 ; C04, C05, C07) ─────────────
def preparation_gouvernee(travail: dict, source: str, objectif: str, porte: dict, *, apres_preparation=None, couche: str = "OS0") -> list[dict]:
    """Chemin natif COMPLET de préparation, arrêté par l'organe lui-même : registre de provenance → sélecteur → contexte pré-exécution → enveloppe et EAH → PRE.
    Aucune approbation n'est créée : le PRE doit refuser pour cette seule raison. `apres_preparation` sert aux contre-épreuves (altération réelle entre préparation et contrôle)."""
    import c2_write_intent_wal_v1 as WAL
    from c2_wal_outcome_observer_v1 import MISSING, PREIMAGE, inspect_c2_wal_outcome_state
    from obsidia_product_engineering_governance_v1 import precondition_status
    import obsidia_batch_execution as E
    import obsidia_batch_selector as S
    import obsidia_branching_ledger as L
    import obsidia_canonical_receipt_envelope_v1 as R
    import obsidia_canonical_receipt_replay_v1 as RR
    import obsidia_kx108_pre_execution_evidence_adapter_v0 as ADP
    import obsidia_os_authority_bindings_v1 as B
    import obsidia_pre_execution_context as PEC
    import obsidia_test_contract as TC
    d, cible = travail["dossier"].resolve(), travail["cible"]
    m = {k: d / k for k in ("registre", "lots", "executions", "contextes", "journal", "recus")}
    src = d / "candidat.py"
    src.write_bytes(source.encode("utf-8"))
    ident = str(travail["depot"].resolve())
    enr = L.register_filesystem_source(src, target_path=cible, reason=objectif, provenance_refs={"operation_type": "REPLACE", "operation_reason": objectif}, repo_root=travail["depot"], ledger_dir=m["registre"])
    lot = _muet(S.propose_batch, objective=objectif, max_batch_size=1, ledger_dir=m["registre"], selector_dir=m["lots"], candidate_entry_ids=[enr.get("ledger_entry_id")])
    ctx = PEC.create_pre_execution_context(execution_worktree_path=travail["worktree"], branch_name=travail["branche"], base_sha=travail["base_sha"], main_worktree_path=travail["depot"], repository_identity=ident, target_path=cible,
                                           target_pre_sha256=travail["cible_sha256"], source_kind="FILESYSTEM_FILE", source_repository_identity=ident, source_commit="", source_blob_sha="", source_path=str(src), source_sha256=enr.get("source_content_sha256") or "",
                                           operation="REPLACE", approved_scope=[cible], protected_scope_status="CLEAN", store_dir=m["contextes"])
    etapes = []
    if enr["status"] != "DISCOVERED" or not lot.get("batch_id") or not ctx.get("context_id"):
        return [_e("PREPARER L'EXECUTION GOUVERNEE", "REFUS", "registre, sélecteur, contexte pré-exécution", "register_filesystem_source + propose_batch + create_pre_execution_context", False, raisons=[str(x) for x in (enr.get("reason"), lot.get("status"), ctx.get("reason")) if x])]
    cid = (lot.get("selected_entries") or [{}])[0].get("candidate_id")
    tc = {"test_contract_schema_version": 1, "contract_id": "tc-" + travail["branche"], "candidate_entry_id": cid, "batch_id": lot["batch_id"], "target_path": cible, "checks": [], "decision_authority": "KX108_ONLY"}
    env = _muet(E.prepare_execution, lot["batch_id"], ledger_dir=m["registre"], selector_dir=m["lots"], execution_dir=m["executions"], repo_root=travail["worktree"], test_contract=tc,
                pre_execution_context={"context_id": ctx["context_id"], "context_record_hash": ctx["record"]["context_record_hash"]}, pre_execution_context_dir=m["contextes"])
    enfant = (env.get("children") or [{}])[0]
    pret = env.get("integrity_verified") is True and enfant.get("execution_status") == "PLANNED"
    etapes.append(_e("PREPARER L'EXECUTION GOUVERNEE", "ENVELOPPE_LIEE" if pret else "REFUS", "registre, sélecteur, contexte pré-exécution, enveloppe", "register_filesystem_source + propose_batch + create_pre_execution_context + prepare_execution", pret,
                     raisons=[] if pret else [str(env.get("integrity_error") or enfant.get("execution_status"))], eah=env.get("execution_authority_hash"), approbation_humaine=env.get("human_execution_approved")))
    if not pret:
        return etapes
    if apres_preparation:
        apres_preparation(m, env)
    pre = ADP.translate_pre_execution_evidence_to_tooling_build_state(env["batch_execution_id"], enfant["child_execution_id"], "", execution_dir=m["executions"], pre_execution_context_dir=m["contextes"])
    ok = pre["status"] == ADP.STATUS_NOT_READY and pre["reason"] == "APPROVAL_ID_ABSENT"                       # toute autre raison = une précondition antérieure a cédé
    etapes.append(_e("CONTROLE PRE", f"{pre['status']}:{pre['reason']}", "adaptateur PRE de KX108", "translate_pre_execution_evidence_to_tooling_build_state", ok, raisons=[] if ok else [str(pre["reason"])],
                     lecture="toutes les preuves précédentes sont acceptées ; il manque l'approbation humaine" if ok else "une précondition antérieure à l'approbation est refusée"))
    b = B.bind_candidate_artifact(os_id=couche, operation_class="PREPARE_CANDIDATE", artifact_ref="sha256:" + enfant["source_content_sha256"], source_jurisdiction="jurisdiction:laboratoire", destination_jurisdiction="jurisdiction:laboratoire")
    bx = B.bind_candidate_artifact(os_id=couche, operation_class="EXECUTE", artifact_ref="sha256:" + enfant["source_content_sha256"], source_jurisdiction="jurisdiction:laboratoire", destination_jurisdiction="jurisdiction:laboratoire")
    recu = R.build_canonical_receipt_envelope(capability="P1_CONSTRUCTION_CANDIDATE", operation_type="REPLACE", request_ref={"candidate_sha256": enfant["source_content_sha256"]}, session_ref={"work_unit": travail["branche"]},
                                              prepare={"descriptor_ref": R.STATUS_NOT_REACHED, "status": "PREPARED"}, domain="P1", layer="GOVERNED_PREPARATION",
                                              authorization={"approval_id": R.STATUS_NOT_REACHED, "approval_status": "ABSENT", "execution_authority_hash": env["execution_authority_hash"], "kx108_verdict": porte.get("status"),
                                                             "kx108_pre_decision_record_id": R.STATUS_NOT_REACHED, "binder_verdict_status": R.STATUS_NOT_REACHED},
                                              execution={"executor_kind": R.STATUS_NOT_REACHED, "physical_effect_dispatched": False}, realized_state={"status": R.STATUS_NOT_REACHED},
                                              receipt={"outcome": R.OUTCOME_APPROVAL_MISSING_OR_INVALID, "failure_stage": R.STAGE_APPROVAL})
    st = R.store_canonical_receipt_envelope(recu, m["recus"] / "receipts")
    rejeu = RR.replay_action_evidence(recu["action_evidence_id"], stores_base_dir=m["recus"])
    c132 = precondition_status()                                              # aucune mesure attestée, aucune autorisation exacte, aucun reçu canonique d'autorisation
    ok = b["status"] == "PROVENANCE_BOUND_CANDIDATE" and bx["status"] == "BLOCK" and st["status"] in (R.STATUS_STORED, R.STATUS_IDEMPOTENT) and rejeu["receipt_found"] and rejeu["envelope_hash_valid"] is True and rejeu["replay_verdict"] not in ("TAMPERED", "CONFLICTING")
    etapes.append(_e("BINDER ET RECU", b["status"] if ok else "REFUS", "liaison d'autorité, reçu canonique et rejeu", "bind_candidate_artifact + build/store_canonical_receipt_envelope + replay_action_evidence + precondition_status", ok,
                     liaison_execution=bx["reason"], rejeu=rejeu["replay_verdict"], binder=rejeu["binder_replay_status"], preconditions={k: v for k, v in c132.items() if k != "authority_mutation"}, raisons=[] if ok else [str(b.get("reason") or b["status"]), str(st["status"]), *rejeu["evidence_conflicts"]]))
    intention = WAL.build_intent(batch_execution_id=env["batch_execution_id"], child_execution_id=enfant["child_execution_id"], execution_authority_hash=env["execution_authority_hash"], approval_id="ABSENTE", pre_decision_record_id="ABSENT:" + str(pre["reason"]),
                                 pre_decision_record_hash=_sha(pre["reason"]), sealed_rollback_evidence_id="preimage:" + cible, sealed_rollback_evidence_hash=travail["cible_sha256"], target_path=cible,
                                 target_pre_sha256=travail["cible_sha256"], target_post_sha256=enfant["source_content_sha256"])
    WAL.store_intent(intention, m["journal"])
    o = inspect_c2_wal_outcome_state(wal_dir=m["journal"], intent_id=intention["intent_id"], repo_root=travail["worktree"].resolve())
    ok = o.get("current_state") == PREIMAGE and o["reason"] == "UNRESOLVED_INTENT" and o["execution_authorized"] is False
    etapes.append(_e("SEPARATION PRE / ACT / POST", "CIBLE_INTACTE, intention non exécutée" if ok else "REFUS", "journal d'intention et observateur POST", "build_intent + store_intent + inspect_c2_wal_outcome_state", ok,
                     cible=str(o.get("current_state")), raisons=[] if ok else [f"{o.get('current_state')}:{o['reason']}"], reprise_autorisee=o["recovery_authorized"]))
    return etapes


# ───────────── traduction produit et composition (organes dormants de CONSTRUIRE) ─────────────
def traduction_produit(demande: dict, contrat: dict, contexte: dict) -> dict:
    from obsidia_product_translator_v1 import translate_product_request
    r = _muet(translate_product_request, request=demande, domain_contract=contrat, organization_context=contexte)
    ok = r["status"] == "PRODUCT_TRANSLATION_CANDIDATE" and r["execution_authorized"] is False
    return _e("TRADUIRE LE DOMAINE", r["status"] if ok else "REFUS", "traducteur produit → OS4 → Sigma", "translate_product_request", ok, observation=r.get("canonical_observation"), raisons=[r["reason"]] if r.get("reason") and not ok else [],
              porte=(r.get("native_consumer_result") or {}).get("kx108_gate"))


def composition(source: str, cible: str = "IR_VALUE", format_source: str = "PYTHON_SOURCE") -> dict:
    import obsidia_translation_composition_v1 as T
    def faire(x: str):
        try:
            y = T.compose_translation(source_format=format_source, target_format=cible, source=x, source_ref="p1:candidat", edges=T.EDGES)      # arêtes statiques natives : pas de sondage des outils du poste
        except T.TranslationCompositionError as exc:
            if str(exc).endswith("IRStructureError"):
                return exc
            raise
        return y, T.verify_translation_composition(y)
    try:
        if format_source == "PYTHON_SOURCE":
            from obsidia_p1_reunification_v1 import par_unites
            tous = par_unites(source, faire, lambda x: isinstance(x, Exception))
        else:
            tous = [faire(source)]
        for x in tous:
            if isinstance(x, Exception):
                raise x
        nombre = len(tous)
        r, v = next(((a, b) for a, b in tous if b["status"] != "COMPOSITION_ENVELOPE_VERIFIED"), tous[0])
        if nombre > 1:
            r = {**r, "result_sha256": _sha([a["result_sha256"] for a, _ in tous])}
    except (T.TranslationCompositionError, ValueError, SyntaxError) as exc:
        return _e("COMPOSER LA TRADUCTION", "REFUS", "composition de traductions", "compose_translation", False, raisons=[str(exc)[:160]])
    ok = v["status"] == "COMPOSITION_ENVELOPE_VERIFIED"
    return _e("COMPOSER LA TRADUCTION", v["status"], "composition de traductions", "compose_translation + verify_translation_composition", ok, chemin=[x["engine"] for x in r["path"]], pertes=r["information_loss"], resultat_sha256=r["result_sha256"], unites=nombre, equivalence_semantique=False)


# ───────────── conservation, ancrage, offre (C23, C26, C22) ─────────────
def conservation(reference: dict[str, str], racine: Path) -> dict:
    """Fichiers protégés d'un ou plusieurs projets : empreintes attendues contre octets présents."""
    from obsidia_product_engineering_governance_v1 import compare_conservation, source_inventory
    inv = source_inventory(list(reference), racine)["files"]
    r = compare_conservation({"features": reference}, {"features": {k: v["sha256"] for k, v in inv.items() if v["sha256"]}}, protected=sorted(reference))
    modifies = [x["reference"] for x in r["matrix"] if x["correspondence"] == "SAME_IDENTIFIER" and not x["preserved"]]
    ok = r["status"] == "PRESERVATION_CHECK_PASS" and not modifies
    return _e("CONSERVER LES PROJETS", f"{len(reference)} source(s) intacte(s)" if ok else "REFUS", "réunification de projets (BUILD09)", "source_inventory + compare_conservation", ok, raisons=["ABSENT:" + x for x in r["missing_protected_features"]] + ["MODIFIE:" + x for x in modifies])


def ancrage(temoin: dict, tete: str, compteur: int) -> dict:
    """Déclaration signée d'un témoin comparée à l'état local. Une clé de laboratoire ne prouve AUCUNE indépendance."""
    import scripts.obsidia_p1_functions_cli_v1 as F
    e, pourquoi = F.freshness(temoin["declaration"], public_key_b64=temoin["cle_publique"], local_head=tete, local_hwm=compteur)
    return _e("ANCRAGE ANTI-RETOUR", e, "témoin externe (contrat C26)", "freshness + verify_witness", e == "A_JOUR", raisons=[] if e == "A_JOUR" else [pourquoi], independance="NON_DEMONTREE")


def offre(o: dict) -> dict:
    import scripts.obsidia_p1_functions_cli_v1 as F
    err = F.verify_offer(o)
    return _e("OFFRE", "STRUCTURE_CONFORME, non validée" if not err else "REFUS", "offres (structure seulement)", "verify_offer", not err, raisons=err, statut_offre=o.get("statut"), prix="décision du Fondateur")


def interface_gouvernee(racine: Path = RUNTIME) -> dict:
    """Points d'écriture gouvernés du runtime, observés sans les exécuter (C18)."""
    from scripts.obsidia_p1_governed_interface_evidence_v1 import collect_governed_interface_evidence
    r = collect_governed_interface_evidence(Path(racine))
    f = r["observed_interface_facts"]
    ok = f["legacy_bounded_apply_fail_closed"] is True and f["execution_driver_git_disposition"] is False and all(x["status"] == "SOURCE_BYTES_OBSERVED" for x in r["source_files"].values())
    return _e("INTERFACES D'ECRITURE", "FERMEES" if ok else "REFUS", "interfaces gouvernées", "collect_governed_interface_evidence", ok, sources=len(r["source_files"]), garanties_globales=r["action_guarantees"]["global_push_prohibition"], raisons=[] if ok else [str(f)])
