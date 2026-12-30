"""P1-USAGE-01 : Exploitation fonctionnelle transversale d'Obsidia en mode READ_AND_PROPOSE.

Réutilise les mécanismes natifs existants (obsidia_p1_engineering_projects_v1, Git lecture seule,
registre persistant) sans créer d'autorité souveraine ni modifier les autres chantiers.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import obsidia_p1_engineering_projects_v1 as EP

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


class RefusUsage(ValueError):
    def __init__(self, code: str, http: int = 403) -> None:
        super().__init__(code)
        self.code = code
        self.http = http


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def observer_chantier_git(nom: str, chemin: str | Path) -> dict[str, Any]:
    """Observation en lecture seule d'un worktree Git réel (sans modifier ni lire de contenu privé)."""
    p = Path(chemin)
    if not p.exists():
        return {"id": nom, "chemin": str(p), "statut_observation": "INCONNU_ABSENT", "dirty_count": None}
    try:
        br = subprocess.check_output(["git", "--no-optional-locks", "-C", str(p), "branch", "--show-current"], text=True, stderr=subprocess.DEVNULL).strip()
        hd = subprocess.check_output(["git", "--no-optional-locks", "-C", str(p), "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        st = subprocess.check_output(["git", "--no-optional-locks", "-C", str(p), "status", "--short"], text=True, stderr=subprocess.DEVNULL).splitlines()
        return {
            "id": nom,
            "chemin": str(p),
            "statut_observation": "OBSERVE",
            "branche": br or "DETACHED",
            "head": hd,
            "dirty_count": len(st),
            "date_observation": _now_iso(),
        }
    except (subprocess.SubprocessError, OSError):
        return {"id": nom, "chemin": str(p), "statut_observation": "INCONNU_ERREUR_GIT", "dirty_count": None}


def traduire_besoin_reel(besoin: dict[str, Any], *, evaluer_labo: bool = False) -> dict[str, Any]:
    """Chaîne native : Besoin -> Codex 1 -> Codex 2 -> Obsidure (si demandé/autorisé en labo) -> Codex 3 / KX108 HOLD."""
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
    codex1 = {
        "etape": "Codex_1_Formalisation",
        "need_id": besoin.get("id") or "BESOIN_NON_NUM",
        "titre": titre,
        "classe": classe,
        "chantier": besoin.get("chantier") or "NON_SPECIFIE",
        "source": besoin.get("source") or "DECLARATION_FONDATEUR",
        "perimetre": "READ_AND_PROPOSE",
    }
    organes = ["obsidia_p1_usage_pilot_v1"]
    if classe in ("reunification_fonctionnelle", "dependances_manquantes", "transfert_machines"):
        organes.append("obsidia_p1_package_v1")
    if classe in ("construction_laboratoire", "qualification_raccordement"):
        organes.append("obsidia_p1_engineering_projects_v1")
    if classe in ("workflow_persistant", "reprise_campagne"):
        organes.append("obsidia_p1_client_service_v1")

    codex2 = {
        "etape": "Codex_2_Transformation",
        "organes_natifs_mobilises": organes,
        "effets_reels_autorises": False,
    }

    obsidure = {"etape": "Obsidure_Laboratoire", "statut": "NON_SOLLICITE"}
    if evaluer_labo and besoin.get("code_candidat") and besoin.get("cas_test"):
        obsidure = EP.run_sandbox_tests(
            besoin["code_candidat"],
            besoin["cas_test"],
            limite_s=20,
            exiger_separee=True,
        )

    codex3 = {
        "etape": "Codex_3_Gouvernance",
        "statut": "PROPOSITION_CANDIDATE_HOLD",
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }
    return {
        "statut": "TRADUIT_EN_PROPOSITION",
        "codex1": codex1,
        "codex2": codex2,
        "obsidure": obsidure,
        "codex3": codex3,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def generer_propositions_optimisation(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Produit des propositions sourcées sans jamais les appliquer (READ_AND_PROPOSE)."""
    props: list[dict[str, Any]] = []
    for obs in observations:
        dirty = obs.get("dirty_count")
        if obs.get("statut_observation") == "OBSERVE" and isinstance(dirty, int) and dirty > 0:
            props.append({
                "id": f"PROP_CONSERVATION_{obs['id']}",
                "constat": f"{dirty} fichiers modifiés ou non suivis observés dans {obs['id']} (branche {obs.get('branche')}).",
                "source": obs.get("chemin"),
                "perimetre_concerne": obs["id"],
                "justification": "Réduire le risque de perte ou de chevauchement entre sessions.",
                "benefice_attendu": {
                    "mesure": f"Nombre de fichiers non conservés ramené de {dirty} à 0 après tri.",
                    "estime": "Reprise inter-agents plus rapide sans ré-inventaire.",
                },
                "risques": "Ne pas supprimer de fichiers patrimoniaux lors du tri.",
                "prerequis": "Revue explicite du Fondateur sur les fichiers non suivis.",
                "travaux_affectes": [obs["id"]],
                "autorisation_necessaire": "ACCORD_FONDATEUR",
                "retour_arriere": "Référence Git de conservation avant tri.",
                "appliquee": False,
                "execution_authorized": False,
            })
        if obs.get("id") == "obsidia-ui-r08-build08" and obs.get("statut_observation") == "OBSERVE":
            props.append({
                "id": "PROP_RACCORDEMENT_UIR08",
                "constat": "L'interface Rust UI-R08 (ui-r08-final-stabilisation) est propre (0 dirty) mais absente de p1-deployment-02.",
                "source": obs.get("chemin"),
                "perimetre_concerne": "Interface Rust / P1 Backend",
                "justification": "Raccorder progressivement les vues UI-R08 au contrat /api/p1/usage/* sans refonte.",
                "benefice_attendu": {
                    "mesure": "1 point d'entrée contrat unifié /api/p1/usage/* exposé en lecture/proposition.",
                    "estime": "Visibilité quotidienne directe des chantiers dans la fenêtre Rust.",
                },
                "risques": "Écrasement si fusion non contrôlée.",
                "prerequis": "Validation du contrat /api/p1/usage/* par le Fondateur.",
                "travaux_affectes": ["C01_P1_GOUVERNANCE", "C05_INTERFACE_RUST_UIR08"],
                "autorisation_necessaire": "ACCORD_FONDATEUR",
                "retour_arriere": "Branche isolée p1-usage-01.",
                "appliquee": False,
                "execution_authorized": False,
            })
    return props


class PiloteUsage:
    """État persistant du pilote P1-USAGE-01 en mode READ_AND_PROPOSE."""

    def __init__(self, dossier_etat: Path) -> None:
        self.dossier = Path(dossier_etat)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.fichier = self.dossier / "usage_state.json"
        if not self.fichier.is_file():
            self._sauver({
                "chantier_actif": "C01_P1_GOUVERNANCE",
                "propositions": [],
                "traductions": [],
                "dossiers_transmission": [],
            })

    def _charger(self) -> dict[str, Any]:
        return json.loads(self.fichier.read_text(encoding="utf-8"))

    def _sauver(self, data: dict[str, Any]) -> None:
        tmp = self.fichier.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.fichier)

    def etat(self) -> dict[str, Any]:
        return {**self._charger(), "invariants": INVARIANTS}

    def changer_chantier_actif(self, chantier_id: str, *, explicit_founder_action: bool = False) -> dict[str, Any]:
        """LE CHANTIER ACTIF NE CHANGE JAMAIS SANS ACTION EXPLICITE DU FONDATEUR."""
        if not explicit_founder_action:
            raise RefusUsage("ACTION_FONDATEUR_EXPLICITE_REQUISE", 403)
        if not chantier_id or not isinstance(chantier_id, str):
            raise RefusUsage("CHANTIER_INVALIDE", 400)
        st = self._charger()
        st["chantier_actif"] = chantier_id
        st["derniere_bascule_utc"] = _now_iso()
        self._sauver(st)
        return {"chantier_actif": chantier_id, "invariants": INVARIANTS}

    def enregistrer_traduction(self, besoin: dict[str, Any], *, evaluer_labo: bool = False) -> dict[str, Any]:
        res = traduire_besoin_reel(besoin, evaluer_labo=evaluer_labo)
        st = self._charger()
        st["traductions"].append({"a": _now_iso(), "besoin": besoin.get("id"), "resultat": res})
        self._sauver(st)
        return res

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
        st["dossiers_transmission"].append(dossier)
        self._sauver(st)
        return dossier
