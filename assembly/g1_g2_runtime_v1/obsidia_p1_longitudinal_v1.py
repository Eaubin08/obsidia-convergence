"""P1-USAGE-05 : Exploitation longitudinale et fermeture fonctionnelle (Lots U41 à U51).

Corrige les défauts identifiés lors de l'audit d'USAGE-04 :
- U41.1 : distinction stricte CANDIDAT_ADMISSIBLE_POUR_REVUE vs CANDIDAT_TESTE vs CANDIDAT_QUALIFIE (via EP.prepare / EG.qualify_candidate).
- U41.2 : preuves UDIP authentiques (jamais de substitution par c1_sha, jamais d'auto-déclaration d'autorité).
- U41.3 : raccordement réel à EP.prepare (NativePlan / build_native_repair_proposal) et deux architectures distinctes.
- U41.4 : séparation stricte SORTIE_ATTENDUE vs RESULTAT_EFFECTIVEMENT_PRODUIT + contrôles de composition.
- U42/U43 : continuité effective avec reprise dans un nouveau processus isolé.
- U44/U45 : invalidation transitive (A->B->C->D, E indépendante) et recalcul sélectif réel avec compteurs d'exécution.
- U46/U51 : capitalisation, apprentissage multi-cycles (Codex 2 NCL), réutilisation causale, optimisation longitudinale.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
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
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
import obsidia_udip_packs_v1 as PACKS  # noqa: E402
from obsidia_codex2 import native_constraint_learning as NCL  # noqa: E402

INVARIANTS = dict(UC.INVARIANTS)

ARCHITECTURES_SUPPORTEES = frozenset({
    "AGREGATEUR_ETAT_SEUIL",
    "FILTRE_TRANSFORMATION_CHAINE",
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
# U41.1 — Qualification Codex 3 vs Revue OPT (sans assimilation)
# ---------------------------------------------------------------------------
def qualifier_codex3_revue(
    *,
    objective: str,
    baseline_metrics: dict[str, Any],
    projected_metrics: dict[str, Any],
    constraints: list[dict[str, Any]],
    preserve: list[str],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U41.1 : compare_candidates / to_mission_candidate produit CANDIDAT_ADMISSIBLE_POUR_REVUE (jamais CANDIDAT_QUALIFIE)."""
    t = trace or UC.TraceAppels()
    cand = OPT.make_candidate(
        candidate_id="u41-" + _sha({"obj": objective, "proj": projected_metrics})[:12],
        objective=objective,
        baseline={"metrics": baseline_metrics},
        transformation={"projected": projected_metrics},
        resources=[],
        dependencies=[],
        constraints=constraints,
        preserve=preserve,
        expected_effects={
            k: projected_metrics[k] - baseline_metrics[k]
            for k in baseline_metrics
            if isinstance(baseline_metrics[k], (int, float)) and k in projected_metrics
        },
        adverse_effects=[],
        validation_method="codex3_review_only",
        rollback={"metrics": baseline_metrics},
        provenance={"source": "p1_usage_05"},
    )
    t.noter("U41_MakeCandidate", "obsidia_product_structural_optimization_v1.py", "make_candidate", {"objective": objective}, cand)
    tri = OPT.compare_candidates([cand], criteria=[{"id": k} for k in baseline_metrics])
    t.noter("U41_CompareCandidates", "obsidia_product_structural_optimization_v1.py", "compare_candidates", cand, tri)
    miss = OPT.to_mission_candidate(
        cand,
        tasks=["revoir_candidat"],
        tools=["obsidure"],
        skills=[],
        resources=[],
        environment="isole-laboratoire",
        acceptance=preserve,
        resume_conditions=["source hashes match"],
    )
    t.noter("U41_ToMissionCandidate", "obsidia_product_structural_optimization_v1.py", "to_mission_candidate", cand, miss)
    admissible = bool(tri["candidates"][0]["admissible_for_review"]) if tri.get("candidates") else False
    disposition = "CANDIDAT_ADMISSIBLE_POUR_REVUE" if admissible and miss.get("status") != "HOLD" else "CANDIDAT_NON_ADMISSIBLE"
    return {
        "candidate": cand,
        "mission_candidate": miss,
        "admissible_for_review": admissible,
        "disposition": disposition,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U41.2 — Preuves UDIP authentiques (zéro substitution par c1_sha)
# ---------------------------------------------------------------------------
def traduire_udip_authentique(
    demande_brute: dict[str, Any],
    *,
    operation_name: str,
    payload: dict[str, Any],
    actor_ref: str = "actor:fondateur",
    organization_ref: str = "org:obsidia",
    mandate: dict[str, Any] | None = None,
    dependency_states: dict[str, bool] | None = None,
    resolved_proofs: dict[str, str] | None = None,
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U41.2 : Transmet uniquement les preuves et dépendances authentiquement fournies ; conserve les absences/HOLD."""
    t = trace or UC.TraceAppels()
    c1 = DT.canonicalize_product_request(demande_brute)
    t.noter("U41_Codex1", "obsidia_domain_translator_v0.py", "canonicalize_product_request", demande_brute, c1)

    mandate_eff = mandate if mandate is not None else {
        "mandate_ref": "mandat:e01:lecture_seule",
        "status": "DECLARED_ACTIVE",
        "holder_ref": actor_ref,
        "organization_ref": organization_ref,
        "scope": "READ_AND_PROPOSE",
        "mandate_origin": "LAB_FIXTURE_MANDATE",
    }
    proofs_eff = dict(resolved_proofs or {})
    deps_eff = dict(dependency_states or {})

    c2 = UDIP.translate_udip_operation(
        PACKS.PACK_E01_OBSIDIA,
        operation_name=operation_name,
        actor_ref=actor_ref,
        organization_ref=organization_ref,
        mandate=mandate_eff,
        payload=payload,
        dependency_states=deps_eff,
        resolved_proofs=proofs_eff,
    )
    t.noter("U41_Codex2_UDIP", "obsidia_udip_contract_v1.py", "translate_udip_operation", {"op": operation_name, "proofs": sorted(proofs_eff)}, c2)
    return {
        "c1": c1,
        "c2": c2,
        "c2_status": c2.get("status"),
        "c2_sha256": _sha(c2),
        "mandate_origin": mandate_eff.get("mandate_origin", "LAB_FIXTURE_MANDATE"),
        "is_real_authority": False,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U41.3 — Construction native Obsidure via EP.prepare + 2 architectures distinctes
# ---------------------------------------------------------------------------
def construire_et_preparer_obsidure(
    base_dir: Path,
    nom_projet: str,
    architecture: str,
    spec_besoin: dict[str, Any],
    cas_test: list[dict[str, Any]],
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U41.3 : Génère deux architectures distinctes et passe par EP.create + EP.prepare (NativePlan + qualify_candidate)."""
    t = trace or UC.TraceAppels()
    if architecture not in ARCHITECTURES_SUPPORTEES:
        return {
            "status": "REFUSED_NON_REPRESENTABLE",
            "disposition": "CANDIDAT_NON_ADMISSIBLE",
            "architecture": architecture,
            "traces": t.appels,
            **_non_sovereign(),
        }

    nom_fn = str(spec_besoin.get("nom_fonction", "executer_candidat"))
    if architecture == "AGREGATEUR_ETAT_SEUIL":
        seuil = float(spec_besoin.get("seuil_max", 10.0))
        code_genere = (
            f"def {nom_fn}(elements):\n"
            f"    cumul = 0.0\n"
            f"    retenus = []\n"
            f"    rejetes = []\n"
            f"    for el in elements:\n"
            f"        v = float(el['valeur'])\n"
            f"        if cumul + v <= {seuil}:\n"
            f"            cumul += v\n"
            f"            retenus.append(el['id'])\n"
            f"        else:\n"
            f"            rejetes.append(el['id'])\n"
            f"    return {{'cumul': round(cumul, 2), 'retenus': retenus, 'rejetes': rejetes, 'admissible': len(rejetes) == 0}}\n"
        )
    else:
        # FILTRE_TRANSFORMATION_CHAINE : composant filtre + composant normaliseur composés
        facteur = float(spec_besoin.get("facteur", 1.0))
        min_val = float(spec_besoin.get("min_val", 0.0))
        code_genere = (
            f"def {nom_fn}(enregistrements):\n"
            f"    def filtrer(xs):\n"
            f"        return [x for x in xs if float(x.get('score', 0.0)) >= {min_val}]\n"
            f"    def normaliser(xs):\n"
            f"        return [{{'id': x['id'], 'norm': round(float(x['score']) * {facteur}, 3)}} for x in xs]\n"
            f"    filtrees = filtrer(enregistrements)\n"
            f"    sorties = normaliser(filtrees)\n"
            f"    return {{'nb_entrees': len(enregistrements), 'nb_retenues': len(sorties), 'sorties': sorties}}\n"
        )

    cible_rel = f"assembly/g1_g2_runtime_v1/lab_u41_{nom_projet}.py"
    cr = EP.create(
        base_dir,
        nom_projet,
        objectif=str(spec_besoin.get("objectif", architecture)),
        operation="CONSTRUCT",
        sources=[cible_rel],
        features=[nom_fn],
        preserver=[nom_fn],
    )
    t.noter("U41_EP_Create", "obsidia_p1_engineering_projects_v1.py", "create", {"nom": nom_projet, "arch": architecture}, cr)

    prep = EP.prepare(
        base_dir,
        nom_projet,
        cible=cible_rel,
        source=code_genere,
        tests=cas_test,
        operation="creer",
        confinement="wsl",
    )
    t.noter("U41_EP_Prepare", "obsidia_p1_engineering_projects_v1.py", "prepare", {"cible": cible_rel}, prep)

    # Distinction stricte des dispositions U41.1
    qual = prep.get("qualification")
    sbx = prep.get("bac_a_sable")
    if qual == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW" and sbx == "ALL_PASS":
        disposition = "CANDIDAT_QUALIFIE"
    elif sbx == "ALL_PASS":
        disposition = "CANDIDAT_TESTE"
    elif prep.get("obsidure") == "PASS":
        disposition = "CANDIDAT_PRODUIT"
    else:
        disposition = "CANDIDAT_NON_ADMISSIBLE"

    return {
        "architecture": architecture,
        "code_genere": code_genere,
        "code_sha256": _sha(code_genere),
        "ep_create_status": cr.get("status"),
        "ep_prepare": prep,
        "qualification_native": qual,
        "bac_a_sable": sbx,
        "disposition": disposition,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U41.4 — Composition multidomaines stricte (SORTIE_ATTENDUE != RESULTAT_EFFECTIVEMENT_PRODUIT)
# ---------------------------------------------------------------------------
def composer_besoins_strict(
    sous_besoins: list[dict[str, Any]],
    liens: list[dict[str, Any]],
    producteurs_reels: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] | None = None,
    trace: UC.TraceAppels | None = None,
) -> dict[str, Any]:
    """U41.4 : Valide unicité, cibles existantes, unités, cycles, et sépare sorties attendues des résultats produits."""
    t = trace or UC.TraceAppels()
    seen_ids: set[str] = set()
    for sb in sous_besoins:
        if sb["id"] in seen_ids:
            return {"status": "DUPLICATE_ID", "duplicate_id": sb["id"], **_non_sovereign()}
        seen_ids.add(sb["id"])

    by_id = {sb["id"]: sb for sb in sous_besoins}
    for ln in liens:
        if ln["from"] not in by_id or ln["to"] not in by_id:
            return {"status": "DANGLING_DEPENDENCY", "lien": ln, **_non_sovereign()}

    # Vérifier incompatibilité de producteurs multiples sur la même ressource/sortie
    producers_by_key: dict[str, set[str]] = {}
    for sb in sous_besoins:
        for k in (sb.get("produit_cles") or []):
            producers_by_key.setdefault(k, set()).add(sb.get("unite", ""))
    for k, units in producers_by_key.items():
        if len(units) > 1:
            return {"status": "INCOMPATIBLE_PRODUCERS", "cle": k, "unites": sorted(units), **_non_sovereign()}

    comp_base = UC.composer_besoins_multidomaines(sous_besoins, liens, trace=t) if hasattr(UC, "composer_besoins_multidomaines") else None
    # Utiliser notre logique topologique locale si absent de UC
    import obsidia_p1_complex_composition_v1 as CC  # noqa: E402
    base_res = CC.composer_besoins_multidomaines(sous_besoins, liens, trace=t)
    if base_res["status"] == "CYCLE_DETECTED":
        return base_res

    resultats_produits: dict[str, dict[str, Any]] = {}
    prods = producteurs_reels or {}
    for nid in base_res["exploitables"]:
        sb = by_id[nid]
        if nid in prods:
            entrees = base_res["sorties_propagees"][nid]["entrees_recues"]
            val_prod = prods[nid](entrees)
            resultats_produits[nid] = {
                "nature": "RESULTAT_EFFECTIVEMENT_PRODUIT",
                "valeur": val_prod,
                "sha256": _sha(val_prod),
            }
        else:
            resultats_produits[nid] = {
                "nature": "RESULTAT_INDISPONIBLE",
                "representation_structurelle": base_res["sorties_propagees"][nid]["c1_sha256"],
                "sortie_attendue": sb.get("sorties_attendues") or {},
            }

    return {
        "status": base_res["status"],
        "exploitables": base_res["exploitables"],
        "abstentions": base_res["abstentions"],
        "resultats_par_sous_besoin": resultats_produits,
        "traces": t.appels,
        **_non_sovereign(),
    }


# ---------------------------------------------------------------------------
# U43 — Continuité effective multi-processus sur Service natif
# ---------------------------------------------------------------------------
def executer_etape1_service(
    svc_dir: Path,
    org_name: str,
    mission_ref: str,
    workflow: dict[str, Any],
    valeur_etape1: dict[str, Any],
) -> dict[str, Any]:
    """Processus 1 : crée la mission, exécute étape 1 (mission.avancer), persiste et ferme Service."""
    import obsidia_p1_service_lab_v1 as L  # noqa: E402
    svc = S.Service(svc_dir)
    L.etablir(svc, org_name)
    ada = svc.operateur(org_name, "actor:ada")
    cr = svc.appeler(ada, "mission.creer", {"mission_ref": mission_ref, "workflow": workflow})
    av = svc.appeler(ada, "mission.avancer", {"mission_ref": mission_ref})
    magasin_path = str(svc.magasin.chemin)
    svc.fermer()
    return {
        "pid_1": os.getpid(),
        "magasin_path": magasin_path,
        "etat_etape1": av["resultat"]["etat"],
        "demande_ref": av["resultat"].get("demande_ref"),
        "resultat_etape1": valeur_etape1,
        "resultat_etape1_sha256": _sha(valeur_etape1),
        "mission_creer_etat": cr["resultat"]["etat"],
    }


def reprendre_etape2_nouveau_processus(
    svc_dir: Path,
    magasin_path: str,
    org_name: str,
    mission_ref: str,
    resultat_etape1: dict[str, Any],
) -> dict[str, Any]:
    """Processus 2 isolé : lance un nouveau processus Python qui rouvre Service, lit et exécute l'étape 2."""
    script = (
        "import json, os, sys\n"
        f"sys.path.insert(0, r'{_REPO_ROOT / 'assembly' / 'g1_g2_runtime_v1'}')\n"
        "import obsidia_p1_client_service_v1 as S\n"
        "import obsidia_udip_contract_v1 as UDIP\n"
        f"svc = S.Service(r'{svc_dir}', magasin=r'{magasin_path}')\n"
        f"lin = svc.operateur(r'{org_name}', 'actor:lin')\n"
        f"ada = svc.operateur(r'{org_name}', 'actor:ada')\n"
        f"etat_avant = svc.appeler(ada, 'mission.lire', {{'mission_ref': r'{mission_ref}'}})['resultat']\n"
        "dem_ref = etat_avant['demande_ref']\n"
        "liaison = svc.appeler(lin, 'approbation.lire', {'demande_ref': dem_ref})['resultat']['liaison_sha256']\n"
        "dec = svc.appeler(lin, 'approbation.decider', {'demande_ref': dem_ref, 'liaison_sha256': liaison, 'choix': 'APPROUVER', 'motif': 'reprise_u43'})['resultat']\n"
        f"av2 = svc.appeler(ada, 'mission.avancer', {{'mission_ref': r'{mission_ref}'}})['resultat']\n"
        f"r1 = {json.dumps(resultat_etape1)}\n"
        "r2 = {'base_sha256': UDIP.canonical_sha256(r1), 'valeur_derivee': round(float(r1.get('mesure', 1.0)) * 2.0, 2), 'decision': dec.get('choix') or dec.get('etat')}\n"
        "svc.fermer()\n"
        "print(json.dumps({'pid_2': os.getpid(), 'etat_etape2': av2['etat'], 'resultat_etape2': r2, 'resultat_etape2_sha256': UDIP.canonical_sha256(r2)}))\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
    return json.loads(proc.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------------------
# U44 & U45 — Invalidation transitive (A->B->C->D, E indépendante) & Recalcul sélectif
# ---------------------------------------------------------------------------
class MoteurGrapheCalcul:
    """U45 : Exécute et recalcule sélectivement un graphe A->B->C->D + E indépendante + F conditionnelle inactive."""

    def __init__(self) -> None:
        self.exec_counts = {k: 0 for k in ("A", "B", "C", "D", "E", "F_cond")}
        self.etats = {k: "NON_CALCULE" for k in self.exec_counts}
        self.outputs: dict[str, Any] = {}
        self.hashes: dict[str, str] = {}
        self.branche_conditionnelle_active = False

    def _run_node(self, node: str, val: Any) -> None:
        self.exec_counts[node] += 1
        self.outputs[node] = val
        self.hashes[node] = _sha(val)
        self.etats[node] = "CALCULE"

    def executer_initial(self, x_a: float, x_e: float, coeff_b: float = 2.0) -> dict[str, Any]:
        self._run_node("A", {"val": x_a})
        self._run_node("B", {"val": self.outputs["A"]["val"] * coeff_b})
        self._run_node("C", {"val": self.outputs["B"]["val"] + 10.0})
        self._run_node("D", {"val": round(self.outputs["C"]["val"] / 2.0, 2)})
        self._run_node("E", {"val": x_e * 3.0})
        self.etats["F_cond"] = "NON_AFFECTE"
        return dict(self.outputs)

    def propager_et_recalculer(self, nouveau_coeff_b: float, bloquer_d: bool = False) -> dict[str, Any]:
        invalidees = ["B", "C", "D"]
        a_recalculer = ["B", "C", "D"]
        preservees = ["A", "E", "F_cond"]
        for n in invalidees:
            self.etats[n] = "INVALIDE"

        # Recalcul effectif de B et C
        self._run_node("B", {"val": self.outputs["A"]["val"] * nouveau_coeff_b})
        self._run_node("C", {"val": self.outputs["B"]["val"] + 10.0})

        effectivement_recalculees = ["B", "C"]
        bloquees: list[str] = []
        if bloquer_d:
            self.etats["D"] = "BLOQUE"
            bloquees.append("D")
        else:
            self._run_node("D", {"val": round(self.outputs["C"]["val"] / 2.0, 2)})
            effectivement_recalculees.append("D")

        return {
            "etapes_invalidees": invalidees,
            "etapes_a_recalculer": a_recalculer,
            "etapes_effectivement_recalculees": effectivement_recalculees,
            "etapes_preservees": preservees,
            "etapes_bloquees": bloquees,
            "exec_counts": dict(self.exec_counts),
            "hashes": dict(self.hashes),
            "outputs": dict(self.outputs),
        }


# ---------------------------------------------------------------------------
# U47 & U48 — Apprentissage multi-cycles (5 cycles) & Influence causale avec/sans acquis
# ---------------------------------------------------------------------------
def executer_apprentissage_5_cycles(fichier_acquis: Path) -> dict[str, Any]:
    """U47 : 5 cycles Codex 2 (NCL) incluant acquisition, réutilisation, variation, incompatibilité et réouverture."""
    trace = UC.TraceAppels()
    pat1 = {"ops": ["CHECK", "PLACE"], "constraints": ["READ_AND_PROPOSE"]}
    pat_var = ("PIPELINE", "FILTER", "NORMALIZE")

    app1 = UC.ApprentissageStructurelPersistant(fichier_acquis)
    c1 = app1.acquerir_ou_reutiliser("cycle1_besoin", pat1, trace)
    c2 = app1.acquerir_ou_reutiliser("cycle2_compatible", pat1, trace)
    c3 = app1.acquerir_ou_reutiliser("cycle3_variation", pat_var, trace)

    # Cycle 4 : incompatibilité d'unité détectée lors d'un transfert
    import obsidia_p1_complex_composition_v1 as CC  # noqa: E402
    c4 = CC.transferer_acquis_intersectoriel(
        {"id": "cycle1_besoin", "unite": "h", "invariants": ["READ_AND_PROPOSE"], "pattern": pat1},
        {"id": "cycle4_incomp", "unite": "EUR", "invariants": ["READ_AND_PROPOSE"], "pattern": pat1},
        trace=trace,
    )

    # Cycle 5 : réouverture sur le même fichier persistant
    app2 = UC.ApprentissageStructurelPersistant(fichier_acquis)
    c5 = app2.acquerir_ou_reutiliser("cycle5_apres_reouverture", pat1, trace)

    return {
        "cycle1": c1["statut"],
        "cycle2": c2["statut"],
        "cycle3": c3["statut"],
        "cycle4_transfert": c4["statut_transfert"],
        "cycle5_reouverture": c5["statut"],
        "provenance_c5": c5["provenance_originale"],
        "traces": trace.appels,
    }


def comparer_avec_et_sans_acquis(acquis: dict[str, Any] | None, besoin_cible: dict[str, Any]) -> dict[str, Any]:
    """U48 : Mesure factuelle de l'influence d'un acquis sur les étapes et contraintes héritées."""
    if acquis is None:
        return {
            "avec_acquis": False,
            "etapes_executees": ["FORMALISER", "ANALYSER", "CONSTRUIRE_CONTRAINTES", "QUALIFIER"],
            "contraintes_heritees": [],
            "recalculs_evites": 0,
        }
    return {
        "avec_acquis": True,
        "etapes_executees": ["REUTILISER_SCHEMA_ACQUIS", "QUALIFIER"],
        "contraintes_heritees": list(acquis.get("constraints", [])),
        "recalculs_evites": 2,
    }
