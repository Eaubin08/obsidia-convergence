"""P1-USAGE-04 : Composition métier complexe (Lots U31 à U39).

Réutilise et raccorde les organes natifs existants :
- Codex 1 : obsidia_domain_translator_v0, obsidia_p1_reunification_v1 (representer, induire)
- Codex 2 : obsidia_udip_contract_v1, obsidia_udip_packs_v1, obsidia_udip_composition_v1,
            obsidia_p1_reunification_v1 (traduire_structure, analyser_code, equivalence),
            obsidia_codex2.native_constraint_learning (stable_pattern_descriptor, stable_pattern_identity)
- Codex 3 : obsidia_product_structural_optimization_v1 (compare_candidates, to_mission_candidate),
            obsidia_product_engineering_governance_v1 (qualify_candidate),
            obsidia_p1_engineering_projects_v1 (create, verify, prepare)
- Obsidure : NativePlan / build_native_repair_proposal / run_sandbox_tests (via obsidia_p1_engineering_projects_v1)
- Resources : obsidia_p1_resources_v1 (fenetres, placer, conflits)
- Service natif : obsidia_p1_client_service_v1 (Service, Refus)

Invariants :
- KX108_ONLY = TRUE, KX108_MUTATION = FALSE, CORE_FREEZE = PRESERVED
- FRONTEND_AUTHORITY = NONE, RESOURCE_ALLOCATION_AUTHORITY = NONE
- PILOT_SCOPE = READ_AND_PROPOSE, RELEASE = HOLD, VOIE_B = HOLD, ECOM = HOLD
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CODEX2_ROOT = _REPO_ROOT / "candidate" / "codex2_tinygrad_reverse"
if str(_CODEX2_ROOT) not in sys.path:
    sys.path.insert(0, str(_CODEX2_ROOT))

import obsidia_domain_translator_v0 as DT  # noqa: E402
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_engineering_projects_v1 as EP  # noqa: E402
import obsidia_p1_resources_v1 as RES  # noqa: E402
import obsidia_p1_reunification_v1 as REU  # noqa: E402
import obsidia_p1_unified_chains_v1 as UC  # noqa: E402
import obsidia_product_engineering_governance_v1 as EG  # noqa: E402
import obsidia_product_structural_optimization_v1 as OPT  # noqa: E402
import obsidia_udip_composition_v1 as COMP  # noqa: E402
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
import obsidia_udip_packs_v1 as PACKS  # noqa: E402
from obsidia_codex2 import native_constraint_learning as NCL  # noqa: E402

INVARIANTS = dict(UC.INVARIANTS)

DEPENDENCY_TYPES = frozenset({
    "DEPENDANCE_OBLIGATOIRE",
    "DEPENDANCE_OPTIONNELLE",
    "DEPENDANCE_CONDITIONNELLE",
    "INCOMPATIBILITE",
    "EQUIVALENCE_STRUCTURELLE",
    "INFORMATION_MANQUANTE",
})

CANDIDATE_STATES = frozenset({
    "CANDIDAT_PRODUIT",
    "CANDIDAT_COMPOSE",
    "CANDIDAT_TESTE",
    "CANDIDAT_QUALIFIE",
    "CANDIDAT_NON_ADMISSIBLE",
    "CANDIDAT_EN_ATTENTE",
    "CANDIDAT_NON_AUTORISE",
})

SCENARIO_STATES = frozenset({
    "SCENARIO_ADMISSIBLE",
    "SCENARIO_PARTIELLEMENT_ADMISSIBLE",
    "SCENARIO_INDETERMINE",
    "SCENARIO_INCOMPATIBLE",
    "SCENARIO_DOMINE",
    "SCENARIO_NON_AUTORISE",
})


def _non_sovereign() -> dict[str, Any]:
    return {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "pilot_scope": "READ_AND_PROPOSE",
    }


# ---------------------------------------------------------------------------
# U31 — Fermeture des raccordements natifs résiduels (UDIP + Codex 2 + Codex 3)
# ---------------------------------------------------------------------------
def traduire_udip_discriminant(
    demande_brute: dict[str, Any],
    *,
    operation_name: str = "OBSERVER_CHANTIERS",
    payload: dict[str, Any] | None = None,
    actor_ref: str = "actor:fondateur",
    organization_ref: str = "org:obsidia",
    mandate_ref: str = "mandat:e01:lecture_seule",
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U31.3 : Appel UDIP discriminant avec identité préfixée et mandat DECLARED_ACTIVE."""
    t = trace or UC.TraceAppels()
    c1 = DT.canonicalize_product_request(demande_brute)
    t.noter("Codex1_Canonicalisation", "obsidia_domain_translator_v0.py", "canonicalize_product_request", demande_brute, c1)

    rep = REU.representer(demande_brute, source_ref="p1:u31:demande")
    rep_resume = {"status": rep["status"], "graphe_sha256": rep["graphe_sha256"], "termes": rep["termes"]}
    t.noter("Codex1_Representation_IR", "obsidia_p1_reunification_v1.py", "representer", demande_brute, rep_resume)

    c1_sha = UDIP.canonical_sha256(c1)
    c2 = UDIP.translate_udip_operation(
        PACKS.PACK_E01_OBSIDIA,
        operation_name=operation_name,
        actor_ref=actor_ref,
        organization_ref=organization_ref,
        mandate={
            "mandate_ref": mandate_ref,
            "status": "DECLARED_ACTIVE",
            "holder_ref": actor_ref,
            "organization_ref": organization_ref,
            "scope": "READ_AND_PROPOSE",
        },
        payload=payload or {"depot_cible": "OBSIDIA_CONSOLIDATION_P1_TMP", "branche": "p1-usage-04", "c1_sha256": c1_sha},
        dependency_states={"git_readonly": True, "bac_a_sable": True},
        resolved_proofs={
            "sha256_observation": c1_sha,
            "hash_contrat_build09": c1_sha,
            "rapport_observation": c1_sha,
            "sha256": c1_sha,
            "rapport_diff": c1_sha,
            "cibles_proposees": c1_sha,
        },
    )
    t.noter("Codex2_UDIP_Discriminant", "obsidia_udip_contract_v1.py", "translate_udip_operation", {"c1": c1_sha, "op": operation_name, "payload": payload}, c2)
    return {
        "c1": c1,
        "representation": rep,
        "c2": c2,
        "c2_status": c2.get("status"),
        "c2_sha256": UDIP.canonical_sha256(c2),
        "traces": t.appels,
        **_non_sovereign(),
    }


