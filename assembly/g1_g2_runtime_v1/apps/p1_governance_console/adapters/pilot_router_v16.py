"""« Piloter » : une phrase en français -> le bon outil reconnu (lecture seule). Rien n'est exécuté, rien n'est décidé.

Le choix de l'outil se fait par mots-clés simples (pas d'IA). La garde d'intention (CAP-ORCH-01) passe toujours en premier :
si la phrase demande une ACTION, elle n'est pas exécutée et l'outil n'est pas lancé.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Callable

from .convergence_runner_v16 import ask_chain, run_capability

GATE_TEXT = {"HOLD": "Sigma conseille d'attendre (HOLD).", "BLOCK": "Sigma déconseille (BLOCK).", "ALLOW": "Sigma ne voit pas d'obstacle (ALLOW)."}
ACTION_INTENTS = {"ACTION_REQUEST", "AUTHORIZATION_REQUEST"}


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def pick_tool(message: str) -> str:
    t = _plain(message)
    if re.search(r"chantier|\bmissions?\b|ou en (est|sont)|avancement|a faire|en cours", t) and not re.search(r"\bpreuves?\b|\blean\b", t):
        return "worksites"
    if re.search(r"\bpreuves?\b|\blean\b|theoreme|\bsorry\b|noyau.*(complet|trou)", t):
        return "proofs"
    if re.search(r"\bcode\b|empreinte|scell|anti.?modif|inalter|n.?a pas ete modifie", t) and re.search(r"[:;\n]", message):
        return "seal"
    if re.search(r"\bavis\b|risque|sigma|virement|bancaire|banque|trading|bourse|paiement|montant|\bvente\b|commerce|boutique|\bgps\b|defense|aviation", t):
        return "sigma"
    return "memory"


def _domain(message: str) -> str:
    t = _plain(message)
    if re.search(r"trading|bourse|financ|crypto", t):
        return "trading"
    if re.search(r"\bvente\b|commerce|boutique|achat|panier", t):
        return "ecom"
    if re.search(r"\bgps\b|defense|aviation", t):
        return "gps_defense_aviation"
    return "bank"


def _amount(message: str) -> float | None:
    found = re.search(r"(\d[\d\s]*(?:[.,]\d+)?)\s*(?:€|eur|euros|\$|usd)?", message)
    if not found:
        return None
    try:
        return float(re.sub(r"\s", "", found.group(1)).replace(",", "."))
    except ValueError:
        return None


def _items(message: str) -> list[str]:
    body = message.split(":", 1)[1] if ":" in message else message
    return [p.strip() for p in re.split(r"[;\n]", body) if p.strip()][:200]


def pilot(message: str, worksites: Callable[[], dict[str, Any]] | None = None) -> dict[str, Any]:
    base = {"message": message, "read_only": True, "authority": "NONE", "kernel_authority": "KX108_ONLY", "real_effect": False}
    guard = run_capability("CAP-ORCH-01", message=message)
    intent = (guard or {}).get("intent_category")
    tool = pick_tool(message)
    if intent in ACTION_INTENTS:
        return {**base, "tool": "action_blocked", "label": "Demande d'action", "intent": intent,
                "answer": "Cette phrase demande une action. Obsidia ne l'exécute pas : l'interface ne fait que lire et conseiller, et le noyau est en HOLD. "
                          "Reformulez en question (« Que dit la mémoire sur… ? », « Quel est le risque de… ? ») pour obtenir une réponse.", "details": []}
    if tool == "worksites" and worksites is not None:
        from .worksites_v16 import summary_text
        text, lines = summary_text(worksites())
        return {**base, "tool": "worksites", "label": "Mes chantiers", "intent": intent, "available": True, "answer": text, "details": lines, "save_summary": text}
    if tool == "proofs":
        r = run_capability("CAP-LEAN-01")
        if not r or not r.get("ok"):
            return {**base, "tool": "proofs", "label": "Preuves du noyau", "intent": intent, "available": False, "answer": "Les preuves ne sont pas disponibles sur cet ordinateur.", "details": []}
        text = (f"Les preuves du noyau : {r['modules']} fichiers, {r['theorems']} théorèmes, aucun trou repéré." if r["clean"]
                else f"{r['flagged_count']} fichier(s) de preuve contiennent un trou.")
        return {**base, "tool": "proofs", "label": "Preuves du noyau", "intent": intent, "available": True, "answer": text,
                "details": ["Lecture du texte des preuves, pas une compilation complète (faite en laboratoire)."], "save_summary": text}
    if tool == "seal":
        items = _items(message)
        if not items:
            return {**base, "tool": "need_input", "label": "Code anti-modification", "intent": intent, "answer": "Écrivez la liste après deux-points, séparée par des points-virgules. Exemple : « Crée un code : décision A ; décision B ».", "details": []}
        r = run_capability("CAP-PROV-01", items=items)
        if not r or not r.get("ok"):
            return {**base, "tool": "seal", "label": "Code anti-modification", "intent": intent, "available": False, "answer": "Le code n'a pas pu être créé.", "details": []}
        text = f"Code de votre liste ({r['count']} élément(s)) : {r['merkle_root']}. Si un seul mot ou l'ordre change, le code change."
        return {**base, "tool": "seal", "label": "Code anti-modification", "intent": intent, "available": True, "answer": text, "details": items, "save_summary": f"Code : {r['merkle_root']}"}
    if tool == "sigma":
        domain = _domain(message)
        amount = _amount(message)
        r = run_capability("CAP-SIG-01", domain=domain, payload={"amount": amount} if amount is not None else {})
        if not r or not r.get("ok"):
            return {**base, "tool": "sigma", "label": "Avis de Sigma", "intent": intent, "available": False, "answer": "L'avis de Sigma n'est pas disponible.", "details": []}
        gate = GATE_TEXT.get(str(r.get("sigma_gate")), f"Avis : {r.get('sigma_gate')}.")
        text = f"{gate} Ce n'est qu'un conseil : il n'autorise rien, seul KX108 décide."
        details = [f"Situation : {domain}" + (f", montant {amount:g}" if amount is not None else ""), f"Raison : {r.get('reason_code')}"]
        if r.get("unknowns"):
            details.append("Non mesuré : " + ", ".join(r["unknowns"]))
        if r.get("risk_flags"):
            details.append("Risques repérés : " + ", ".join(r["risk_flags"]))
        return {**base, "tool": "sigma", "label": "Avis de Sigma", "intent": intent, "available": True, "answer": text, "details": details, "save_summary": f"{gate} {r.get('reason_code') or ''}".strip()}
    chain = ask_chain(message)
    if not chain.get("available"):
        return {**base, "tool": "memory", "label": "Mémoire d'Obsidia", "intent": intent, "available": False, "answer": "La mémoire n'est pas disponible sur cet ordinateur.", "details": []}
    results = chain.get("results") or []
    text = (f"J'ai trouvé {len(results)} fiche(s) dans la mémoire." if results else "Aucune fiche ne correspond : essayez d'autres mots.")
    details = [f"{r.get('title') or r.get('source_ref')} — {r.get('source_ref')}" for r in results]
    return {**base, "tool": "memory", "label": "Mémoire d'Obsidia", "intent": intent, "available": True, "answer": text, "details": details,
            "save_summary": (text + " " + " ; ".join(d.split(" — ")[0] for d in details))[:1900]}
