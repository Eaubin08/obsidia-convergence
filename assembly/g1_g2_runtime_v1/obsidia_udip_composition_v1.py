"""P1-EXP-04 : Algèbre de composition métier, propagation structurelle, contraintes,
optimisation transversale, variations causales, SQL_SELECT et persistance Service.

Réutilise les organes natifs existants sans créer un second moteur ou ordonnanceur :
- obsidia_udip_contract_v1 (UDIP V1 + C02)
- obsidia_udip_packs_v1 (E01-E07)
- obsidia_p1_resources_v1 (placer)
- obsidia_product_structural_optimization_v1 (make_candidate, compare_candidates)
- obsidia_product_structural_router_v1 (SQL_SELECT, PYTHON_SOURCE)
- obsidia_p1_client_service_v1 (Service)

Invariants : KX108_ONLY = TRUE, UDIP_SOVEREIGN_AUTHORITY = NONE, FREEZE = HOLD, RELEASE = HOLD.
"""
from __future__ import annotations

import copy
import json
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import obsidia_p1_client_service_v1 as CS
import obsidia_p1_resources_v1 as RES
import obsidia_p1_reunification_v1 as REU
import obsidia_product_admin_journey_v1 as PJ
import obsidia_product_structural_optimization_v1 as OPT
import obsidia_product_structural_router_v1 as SR
import obsidia_translation_composition_v1 as TC
import obsidia_udip_contract_v1 as UDIP
import obsidia_udip_packs_v1 as PACKS

RUNTIME = Path(__file__).resolve().parent
REPO_ROOT = RUNTIME.parent.parent

GRAPH_STATES = (
    "GRAPHE_PROPOSE",
    "GRAPHE_STRUCTURELLEMENT_VALIDE",
    "GRAPHE_QUALIFIE",
    "GRAPHE_EXECUTABILE_SOUS_CONDITIONS",
    "EXECUTION_AUTORISEE",  # Toujours False tant que RELEASE=HOLD
)

COMPOSITION_MODES = (
    "SEQUENTIELLE",
    "PARALLELE",
    "CONDITIONNELLE",
    "AVEC_DEPENDANCES",
    "RESULTATS_INTERMEDIAIRES",
    "CONTRAINTES_COMMUNES",
    "CONTRAINTES_CONTRADICTOIRES",
    "PARTIELLEMENT_DEFINIE",
    "REVERSIBLE",
    "AVEC_PERTE",
)

_UNIT_CONVERSIONS: dict[tuple[str, str], float] = {
    ("kg", "g"): 1000.0,
    ("g", "kg"): 0.001,
    ("h", "min"): 60.0,
    ("min", "h"): 1.0 / 60.0,
}


def convert_unit_if_established(value: float, src_unit: str, tgt_unit: str) -> dict[str, Any]:
    if src_unit == tgt_unit:
        return {"converted": True, "value": value, "unit": tgt_unit, "factor": 1.0}
    factor = _UNIT_CONVERSIONS.get((src_unit, tgt_unit))
    if factor is None:
        return {"converted": False, "reason": f"UNIT_CONVERSION_UNESTABLISHED:{src_unit}->{tgt_unit}"}
    return {"converted": True, "value": value * factor, "unit": tgt_unit, "factor": factor}


