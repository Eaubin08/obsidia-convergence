"""P1-USAGE-03 : Réunification fonctionnelle native (Codex 1/2/3, UDIP, Resources, Optimisation, Obsidure, Service).

Raccorde les véritables organes natifs existants sans créer de moteur parallèle ni d'autorité souveraine.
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
import obsidia_p1_engineering_projects_v1 as EP  # noqa: E402
import obsidia_p1_resources_v1 as RES  # noqa: E402
import obsidia_product_structural_optimization_v1 as OPT  # noqa: E402
import obsidia_udip_composition_v1 as COMP  # noqa: E402
import obsidia_udip_contract_v1 as UDIP  # noqa: E402
import obsidia_udip_packs_v1 as PACKS  # noqa: E402
from apps.p1_governance_console.adapters import codex3_convergence as C3  # noqa: E402
from obsidia_codex2 import native_constraint_learning as NCL  # noqa: E402

INVARIANTS = {
    "KX108_ONLY": True,
    "KX108_MUTATION": False,
    "KX108_AUTHORITY": "UNCHANGED",
    "CORE_FREEZE": "PRESERVED",
    "FRONTEND_AUTHORITY": "NONE",
    "RESOURCE_ALLOCATION_AUTHORITY": "NONE",
    "PILOT_SCOPE": "READ_AND_PROPOSE",
    "RELEASE": "HOLD",
    "VOIE_B": "HOLD",
    "ECOM": "HOLD",
}


class TraceAppels:
    """Enregistre chaque appel natif réel (producteur, module, fonction, empreintes)."""

    def __init__(self) -> None:
        self.appels: list[dict[str, Any]] = []

    def noter(self, etape: str, module: str, fonction: str, entree: Any, sortie: Any) -> None:
        self.appels.append({
            "etape": etape,
            "module_source": module,
            "fonction_appelee": fonction,
            "empreinte_entree": UDIP.canonical_sha256(entree),
            "empreinte_sortie": UDIP.canonical_sha256(sortie),
        })


class ApprentissageStructurelPersistant:
    """Stockage persistant des empreintes structurelles Codex 1/2 (sans réentraîner de corpus)."""

    def __init__(self, fichier: Path) -> None:
        self.fichier = Path(fichier)
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        if not self.fichier.is_file():
            self._sauver({"patterns": {}})

    def _charger(self) -> dict[str, Any]:
        return json.loads(self.fichier.read_text(encoding="utf-8"))

    def _sauver(self, data: dict[str, Any]) -> None:
        tmp = self.fichier.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.fichier)

    def acquerir_ou_reutiliser(self, besoin_id: str, pattern: dict[str, Any], trace: TraceAppels) -> dict[str, Any]:
        desc = NCL.stable_pattern_descriptor(pattern, callback_id=besoin_id)
        trace.noter("Codex1_Descripteur", "native_constraint_learning.py", "stable_pattern_descriptor", pattern, desc)
        pid = NCL.stable_pattern_identity(pattern, callback_id=besoin_id)
        trace.noter("Codex1_Identite", "native_constraint_learning.py", "stable_pattern_identity", pattern, pid)

        st = self._charger()
        # Recherche d'une structure identique déjà acquise (indépendamment de besoin_id)
        base_desc = NCL.stable_pattern_descriptor(pattern)
        sig_struct = UDIP.canonical_sha256(base_desc)
        existant = st["patterns"].get(sig_struct)
        if existant:
            return {
                "statut": "REUTILISE_DEPUIS_ACQUIS",
                "sig_struct": sig_struct,
                "pattern_id": pid,
                "provenance_originale": existant["premier_besoin"],
                "nb_reutilisations": existant["nb_reutilisations"] + 1,
            }
        st["patterns"][sig_struct] = {
            "premier_besoin": besoin_id,
            "pattern_id": pid,
            "descripteur": base_desc,
            "nb_reutilisations": 0,
        }
        self._sauver(st)
        return {
            "statut": "NOUVEL_ACQUIS_PERSISTE",
            "sig_struct": sig_struct,
            "pattern_id": pid,
            "provenance_originale": besoin_id,
            "nb_reutilisations": 0,
        }


def executer_chaine_gouvernance(demande_brute: dict[str, Any], org_res: dict[str, Any], besoins_res: dict[str, Any], at: str) -> dict[str, Any]:
    """Parcours A : Codex 1 (canonicalisation) -> Codex 2 (UDIP) -> Resources -> Codex 3 (registre)."""
    trace = TraceAppels()
    c1 = DT.canonicalize_product_request(demande_brute)
    trace.noter("Codex1_Canonicalisation", "obsidia_domain_translator_v0.py", "canonicalize_product_request", demande_brute, c1)

    c2 = UDIP.translate_udip_operation(
        PACKS.PACK_E01_OBSIDIA,
        operation_name="OBSERVER_CHANTIERS",
        actor_ref="fondateur",
        organization_ref="org:obsidia",
        mandate={"mandate_ref": "mandat:e01:lecture_seule", "status": "ACTIVE_CANDIDATE", "actor_ref": "fondateur", "organization_ref": "org:obsidia", "scope": "READ_AND_PROPOSE"},
        payload={"depot_cible": "OBSIDIA_CONSOLIDATION_P1_TMP", "branche": "p1-usage-03"},
        dependency_states={"git_readonly": True},
        resolved_proofs={"sha256_observation": UDIP.canonical_sha256(c1)},
    )
    trace.noter("Codex2_UDIP", "obsidia_udip_contract_v1.py", "translate_udip_operation", c1, c2)

    res_place = RES.placer(org_res, besoins_res, at)
    trace.noter("Resources_Placement", "obsidia_p1_resources_v1.py", "placer", besoins_res, res_place)

    c3 = C3.get_codex3_capability_registry()
    trace.noter("Codex3_Registre", "codex3_convergence.py", "get_codex3_capability_registry", {}, c3)

    return {
        "parcours": "A_GOUVERNANCE",
        "codex1_canonical": c1,
        "codex2_udip_status": c2.get("status"),
        "resources_statut": res_place.get("etat") or res_place.get("statut"),
        "codex3_capacites": len(c3.get("capabilities", [])),
        "traces": trace.appels,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def executer_chaine_optimisation(modele_initial: dict[str, Any], contraintes_par_domaine: dict[str, list[dict[str, Any]]], mesure_labo: dict[str, Any]) -> dict[str, Any]:
    """Parcours B : Formalisation -> Composition contraintes -> Optimisation structurelle + Mesure comparative."""
    trace = TraceAppels()
    comp = COMP.compose_constraints(contraintes_par_domaine)
    trace.noter("Codex2_Composition", "obsidia_udip_composition_v1.py", "compose_constraints", contraintes_par_domaine, comp)

    analyse = OPT.analyze_structure(modele_initial)
    trace.noter("Optimisation_Structure", "obsidia_product_structural_optimization_v1.py", "analyze_structure", modele_initial, analyse)

    eval_eff = OPT.evaluate_synthetic_effects(**mesure_labo)
    trace.noter("Optimisation_Mesure", "obsidia_product_structural_optimization_v1.py", "evaluate_synthetic_effects", mesure_labo, eval_eff)

    return {
        "parcours": "B_OPTIMISATION",
        "composition": comp,
        "analyse_status": analyse.get("status"),
        "findings": analyse.get("findings", []),
        "mesure_status": eval_eff.get("integration_status"),
        "traces": trace.appels,
        "execution_authorized": False,
    }


def executer_chaine_construction(besoin: dict[str, Any], code_candidat: str, cas_test: list[dict[str, Any]]) -> dict[str, Any]:
    """Parcours C : Codex 1 -> Codex 2 -> Obsidure (exiger_separee=True) -> Codex 3 HOLD."""
    trace = TraceAppels()
    c1 = DT.canonicalize_product_request(besoin)
    trace.noter("Codex1_Canonicalisation", "obsidia_domain_translator_v0.py", "canonicalize_product_request", besoin, c1)

    c2 = UDIP.translate_udip_operation(
        PACKS.PACK_E01_OBSIDIA,
        operation_name="PROPOSER_RACCORD",
        actor_ref="fondateur",
        organization_ref="org:obsidia",
        mandate={"mandate_ref": "mandat:e01:proposition", "status": "ACTIVE_CANDIDATE", "actor_ref": "fondateur", "organization_ref": "org:obsidia", "scope": "READ_AND_PROPOSE"},
        payload={"chaine_dormante": besoin.get("intent", "build"), "module_cible": "obsidia_p1"},
        dependency_states={"git_readonly": True},
        resolved_proofs={"sha256_observation": UDIP.canonical_sha256(c1)},
    )
    trace.noter("Codex2_UDIP", "obsidia_udip_contract_v1.py", "translate_udip_operation", c1, c2)

    sbx = EP.run_sandbox_tests(code_candidat, cas_test, limite_s=25, exiger_separee=True)
    trace.noter("Obsidure_Qualification", "obsidia_p1_engineering_projects_v1.py", "run_sandbox_tests", {"cas": cas_test}, sbx)

    return {
        "parcours": "C_CONSTRUCTION",
        "codex1_status": c1.get("status"),
        "codex2_status": c2.get("status"),
        "obsidure_status": sbx.get("status"),
        "observation_separee_uniquement": sbx.get("observation_separee_uniquement"),
        "traces": trace.appels,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }
