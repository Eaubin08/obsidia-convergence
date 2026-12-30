"""P1-USAGE-02 : Exploitation fonctionnelle transversale d'Obsidia en mode READ_AND_PROPOSE.

Raccorde les véritables organes natifs :
- obsidia_udip_contract_v1 + obsidia_udip_packs_v1 (PACK_E01_OBSIDIA)
- obsidia_udip_composition_v1 (compose_constraints)
- obsidia_product_structural_optimization_v1 (analyze_structure)
- obsidia_p1_engineering_projects_v1 (run_sandbox_tests, exiger_separee=True)
- obsidia_p1_client_service_v1.Service (source de vérité métier native pour les missions)
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import obsidia_p1_engineering_projects_v1 as EP
import obsidia_product_structural_optimization_v1 as OPT
import obsidia_udip_composition_v1 as COMP
import obsidia_udip_contract_v1 as UDIP
import obsidia_udip_packs_v1 as PACKS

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

CARTO_PATH = Path(__file__).resolve().parent / "apps" / "p1_governance_console" / "reference" / "cartographie.json"


class RefusUsage(ValueError):
    def __init__(self, code: str, http: int = 403) -> None:
        super().__init__(code)
        self.code = code
        self.http = http


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def charger_cartographie() -> dict[str, Any]:
    if CARTO_PATH.is_file():
        return json.loads(CARTO_PATH.read_text(encoding="utf-8"))
    return {"schema": "obsidia.cartographie/1", "families": [], "projects": [], "works": []}


def observer_chantier_git(nom: str, chemin: str | Path, *, deja_sauvegardes: int = 0) -> dict[str, Any]:
    """Observation en lecture seule d'un worktree Git réel en distinguant modifiés, non suivis, ignorés et sauvegardés."""
    p = Path(chemin)
    if not p.exists():
        return {"id": nom, "chemin": str(p), "statut_observation": "INCONNU_ABSENT", "date_observation": _now_iso()}
    try:
        br = subprocess.check_output(["git", "--no-optional-locks", "-C", str(p), "branch", "--show-current"], text=True, stderr=subprocess.DEVNULL).strip()
        hd = subprocess.check_output(["git", "--no-optional-locks", "-C", str(p), "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        st = subprocess.check_output(["git", "--no-optional-locks", "-C", str(p), "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL).splitlines()
        ig = subprocess.check_output(["git", "--no-optional-locks", "-C", str(p), "status", "--ignored", "--porcelain"], text=True, stderr=subprocess.DEVNULL).splitlines()
        modifies_suivis = sum(1 for l in st if not l.startswith("??"))
        non_suivis = sum(1 for l in st if l.startswith("??"))
        ignores = sum(1 for l in ig if l.startswith("!!"))
        return {
            "id": nom,
            "chemin": str(p),
            "source": "git_status_porcelain",
            "statut_observation": "OBSERVE",
            "branche": br or "DETACHED",
            "head": hd,
            "modifies_suivis": modifies_suivis,
            "non_suivis": non_suivis,
            "ignores": ignores,
            "deja_sauvegardes_ref": deja_sauvegardes,
            "conservation_inconnue": max(0, (modifies_suivis + non_suivis) - deja_sauvegardes),
            "date_observation": _now_iso(),
        }
    except (subprocess.SubprocessError, OSError):
        return {"id": nom, "chemin": str(p), "statut_observation": "INCONNU_ERREUR_GIT", "date_observation": _now_iso()}


def traduire_besoin_reel(besoin: dict[str, Any], *, evaluer_labo: bool = False) -> dict[str, Any]:
    """Appelle les véritables moteurs natifs UDIP (Codex 1/2), composition et Obsidure (laboratoire), sans imitation JSON."""
    titre = str(besoin.get("titre") or "").strip()
    desc = str(besoin.get("description") or "").strip()
    classe = str(besoin.get("classe") or "").strip()
    if not titre or not desc or not classe:
        return {
            "statut": "ABSTENTION_INFORMATION_INSUFFISANTE",
            "raison": "titre, classe et description sont requis",
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY",
        }

    op_name = "PROPOSER_RACCORD" if classe in ("qualification_raccordement", "construction_laboratoire") else "OBSERVER_CHANTIERS"
    mandate = {
        "mandate_ref": f"mandat:e01:{'proposition' if op_name == 'PROPOSER_RACCORD' else 'lecture_seule'}",
        "status": "ACTIVE_CANDIDATE",
        "actor_ref": "fondateur",
        "organization_ref": "org:obsidia",
        "scope": "READ_AND_PROPOSE",
    }
    entree_udip = {
        "operation_name": op_name,
        "actor_ref": "fondateur",
        "organization_ref": "org:obsidia",
        "payload": {"depot_cible": str(besoin.get("source") or "OBSIDIA_CONSOLIDATION_P1_TMP"), "branche": "p1-usage-02", "chaine_dormante": titre, "module_cible": str(besoin.get("chantier") or "P1")},
    }
    sortie_udip = UDIP.translate_udip_operation(
        PACKS.PACK_E01_OBSIDIA,
        operation_name=op_name,
        actor_ref="fondateur",
        organization_ref="org:obsidia",
        mandate=mandate,
        payload=entree_udip["payload"],
        dependency_states={"git_readonly": True, "registry_present": True},
        resolved_proofs={"sha256_observation": UDIP.canonical_sha256(entree_udip)},
    )

    comp_entree = {
        "E01_obsidia_org": [
            {"id": "pilot_scope", "value": "READ_AND_PROPOSE", "scope": "org:obsidia", "satisfied": True},
            {"id": "kx108_only", "value": True, "scope": "global", "satisfied": True},
        ],
        str(besoin.get("chantier") or "C01_P1"): [
            {"id": "pilot_scope", "value": "READ_AND_PROPOSE", "scope": "org:obsidia", "satisfied": True},
        ],
    }
    sortie_comp = COMP.compose_constraints(comp_entree)

    obsidure_res: dict[str, Any] = {"statut": "NON_SOLLICITEE", "module_source": "obsidia_p1_engineering_projects_v1.py"}
    if evaluer_labo and besoin.get("code_candidat") and besoin.get("cas_test"):
        obsidure_res = EP.run_sandbox_tests(
            besoin["code_candidat"],
            besoin["cas_test"],
            limite_s=20,
            exiger_separee=True,
        )

    return {
        "statut": "TRADUIT_PAR_MOTEURS_NATIFS",
        "etapes_natives": [
            {
                "etape": "UDIP_Codex_Formalisation",
                "fonction_appelee": "translate_udip_operation",
                "module_source": "obsidia_udip_contract_v1.py",
                "entree_native": entree_udip,
                "sortie_native_statut": sortie_udip.get("status"),
                "empreinte_entree": UDIP.canonical_sha256(entree_udip),
                "empreinte_sortie": UDIP.canonical_sha256(sortie_udip),
                "limites": "CANDIDATE_LAB_ONLY : identité non vérifiée civilement (require_verified_identity=False)",
            },
            {
                "etape": "Composition_Contraintes",
                "fonction_appelee": "compose_constraints",
                "module_source": "obsidia_udip_composition_v1.py",
                "entree_native": comp_entree,
                "sortie_native": sortie_comp,
                "empreinte_sortie": UDIP.canonical_sha256(sortie_comp),
                "limites": "Vérification algébrique de cohérence ; aucune autorisation d'exécution",
            },
            {
                "etape": "Obsidure_Qualification",
                "fonction_appelee": "run_sandbox_tests" if evaluer_labo else "NON_SOLLICITEE",
                "module_source": "obsidia_p1_engineering_projects_v1.py",
                "sortie_native": obsidure_res,
                "limites": "Noyau WSL2 partagé ; exiger_separee=True",
            },
        ],
        "codex1_corpus_apprentissage": "NON_RACCORDEE (branche codex1/persistent-structural-learning-20261216 séparée)",
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def analyser_optimisation_native(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Appelle le moteur natif obsidia_product_structural_optimization_v1.analyze_structure sur les chantiers observés."""
    entities = [
        {"id": "org:obsidia", "kind": "organization", "source_refs": ["cartographie.json"]},
        {"id": "kx108", "kind": "authority", "source_refs": ["constitution_v0.3"]},
    ]
    relations = []
    facts = []
    for o in observations:
        oid = o["id"]
        src = str(o.get("chemin") or "cartographie.json")
        entities.append({"id": oid, "kind": "worktree", "source_refs": [src]})
        relations.append({"source": "org:obsidia", "target": oid, "kind": o.get("statut_observation", "INCONNU"), "source_ref": src})
        if o.get("conservation_inconnue", 0) > 0:
            facts.append({"subject": oid, "epistemic_state": "UNKNOWN", "sources": [src]})
    modele = {"scope": "READ_AND_PROPOSE", "entities": entities, "relations": relations, "facts": facts}
    analyse = OPT.analyze_structure(modele)
    propositions = []
    for o in observations:
        if o.get("statut_observation") == "OBSERVE" and o.get("conservation_inconnue", 0) > 0:
            propositions.append({
                "id": f"PROP_OPT_{o['id']}",
                "source": o.get("chemin"),
                "date_observation": o.get("date_observation"),
                "justification": f"{o['modifies_suivis']} modifiés suivis, {o['non_suivis']} non suivis, {o['ignores']} ignorés (réf sauvegardée: {o['deja_sauvegardes_ref']}).",
                "benefice_attendu": f"Clarifier l'état de conservation de {o['conservation_inconnue']} entrées non couvertes par la référence.",
                "mesure_reelle": {"modifies_suivis": o["modifies_suivis"], "non_suivis": o["non_suivis"], "ignores": o["ignores"]},
                "risque": "Ne jamais supprimer d'artefact patrimonial.",
                "prerequis": "Revue du Fondateur.",
                "travaux_affectes": [o["id"]],
                "autorite_necessaire": "ACCORD_FONDATEUR",
                "appliquee": False,
                "execution_authorized": False,
            })
    return {
        "module_source": "obsidia_product_structural_optimization_v1.py",
        "fonction_appelee": "analyze_structure",
        "analyse_native": analyse,
        "propositions": propositions,
        "execution_authorized": False,
    }


def generer_propositions_optimisation(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compatibilité ascendante USAGE-01 -> délègue à analyser_optimisation_native."""
    return analyser_optimisation_native(observations)["propositions"]


class PiloteUsage:
    """État de PRÉSENTATION et de registre déclaratif uniquement (la vérité métier des missions vit dans Service/SQLite)."""

    def __init__(self, dossier_etat: Path) -> None:
        self.dossier = Path(dossier_etat)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.fichier = self.dossier / "usage_state.json"
        if not self.fichier.is_file():
            self._sauver({"chantier_actif": "p1", "chantiers_declares": [], "dossiers_transmission": []})

    def _charger(self) -> dict[str, Any]:
        return json.loads(self.fichier.read_text(encoding="utf-8"))

    def _sauver(self, data: dict[str, Any]) -> None:
        tmp = self.fichier.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.fichier)

    def etat(self) -> dict[str, Any]:
        return {**self._charger(), "role_fichier": "PRESENTATION_ET_REGISTRE_UNIQUEMENT", "invariants": INVARIANTS}

    def changer_chantier_actif(self, chantier_id: str, *, explicit_founder_action: bool = False) -> dict[str, Any]:
        """Garde-fou d'intention UI : explicit_founder_action n'est PAS une authentification cryptographique du Fondateur."""
        if not explicit_founder_action:
            raise RefusUsage("ACTION_FONDATEUR_EXPLICITE_REQUISE", 403)
        if not chantier_id or not isinstance(chantier_id, str):
            raise RefusUsage("CHANTIER_INVALIDE", 400)
        st = self._charger()
        st["chantier_actif"] = chantier_id
        st["derniere_bascule_utc"] = _now_iso()
        self._sauver(st)
        return {"chantier_actif": chantier_id, "avertissement_authentification": "INTENTION_UI_NON_CRYPTOGRAPHIQUE", "invariants": INVARIANTS}

    def declarer_chantier(self, projet: dict[str, Any]) -> dict[str, Any]:
        pid = str(projet.get("id") or "").strip()
        nom = str(projet.get("name") or "").strip()
        if not pid or not nom:
            raise RefusUsage("CHAMPS_CHANTIER_REQUIS", 400)
        st = self._charger()
        decl = [p for p in st.get("chantiers_declares", []) if p.get("id") != pid]
        entree = {"id": pid, "name": nom, "what": str(projet.get("what") or ""), "paths": list(projet.get("paths") or []), "source": "DECLARATION_INTERFACE", "declare_a": _now_iso()}
        decl.append(entree)
        st["chantiers_declares"] = decl
        self._sauver(st)
        return entree

    def preparer_dossier_transmission(self, mission_id: str, *, instruction_originale: str, plan_directeur: str, etat_reel: dict[str, Any], acquis: list[str], sources: list[str], checkpoint: dict[str, Any], limites: list[str], prochaine_action: str) -> dict[str, Any]:
        dossier = {
            "schema": "P1_USAGE_HANDOFF_V1",
            "mission_id": mission_id,
            "cree_a": _now_iso(),
            "instruction_originale": instruction_originale,
            "plan_directeur": plan_directeur,
            "etat_reel": etat_reel,
            "acquis": acquis,
            "sources": sources,
            "checkpoint": checkpoint,
            "limites": limites,
            "prochaine_action": prochaine_action,
            "invariants": INVARIANTS,
            "envoi_automatique": False,
        }
        st = self._charger()
        st.setdefault("dossiers_transmission", []).append(dossier)
        self._sauver(st)
        return dossier
