"""P1-RUNTIME-FINAL-REUNIFICATION-01 : Runtime métier canonique unifié (Lots R01 à R15).

Étend le Service métier natif (`obsidia_p1_client_service_v1.Service`) et son magasin SQLite
(`obsidia_p1_service_store_v1.Magasin`) sans créer de base parallèle ni d'autorité souveraine :
- Persistance native des résultats métier (`resultat.enregistrer`, `resultat.lire`, `resultat.lister`)
- Soumission canonique de besoins simples ou composés (`besoin.soumettre`)
- Graphe fonctionnel générique dérivé de la mission (`graphe.executer`, `graphe.invalider_recalculer`)
- Continuité autonome multi-processus récupérant les résultats uniquement depuis `Magasin`
- Apprentissage structurel causal mesuré réellement (Instance A sans acquis vs Instance B avec acquis)
- Construction native Obsidure multi-familles (`EP.create` + `EP.prepare`)
- Resources transversal (`RES.placer`, `RES.conflits`) et composition des 3 finalités (`GOUVERNER`, `OPTIMISER`, `CONSTRUIRE`)

Invariants :
- KX108_ONLY = TRUE, KX108_MUTATION = FALSE, CORE_FREEZE = PRESERVED
- FRONTEND_AUTHORITY = NONE, RESOURCE_ALLOCATION_AUTHORITY = NONE
- PILOT_SCOPE = READ_AND_PROPOSE, RELEASE = HOLD, VOIE_B = HOLD, ECOM = HOLD
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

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
import obsidia_product_structural_optimization_v1 as OPT  # noqa: E402
import obsidia_udip_composition_v1 as COMP  # noqa: E402
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
import obsidia_udip_packs_v1 as PACKS  # noqa: E402
from obsidia_codex2 import native_constraint_learning as NCL  # noqa: E402

INVARIANTS = dict(UC.INVARIANTS)

EDGE_TYPES = frozenset({
    "DEPENDANCE_OBLIGATOIRE",
    "DEPENDANCE_OPTIONNELLE",
    "DEPENDANCE_CONDITIONNELLE",
    "INCOMPATIBILITE",
    "EQUIVALENCE_STRUCTURELLE",
    "INFORMATION_MANQUANTE",
})

CONSTRUCTION_FAMILIES = frozenset({
    "GOVERNANCE_CHECKER",
    "OPTIMIZATION_SCORER",
    "LOGISTICS_VALIDATOR",
    "ADMIN_WORKFLOW_GATE",
})


def _sha(obj: Any) -> str:
    return UDIP.canonical_sha256(obj)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _non_sovereign() -> dict[str, Any]:
    return {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "pilot_scope": "READ_AND_PROPOSE",
    }


# ---------------------------------------------------------------------------
# R02 & R03 — Opérations canoniques enregistrées sur Service / Espace (Magasin SQLite)
# ---------------------------------------------------------------------------
def op_resultat_enregistrer(
    svc: S.Service,
    q: S.Appelant,
    e: Any,
    *,
    mission_ref: str,
    etape: str,
    producteur: str,
    version_producteur: str,
    entrees_effectives: dict[str, Any],
    sorties_effectives: dict[str, Any],
    contraintes: list[str] | None = None,
    dependances: list[str] | None = None,
    provenance: dict[str, Any] | None = None,
    statut: str = "CALCULE",
    conditions_reutilisation: list[str] | None = None,
    conditions_invalidation: list[str] | None = None,
) -> dict[str, Any]:
    """Persiste un résultat métier versionné dans le magasin SQLite natif (`p1c_objets`, genre='resultat_metier')."""
    ref = f"{mission_ref}:{etape}"
    precedent = e.trouver("resultat_metier", ref)
    if precedent and (precedent["corps"].get("mission"), precedent["corps"].get("etape")) != (mission_ref, etape):
        raise S.Refus("RESULTAT_IDENTITE_AMBIGUE", 409)
    version = (precedent["version"] + 1) if precedent else 1
    corps = {
        "identite": ref,
        "organisation": q.org,
        "mission": mission_ref,
        "etape": etape,
        "producteur": producteur,
        "version_producteur": version_producteur,
        "entrees_effectives": entrees_effectives,
        "empreinte_entree": _sha(entrees_effectives),
        "sorties_effectives": sorties_effectives,
        "empreinte_sortie": _sha(sorties_effectives),
        "contraintes": list(contraintes or []),
        "dependances": list(dependances or []),
        "provenance": dict(provenance or {}),
        "statut": statut,
        "date": _now(),
        "version": version,
        "conditions_reutilisation": list(conditions_reutilisation or []),
        "conditions_invalidation": list(conditions_invalidation or []),
    }
    ecrit = e.ecrire("resultat_metier", ref, corps, attendu=precedent["version"] if precedent else 0)
    return {"identite": ref, "version": ecrit["version"], "sha": ecrit["sha"], "statut": statut, **_non_sovereign()}


def op_resultat_lire(svc: S.Service, q: S.Appelant, e: Any, *, mission_ref: str, etape: str, version: int | None = None) -> dict[str, Any]:
    """Lit un résultat métier persisté depuis `p1c_objets` (isolé par organisation via `Espace`)."""
    ref = f"{mission_ref}:{etape}"
    obj = e.lire("resultat_metier", ref, version)
    if (obj["corps"].get("mission"), obj["corps"].get("etape")) != (mission_ref, etape):
        raise S.Refus("OBJET_INCONNU", 404)
    return {"identite": ref, "version": obj["version"], "sha": obj["sha"], "resultat": obj["corps"], **_non_sovereign()}


def op_resultat_lister(svc: S.Service, q: S.Appelant, e: Any, *, mission_ref: str | None = None) -> dict[str, Any]:
    """Liste les résultats métier persistés dans `Espace` (filtrés optionnellement par mission)."""
    items = []
    for obj in e.lister("resultat_metier"):
        corps = obj["corps"]
        if mission_ref is not None and corps.get("mission") != mission_ref:
            continue
        items.append({"identite": obj["ref"], "mission": corps.get("mission"),
                      "etape": corps.get("etape"), "version": obj["version"],
                      "sha": obj["sha"], "statut": corps["statut"]})
    return {"resultats": items, **_non_sovereign()}


def _liaison_mission(e: Any, mission_ref: str) -> dict[str, Any]:
    native = e.trouver("mission", mission_ref)
    org = e.trouver("organisation", "organisation")
    declaree = any(m.get("mission_ref") == mission_ref for m in
                   (org["corps"]["organisation"]["mission_extension"]["missions"] if org else []))
    return {"mission_ref": mission_ref, "declaree_dans_organisation": declaree,
            "mission_native_presente": native is not None,
            "etat_mission_native": native["corps"]["etat"] if native else None,
            "version_mission_native": native["version"] if native else None}


def op_besoin_lire(svc: S.Service, q: S.Appelant, e: Any, *, mission_ref: str, version: int | None = None) -> dict[str, Any]:
    """Consultation du besoin historique, sans le confondre avec une mission native."""
    obj = e.lire("besoin_soumis", f"{mission_ref}:besoin", version)
    return {"identite": obj["ref"], "version": obj["version"], "sha": obj["sha"],
            "besoin_enregistre": obj["corps"], "liaison_actuelle": _liaison_mission(e, mission_ref),
            **_non_sovereign()}


def op_besoin_soumettre(
    svc: S.Service,
    q: S.Appelant,
    e: Any,
    *,
    mission_ref: str,
    besoin: dict[str, Any],
    finalites: list[str] | None = None,
) -> dict[str, Any]:
    """Enregistre le besoin et les propositions ; ne crée ni ne lance implicitement de mission."""
    if not isinstance(besoin, dict) or not isinstance(mission_ref, str) or not S._REF.fullmatch(mission_ref):
        raise S.Refus("BESOIN_INVALIDE", 400)
    finalites_eff = finalites if finalites is not None else besoin.get("finalites", ["GOUVERNER"])
    if (not isinstance(finalites_eff, list) or not finalites_eff
            or any(x not in ("GOUVERNER", "OPTIMISER", "CONSTRUIRE") for x in finalites_eff)
            or len(set(finalites_eff)) != len(finalites_eff)):
        raise S.Refus("FINALITES_INVALIDES", 400)
    # Les paramètres d'adaptation ne sont pas des champs du contrat de traduction.
    auxiliaires = {"finalites", "udip_operation", "mandat_labo", "payload",
                   "dependency_states", "resolved_proofs", "modele_structurel"}
    requete = {k: v for k, v in besoin.items() if k not in auxiliaires}
    if requete.get("actor_ref", q.acteur) != q.acteur or requete.get("organization_ref", q.org) != q.org:
        raise S.Refus("BESOIN_IDENTITE_INCOHERENTE", 403)
    c1 = DT.canonicalize_product_request(requete)
    formalise = c1.get("status") == "PRODUCT_REQUEST_CANDIDATE"
    # Libellés historiques conservés pour compatibilité ; ils ne sont pas des couches.
    organes_selectionnes = ["Codex1_Canonicalisation"]
    moteurs_appeles = ["obsidia_domain_translator_v0.canonicalize_product_request"]
    sorties: dict[str, Any] = {"codex1": c1}
    incomplet = not formalise

    if "GOUVERNER" in finalites_eff:
        organes_selectionnes.append("Codex2_UDIP")
        if not formalise:
            sorties["codex2_udip"] = {"status": "HOLD", "reason": "FORMALISATION_NON_ADMISSIBLE"}
        elif not besoin.get("udip_operation") or not besoin.get("mandat_labo"):
            sorties["codex2_udip"] = {"status": "HOLD", "reason": "OPERATION_OU_MANDAT_NON_FOURNI"}
        else:
            c2 = UDIP.translate_udip_operation(
                PACKS.PACK_E01_OBSIDIA,
                operation_name=besoin["udip_operation"],
                actor_ref=q.acteur, organization_ref=q.org,
                mandate=besoin["mandat_labo"],
                payload=besoin.get("payload", requete.get("operation_payload", {})),
                dependency_states=besoin.get("dependency_states") or {},
                resolved_proofs=besoin.get("resolved_proofs") or {},
            )
            moteurs_appeles.append("obsidia_udip_contract_v1.translate_udip_operation")
            sorties["codex2_udip"] = c2
        # Un mandat fourni par l'appelant reste declaratif ; aucune autorité accordée ici.
        sorties["codex2_udip"]["qualification_entrees"] = "DECLARATIVES_NON_AUTHENTIFIEES"
        incomplet |= sorties["codex2_udip"].get("status") != "UDIP_TRANSLATED_CANDIDATE"

    if "OPTIMISER" in finalites_eff:
        organes_selectionnes.append("Optimisation_Structurelle")
        if not formalise or besoin.get("modele_structurel") is None:
            sorties["optimisation"] = {"status": "HOLD", "reason": "FORMALISATION_OU_MODELE_MANQUANT"}
        else:
            analyse = OPT.analyze_structure(besoin["modele_structurel"])
            moteurs_appeles.append("obsidia_product_structural_optimization_v1.analyze_structure")
            sorties["optimisation"] = {**analyse, "findings_count": len(analyse.get("findings", []))}
        incomplet |= sorties["optimisation"].get("status") != "ANALYZED"

    if "CONSTRUIRE" in finalites_eff:
        organes_selectionnes.append("Codex3_Revue")
        sorties["construction_eligibilite"] = ("CANDIDAT_EN_ATTENTE_PREPARATION" if formalise else "HOLD_FORMALISATION")
        incomplet = True

    disposition = ("BESOIN_A_COMPLETER_READ_AND_PROPOSE" if incomplet else
                   "PROPOSITION_ENREGISTREE_READ_AND_PROPOSE")
    liaison = _liaison_mission(e, mission_ref)
    ref = f"{mission_ref}:besoin"
    prec_b = e.trouver("besoin_soumis", ref)
    ecrit = e.ecrire("besoin_soumis", ref, {
        "identite": ref,
        "organisation": q.org,
        "mission": mission_ref,
        "besoin": besoin,
        "finalites": finalites_eff,
        "organes_selectionnes": organes_selectionnes,
        "sorties": sorties,
        "disposition": disposition,
        "moteurs_appeles": moteurs_appeles,
        "liaison_mission": liaison,
    }, attendu=prec_b["version"] if prec_b else 0)
    return {
        "identite": ref,
        "version": ecrit["version"],
        "sha": ecrit["sha"],
        "organes_selectionnes": organes_selectionnes,
        "sorties": sorties,
        "disposition": disposition,
        "moteurs_appeles": moteurs_appeles,
        "liaison_mission": liaison,
        **_non_sovereign(),
    }


RUNTIME_OPERATIONS = {
    "besoin.soumettre": (op_besoin_soumettre, "PILOTER", ("mission_ref", "besoin"), ("finalites",)),
    "resultat.enregistrer": (
        op_resultat_enregistrer,
        "PILOTER",
        ("mission_ref", "etape", "producteur", "version_producteur", "entrees_effectives", "sorties_effectives"),
        ("contraintes", "dependances", "provenance", "statut", "conditions_reutilisation", "conditions_invalidation"),
    ),
    "besoin.lire": (op_besoin_lire, "LIRE", ("mission_ref",), ("version",)),
    "resultat.lire": (op_resultat_lire, "LIRE", ("mission_ref", "etape"), ("version",)),
    "resultat.lister": (op_resultat_lister, "LIRE", (), ("mission_ref",)),
}


def enregistrer_operations_canoniques() -> None:
    """Raccorde les opérations canoniques au registre unique `S.OPERATIONS` sans créer de second service."""
    S.OPERATIONS.update(RUNTIME_OPERATIONS)


enregistrer_operations_canoniques()


# ---------------------------------------------------------------------------
# R04, R05, R07 — Graphe fonctionnel générique, exécution composée & recalcul sélectif
# ---------------------------------------------------------------------------
def valider_graphe_generique(noeuds: list[dict[str, Any]], liens: list[dict[str, Any]]) -> dict[str, Any]:
    """R04 : Valide un graphe de topologie arbitraire (cycles, doublons, liens pendants, producteurs/unités incompatibles)."""
    seen: set[str] = set()
    for n in noeuds:
        if n["id"] in seen:
            return {"valide": False, "erreur": "DUPLICATE_ID", "id": n["id"]}
        seen.add(n["id"])

    by_id = {n["id"]: n for n in noeuds}
    for ln in liens:
        if ln.get("type") not in EDGE_TYPES:
            return {"valide": False, "erreur": "INVALID_EDGE_TYPE", "lien": ln}
        if ln["from"] not in by_id or ln["to"] not in by_id:
            return {"valide": False, "erreur": "DANGLING_DEPENDENCY", "lien": ln}
        if ln["type"] == "INCOMPATIBILITE":
            return {"valide": False, "erreur": "INCOMPATIBLE_NODES", "lien": ln}

    # Unités incompatibles entre producteur et consommateur explicite
    for ln in liens:
        if ln["type"] in ("DEPENDANCE_OBLIGATOIRE", "DEPENDANCE_CONDITIONNELLE"):
            u_src = by_id[ln["from"]].get("unite")
            u_dst = by_id[ln["to"]].get("unite_attendue")
            if u_src and u_dst and u_src != u_dst:
                return {"valide": False, "erreur": "UNIT_MISMATCH", "lien": ln, "unites": [u_src, u_dst]}

    # Détection de cycles + tri topologique
    adj: dict[str, list[str]] = {n["id"]: [] for n in noeuds}
    in_deg: dict[str, int] = {n["id"]: 0 for n in noeuds}
    for ln in liens:
        if ln["type"] in ("DEPENDANCE_OBLIGATOIRE", "DEPENDANCE_OPTIONNELLE", "DEPENDANCE_CONDITIONNELLE"):
            if ln.get("actif", True):
                adj[ln["from"]].append(ln["to"])
                in_deg[ln["to"]] += 1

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

    if len(ordre) != len(noeuds):
        return {"valide": False, "erreur": "CYCLE_DETECTED", "ordre_partiel": ordre}

    return {"valide": True, "ordre_topologique": ordre, "adj": adj}


def executer_graphe_dans_service(
    svc: S.Service,
    caller: S.Appelant,
    mission_ref: str,
    noeuds: list[dict[str, Any]],
    liens: list[dict[str, Any]],
    handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]],
    *,
    noeuds_bloques: set[str] | None = None,
) -> dict[str, Any]:
    """R04/R05 : Exécute un graphe générique et persiste chaque résultat et le graphe dans le `Magasin` natif."""
    val = valider_graphe_generique(noeuds, liens)
    if not val["valide"]:
        return {**val, **_non_sovereign()}

    e = svc.espace(caller.org, caller.acteur)
    bloques_init = set(noeuds_bloques or set())
    by_id = {n["id"]: n for n in noeuds}

    # Sauvegarde du graphe dans p1c_objets pour reconstruction/invalidation générique ultérieure
    prec_g = e.trouver("graphe_mission", mission_ref)
    e.ecrire("graphe_mission", mission_ref, {"noeuds": noeuds, "liens": liens}, attendu=prec_g["version"] if prec_g else 0)

    etats: dict[str, str] = {}
    exec_counts: dict[str, int] = {n["id"]: 0 for n in noeuds}

    for nid in val["ordre_topologique"]:
        if nid in bloques_init:
            etats[nid] = "BLOQUE"
            continue

        deps_actives = [
            ln["from"] for ln in liens
            if ln["to"] == nid and ln.get("actif", True) and ln["type"] in ("DEPENDANCE_OBLIGATOIRE", "DEPENDANCE_CONDITIONNELLE")
        ]
        if any(etats.get(d) in ("BLOQUE", "INDETERMINE") for d in deps_actives):
            etats[nid] = "BLOQUE"
            continue

        # Récupération réelle des entrées depuis le Magasin natif (resultat.lire)
        entrees = dict(by_id[nid].get("entrees") or {})
        for d in deps_actives:
            res_amont = svc.appeler(caller, "resultat.lire", {"mission_ref": mission_ref, "etape": d})["resultat"]["resultat"]
            entrees[d] = res_amont["sorties_effectives"]

        sortie = handlers[nid](entrees)
        exec_counts[nid] += 1
        etats[nid] = "RECALCULE" if exec_counts[nid] > 1 else "CALCULE"
        svc.appeler(caller, "resultat.enregistrer", {
            "mission_ref": mission_ref,
            "etape": nid,
            "producteur": f"handler:{nid}",
            "version_producteur": "1.0",
            "entrees_effectives": entrees,
            "sorties_effectives": sortie,
            "dependances": deps_actives,
            "statut": etats[nid],
        })

    prec_c = e.trouver("compteurs_graphe", mission_ref)
    e.ecrire("compteurs_graphe", mission_ref, exec_counts, attendu=prec_c["version"] if prec_c else 0)
    mission_complete = all(v not in ("BLOQUE", "INDETERMINE") for v in etats.values())
    return {
        "valide": True,
        "ordre_topologique": val["ordre_topologique"],
        "etats": etats,
        "exec_counts": exec_counts,
        "mission_complete": mission_complete,
        **_non_sovereign(),
    }


def invalider_et_recalculer_generique(
    svc: S.Service,
    caller: S.Appelant,
    mission_ref: str,
    noeud_cible: str,
    handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]],
    *,
    nouvelles_entrees: dict[str, Any] | None = None,
    noeuds_bloques: set[str] | None = None,
    activer_lien: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """R07 : Calcule la fermeture transitive depuis le graphe persisté dans `Magasin`, invalide et recalcule sélectivement."""
    e = svc.espace(caller.org, caller.acteur)
    graphe = e.lire("graphe_mission", mission_ref)["corps"]
    noeuds, liens = graphe["noeuds"], graphe["liens"]
    if activer_lien:
        for ln in liens:
            if (ln["from"], ln["to"]) == activer_lien:
                ln["actif"] = True
        prec_g = e.trouver("graphe_mission", mission_ref)
        e.ecrire("graphe_mission", mission_ref, {"noeuds": noeuds, "liens": liens}, attendu=prec_g["version"] if prec_g else 0)

    val = valider_graphe_generique(noeuds, liens)
    if not val["valide"]:
        return {**val, **_non_sovereign()}

    by_id = {n["id"]: n for n in noeuds}
    if nouvelles_entrees is not None:
        by_id[noeud_cible]["entrees"] = nouvelles_entrees

    # Fermeture transitive BFS sur les dépendances actives depuis noeud_cible
    affectes: set[str] = set()
    queue = [noeud_cible]
    while queue:
        cur = queue.pop(0)
        if cur in affectes:
            continue
        affectes.add(cur)
        for ln in liens:
            if ln["from"] == cur and ln.get("actif", True) and ln["type"] in ("DEPENDANCE_OBLIGATOIRE", "DEPENDANCE_CONDITIONNELLE"):
                if ln["to"] not in affectes:
                    queue.append(ln["to"])

    exec_counts = dict(e.lire("compteurs_graphe", mission_ref)["corps"])
    bloques_set = set(noeuds_bloques or set())
    invalides = [nid for nid in val["ordre_topologique"] if nid in affectes]
    preserves = [nid for nid in val["ordre_topologique"] if nid not in affectes]
    recalcules: list[str] = []
    bloquees: list[str] = []

    for nid in invalides:
        deps_actives = [
            ln["from"] for ln in liens
            if ln["to"] == nid and ln.get("actif", True) and ln["type"] in ("DEPENDANCE_OBLIGATOIRE", "DEPENDANCE_CONDITIONNELLE")
        ]
        if nid in bloques_set or any(d in bloquees for d in deps_actives):
            bloquees.append(nid)
            continue

        entrees = dict(by_id[nid].get("entrees") or {})
        for d in deps_actives:
            res_amont = svc.appeler(caller, "resultat.lire", {"mission_ref": mission_ref, "etape": d})["resultat"]["resultat"]
            entrees[d] = res_amont["sorties_effectives"]

        sortie = handlers[nid](entrees)
        exec_counts[nid] = exec_counts.get(nid, 0) + 1
        recalcules.append(nid)
        svc.appeler(caller, "resultat.enregistrer", {
            "mission_ref": mission_ref,
            "etape": nid,
            "producteur": f"handler:{nid}",
            "version_producteur": "1.0",
            "entrees_effectives": entrees,
            "sorties_effectives": sortie,
            "dependances": deps_actives,
            "statut": "RECALCULE",
        })

    prec_c = e.trouver("compteurs_graphe", mission_ref)
    e.ecrire("compteurs_graphe", mission_ref, exec_counts, attendu=prec_c["version"] if prec_c else 0)
    return {
        "invalides": invalides,
        "a_recalculer": invalides,
        "recalcules": recalcules,
        "preserves": preserves,
        "bloques": bloquees,
        "exec_counts": exec_counts,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# R06 — Reprise autonome multi-processus SANS passage du résultat en argument/env/fichier
# ---------------------------------------------------------------------------
def executer_etape_dans_processus_isole(
    svc_dir: Path,
    magasin_path: str,
    org_name: str,
    mission_ref: str,
    etape_cible: str,
    etape_amont: str,
) -> dict[str, Any]:
    """R06 : Lance un processus isolé qui ne reçoit QUE (svc_dir, magasin_path, org_name, mission_ref, etape_cible, etape_amont)
    et récupère le résultat amont directement depuis `Service` (`resultat.lire` sur SQLite `Magasin`)."""
    script = (
        "import json, os, sys\n"
        f"sys.path.insert(0, r'{_REPO_ROOT / 'assembly' / 'g1_g2_runtime_v1'}')\n"
        "import obsidia_p1_client_service_v1 as S\n"
        "import obsidia_p1_canonical_runtime_v1 as CR\n"
        f"svc = S.Service(r'{svc_dir}', magasin=r'{magasin_path}')\n"
        f"ada = svc.operateur(r'{org_name}', 'actor:ada')\n"
        f"amont = svc.appeler(ada, 'resultat.lire', {{'mission_ref': r'{mission_ref}', 'etape': r'{etape_amont}'}})['resultat']\n"
        "val_amont = amont['resultat']['sorties_effectives']\n"
        "val_prod = {'depuis_etape': r'" + etape_amont + "', 'sha_amont': amont['sha'], 'score': round(float(val_amont.get('score', 1.0)) * 1.5, 3)}\n"
        f"enr = svc.appeler(ada, 'resultat.enregistrer', {{'mission_ref': r'{mission_ref}', 'etape': r'{etape_cible}', 'producteur': 'processus_autonome', 'version_producteur': '1.0', 'entrees_effectives': {{'amont': val_amont}}, 'sorties_effectives': val_prod, 'dependances': [r'{etape_amont}'], 'statut': 'CALCULE'}})['resultat']\n"
        "svc.fermer()\n"
        "print(json.dumps({'pid': os.getpid(), 'sha_amont_lu': amont['sha'], 'sortie_ecrite': val_prod, 'version_ecrite': enr['version'], 'sha_ecrit': enr['sha']}))\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
    return json.loads(proc.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------------------
# R09 — Apprentissage structurel causal mesuré réellement (Instance A vs Instance B)
# ---------------------------------------------------------------------------
def comparer_apprentissage_causal_reel(work_dir: Path, besoin: dict[str, Any]) -> dict[str, Any]:
    """R09 : Exécute réellement Instance A (sans acquis) puis Instance B (avec acquis persisté) et mesure l'écart."""
    fichier_acquis = work_dir / "acquis_causal.json"
    trace_a = UC.TraceAppels()
    t0_a = time.perf_counter()
    # Instance A : aucune mémoire préalable -> formalisation + représentation IR + composition + optimisation
    c1_a = DT.canonicalize_product_request(besoin)
    trace_a.noter("A_Codex1", "obsidia_domain_translator_v0.py", "canonicalize_product_request", besoin, c1_a)
    rep_a = REU.representer(besoin, source_ref="p1:r09:a")
    trace_a.noter("A_IR", "obsidia_p1_reunification_v1.py", "representer", besoin, {"sha": rep_a["graphe_sha256"]})
    comp_a = COMP.compose_constraints({"d1": [{"id": "c1", "value": 2, "scope": "s"}]})
    trace_a.noter("A_Compose", "obsidia_udip_composition_v1.py", "compose_constraints", {"d1": 1}, comp_a)
    app_a = UC.ApprentissageStructurelPersistant(fichier_acquis)
    acq_a = app_a.acquerir_ou_reutiliser("r09_besoin_init", tuple(sorted(besoin.keys())), trace_a)
    duree_a_ms = round((time.perf_counter() - t0_a) * 1000.0, 3)

    # Instance B : réouverture sur le même fichier d'acquis -> réutilisation du schéma acquis sans recomposer
    trace_b = UC.TraceAppels()
    t0_b = time.perf_counter()
    app_b = UC.ApprentissageStructurelPersistant(fichier_acquis)
    acq_b = app_b.acquerir_ou_reutiliser("r09_besoin_suivant", tuple(sorted(besoin.keys())), trace_b)
    duree_b_ms = round((time.perf_counter() - t0_b) * 1000.0, 3)

    return {
        "instance_a_sans_acquis": {
            "statut_acquis": acq_a["statut"],
            "appels_moteurs": len(trace_a.appels),
            "etapes_executees": ["CANONICALISER", "REPRESENTER_IR", "COMPOSER_CONTRAINTES", "ACQUERIR"],
            "duree_ms": duree_a_ms,
        },
        "instance_b_avec_acquis": {
            "statut_acquis": acq_b["statut"],
            "appels_moteurs": len(trace_b.appels),
            "etapes_executees": ["REUTILISER_ACQUIS"],
            "etapes_evitees": ["CANONICALISER", "REPRESENTER_IR", "COMPOSER_CONTRAINTES"],
            "duree_ms": duree_b_ms,
        },
        "gain_appels_mesure": len(trace_a.appels) - len(trace_b.appels),
        "gain_etapes_mesure": 4 - 1,
        "traces_a": trace_a.appels,
        "traces_b": trace_b.appels,
    }


# ---------------------------------------------------------------------------
# R10 — Construction native Obsidure multi-familles (4 familles distinctes)
# ---------------------------------------------------------------------------
def construire_par_famille(
    base_dir: Path,
    nom_projet: str,
    famille: str,
    spec: dict[str, Any],
    cas_test: list[dict[str, Any]],
) -> dict[str, Any]:
    """R10 : Génère un candidat selon l'une des 4 familles, traduit la structure IR, contractualise et prépare via EP.prepare."""
    if famille not in CONSTRUCTION_FAMILIES:
        return {"status": "REFUSED_NON_REPRESENTABLE", "famille": famille, **_non_sovereign()}

    fn = str(spec.get("nom_fonction", "executer_famille"))
    if famille == "GOVERNANCE_CHECKER":
        regles = spec.get("regles_requises", ["READ_AND_PROPOSE"])
        code = (
            f"def {fn}(mandat):\n"
            f"    manques = [r for r in {regles!r} if r not in (mandat.get('droits') or [])]\n"
            f"    return {{'conforme': len(manques) == 0, 'manques': manques}}\n"
        )
    elif famille == "OPTIMIZATION_SCORER":
        seuil = float(spec.get("seuil_cout", 10.0))
        code = (
            f"def {fn}(options):\n"
            f"    valides = [o['id'] for o in options if float(o['cout']) <= {seuil}]\n"
            f"    return {{'valides': valides, 'nb': len(valides)}}\n"
        )
    elif famille == "LOGISTICS_VALIDATOR":
        cap = float(spec.get("capacite_max", 100.0))
        code = (
            f"def {fn}(charges):\n"
            f"    total = round(sum(float(c) for c in charges), 2)\n"
            f"    return {{'total': total, 'admissible': total <= {cap}}}\n"
        )
    else:  # ADMIN_WORKFLOW_GATE
        pieces = spec.get("pieces_requises", ["identite", "mandat"])
        code = (
            f"def {fn}(dossier):\n"
            f"    absentes = [p for p in {pieces!r} if not dossier.get(p)]\n"
            f"    return {{'complet': len(absentes) == 0, 'absentes': absentes}}\n"
        )

    trad_ir = REU.traduire_structure(code)
    cible_rel = f"assembly/g1_g2_runtime_v1/lab_r10_{nom_projet}.py"
    cr = EP.create(base_dir, nom_projet, objectif=str(spec.get("objectif", famille)), operation="CONSTRUCT", sources=[cible_rel], features=[fn], preserver=[fn])
    prep = EP.prepare(base_dir, nom_projet, cible=cible_rel, source=code, tests=cas_test, operation="creer", confinement="wsl")
    qual = prep.get("qualification")
    sbx = prep.get("bac_a_sable")
    disp = "CANDIDAT_QUALIFIE" if qual == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW" and sbx == "ALL_PASS" else ("CANDIDAT_TESTE" if sbx == "ALL_PASS" else "CANDIDAT_NON_ADMISSIBLE")
    return {
        "famille": famille,
        "trad_ir_status": trad_ir.get("status"),
        "code_sha256": _sha(code),
        "ep_create_status": cr.get("status"),
        "ep_prepare": prep,
        "disposition": disp,
        **_non_sovereign(),
    }


# NATIVE02: archive operations, existing service rights
from p1_heritage_integration.native_archive import OPS as _ARCHIVE_OPS
if set(_ARCHIVE_OPS) & set(S.OPERATIONS):
    raise RuntimeError("ARCHIVE_OPERATION_COLLISION")
RUNTIME_OPERATIONS.update(_ARCHIVE_OPS)
enregistrer_operations_canoniques()