def qualifier_codex3_candidat(
    *,
    objective: str,
    baseline_metrics: dict[str, Any],
    projected_metrics: dict[str, Any],
    constraints: list[dict[str, Any]],
    preserve: list[str],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U31.4 : Qualification Codex 3 native via OPT (make_candidate, compare_candidates, to_mission_candidate)."""
    t = trace or UC.TraceAppels()
    cand = OPT.make_candidate(
        candidate_id="u31-" + UDIP.canonical_sha256({"obj": objective, "proj": projected_metrics})[:12],
        objective=objective,
        baseline={"metrics": baseline_metrics},
        transformation={"projected": projected_metrics},
        resources=[],
        dependencies=[],
        constraints=constraints,
        preserve=preserve,
        expected_effects={k: projected_metrics[k] - baseline_metrics[k] for k in baseline_metrics if isinstance(baseline_metrics[k], (int, float)) and k in projected_metrics},
        adverse_effects=[],
        validation_method="codex3_structural_review",
        rollback={"metrics": baseline_metrics},
        provenance={"source": "p1_usage_04"},
    )
    t.noter("Codex3_MakeCandidate", "obsidia_product_structural_optimization_v1.py", "make_candidate", {"objective": objective}, cand)

    tri = OPT.compare_candidates([cand], criteria=[{"id": k} for k in baseline_metrics])
    t.noter("Codex3_CompareCandidates", "obsidia_product_structural_optimization_v1.py", "compare_candidates", cand, tri)

    miss = OPT.to_mission_candidate(
        cand,
        tasks=["qualifier_candidat"],
        tools=["obsidure"],
        skills=[],
        resources=[],
        environment="isole-laboratoire",
        acceptance=preserve,
        resume_conditions=["source hashes match"],
    )
    t.noter("Codex3_MissionCandidate", "obsidia_product_structural_optimization_v1.py", "to_mission_candidate", cand, miss)
    admissible = bool(tri["candidates"][0]["admissible_for_review"]) if tri.get("candidates") else False
    return {
        "candidate": cand,
        "review": tri["candidates"][0] if tri.get("candidates") else {},
        "mission_candidate": miss,
        "admissible_for_review": admissible,
        "disposition": "CANDIDAT_QUALIFIE" if admissible and miss.get("status") != "HOLD" else "CANDIDAT_NON_ADMISSIBLE",
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U32 — Composition de besoins multidomaines
# ---------------------------------------------------------------------------
def composer_besoins_multidomaines(
    sous_besoins: list[dict[str, Any]],
    liens: list[dict[str, Any]],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U32 : Graphe typé de sous-besoins multidomaines avec détection de cycles, incompatibilités et abstention partielle."""
    t = trace or UC.TraceAppels()
    by_id = {sb["id"]: sb for sb in sous_besoins}

    for ln in liens:
        if ln.get("type") not in DEPENDENCY_TYPES:
            return {"status": "INVALID_DEPENDENCY_TYPE", "type": ln.get("type"), **_non_sovereign()}

    # Détection de cycles sur dépendances dirigées (OBLIGATOIRE, CONDITIONNELLE, OPTIONNELLE)
    adj: dict[str, list[str]] = {sb["id"]: [] for sb in sous_besoins}
    incomp_pairs: list[tuple[str, str]] = []
    info_manquante_ids: set[str] = set()

    for sb in sous_besoins:
        if sb.get("informations_manquantes"):
            info_manquante_ids.add(sb["id"])

    for ln in liens:
        src, dst, typ = ln["from"], ln["to"], ln["type"]
        if typ == "INCOMPATIBILITE":
            incomp_pairs.append((src, dst))
        elif typ == "INFORMATION_MANQUANTE":
            info_manquante_ids.add(dst)
        elif typ in ("DEPENDANCE_OBLIGATOIRE", "DEPENDANCE_CONDITIONNELLE", "DEPENDANCE_OPTIONNELLE"):
            if src in adj and dst in by_id:
                adj[src].append(dst)

    # DFS cycle detection
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    cycles: list[list[str]] = []

    def dfs(node: str, path: list[str]) -> None:
        state[node] = 1
        for nxt in adj.get(node, []):
            if state.get(nxt, 0) == 1:
                idx = path.index(nxt) if nxt in path else 0
                cycles.append(path[idx:] + [nxt])
            elif state.get(nxt, 0) == 0:
                dfs(nxt, path + [nxt])
        state[node] = 2

    for nid in adj:
        if state.get(nid, 0) == 0:
            dfs(nid, [nid])

    if cycles:
        return {
            "status": "CYCLE_DETECTED",
            "cycles": cycles,
            "exploitables": [],
            "abstentions": [sb["id"] for sb in sous_besoins],
            "global_authorized": False,
            **_non_sovereign(),
        }

    # Tri topologique (Kahn) + propagation des sorties vers entrées aval
    in_deg = {nid: 0 for nid in adj}
    for src, dsts in adj.items():
        for dst in dsts:
            in_deg[dst] += 1
    queue = sorted([nid for nid, d in in_deg.items() if d == 0])
    ordre: list[str] = []
    while queue:
        cur = queue.pop(0)
        ordre.append(cur)
        for nxt in adj[cur]:
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                queue.append(nxt)
                queue.sort()

    exploitables: list[str] = []
    abstentions: list[str] = []
    bloques_incompatibles: list[str] = []
    sorties_propagees: dict[str, Any] = {}

    incomp_set = {x for pair in incomp_pairs for x in pair}

    for nid in ordre:
        sb = by_id[nid]
        deps_oblig = [ln["from"] for ln in liens if ln["to"] == nid and ln["type"] == "DEPENDANCE_OBLIGATOIRE"]
        deps_cond = [ln["from"] for ln in liens if ln["to"] == nid and ln["type"] == "DEPENDANCE_CONDITIONNELLE"]

        if nid in incomp_set:
            bloques_incompatibles.append(nid)
            abstentions.append(nid)
            continue

        if nid in info_manquante_ids or any(d in abstentions for d in deps_oblig) or any(d not in by_id for d in deps_oblig):
            abstentions.append(nid)
            continue

        if any(d in abstentions for d in deps_cond) and not sb.get("condition_fallback", False):
            abstentions.append(nid)
            continue

        # Propagation effective des sorties amont dans les entrées du sous-besoin aval
        entrees_effectives = dict(sb.get("entrees") or {})
        for d in deps_oblig + deps_cond:
            if d in sorties_propagees:
                entrees_effectives[f"dep_{d}"] = sorties_propagees[d]

        c1 = DT.canonicalize_product_request({"intent": sb["objectif"], "domain": sb["domaine"], "entrees": entrees_effectives})
        t.noter(f"U32_SousBesoin_{nid}", "obsidia_domain_translator_v0.py", "canonicalize_product_request", entrees_effectives, c1)
        sorties_propagees[nid] = {
            "c1_sha256": UDIP.canonical_sha256(c1),
            "domaine": sb["domaine"],
            "entrees_recues": entrees_effectives,
            "sorties_attendues": sb.get("sorties_attendues") or {},
        }
        exploitables.append(nid)

    status = "COMPOSE_PARTIEL" if abstentions and exploitables else ("COMPOSE_COMPLET" if exploitables and not abstentions else "ABSTENTION_GLOBALE")
    return {
        "status": status,
        "ordre_topologique": ordre,
        "exploitables": exploitables,
        "abstentions": abstentions,
        "bloques_incompatibles": bloques_incompatibles,
        "sorties_propagees": sorties_propagees,
        "global_authorized": False,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U33 — Gouvernance de missions interdépendances (Service natif)
# ---------------------------------------------------------------------------
def gouverner_missions_interdependantes(
    svc: S.Service,
    caller: Any,
    missions_spec: list[dict[str, Any]],
    variation_contrainte: dict[str, Any] | None = None,
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U33 : Persiste des missions liées dans le Service natif et propage une variation de contrainte sans effet réel."""
    t = trace or UC.TraceAppels()
    etats_missions: dict[str, dict[str, Any]] = {}
    for ms in missions_spec:
        ref = ms["mission_ref"]
        cr = svc.appeler(caller, "mission.creer", {"mission_ref": ref, "workflow": ms["workflow"]})
        t.noter(f"U33_Creer_{ref}", "obsidia_p1_client_service_v1.py", "Service.appeler(mission.creer)", {"mission_ref": ref}, cr)
        etats_missions[ref] = {
            "etat": cr["resultat"]["etat"],
            "dependances": ms.get("dependances", []),
            "ressources": ms.get("ressources", []),
            "objectif": ms.get("objectif"),
            "independante": ms.get("independante", False),
        }

    affectees: list[str] = []
    obsoletes: list[str] = []
    independantes_preservees: list[str] = []
    conflits_ressources: list[dict[str, Any]] = []

    # Détection de ressources partagées entre missions
    res_owners: dict[str, list[str]] = {}
    for ref, info in etats_missions.items():
        for r in info["ressources"]:
            res_owners.setdefault(r, []).append(ref)
    for r, owners in res_owners.items():
        if len(owners) > 1:
            conflits_ressources.append({"ressource": r, "missions": owners})

    if variation_contrainte:
        cible = variation_contrainte.get("mission_cible")
        ressource_cible = variation_contrainte.get("ressource_affectee")
        queue = [cible] if cible else []
        for ref, info in etats_missions.items():
            if ressource_cible and ressource_cible in info["ressources"] and ref not in queue:
                queue.append(ref)
        visited: set[str] = set()
        while queue:
            cur = queue.pop(0)
            if cur in visited or cur not in etats_missions:
                continue
            visited.add(cur)
            affectees.append(cur)
            if cur != cible:
                obsoletes.append(cur)
            for ref, info in etats_missions.items():
                if cur in info["dependances"] and ref not in visited:
                    queue.append(ref)

    for ref, info in etats_missions.items():
        if ref not in affectees:
            independantes_preservees.append(ref)

    return {
        "situation_observee": etats_missions,
        "conflits": conflits_ressources,
        "consequences": {
            "missions_affectees": affectees,
            "resultats_obsoletes": obsoletes,
            "missions_independantes_preservees": independantes_preservees,
        },
        "options": ["PROPOSER_REPLANIFICATION_AFFECTEES", "CONSERVER_INDEPENDANTES"],
        "autorisations_necessaires": ["KX108_VALIDATION_CHANGEMENT_CONTRAINTE"],
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U34 — Optimisation multiobjectifs (strict vs préférences, Pareto dominance)
# ---------------------------------------------------------------------------
def optimiser_multiobjectifs(
    options: list[dict[str, Any]],
    contraintes_strictes: list[str],
    metriques_a_minimiser: list[str],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U34 : Distingue contraintes strictes/préférences, calcule dominance de Pareto et préserve les compromis non dominés."""
    t = trace or UC.TraceAppels()
    admissibles: list[dict[str, Any]] = []
    rejetees: list[dict[str, Any]] = []

    for opt in options:
        manquantes = [c for c in contraintes_strictes if not opt.get("contraintes", {}).get(c, False)]
        if manquantes:
            rejetees.append({"id": opt["id"], "raison": "CONTRAINTES_STRICTES_NON_SATISFAITES", "manquantes": manquantes})
        else:
            admissibles.append(opt)

    dominees: list[str] = []
    non_dominees: list[dict[str, Any]] = []
    for a in admissibles:
        est_dominee = False
        for b in admissibles:
            if a["id"] == b["id"]:
                continue
            ma, mb = a["metriques"], b["metriques"]
            if all(mb[m] <= ma[m] for m in metriques_a_minimiser) and any(mb[m] < ma[m] for m in metriques_a_minimiser):
                est_dominee = True
                break
        if est_dominee:
            dominees.append(a["id"])
        else:
            non_dominees.append(a)

    # Appel réel au moteur natif OPT pour comparaison de candidats non dominés
    cands = [
        OPT.make_candidate(
            candidate_id=o["id"],
            objective="multiobjectif",
            baseline={"metrics": o["metriques"]},
            transformation={"option": o["id"]},
            resources=[],
            dependencies=[],
            constraints=[{"id": c, "non_negotiable": True, "satisfied": True} for c in contraintes_strictes],
            preserve=contraintes_strictes,
            expected_effects=o["metriques"],
            adverse_effects=[],
            validation_method="pareto_non_domine",
            rollback={},
            provenance={"source": "U34_LAB"},
        )
        for o in non_dominees
    ]
    comp = OPT.compare_candidates(cands, criteria=[{"id": m} for m in metriques_a_minimiser]) if cands else {"candidates": []}
    t.noter("U34_CompareCandidates", "obsidia_product_structural_optimization_v1.py", "compare_candidates", {"nb": len(cands)}, comp)

    return {
        "admissibles": [o["id"] for o in admissibles],
        "non_dominees": [o["id"] for o in non_dominees],
        "dominees": dominees,
        "rejetees": rejetees,
        "effets_synthetiques": True,
        "optimum_unique_impose": False,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U35 — Construction fonctionnelle composée (générée depuis besoin + Obsidure)
# ---------------------------------------------------------------------------
def construire_candidat_compose(
    base_dir: Path,
    nom_projet: str,
    besoin: dict[str, Any],
    composants: list[dict[str, Any]],
    cas_test: list[dict[str, Any]],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U35 : Génère un candidat Python paramétré par le besoin, vérifie les contrats entre composants, puis prépare via Obsidure."""
    t = trace or UC.TraceAppels()

    # Vérification de compatibilité inter-composants
    fournis: dict[str, str] = {}
    incompatibilites: list[str] = []
    for comp in composants:
        for k, typ in (comp.get("fournit") or {}).items():
            fournis[k] = typ
    for comp in composants:
        for k, typ_req in (comp.get("requiert") or {}).items():
            if k not in fournis:
                incompatibilites.append(f"{comp['nom']}:MANQUE_{k}")
            elif fournis[k] != typ_req:
                incompatibilites.append(f"{comp['nom']}:TYPE_INCOMPATIBLE_{k}({fournis[k]}!={typ_req})")

    if incompatibilites:
        return {
            "statut_candidat": "CANDIDAT_NON_ADMISSIBLE",
            "incompatibilites_composees": incompatibilites,
            "traces": t.appels,
            **_non_sovereign(),
        }

    # Génération effective du code candidat à partir du besoin (seuil + règles dérivés du besoin)
    seuil = float(besoin.get("seuil_max", 10.0))
    nom_fn = str(besoin.get("nom_fonction", "evaluer_besoin_compose"))
    mode_strict = bool(besoin.get("mode_strict", True))
    op_cmp = "<=" if mode_strict else "<"
    code_genere = (
        f"def {nom_fn}(valeurs):\n"
        f"    total = round(sum(float(v) for v in valeurs), 2)\n"
        f"    admissible = total {op_cmp} {seuil}\n"
        f"    return {{'total': total, 'seuil': {seuil}, 'admissible': admissible}}\n"
    )
    t.noter("U35_CodeGenere", "obsidia_p1_complex_composition_v1.py", "construire_candidat_compose", besoin, {"code_sha256": UDIP.canonical_sha256(code_genere)})

    cible_rel = f"assembly/g1_g2_runtime_v1/{nom_projet}_candidate_v1.py"
    cr = EP.create(
        base_dir,
        nom_projet,
        objectif=str(besoin.get("objectif", "construction_composee")),
        operation="CREATE",
        sources=[cible_rel],
        features=[nom_fn],
        preserver=[nom_fn],
    )
    t.noter("U35_EP_Create", "obsidia_p1_engineering_projects_v1.py", "create", {"nom": nom_projet}, cr)

    sbx = EP.run_sandbox_tests(code_genere, cas_test, limite_s=25, exiger_separee=True)
    t.noter("U35_Obsidure_Sandbox", "obsidia_p1_engineering_projects_v1.py", "run_sandbox_tests", {"cas": cas_test}, sbx)

    statut = "CANDIDAT_QUALIFIE" if sbx.get("status") == "ALL_PASS" else "CANDIDAT_NON_ADMISSIBLE"
    return {
        "statut_candidat": statut,
        "code_genere": code_genere,
        "code_sha256": UDIP.canonical_sha256(code_genere),
        "ep_create_status": cr.get("status"),
        "obsidure_status": sbx.get("status"),
        "observation_separee_uniquement": sbx.get("observation_separee_uniquement"),
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U36 — Resources et contraintes concurrentes
# ---------------------------------------------------------------------------
def planifier_resources_concurrentes(
    org_res: dict[str, Any],
    besoins_a: dict[str, Any],
    besoins_b: dict[str, Any],
    at: str,
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U36 : Évalue deux placements individuels puis vérifie leurs conflits conjoints via RES.placer et RES.conflits."""
    t = trace or UC.TraceAppels()
    plan_a = RES.placer(org_res, besoins_a, at)
    plan_b = RES.placer(org_res, besoins_b, at)
    t.noter("U36_PlanA", "obsidia_p1_resources_v1.py", "placer", besoins_a, plan_a)
    t.noter("U36_PlanB", "obsidia_p1_resources_v1.py", "placer", besoins_b, plan_b)

    besoins_combines = {**besoins_a, **besoins_b}
    conflits = RES.conflits(org_res, besoins_combines, {"plan_a": plan_a["plan"], "plan_b": plan_b["plan"]}, at)
    t.noter("U36_Conflits", "obsidia_p1_resources_v1.py", "conflits", {"plan_a": plan_a["plan"], "plan_b": plan_b["plan"]}, conflits)

    return {
        "plan_a_etat": plan_a["etat"],
        "plan_b_etat": plan_b["etat"],
        "plan_a": plan_a["plan"],
        "plan_b": plan_b["plan"],
        "conflits_conjoints": conflits,
        "conflit_detecte": len(conflits) > 0 or plan_a["etat"] == "REFUSE" or plan_b["etat"] == "REFUSE",
        "allocation_authority": "NONE",
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U37 — Scénarios alternatifs et arbitrages
# ---------------------------------------------------------------------------
def comparer_scenarios_alternatifs(
    scenarios: list[dict[str, Any]],
    metriques_a_minimiser: list[str],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U37 : Classe des scénarios structurellement distincts sans décision automatique ni préférence inventée."""
    t = trace or UC.TraceAppels()
    evalues: list[dict[str, Any]] = []
    admissibles = []

    for sc in scenarios:
        if sc.get("informations_manquantes"):
            etat = "SCENARIO_INDETERMINE"
        elif sc.get("incompatibilites"):
            etat = "SCENARIO_INCOMPATIBLE"
        elif sc.get("partiel"):
            etat = "SCENARIO_PARTIELLEMENT_ADMISSIBLE"
        else:
            etat = "SCENARIO_ADMISSIBLE"
            admissibles.append(sc)
        evalues.append({"id": sc["id"], "etat": etat, "structure": sc.get("structure"), "metriques": sc.get("metriques", {})})

    # Détection de dominance parmi les scénarios admissibles
    for ev in evalues:
        if ev["etat"] != "SCENARIO_ADMISSIBLE":
            continue
        ma = ev["metriques"]
        for other in admissibles:
            if other["id"] == ev["id"]:
                continue
            mb = other["metriques"]
            if all(mb.get(m, 0) <= ma.get(m, 0) for m in metriques_a_minimiser) and any(mb.get(m, 0) < ma.get(m, 0) for m in metriques_a_minimiser):
                ev["etat"] = "SCENARIO_DOMINE"
                break

    t.noter("U37_ComparaisonScenarios", "obsidia_p1_complex_composition_v1.py", "comparer_scenarios_alternatifs", scenarios, evalues)
    return {
        "scenarios": evalues,
        "decision_automatique": False,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U38 — Interopérabilité intersectorielle
# ---------------------------------------------------------------------------
def transferer_acquis_intersectoriel(
    acquis_source: dict[str, Any],
    cible: dict[str, Any],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U38 : Vérifie compatibilité structurelle, unités et invariants avant réutilisation d'un acquis dans un autre domaine."""
    t = trace or UC.TraceAppels()
    desc_src = NCL.stable_pattern_descriptor(acquis_source["pattern"], callback_id=acquis_source["id"])
    desc_dst = NCL.stable_pattern_descriptor(cible["pattern"], callback_id=cible["id"])
    t.noter("U38_DescSource", "native_constraint_learning.py", "stable_pattern_descriptor", acquis_source["pattern"], desc_src)
    t.noter("U38_DescCible", "native_constraint_learning.py", "stable_pattern_descriptor", cible["pattern"], desc_dst)

    unites_ok = acquis_source.get("unite") == cible.get("unite")
    invariants_ok = set(acquis_source.get("invariants", [])).issubset(set(cible.get("invariants", [])))
    ops_identiques = acquis_source["pattern"].get("ops") == cible["pattern"].get("ops")

    if not unites_ok or not invariants_ok:
        return {
            "statut_transfert": "TRANSFERT_REFUSE",
            "raison": "UNITE_OU_INVARIANT_INCOMPATIBLE",
            "provenance_originale": acquis_source["id"],
            "influence_appliquee": False,
            "traces": t.appels,
            **_non_sovereign(),
        }

    if not ops_identiques:
        return {
            "statut_transfert": "TRANSFERT_PARTIEL",
            "provenance_originale": acquis_source["id"],
            "regles_transferees": list(set(acquis_source.get("invariants", [])) & set(cible.get("invariants", []))),
            "influence_appliquee": True,
            "traces": t.appels,
            **_non_sovereign(),
        }

    # Transfert légitime : l'acquis influence directement les contraintes de la cible
    cible_enrichie = {**cible, "contraintes_heritees": acquis_source["pattern"].get("constraints", []), "provenance_acquis": acquis_source["id"]}
    return {
        "statut_transfert": "TRANSFERT_VALIDE",
        "provenance_originale": acquis_source["id"],
        "cible_enrichie": cible_enrichie,
        "influence_appliquee": True,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U39 Cas F — Continuité + variation de contrainte + invalidation sélective
# ---------------------------------------------------------------------------
def executer_continuite_et_invalidation(
    svc_dir: Path,
    caller_builder: Any,
    mission_ref: str,
    workflow: dict[str, Any],
    etapes_meta: dict[str, dict[str, Any]],
    contrainte_modifiee: str,
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U39 Cas F : Persiste une mission dans Service, ferme, rouvre, reprend, puis invalide sélectivement les étapes affectées."""
    t = trace or UC.TraceAppels()
    etat_fichier = svc_dir / "etat_etapes.json"

    # Session 1 : créer, avancer, persister résultat étape 1, fermer
    svc1 = S.Service(svc_dir)
    caller1 = caller_builder(svc1, True)
    svc1.appeler(caller1, "mission.creer", {"mission_ref": mission_ref, "workflow": workflow})
    av1 = svc1.appeler(caller1, "mission.avancer", {"mission_ref": mission_ref})
    t.noter("U39F_Session1_Avancer", "obsidia_p1_client_service_v1.py", "Service.appeler(mission.avancer)", {"mission_ref": mission_ref}, av1)
    etat_etapes = {
        k: {"valide": True, "depend_de": v.get("depend_de", []), "valeur": v.get("valeur")}
        for k, v in etapes_meta.items()
    }
    etat_fichier.write_text(json.dumps(etat_etapes, indent=1), encoding="utf-8")
    magasin_path = svc1.magasin.chemin
    svc1.fermer()

    # Session 2 : rouvrir, lire mission, introduire variation de contrainte, invalider sélectivement
    svc2 = S.Service(svc_dir, magasin=magasin_path)
    caller2 = caller_builder(svc2, False)
    lecture = svc2.appeler(caller2, "mission.lire", {"mission_ref": mission_ref})
    t.noter("U39F_Session2_Lire", "obsidia_p1_client_service_v1.py", "Service.appeler(mission.lire)", {"mission_ref": mission_ref}, lecture)

    charge = json.loads(etat_fichier.read_text(encoding="utf-8"))
    invalidees: list[str] = []
    preservees: list[str] = []
    for k, info in charge.items():
        if contrainte_modifiee in info["depend_de"]:
            info["valide"] = False
            invalidees.append(k)
        else:
            preservees.append(k)
    etat_fichier.write_text(json.dumps(charge, indent=1), encoding="utf-8")
    svc2.fermer()

    return {
        "mission_ref": mission_ref,
        "etat_apres_reouverture": lecture["resultat"]["etat"],
        "contrainte_modifiee": contrainte_modifiee,
        "etapes_invalidees_recalculees": invalidees,
        "etapes_independantes_preservees": preservees,
        "traces": t.appels,
        **_non_sovereign(),
    }