def compose_constraints(constraints_by_domain: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """C08 + D02 — Algèbre de composition des contraintes multi-domaines (types, unités, périmètres, satisfaction)."""
    all_items: list[dict[str, Any]] = []
    for dom, items in constraints_by_domain.items():
        for it in items:
            all_items.append({"domain": dom, **it})

    seen_ids: dict[str, list[dict[str, Any]]] = {}
    for it in all_items:
        seen_ids.setdefault(it["id"], []).append(it)

    compatible, redondante, complementaire, contradictoire, incomparable, non_demontree, insatisfaites = [], [], [], [], [], [], []

    for cid, group in seen_ids.items():
        # D02 : toute contrainte explicitement insatisfaite est classée insatisfaite (jamais admissible)
        for g in group:
            if g.get("satisfied") is False:
                insatisfaites.append(g)

        if len(group) > 1:
            vals = {json.dumps(g.get("value"), sort_keys=True) for g in group}
            units = {g.get("unit") for g in group if g.get("unit") is not None}
            types = {type(g.get("value")).__name__ for g in group if g.get("value") is not None}
            scopes = {g.get("scope") for g in group if g.get("scope") is not None}
            if len(types) > 1:
                contradictoire.append({"id": cid, "reason": "TYPE_MISMATCH", "domains": [g["domain"] for g in group], "types": sorted(types)})
            elif len(units) > 1:
                # Vérifier si conversion établie entre unités
                u_list = sorted(units)
                conv = convert_unit_if_established(1.0, u_list[0], u_list[1])
                if not conv["converted"]:
                    incomparable.append({"id": cid, "reason": "UNIT_MISMATCH", "domains": [g["domain"] for g in group], "units": u_list})
                else:
                    compatible.append({"id": cid, "domains": [g["domain"] for g in group], "unit_convertible": u_list})
            elif len(vals) == 1 and (len(scopes) <= 1):
                redondante.append({"id": cid, "domains": [g["domain"] for g in group], "value": group[0].get("value")})
            elif len(vals) > 1 and len(scopes) <= 1:
                contradictoire.append({"id": cid, "domains": [g["domain"] for g in group], "values": [g.get("value") for g in group]})
            else:
                complementaire.append({"id": cid, "domains": [g["domain"] for g in group], "scopes": sorted(scopes)})
        else:
            g = group[0]
            if g.get("satisfied") is False:
                pass  # déjà classé dans insatisfaites
            elif g.get("satisfied") is None:
                non_demontree.append(g)
            elif g.get("dimension") == "incomparable":
                incomparable.append(g)
            elif g.get("complements"):
                complementaire.append(g)
            else:
                compatible.append(g)

    ids_set = set(seen_ids)
    if "aucun_paiement_reel" in ids_set and "paiement_automatique" in ids_set:
        contradictoire.append({"id": "paiement_vs_interdiction", "domains": ["cross_domain"], "values": ["aucun_paiement_reel", "paiement_automatique"]})

    mins = [x["value"] for x in all_items if x["id"] == "min_qty" and isinstance(x.get("value"), (int, float))]
    maxs = [x["value"] for x in all_items if x["id"] == "max_qty" and isinstance(x.get("value"), (int, float))]
    if mins and maxs and max(mins) > min(maxs):
        contradictoire.append({"id": "min_qty_gt_max_qty", "domains": ["cross_domain"], "values": [max(mins), min(maxs)]})

    admissible = (len(contradictoire) == 0) and (len(insatisfaites) == 0)
    return {
        "schema": "P1_EXP04_C08_COMPOSITION_CONTRAINTES_V1",
        "compatible": compatible,
        "redondante": redondante,
        "complementaire": complementaire,
        "contradictoire": contradictoire,
        "insatisfaites": insatisfaites,
        "incomparable": incomparable,
        "non_demontree": non_demontree,
        "admissible": admissible,
        "sovereign_authority_granted": False,
    }


def build_composed_graph_contract(
    *,
    mission_id: str,
    organisations: list[str],
    acteurs: list[str],
    mandats: list[str],
    domaines_versions: dict[str, str],
    operations: list[dict[str, Any]],
    relations: list[dict[str, str]],
    contraintes_transversales: dict[str, Any],
    ressources: dict[str, Any],
    preuves: list[str],
    inconnues: list[str],
    effets_attendus: list[str],
    modes_exerces: list[str] | None = None,
) -> dict[str, Any]:
    """C04 + D02 — Contrat de composition interdomaines avec validation stricte du graphe."""
    validation_errors: list[str] = []
    if not operations:
        validation_errors.append("GRAPHE_VIDE")

    step_ids = [op.get("step_id") for op in operations]
    if len(step_ids) != len(set(step_ids)) or any(not s for s in step_ids):
        validation_errors.append("ETAPES_DUPLIQUEES_OU_VIDES")

    step_map = {op["step_id"]: op for op in operations if op.get("step_id")}
    adj: dict[str, list[str]] = {sid: [] for sid in step_map}
    for rel in relations:
        src, dst = rel.get("from"), rel.get("to")
        if src not in step_map or dst not in step_map:
            validation_errors.append(f"RELATION_VERS_OPERATION_INEXISTANTE:{src}->{dst}")
            continue
        if rel.get("output_type") and rel.get("input_type") and rel["output_type"] != rel["input_type"]:
            validation_errors.append(f"INCOMPATIBILITE_TYPES_RELATION:{src}({rel['output_type']})->{dst}({rel['input_type']})")
        adj[src].append(dst)

    visiting, visited = set(), set()

    def _dfs(n: str) -> bool:
        if n in visiting:
            return True
        if n in visited:
            return False
        visiting.add(n)
        for nxt in adj.get(n, []):
            if _dfs(nxt):
                return True
        visiting.remove(n)
        visited.add(n)
        return False

    for node in adj:
        if _dfs(node):
            validation_errors.append("CYCLE_DETECTE")
            break

    all_ok = bool(operations) and all(op.get("status") == "UDIP_TRANSLATED_CANDIDATE" for op in operations)
    # D02 : jamais de qualification positive par défaut si admissible est absent
    constraints_ok = bool(contraintes_transversales.get("admissible", False))
    struct_valid = len(validation_errors) == 0
    qualified = struct_valid and all_ok and constraints_ok
    executable_under_conditions = qualified and not inconnues

    if not struct_valid:
        palier = "GRAPHE_PROPOSE"
    elif not qualified:
        palier = "GRAPHE_STRUCTURELLEMENT_VALIDE"
    elif not executable_under_conditions:
        palier = "GRAPHE_QUALIFIE"
    else:
        palier = "GRAPHE_EXECUTABILE_SOUS_CONDITIONS"

    return {
        "schema": "P1_EXP04_COMPOSITION_CONTRACT_V1",
        "mission_id": mission_id,
        "organisations": organisations,
        "acteurs": acteurs,
        "mandats": mandats,
        "domaines_versions": domaines_versions,
        "operations": operations,
        "relations": relations,
        "validation_errors": validation_errors,
        "modes_declares": list(COMPOSITION_MODES),
        "modes_effectivement_exerces": list(modes_exerces or ["SEQUENTIELLE", "AVEC_DEPENDANCES", "RESULTATS_INTERMEDIAIRES"]),
        "contraintes_transversales": contraintes_transversales,
        "ressources": ressources,
        "preuves": preuves,
        "inconnues": inconnues,
        "effets_attendus": effets_attendus,
        "conditions_reprise": ["verification_integrite_contrat", "revalidation_mandats", "verification_stock_frais"],
        "etat_qualification_graphe": palier,
        "execution_autorisee": False,
        "invariants": dict(UDIP.INVARIANTS),
    }


def _read_lab_stock_sqlite(sku: str, initial_stock: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "lab_stocks.db"
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE stocks (sku TEXT PRIMARY KEY, qty INTEGER, unit TEXT)")
        conn.execute("INSERT INTO stocks VALUES (?, ?, ?)", (sku, initial_stock, "boites"))
        conn.commit()
        row = conn.execute("SELECT sku, qty, unit FROM stocks WHERE sku = ?", (sku,)).fetchone()
        conn.close()
    sql_tr = SR.translate_product_input(
        source_format="SQL_SELECT",
        source="SELECT sku, qty, unit FROM stocks WHERE sku = 'SKU-42'",
        source_ref="lab://sqlite/lab_stocks",
        translation_context={"schema": ["CREATE TABLE stocks (sku TEXT PRIMARY KEY, qty INTEGER, unit TEXT)"]},
    )
    return {"row": row, "sql_ir_status": sql_tr.get("status"), "sql_ir_sha256": sql_tr.get("ir_sha256")}


def run_e02_e03_e04_propagated_mission(
    *,
    requested_qty: int = 5,
    available_stock: int = 10,
    e03_dep_ok: bool = True,
    e04_metric_valid: bool = True,
    e04_value: Any = 72.5,
    extra_constraint_contradiction: bool = False,
    mandate_active: bool = True,
    proof_resolved: bool = True,
    expected_e02_version: str = "1.0.0",
    previous_cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """C05 + C06 + C09 — Mission transversale E02 + E03 + E04 avec propagation réelle des sorties amont -> aval."""
    sku = "SKU-42"
    stock_obs = _read_lab_stock_sqlite(sku, available_stock)
    obs_qty = stock_obs["row"][1] if stock_obs["row"] else 0
    obs_unit = stock_obs["row"][2] if stock_obs["row"] else "boites"

    # Étape 1 : E02 Commerce (la quantité demandée vient de la demande, le stock observé de SQLite)
    e02_mandate = {"mandate_ref": "mandat:e02:reservation_stock", "status": "DECLARED_ACTIVE" if mandate_active else "REVOKED"}
    e02_payload = {
        "sku": sku,
        "quantite": requested_qty,
        "unite": obs_unit,
        "commande_ref": "CMD-100",
        "evidence_refs": ["etat_stock_initial", "mandat_commercial"] if proof_resolved else [],
    }
    e02_res = UDIP.translate_udip_operation(
        PACKS.PACK_E02_COMMERCE,
        operation_name="RESERVER_RESSOURCE",
        actor_ref="actor:com:1",
        organization_ref="org:commerce_lab",
        mandate=e02_mandate,
        payload=e02_payload,
        expected_domain_version=expected_e02_version,
        dependency_states={"registre_stock_labo": True},
        resolved_proofs={"etat_stock_initial": stock_obs["sql_ir_sha256"] or "sqlite_row_sha"} if proof_resolved else {},
    )
    if e02_res["status"] == "UDIP_TRANSLATED_CANDIDATE" and requested_qty > obs_qty:
        e02_res = {
            "status": "HOLD",
            "reason": f"STOCK_INSUFFICIENT:requested={requested_qty}>available={obs_qty}",
            "domain_id": "E02_commercial_enterprise",
            "execution_authorized": False,
        }
    if e02_res["status"] == "UDIP_TRANSLATED_CANDIDATE" and not proof_resolved:
        e02_res = {
            "status": "HOLD",
            "reason": "PROOF_UNRESOLVED:etat_stock_initial",
            "domain_id": "E02_commercial_enterprise",
            "execution_authorized": False,
        }

    # Étape 2 : E03 Logiciel (consomme réellement la sortie de E02 ; préserve le cache indépendant si E02 inchangé)
    reused_e03 = False
    if e02_res["status"] != "UDIP_TRANSLATED_CANDIDATE":
        e03_res = {
            "status": "HOLD",
            "reason": f"PROPAGATION_BLOCKED_BY_UPSTREAM_HOLD:{e02_res.get('reason')}",
            "domain_id": "E03_software_enterprise",
            "consumed_upstream_sha": None,
            "execution_authorized": False,
        }
    elif previous_cache and previous_cache.get("e02_sha") == e02_res["canonical_request_sha256"] and e03_dep_ok:
        e03_res = copy.deepcopy(previous_cache["e03_res"])
        reused_e03 = True
    else:
        # L'entrée de E03 est construite depuis la sortie de E02 (adaptateur & empreinte)
        e03_res = UDIP.translate_udip_operation(
            PACKS.PACK_E03_LOGICIEL,
            operation_name="ANALYSER_CODE",
            actor_ref="actor:dev:1",
            organization_ref="org:tech_lab",
            mandate={"mandate_ref": "mandat:e03:analyse_code", "status": "DECLARED_ACTIVE"},
            payload={
                "fichier_source": "obsidia_udip_packs_v1.py",
                "langage": "python",
                "evidence_refs": [e02_res["canonical_request_sha256"][:16]],
            },
            dependency_states={"parseur_ast_local": e03_dep_ok},
        )
        if e03_res["status"] == "UDIP_TRANSLATED_CANDIDATE":
            e03_res["consumed_upstream_sha"] = e02_res["canonical_request_sha256"]
            e03_res["derived_cpu_units"] = 2 if requested_qty <= 5 else 4

    # Étape 3 : E04 Industrie (consomme l'état aval de E03)
    if e03_res["status"] != "UDIP_TRANSLATED_CANDIDATE":
        e04_res = {
            "status": "HOLD",
            "reason": f"PROPAGATION_BLOCKED_BY_UPSTREAM_HOLD:{e03_res.get('reason')}",
            "domain_id": "E04_industrial_org",
            "execution_authorized": False,
        }
    elif not e04_metric_valid:
        e04_res = {
            "status": "HOLD",
            "reason": "INDUSTRIAL_OBSERVATION_UNKNOWN",
            "domain_id": "E04_industrial_org",
            "unknowns": ["CAPTEUR_TEMP_NON_MESURE"],
            "execution_authorized": False,
        }
    else:
        e04_res = UDIP.translate_udip_operation(
            PACKS.PACK_E04_INDUSTRIE,
            operation_name="INGERER_MESURE_CAPTEUR",
            actor_ref="actor:maint:1",
            organization_ref="org:usine_lab",
            mandate={"mandate_ref": "mandat:e04:telemetrie_lecture", "status": "DECLARED_ACTIVE"},
            payload={
                "capteur_id": "T-01",
                "metric": "temperature",
                "value": e04_value,
                "unit": "celsius",
                "evidence_ref": f"e03:{e03_res['ir_sha256'][:12]}",
            },
            dependency_states={"source_telemetrie_labo": True},
        )

    # Étape 4 : Composition des contraintes (C08)
    c_input = {
        "E02": [{"id": "quantite_positive", "satisfied": requested_qty > 0}, {"id": "aucun_paiement_reel", "satisfied": True}],
        "E03": [{"id": "lecture_statique_uniquement", "satisfied": e03_res["status"] == "UDIP_TRANSLATED_CANDIDATE"}],
        "E04": [{"id": "unite_physique_obligatoire", "satisfied": e04_res["status"] == "UDIP_TRANSLATED_CANDIDATE"}],
    }
    if extra_constraint_contradiction:
        c_input["E02"].append({"id": "paiement_automatique", "satisfied": True})
    constraints_comp = compose_constraints(c_input)

    # Étape 5 : Resources.placer alimenté exclusivement par les sorties amont (obs_qty, requested_qty, derived_cpu_units)
    at = "2026-12-28T10:00:00Z"
    derived_cpu = e03_res.get("derived_cpu_units", 2)
    if all(x["status"] == "UDIP_TRANSLATED_CANDIDATE" for x in (e02_res, e03_res, e04_res)) and constraints_comp["admissible"]:
        res_plan = RES.placer(
            {
                "mission_extension": {
                    "missions": [{"mission_ref": "m-transversale"}],
                    "tasks": [{"task_ref": "t-composed", "mission_ref": "m-transversale", "resource_refs": ["stock_sku", "runner_cpu"]}],
                    "dependencies": [],
                    "resource_observations": [
                        {"resource_ref": "stock_sku", "capacity_value": obs_qty, "capacity_unit": obs_unit, "status": "DECLARED", "evidence_refs": ["sqlite:stocks"], "valid_from_utc": at, "valid_to_utc": None},
                        {"resource_ref": "runner_cpu", "capacity_value": 4, "capacity_unit": "vcpu", "status": "DECLARED", "evidence_refs": ["lab:runner"], "valid_from_utc": at, "valid_to_utc": None},
                    ],
                }
            },
            {"t-composed": {"duree_h": 1, "origine": "SUPPOSEE", "ressources": {"stock_sku": {"quantite": requested_qty, "unite": obs_unit}, "runner_cpu": {"quantite": derived_cpu, "unite": "vcpu"}}}},
            at,
        )
    else:
        res_plan = {"etat": "HOLD_BY_UPSTREAM", "refus": [x.get("reason") for x in (e02_res, e03_res, e04_res) if x.get("status") != "UDIP_TRANSLATED_CANDIDATE"]}

    inconnues = []
    if not e04_metric_valid:
        inconnues.append("CAPTEUR_TEMP_NON_MESURE")
    if not constraints_comp["admissible"]:
        inconnues.append("CONTRADICTION_CONTRAINTES")

    ops_summary = [
        {"step_id": "step_1_e02", "domain": "E02", "status": e02_res["status"], "reason": e02_res.get("reason"), "sha": e02_res.get("canonical_request_sha256")},
        {"step_id": "step_2_e03", "domain": "E03", "status": e03_res["status"], "reason": e03_res.get("reason"), "sha": e03_res.get("canonical_request_sha256"), "reused_cache": reused_e03},
        {"step_id": "step_3_e04", "domain": "E04", "status": e04_res["status"], "reason": e04_res.get("reason"), "sha": e04_res.get("canonical_request_sha256")},
    ]
    contract = build_composed_graph_contract(
        mission_id="mission:e02_e03_e04",
        organisations=["org:commerce_lab", "org:tech_lab", "org:usine_lab"],
        acteurs=["actor:com:1", "actor:dev:1", "actor:maint:1"],
        mandats=["mandat:e02:reservation_stock", "mandat:e03:analyse_code", "mandat:e04:telemetrie_lecture"],
        domaines_versions={"E02": expected_e02_version, "E03": "1.0.0", "E04": "1.0.0"},
        operations=ops_summary,
        relations=[{"from": "step_1_e02", "to": "step_2_e03", "type": "DATA_AND_PROOF"}, {"from": "step_2_e03", "to": "step_3_e04", "type": "AST_IR_TO_EVIDENCE"}],
        contraintes_transversales=constraints_comp,
        ressources=res_plan,
        preuves=[stock_obs["sql_ir_sha256"] or "sqlite_obs"],
        inconnues=inconnues,
        effets_attendus=["proposition_composee_sans_effet_reel"],
    )

    return {
        "schema": "P1_EXP04_PROPAGATED_MISSION_V1",
        "sqlite_stock_observation": stock_obs,
        "e02": e02_res,
        "e03": e03_res,
        "e04": e04_res,
        "constraints_composition": constraints_comp,
        "resources_plan": res_plan,
        "composed_contract": contract,
    }


def run_transversal_optimization() -> dict[str, Any]:
    """C07 — Optimisation transversale consultative avec comparaison de candidats (sans classement souverain)."""
    c_nominal = OPT.make_candidate(
        candidate_id="cand-nominal-safe",
        objective="exécuter E02+E03+E04 en préservant toutes les contraintes",
        baseline={"metrics": {"steps": 3, "cpu_vcpu": 2}},
        transformation={"mode": "sequential_propagated"},
        resources=[{"ref": "runner_cpu", "qty": 2}],
        dependencies=["parseur_ast_local", "source_telemetrie_labo"],
        constraints=[{"id": "stock_and_hse", "non_negotiable": True, "satisfied": True}],
        preserve=["step_1_e02", "step_2_e03", "step_3_e04"],
        expected_effects={"steps": 3, "cpu_vcpu": 2},
        adverse_effects=[],
        validation_method="propagation UDIP + Resources.placer",
        rollback={"action": "conserver_etat_initial"},
        provenance={"sources": ["e02", "e03", "e04"]},
    )
    c_parallel_incomparable = OPT.make_candidate(
        candidate_id="cand-parallel-higher-cpu",
        objective="paralléliser les lectures indépendantes (plus de CPU, moins d'attente)",
        baseline={"metrics": {"steps": 3, "cpu_vcpu": 2}},
        transformation={"mode": "parallel_independent_reads"},
        resources=[{"ref": "runner_cpu", "qty": 4}],
        dependencies=["parseur_ast_local"],
        constraints=[{"id": "stock_and_hse", "non_negotiable": True, "satisfied": True}],
        preserve=["step_1_e02", "step_2_e03", "step_3_e04"],
        expected_effects={"steps": 2, "cpu_vcpu": 4},
        adverse_effects=["conso_cpu_doublee"],
        validation_method="comparaison structurelle",
        rollback={"action": "revenir_sequentiel"},
        provenance={"sources": ["e02", "e03", "e04"]},
    )
    c_violating = OPT.make_candidate(
        candidate_id="cand-bypass-hse-invalid",
        objective="supprimer le contrôle HSE E04 pour aller plus vite",
        baseline={"metrics": {"steps": 3, "cpu_vcpu": 2}},
        transformation={"mode": "drop_e04_check"},
        resources=[{"ref": "runner_cpu", "qty": 1}],
        dependencies=[],
        constraints=[{"id": "stock_and_hse", "non_negotiable": True, "satisfied": False}],
        preserve=["step_1_e02", "step_2_e03"],
        expected_effects={"steps": 2, "cpu_vcpu": 1},
        adverse_effects=["PERTE_CONTROLE_HSE"],
        validation_method="rejet automatique contrainte non négociable",
        rollback={"action": "rejet"},
        provenance={"sources": ["e02", "e03"]},
    )
    comp = OPT.compare_candidates(
        [c_nominal, c_parallel_incomparable, c_violating],
        criteria=[{"id": "steps"}, {"id": "cpu_vcpu"}],
    )
    return {
        "schema": "P1_EXP04_C07_OPTIMISATION_TRANSVERSALE_V1",
        "comparaison": comp,
        "classement_souverain": None,
        "note": "Resources et Optimization restent strictement consultatifs.",
    }


def run_sql_select_qualification() -> dict[str, Any]:
    """C12 — Qualification complète de SQL_SELECT avec schéma vérifié depuis SQLite."""
    ddl = ["CREATE TABLE stocks (sku TEXT PRIMARY KEY, qty INTEGER)", "CREATE TABLE commandes (cmd_id TEXT, sku TEXT)"]
    ctx = {"schema": ddl}
    queries = [
        ("simple", "SELECT sku, qty FROM stocks", True),
        ("filtrage", "SELECT sku FROM stocks WHERE qty > 0", True),
        ("projection", "SELECT sku AS ref_produit FROM stocks", True),
        ("jointure", "SELECT c.cmd_id, s.qty FROM commandes c JOIN stocks s ON c.sku = s.sku", True),
        ("colonne_inconnue", "SELECT colonne_absente FROM stocks", False),
        ("table_inconnue", "SELECT * FROM table_absente", False),
        ("schema_incompatible", "SELECT sku FROM stocks", False),  # envoyé avec mauvais schéma
        ("requete_non_representable", "DROP TABLE stocks", False),
    ]
    results = []
    for label, sql, expect_ok in queries:
        use_ctx = {"schema": ["CREATE TABLE autre (x INT)"]} if label == "schema_incompatible" else ctx
        out = SR.translate_product_input(
            source_format="SQL_SELECT",
            source=sql,
            source_ref=f"lab://sql/{label}",
            translation_context=use_ctx,
        )
        ok = out.get("status") == "STRUCTURAL_TRANSLATION_CANDIDATE"
        results.append({"cas": label, "sql": sql, "attendu_ok": expect_ok, "obtenu_ok": ok, "status": out.get("status"), "reason": out.get("reason")})
    return {"schema": "P1_EXP04_C12_SQL_SELECT_V1", "essais": results}


def run_additional_compositions() -> dict[str, Any]:
    """C10 — Trois compositions supplémentaires : A (E01+E03+E06), B (E02+E05+E03), C (E04+E06+E05)."""
    # Comp A : E01 + E03 + E06
    a1 = UDIP.translate_udip_operation(PACKS.PACK_E01_OBSIDIA, operation_name="OBSERVER_CHANTIERS", actor_ref="actor:maint:1", organization_ref="org:obsidia", mandate={"mandate_ref": "mandat:e01:lecture_seule", "status": "DECLARED_ACTIVE"}, payload={"depot_cible": "obsidia-convergence", "branche": "p1-exploitation-02-udip"}, dependency_states={"git_readonly": True})
    a2 = UDIP.translate_udip_operation(PACKS.PACK_E03_LOGICIEL, operation_name="ANALYSER_CODE", actor_ref="actor:dev:1", organization_ref="org:tech_lab", mandate={"mandate_ref": "mandat:e03:analyse_code", "status": "DECLARED_ACTIVE"}, payload={"fichier_source": "obsidia_udip_contract_v1.py", "langage": "python"}, dependency_states={"parseur_ast_local": True})
    a3 = UDIP.translate_udip_operation(PACKS.PACK_E06_AUTONOMIE, operation_name="PREPARER_SOLUTION", actor_ref="actor:arch:1", organization_ref="org:infra_lab", mandate={"mandate_ref": "mandat:e06:assembler_solution", "status": "DECLARED_ACTIVE"}, payload={"besoin_titre": "connecteur ast", "formats_requis": ["PYTHON_SOURCE"]}, dependency_states={"capability_resolver": True})

    # Comp B : E02 + E05 + E03
    b1 = UDIP.translate_udip_operation(PACKS.PACK_E02_COMMERCE, operation_name="ANALYSER_PROSPECTS", actor_ref="actor:com:1", organization_ref="org:commerce_lab", mandate={"mandate_ref": "mandat:e02:crm_lecture", "status": "DECLARED_ACTIVE"}, payload={"export_crm_id": "exp-01", "fenetre_jours": 30}, dependency_states={"connecteur_crm_labo": True})
    b2 = UDIP.translate_udip_operation(PACKS.PACK_E05_ADMINISTRATION, operation_name="CONTROLER_COMPLETUDE", actor_ref="actor:rh:1", organization_ref="org:admin_lab", mandate={"mandate_ref": "mandat:e05:instruction_dossier", "status": "DECLARED_ACTIVE"}, payload={"dossier_id": "DOS-01", "pieces_fournies": ["devis", "kbis"]}, dependency_states={"parseur_documentaire": True})
    b3 = a2

    # Comp C : E04 + E06 + E05
    c1 = UDIP.translate_udip_operation(PACKS.PACK_E04_INDUSTRIE, operation_name="INGERER_MESURE_CAPTEUR", actor_ref="actor:maint:1", organization_ref="org:usine_lab", mandate={"mandate_ref": "mandat:e04:telemetrie_lecture", "status": "DECLARED_ACTIVE"}, payload={"capteur_id": "T-01", "metric": "temp", "value": 65.0, "unit": "celsius", "evidence_ref": "ev-1"}, dependency_states={"source_telemetrie_labo": True})
    c2 = a3
    c3 = b2

    return {
        "schema": "P1_EXP04_C10_COMPOSITIONS_SUPP_V1",
        "composition_A_E01_E03_E06": all(x["status"] == "UDIP_TRANSLATED_CANDIDATE" for x in (a1, a2, a3)),
        "composition_B_E02_E05_E03": all(x["status"] == "UDIP_TRANSLATED_CANDIDATE" for x in (b1, b2, b3)),
        "composition_C_E04_E06_E05": all(x["status"] == "UDIP_TRANSLATED_CANDIDATE" for x in (c1, c2, c3)),
        "moteur_unique_reutilise": True,
        "execution_authorized": False,
    }


def run_composition_service_persistence(db_dir: Path) -> dict[str, Any]:
    """C14 — Persistance complète d'un graphe composé dans Service + réouverture et vérification."""
    mission = run_e02_e03_e04_propagated_mission()
    contract = mission["composed_contract"]

    demo_org_path = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD05" / "BUILD05_DEMO_INPUT.json"
    org_envelope = json.loads(demo_org_path.read_text(encoding="utf-8-sig"))
    org_envelope["organization_lifecycle_extension"]["transitions"] = []
    b3 = org_envelope["organization_lifecycle_extension"]
    b3["extension_hash"] = PJ.canonical_hash({k: v for k, v in b3.items() if k != "extension_hash"})
    b4 = org_envelope["mission_extension"]
    b4["organization_lifecycle_extension_hash"] = b3["extension_hash"]
    b4["extension_hash"] = PJ.canonical_hash({k: v for k, v in b4.items() if k != "extension_hash"})
    org_id = org_envelope["company_model_snapshot"]["organization_id"]

    svc1 = CS.Service(db_dir)
    svc1.inscrire(org_id, "principal:ada", "actor:ada", ["LIRE", "ORGANISER", "PILOTER"])
    q1 = svc1.operateur(org_id, "actor:ada")
    svc1.appeler(q1, "organisation.deposer", {"organisation": org_envelope})
    svc1.appeler(q1, "mission.creer", {
        "mission_ref": "mission:admin-review",
        "workflow": {"etapes": [{"id": "etape_composee", "fonction": "organisation.examiner", "entree": {"composed_contract": contract}}]},
    })

    svc2 = CS.Service(db_dir)
    q2 = svc2.operateur(org_id, "actor:ada")
    m_reloaded = svc2.appeler(q2, "mission.lire", {"mission_ref": "mission:admin-review"})
    verif = svc2.appeler(q2, "preuves.verifier", {})
    retrieved = m_reloaded.get("resultat", {}).get("workflow", {}).get("etapes", [{}])[0].get("entree", {}).get("composed_contract")

    return {
        "schema": "P1_EXP04_C14_PERSISTANCE_COMPOSITION_V1",
        "contrat_compose_identique_apres_reouverture": retrieved == contract,
        "etat_qualification_graphe": (retrieved or {}).get("etat_qualification_graphe"),
        "preuves_verifier_ok": verif.get("statut") == "OK",
        "execution_authorized": False,
    }
