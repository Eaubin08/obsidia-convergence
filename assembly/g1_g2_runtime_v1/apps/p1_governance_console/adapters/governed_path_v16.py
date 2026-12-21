"""Parcours gouverné d'une action proposée sur un chantier (livre blanc P1) : intention -> compréhension -> capacités -> avis Sigma -> décision KX108 -> preuve.

Rien n'est exécuté : la porte KX108 répond HOLD tant que l'exécution n'est pas libérée, et l'action reste alors SUSPENDUE.
Sigma est consultatif ; l'interface ne décide rien. Le résultat est un journal de preuves, pas une autorisation.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from .convergence_runner_v16 import run_capability
from .pilot_router_v16 import ACTION_INTENTS, GATE_TEXT, _amount, _domain

EFFECTS = {
    "CREATE_TARGET_FROM_SOURCE": "Créer quelque chose à partir d'une source (fichier, dépôt, composant)",
    "UPDATE_TARGET_FROM_SOURCE": "Modifier quelque chose qui existe déjà",
    "WORLD_ACTION": "Agir sur le monde extérieur (compte, service, client)",
}
SIGMA_WORDS = ("virement", "banque", "bancaire", "paiement", "trading", "bourse", "vente", "commerce", "gps", "defense", "défense", "aviation", "montant")


def govern(site: dict[str, Any], action: str, effect: str, attempt: Callable[[str], dict[str, Any]]) -> dict[str, Any]:
    action = (action or "").strip()[:500]
    if not action:
        return {"ok": False, "reason": "ACTION_REQUIRED"}
    if effect not in EFFECTS:
        return {"ok": False, "reason": "EFFECT_UNKNOWN"}
    steps: list[dict[str, Any]] = []

    guard = run_capability("CAP-ORCH-01", message=action)
    intent = (guard or {}).get("intent_category")
    steps.append({"n": 1, "name": "Demande reçue et classée", "result": f"Catégorie : {intent or 'indisponible'}", "by": "CAP-ORCH-01"})

    caps = site.get("capabilities") or []
    usable = [c["id"] for c in caps if c.get("status") in ("MERGED_IN_LAB", "FUNCTIONAL_FOR_P1")]
    missing = [c["id"] for c in caps if c.get("status") not in ("MERGED_IN_LAB", "FUNCTIONAL_FOR_P1")]
    steps.append({"n": 2, "name": "Compréhension du chantier", "result": f"Chantier : {site.get('title')} ; effet visé : {EFFECTS[effect]}", "by": "registre"})
    steps.append({"n": 3, "name": "Capacités disponibles", "result": f"{len(usable)} utilisable(s) ({', '.join(usable) or 'aucune'}) ; {len(missing)} pas encore reprise(s)", "by": "registre"})

    low = action.lower()
    sigma_line, gate = "Non applicable : aucun domaine mesurable reconnu (banque, commerce, trading, GPS…).", None
    if any(w in low for w in SIGMA_WORDS):
        amount = _amount(action)
        r = run_capability("CAP-SIG-01", domain=_domain(action), payload={"amount": amount} if amount is not None else {})
        if r and r.get("ok"):
            gate = str(r.get("sigma_gate"))
            sigma_line = f"{GATE_TEXT.get(gate, gate)} Raison : {r.get('reason_code')}. Conseil seulement."
        else:
            sigma_line = "Avis indisponible."
    steps.append({"n": 4, "name": "Évaluation (Sigma, consultative)", "result": sigma_line, "by": "CAP-SIG-01"})

    res = attempt(effect)
    verdict = res.get("verdict", res) if isinstance(res, dict) else {}
    status = str(verdict.get("status", "HOLD"))
    authorized = bool(verdict.get("execution_authorized"))
    steps.append({"n": 5, "name": "Décision du noyau KX108", "result": f"{status} — {verdict.get('reason', '')}", "by": "KX108_ONLY"})
    suspended = status != "ALLOW" or not authorized
    outcome = ("Action SUSPENDUE : le noyau n'a rien autorisé, rien n'a été exécuté. Vous pouvez continuer à préparer et à rechercher."
               if suspended else "Le noyau déclare l'action admissible : l'exécution reste à faire par les mécanismes prévus, pas par cette page.")
    if intent in ACTION_INTENTS and not suspended:
        outcome += " (La phrase demandait une action : vérifiez le contrat avant tout effet.)"
    steps.append({"n": 6, "name": "Résultat", "result": outcome, "by": "OBSIDIA"})

    lines = [f"{s['n']}. {s['name']} : {s['result']}" for s in steps]
    seal = run_capability("CAP-PROV-01", items=[site.get("id", ""), action, effect, *lines])
    return {"ok": True, "site_id": site.get("id"), "action": action, "effect": effect, "effect_label": EFFECTS[effect], "steps": steps, "status": status,
            "suspended": suspended, "sigma_gate": gate, "seal": (seal or {}).get("merkle_root"), "execution_authorized": authorized, "target_mutated": False,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "authority": "NONE", "kernel_authority": "KX108_ONLY", "real_effect": False}
