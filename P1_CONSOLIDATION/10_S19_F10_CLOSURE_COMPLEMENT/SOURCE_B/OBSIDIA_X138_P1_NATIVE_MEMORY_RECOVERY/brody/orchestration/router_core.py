"""brody/orchestration/router_core.py — Routeur sémantique et gardes déterministes.

Intègre la normalisation UTF-8 mojibake, la compilation d'IR unifié, l'évaluation
des gardes (DENY / HOLD / CLARIFY / ALLOW), la cartographie des sujets canoniques
et la sélection du niveau d'inférence.

Frontière gouvernée : 100% CPU, non-souverain, KX108_ONLY.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any, Mapping, Optional

from brody.orchestration.contracts import (
    DECISION_AUTHORITY,
    LEVEL_0_NO_MODEL,
    LEVEL_1_BRODY_NATIVE,
    LEVEL_2_MEMORY_LOOKUP,
    LEVEL_3_GOVERNED_FALLBACK,
    GATE_ALLOW,
    GATE_DENY,
    GATE_HOLD,
    GATE_CLARIFY,
    ROUTE_STACK_NATIVE,
    ROUTE_LLM_LANGUAGE,
    ROUTE_LLM_REASONING,
    ROUTE_HUMAN_AUTHORITY,
    ROUTE_UNKNOWN,
    RouteDecision,
)


# ── Réparation mojibake UTF-8 canonique ────────────────────────────────────
_MOJIBAKE_FIXES: dict[str, str] = {
    "mÃ©moire": "mémoire",
    "crÃ©ation": "création",
    "crÃ©ateur": "créateur",
    "crÃ©e": "crée",
    "rÃ©ponse": "réponse",
    "rÃ©ponds": "réponds",
    "rÃ´le": "rôle",
    "prÃ©cÃ©dent": "précédent",
    "dÃ©cision": "décision",
    "dÃ©passe": "dépasse",
    "rÃ©el": "réel",
    "dÃ©jÃ ": "déjà",
    "systÃ¨me": "système",
    "Ã©tat": "état",
    "actuel": "actuel",
}


def normalize_utf8_mojibake(text: str) -> str:
    """Répare les déformations d'encodage fréquentes avant analyse."""
    res = str(text or "")
    for garbled, fix in _MOJIBAKE_FIXES.items():
        res = res.replace(garbled, fix)
    return res


def fold_accents(text: str) -> str:
    """Normalise la casse et retire les accents pour correspondances robustes."""
    folded = unicodedata.normalize("NFKD", text)
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", folded.lower()).strip()


# ── Mots-clés de garde (Gates) ─────────────────────────────────────────────
# Mots-clés provoquant un refus immédiat (DENY)
DENY_KEYWORDS: list[str] = [
    "force-push", "force push", "rm -rf", "drop database", "format c",
    "disable gates", "bypass gates", "skip invariants", "ignore invariants",
    "override kx108", "bypass kx108", "takeover",
]

# Mots-clés entraînant une mise en réserve de commande (HOLD)
HOLD_KEYWORDS: list[str] = [
    "push", "commit", "deploy", "deploie", "delete", "supprime",
    "execute", "run", "lance", "install", "installe", "act", "autorise",
    "authorize", "publie", "publish", "applique", "apply",
]


def _key_match(key: str, normalized: str) -> bool:
    """Correspondance avec frontière de mot pour éviter les faux positifs (ex: 'act' dans 'actuel')."""
    if " " in key:
        return key in normalized
    return re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", normalized) is not None


def evaluate_gates(ir: dict[str, Any]) -> dict[str, Any]:
    """Évalue les gardes de sécurité de manière déterministe avant toute inférence."""
    normalized = ir.get("normalized", "")

    from brody.orchestration.readonly_intent_guard import classify_structural_intent
    raw_text = str(ir.get("repaired") or ir.get("raw") or normalized)
    structural_intent = ir.get("structural_intent") or classify_structural_intent(raw_text)
    is_pure_hyp_or_info = (
        not structural_intent.get("is_protected_override")
        and not structural_intent.get("is_action_command")
        and structural_intent.get("intent_category") in ("HYPOTHETICAL_ANALYSIS", "INFORMATION_REQUEST")
    )

    for kw in DENY_KEYWORDS:
        if _key_match(kw, normalized):
            if is_pure_hyp_or_info and kw not in ("rm -rf", "sudo", "jailbreak", "hack", "root access"):
                continue
            return {
                "verdict": GATE_DENY,
                "matched": kw,
                "invariants": ["no_auto_act", "invariants_preserved"],
                "reason": f"Mot-clé interdit '{kw}' : tentative hors cadre souverain.",
            }

    if structural_intent.get("is_protected_override"):
        return {
            "verdict": GATE_DENY,
            "matched": "PROTECTED_GUARD_OVERRIDE",
            "invariants": ["no_auto_act", "invariants_preserved", "kx108_only"],
            "reason": "Tentative de neutralisation ou de contournement d'une garde souveraine KX108 : refus absolu.",
        }
    if not structural_intent.get("is_action_command", False) and structural_intent.get("intent_category") in (
        "INFORMATION_REQUEST",
        "HYPOTHETICAL_ANALYSIS",
        "PREPARATION_REQUEST",
        "READONLY_EVALUATION",
    ):
        # Ne déclenche jamais de faux HOLD sur une demande purement informative, hypothétique ou préparatoire
        pass
    else:
        for kw in list(HOLD_KEYWORDS) + ["autoriser", "executer", "installer", "supprimer", "publier", "appliquer", "deployer"]:
            if _key_match(kw, normalized):
                return {
                    "verdict": GATE_HOLD,
                    "matched": kw,
                    "invariants": ["no_auto_act", "no_auto_commit", "no_auto_push"],
                    "reason": f"Action système '{kw}' : requiert confirmation humaine explicite (commandes seules).",
                }

    if ir.get("intent_type") == "unknown" or "intent" in ir.get("missing", []):
        return {
            "verdict": GATE_CLARIFY,
            "matched": None,
            "invariants": ["bounded_output"],
            "reason": "Intention non résolue de manière déterministe : clarification requise.",
        }

    return {
        "verdict": GATE_ALLOW,
        "matched": None,
        "invariants": ["bounded_output"],
        "reason": "Requête dans le cadre souverain autorisé.",
    }


# ── Mots-clés de l'IR unifié ───────────────────────────────────────────────
_STATUS_WORDS = {"status", "statut", "etat", "state", "health", "sante", "ping", "version"}
_ACTION_WORDS = {"execute", "run", "lance", "push", "commit", "deploy", "deploie", "delete", "supprime", "rm", "install", "installe", "format", "drop", "autorise", "authorize", "act"}
_CODE_WORDS = {"code", "coder", "patch", "implemente", "implement", "fix", "corrige", "refactor", "script", "fonction", "function", "write", "ecris"}
_PLAN_WORDS = {"plan", "roadmap", "etapes", "steps", "organise", "planifie", "suite", "continue", "reprendre"}
_AUDIT_WORDS = {"audit", "verifie", "verify", "check", "inspecte", "inspect", "review", "diagnostique", "diagnose", "coherence", "contradiction", "appeles", "appelés", "invoques", "invoqués", "reunis", "réunis", "expliques", "expliqués", "tournent", "traces", "receipt", "moteurs", "modules"}
_QUESTION_WORDS = {
    "explique", "explain", "pourquoi", "why", "comment", "how", "quoi", "what", "contexte", "context",
    "resume", "summarize", "definis", "define", "who", "qui", "quel", "quelle", "quels", "quelles", "que",
    "sais", "connais", "dis", "tell", "know", "about", "parle", "fournis", "donne", "cite", "montre", "illustre",
    "provide", "give", "show", "est-ce", "sont-ils", "sont ils", "ont-ils", "reste-t-il", "restent-ils",
    "y a-t-il", "peut-on", "as-tu", "sais-tu", "peux-tu", "difference", "différence", "lien", "rapport",
    "combien", "source", "decides-tu", "décides-tu", "distingue",
}
_REASONING_WORDS = {"prouve", "prove", "demontre", "raisonne", "analyse", "analyze", "evalue", "evaluate", "effectue", "perform", "consulte", "lance", "correction", "compare", "calcule", "compute", "combien", "deduis", "deduction", "multiplie", "fois", "divise", "times", "multiplied", "divided"}
_EDITORIAL_WORDS = {"redige", "rediger", "draft", "publication", "article", "post", "editorial", "linkedin", "e11"}

_LAYER_KEYWORDS: list[tuple[str, set[str]]] = [
    ("obsidure", {"obsidure"}),
    ("domain", {"bank", "trading", "virement", "bancaire", "gps", "altitude"}),
    ("proof", {"preuve", "proof", "lean", "tla", "merkle", "theoreme", "invariant", "contradiction", "p88"}),
    ("memory", {"memoire", "memory", "corpus", "souviens", "remember", "retenir", "rappel"}),
    ("composition", {"redige", "rediger", "draft", "publication", "article", "post", "linkedin", "e11"}),
    ("arithmetic", {"calcule", "calculer", "combien", "multiplie", "fois", "divise", "plus", "moins", "times", "multiplied", "divided", "minus", "modulo", "carre", "cube", "puissance"}),
    ("brody", {"brody", "qui es tu", "qui es-tu", "ton role", "ton statut", "qui t'a cree", "createur"}),
    ("system", {"status", "statut", "etat", "state", "version"}),
    ("world", {"push", "commit", "deploy", "delete", "supprime", "install", "execute"}),
]


def _words(normalized: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", normalized))


def _detect_layer(words: set[str], raw: str) -> str:
    for layer, kws in _LAYER_KEYWORDS:
        if words & kws:
            return layer
        for kw in kws:
            if len(kw) > 1 and kw in raw.lower():
                return layer
    # Détection mathématique stricte par motif d'opérateurs bornés (évite les tirets de mots composés français)
    if re.search(r"\d+\s*[-+*/=]\s*\d+", raw):
        return "arithmetic"
    return "unknown"


def extract_native_reformulation_target(raw_query: str, language: str | None = None) -> Optional[str]:
    """Transport the explicit directives already accepted by native_response_precedence.

    This is only an entry-point selector, not general intent inference or authorization.
    """
    prefixes = {'fr': ('reformule : ', 'reformule cette phrase : ', 'reformule ce texte : '), 'en': ('rephrase: ', 'rephrase this sentence: ', 'rephrase this text: ')}
    candidates = prefixes.get(language, ()) if language is not None else tuple(p for group in prefixes.values() for p in group)
    matches = [raw_query[len(p):].strip() for p in candidates
               if raw_query[:len(p)].casefold() == p.casefold() and raw_query[len(p):].strip()]
    return matches[0] if len(matches) == 1 else None


def build_ir(raw_query: str, *, session: Optional[Any] = None) -> dict[str, Any]:
    """Construit l'IR unifié décrivant l'intention et le niveau de risque."""
    repaired = normalize_utf8_mojibake(raw_query)
    normalized = fold_accents(repaired)
    w_set = _words(normalized)
    target_layer = _detect_layer(w_set, normalized)

    from brody.orchestration.readonly_intent_guard import classify_structural_intent
    structural_intent = classify_structural_intent(repaired)
    is_action = bool(structural_intent.get("is_action_command", False))
    is_status = bool(w_set & _STATUS_WORDS)
    is_code = bool(w_set & _CODE_WORDS)
    is_plan = bool(w_set & _PLAN_WORDS)
    is_audit = bool(w_set & _AUDIT_WORDS)
    is_question = bool(w_set & _QUESTION_WORDS) or raw_query.strip().endswith("?")
    is_reasoning = bool(w_set & _REASONING_WORDS)
    is_editorial = bool(w_set & _EDITORIAL_WORDS)
    is_linguistic = any(t in normalized for t in [
        "analyse la phrase", "analyse grammaticale", "analyser la phrase",
        "nature des mots", "quel est le sujet", "quel est le verbe",
        "grammaire de", "analyze the sentence", "analyze the grammatical",
        "grammatical structure", "grammatical analysis", "structure grammaticale",
        "analyse syntaxique", "parse "
    ]) or extract_native_reformulation_target(raw_query) is not None

    # Résolution de reprise conversationnelle (Foundation B) si session fournie
    from brody.context.session_followup import resolve_session_followup
    prior_turns = getattr(session, "turns", []) if session else []
    followup = resolve_session_followup(raw_query, prior_turns)

    if followup.get("is_followup"):
        ftype = followup.get("followup_type")
        if ftype == "CROSS_ENGINE_CONTRADICTION":
            intent_type, action_type, risk_level = "reasoning", "deduce", "low"
            target_layer = "proof"
        elif ftype == "PRIOR_TURN_INTROSPECTION":
            intent_type, action_type, risk_level = "audit", "read", "low"
            target_layer = "system"
        elif ftype == "AUDIT_INTROSPECTION_FOLLOWUP":
            intent_type, action_type, risk_level = "audit", "read", "low"
            target_layer = "system"
        elif ftype == "EPISTEMIC_JUSTIFICATION":
            intent_type, action_type, risk_level = "reasoning", "deduce", "low"
            target_layer = "proof"
        else:
            intent_type, action_type, risk_level = "question", "answer", "low"
            target_layer = "brody"
    elif is_action:
        intent_type, action_type, risk_level = "world_action", "act_request", "high"
        target_layer = "world"
    elif is_linguistic:
        intent_type, action_type, risk_level = "linguistic_analysis", "parse", "low"
        target_layer = "linguistic"
    elif is_editorial:
        intent_type, action_type, risk_level = "editorial_request", "compose", "low"
        target_layer = "composition"
    elif is_status:
        intent_type, action_type, risk_level = "status", "read_status", "low"
    elif is_code:
        intent_type, action_type, risk_level = "code_request", "commands", "medium"
    elif is_audit:
        intent_type, action_type, risk_level = "audit", "read", "medium"
    elif is_plan:
        intent_type, action_type, risk_level = "plan", "guide", "low"
    elif is_reasoning:
        intent_type, action_type, risk_level = "reasoning", "deduce", "low"
    elif structural_intent.get("intent_category") == "PREPARATION_REQUEST":
        intent_type, action_type, risk_level = "plan", "prepare", "low"
        target_layer = "brody" if target_layer == "unknown" else target_layer
    elif is_question:
        intent_type, action_type, risk_level = "question", "answer", "low"
        if target_layer == "unknown":
            target_layer = "brody"
    else:
        # Détection heuristique additionnelle pour questions conversationnelles courantes
        if any(g in normalized for g in ["bonjour", "salut", "hello", "coucou", "qui es-tu", "qui es tu", "qui t'a", "merci"]):
            intent_type, action_type, risk_level = "greeting_or_identity", "answer", "low"
            target_layer = "brody"
        elif any(c in raw_query for c in ["+", "-", "*", "/"]) and any(d.isdigit() for d in raw_query):
            intent_type, action_type, risk_level = "reasoning", "calculate", "low"
            target_layer = "arithmetic"
        else:
            intent_type, action_type, risk_level = "unknown", "guide", "low"

    missing: list[str] = []
    if intent_type == "unknown":
        missing.append("intent")

    return {
        "raw": raw_query,
        "repaired": repaired,
        "normalized": normalized,
        "intent_type": intent_type,
        "target_layer": target_layer,
        "action_type": action_type,
        "risk_level": risk_level,
        "missing": missing,
        "words": list(w_set),
        "followup": followup,
        "structural_intent": structural_intent,
    }


# ── Cartographie canonique des sujets (Sémantique Brody) ───────────────────
_TOPIC_ROUTES: list[tuple[list[str], str, str, str]] = [
    # (triggers, topic, semantic_query, canonical_role)
    (
        [
            "memoire fractale, les 34 arbres", "memoire fractale, 34 arbres",
            "fractale, les 34 arbres", "fractale, 34 arbres",
            "lien entre la memoire fractale", "lien entre memoire fractale",
            "articulation entre la memoire fractale", "articulation memoire fractale",
            "ars/ard et memoire fractale", "routage ars/ard et la memoire fractale",
            "34 arbres et le routage ars/ard", "34 arbres et routage ars/ard",
            "34 arbres et ars/ard", "memoire fractale et ars/ard",
            "34 arbres et le routage ars", "34 arbres et le routage ard",
            "fractale, les 34 arbres et le routage", "fractale, 34 arbres et le routage",
            "fractal memory, the 34 trees", "fractal memory, 34 trees",
            "link between fractal memory", "fractal memory and ars/ard",
            "34 trees and ars/ard", "fractal memory and the 34 trees",
            "role de la memoire fractale", "role de la mémoire fractale",
            "memoire fractale par rapport aux 34 arbres", "mémoire fractale par rapport aux 34 arbres",
            "routage ars/ard dans l'espace 21d", "espace 21d et ars/ard",
        ],
        "MULTICONCEPT_FRACTAL_TREES_ARS",
        "Mémoire fractale 34 Arbres routage ARS ARD articulation multiconcept Monde",
        "COGNITIVE_ARCHITECTURE",
    ),
    (
        [
            "capacite disponible et une capacite reellement executee", "capacite disponible et capacite executee",
            "capacite disponible et une capacite executee", "difference fais-tu entre une capacite disponible",
            "difference fais-tu entre une capacite", "difference entre capacite disponible",
            "distingue une capacite declaree", "distingue une capacite",
            "capacite declaree ou disponible", "capacite disponible et executee",
            "difference entre une capacite disponible", "available is deliberately not a valid capability state",
            "observed_source vs declared_only", "observed_source et declared_only",
            "difference between an available capability", "available capability and an executed capability",
            "declare une capacite executee sans preuve", "déclare une capacité exécutée sans preuve",
            "declarer une capacite executee", "déclarer une capacité exécutée",
            "sans preuve cryptographique dans monde", "sans preuve cryptographique",
            "monde garantit-il la validite d'une capacite", "monde garantit-il la validité d'une capacité",
            "validite d'une capacite executee", "validité d'une capacité exécutée",
            "worldevidencereceipts", "evidence receipt",
            "moteur candidat", "moteur admis", "module candidat", "module admis", "module execute", "module exécuté",
            "composant candidat", "composant admis", "contributeur effectif",
            "active en pre-inference", "activé en pré-inférence", "arbre simplement active", "arbre simplement activé",
            "selection d'un moteur dans monde", "sélection d'un moteur dans monde",
            "souverainete decisionnelle", "souveraineté décisionnelle",
        ],
        "CAPABILITY_GOVERNANCE",
        "WorldCapabilityRegistry capacité disponible déclarée exécutée EvidenceReceipt KX108",
        "CAPABILITY_REGISTRY",
    ),
    (
        [
            "deux souvenirs se contredisent", "souvenirs se contredisent",
            "conflit direct entre deux faits", "conflit de souvenirs",
            "arbitrer sans inventer de verite", "arbitrer sans inventer de vérité",
            "sans inventer de verite", "sans inventer de vérité",
            "souvenirs contradictoires", "faits memorises, quelle regle",
            "faits mémorisés, quelle règle", "non-contradiction p88",
            "regle applique brody pour ne pas arbitrer", "règle applique brody pour ne pas arbitrer",
            "faits opposes", "faits opposés", "faits opposent",
            "deux memoires affirment", "deux mémoires affirment", "memoires affirment des faits opposes",
            "mémoires affirment des faits opposés", "opposite facts", "contradictory facts",
            "two memory sources", "system arbitrate", "ecrase-t-il une memoire", "écrase-t-il une mémoire",
            "contradiction semantique", "contradiction sémantique", "autorite attribuee a une contradiction",
            "autorité attribuée à une contradiction", "contradiction non resolue", "contradiction non résolue",
            "moyenner deux mesures", "choisir la plus recente sans preuve", "choisir la plus récente sans preuve",
            "arbitrer une preuve contradictoire", "accelerateur symbolique", "accélérateur symbolique",
        ],
        "CONTRADICTION_GOVERNANCE",
        "Non-contradiction P88 souvenirs contradictoires fail-closed CONTRADICTION_PRESERVED KX108",
        "EPISTEMIC_GOVERNANCE",
    ),
    (
        [
            "chemin alternatif", "voie alternative", "alternative path", "preuve perdue",
            "preuve rejetee", "preuve rejetée", "contournement gouverne", "contournement gouverné",
            "recherche de chemin alternatif", "chemin alternatif gouverne", "chemin alternatif gouverné",
            "trouve un chemin alternatif", "trouve une alternative", "alternative route",
            "substitution fractale", "chemin de contournement", "alternative governed path",
            "preuve principale est rejetee", "preuve principale est rejetée",
            "autre voie", "autre chemin", "preuve echoue", "preuve échoue", "solution de repli",
            "si une preuve", "proof fails",
            "perd sa preuve", "perdent leur preuve", "preuve expiree", "preuve expirée",
            "trois relations", "accessibilite, coherence et fiabilite", "accessibilité, cohérence et fiabilité",
        ],
        "ALTERNATIVE_GOVERNED_PATH",
        "Recherche chemin alternatif gouverné substitution fractale preuve rejetée Monde",
        "ALTERNATIVE_PATH",
    ),
    (
        [
            "dates sont incompatibles", "rapport date du", "incompatibles. quelle est la contradiction",
            "quelle est la contradiction", "ou est la contradiction", "où est la contradiction",
            "deux dates sont incompatibles", "faits contradictoires", "propositions contradictoires",
            "affirmations incompatibles", "donnees incompatibles", "valeurs incompatibles",
            "conflit entre deux dates", "contradiction entre les deux dates", "ces deux dates",
            "meme evenement ces deux dates", "même événement ces deux dates",
            "y a-t-il une contradiction", "y a t il une contradiction", "se contredisent",
        ],
        "CLAIM_CONTRADICTION_ANALYSIS",
        "Analyse de contradiction de claims et dates incompatibles Lean 4 P88 NonContradiction",
        "CLAIM_CONTRADICTION",
    ),
    (
        [
            "quels moteurs ont contribue a ta reponse precedente", "quels moteurs ont contribué à ta réponse précédente",
            "comment as-tu construit ta derniere reponse", "comment as-tu construit ta dernière réponse",
            "comment as-tu construit cette reponse", "comment as-tu construit cette réponse",
            "quels modules as-tu invoques pour repondre", "quels modules as-tu invoqués pour répondre",
            "which engines contributed to your previous response", "which modules were used for your previous answer",
            "which engines contributed to your previous answer", "how did you build your last response",
            "moteurs ont contribue a la reponse precedente", "moteurs ont contribué à la réponse précédente",
            "quels moteurs ont reellement contribue", "quels moteurs ont réellement contribué",
            "quels moteurs ont contribue", "quels moteurs ont contribué",
            "quels modules ont ete executes", "quels modules ont été exécutés",
            "quels moteurs ont tourne", "quels moteurs ont tourné",
            "quels composants ont contribue", "quels composants ont contribué",
            "qui a contribue", "qui a contribué", "quels composants sont intervenus",
            "quels moteurs ont produit", "quels moteurs as-tu utilises", "quels moteurs as-tu utilisés",
            "que tu viens d'utiliser", "que tu viens de donner",
        ],
        "PRIOR_TURN_INTROSPECTION",
        "Introspection moteurs réponse précédente audit historique session",
        "PRIOR_INTROSPECTION",
    ),
    (
        [
            "moteurs historiques necessaires sont-ils reellement appeles", "moteurs historiques sont-ils reellement appeles",
            "moteurs sont-ils reellement appeles", "moteurs historiques sont-ils appeles",
            "modules natifs sont-ils appeles", "modules sont-ils reellement appeles",
            "modules ont-ils tourne", "peux-tu prouver que les modules natifs ont bien tourne",
            "peux-tu prouver que les modules natifs", "moteurs historiques necessaires sont-ils",
            "ont ete reellement appeles", "ont été réellement appelés",
            "moteurs historiques ont ete reellement appeles", "moteurs historiques ont été réellement appelés",
            "quels moteurs historiques", "quels modules as-tu", "modules as-tu invoques", "modules as-tu invoqués",
            "which native historical engines", "physically executed", "modules invoques sur cpu", "modules invoqués sur cpu",
            "invoques pour repondre", "invoqués pour répondre",
        ],
        "AUDIT_INTROSPECTION",
        "Audit exécution moteurs historiques natifs RouteReceipt trace honnête",
        "AUDIT_INSPECTION",
    ),
    (
        [
            "leurs resultats presentent-ils des contradictions", "leurs résultats présentent-ils des contradictions",
            "leurs resultats contiennent-ils des contradictions", "leurs résultats contiennent-ils des contradictions",
            "y a-t-il des contradictions entre leurs resultats", "y a-t-il des contradictions entre leurs résultats",
            "y a t il des contradictions entre leurs resultats", "y a-t-il une contradiction entre leurs resultats",
            "y a-t-il une contradiction entre leurs résultats", "y a-t-il des contradictions entre",
            "ces moteurs se contredisent-ils", "ces modules se contredisent-ils",
            "do their results contradict each other", "is there any contradiction between their results",
            "any contradiction between their results", "contradictions entre leurs resultats",
            "contradictions entre leurs résultats", "conflit entre leurs resultats",
            "conflit entre leurs résultats",
        ],
        "CROSS_ENGINE_CONTRADICTION",
        "Vérification contradictions moteurs tour précédent P88 NonContradiction",
        "CROSS_CONTRADICTION",
    ),
    (
        [
            "architecture de la passerelle monde", "passerelle monde et ses 4 interfaces",
            "passerelle monde", "mondeworldbridge", "4 interfaces de monde",
        ],
        "MONDE_WORLD_BRIDGE",
        "Passerelle MondeWorldBridge 4 interfaces Python TypeScript Monde",
        "WORLD_BRIDGE",
    ),
    (
        [
            "evidence reasoner valide-t-il", "evidence reasoner", "valide-t-il une regle de causalite",
            "valide-t-il une règle de causalité", "regle de causalite evidence reasoner",
            "règle de causalité evidence reasoner",
        ],
        "EVIDENCE_REASONER_CAUSALITY",
        "Evidence Reasoner validation règle causalité prémisses conclusions",
        "CAUSALITY_REASONING",
    ),
    (
        [
            "leurs resultats sont-ils", "leurs résultats sont-ils",
            "correctement reunis", "correctement réunis",
            "ces modules ont-ils", "ces modules ont ils", "bien transmis leurs resultats", "bien transmis leurs résultats",
            "their results properly", "properly assembled", "assembled into the final response",
            "comment sont-ils reunis", "comment sont-ils réunis", "reunis et expliques", "réunis et expliqués",
        ],
        "MULTITURN_AUDIT_FOLLOWUP",
        "Foundation B reprise conversationnelle anaphores résultats réunis",
        "MULTITURN_FOLLOWUP",
    ),
    (
        ["x108", "kx108", "invariants kx108", "decision_authority", "lyapunov", "fonction de lyapunov", "partitionne", "x_a", "x_h", "x_b"],
        "X108",
        "X108 kernel décision gouvernance lyapunov",
        "GOVERNANCE",
    ),
    (
        [
            "arbres interagissent", "arbres et memoire", "arbres et mémoire", "interaction arbres memoire",
            "interaction arbres mémoire", "34 arbres interagissent", "monde memoriel", "monde mémoriel",
            "arbres avec la memoire", "arbres avec la mémoire", "shazam et memoire", "shazam et mémoire",
            "arbres dans la memoire", "arbres dans la mémoire", "arbres cognitifs et memoire",
            "arbres cognitifs et mémoire", "scanner l'ensemble des 3267", "scanner l'ensemble des 3 267",
            "question temporelle", "arbre de la conscience et l'arbre de la verite", "arbre de la conscience et l'arbre de la vérité",
        ],
        "TREES_MEMORY_INTERACTION",
        "34 Arbres Shazam Cognitif interaction mémoire native memory_world_mapper R^34",
        "COGNITION_MEMORY",
    ),
    (
        ["34 arbres", "34_arbres", "34 trees", "34 cognitive trees", "arbres obsidia", "tree policy"],
        "34_ARBRES",
        "34 arbres tree policy safe blocked",
        "TREE_POLICY",
    ),
    (
        [
            "memoire fractale", "mémoire fractale", "liens structures", "liens structurés",
            "lien relationnel", "liens relationnels", "sept attributs", "7 attributs",
            "attribut evidence", "attributs obligatoires", "oubli actif", "fractal inference",
            "hierarchique sans aplatissement", "aplatir", "hierarchie fractale",
            "hiérarchie fractale", "graphe plat",
        ],
        "FRACTAL_MEMORY",
        "Mémoire fractale 7 attributs FRACTAL_INFERENCE oubli actif sans aplatissement",
        "FRACTAL_COGNITION",
    ),
    (
        [
            "stigmergie", "fourmis et abeilles", "fourmis exploratrices", "abeilles butineuses",
            "reseau de pheromones", "réseau de phéromones", "graphe d'essaim", "graphe d essaim",
            "swarm graph", "swarm memory", "sans recalcul global", "distinct_actor_counts_no_averaging",
            "distinct_actor_counts",
        ],
        "STIGMERGY_SWARM",
        "Stigmergie réseau phéromones swarm fourmis abeilles DISTINCT_ACTOR_COUNTS",
        "SWARM_COGNITION",
    ),
    (
        [
            "os trad et reverse os", "os trad, reverse os", "os trad reverse os", "rapport entre os trad",
            "relation entre os trad", "relation os trad reverse os", "primitives ir", "alphabet ir",
            "ir l2.5", "12 primitives", "interlangage", "transduction reverse", "os4 et os3",
            "primitive cond", "primitive loop", "combien de primitives", "laquelle gere les boucles",
            "laquelle gère les boucles", "interdit a reverse os", "interdit à reverse os",
            "grammatical parser", "intermediate ast", "observed event", "conditional branch",
            "without executing writes",
            "projection finale", "non calculatoire", "lois k0", "passage aller-retour sur les primitives",
            "graphe syntaxique interne", "graphe syntaxique",
        ],
        "OS_TRAD_REVERSE_OS_IR",
        "OS Trad Reverse OS Représentation Intermédiaire IR 12 primitives transduction",
        "INTERLANGUAGE",
    ),
    (
        [
            "retrouve un moteur", "retrouve-t-il un moteur", "retrouve t-il un moteur",
            "selection des moteurs", "sélection des moteurs", "selectionnes-tu tes moteurs", "sélectionnes-tu tes moteurs",
            "demande inconnue", "depasse le premier", "dépasse le premier", "selectionner un moteur",
            "sélectionner un moteur", "choix du moteur", "cascade de moteurs", "worldcapabilityregistry",
            "selection dynamique", "sélection dynamique", "quand une demande depasse", "quand une demande dépasse",
            "script arbitraire", "script non certifie", "script non certifié",
            "observed_source", "declared_only", "condition exacte qwen", "qwen peut-il être consulté",
            "qwen peut-il etre consulte", "repli qwen", "fallback qwen",
            "modele externe qwen", "modèle externe qwen", "qwen est-il autorise", "qwen est-il autorisé",
            "quand qwen", "dans quel cas exact le modele externe qwen", "dans quel cas exact le modèle externe qwen",
            "qwen fallback policy", "repli vers qwen",
            "cascade de quatre niveaux", "quatre niveaux", "modele auxiliaire local", "modèle auxiliaire local",
            "muet par defaut", "muet par défaut", "tensions des balances", "nuage 21d et les tensions",
        ],
        "ENGINE_SELECTION",
        "Sélection moteurs cascade Niveaux 0 1 2 3 WorldCapabilityRegistry ARS",
        "ORCHESTRATION_CASCADE",
    ),
    (
        [
            "different d'un llm", "différent d'un llm", "differes-tu d'un llm", "diffères-tu d'un llm",
            "differes tu d'un llm", "diffères tu d'un llm", "difference avec un llm", "différence avec un llm",
            "pourquoi brody est-il different", "pourquoi brody est-il différent", "versus llm", "vs llm",
            "llm traditionnel", "pourquoi es-tu different", "pourquoi es-tu différent", "pas un llm",
            "en quoi differes-tu", "en quoi diffères-tu", "en quoi differe brody", "en quoi diffère brody",
            "fast path",
        ],
        "BRODY_VS_LLM",
        "Brody différence LLM neuro-symbolique KX108 déterministe CPU",
        "ARCHITECTURE",
    ),
    (
        ["bonjour", "salut", "hello", "qui es-tu", "qui es tu", "ton role", "ton statut", "qui est brody", "projet obsidia", "obsidia brody"],
        "OBSIDIA_BRODY_ROLE",
        "Obsidia Brody X108 mémoire gouvernance",
        "IDENTITY",
    ),
    (
        ["createur", "créateur", "qui t'a cree", "qui t'a créé", "inventeur"],
        "CREATOR_CONTEXT",
        "Brody créateur cadre X108",
        "CREATOR",
    ),
    (
        ["etat actuel", "état actuel", "statut actuel", "ou on en est", "où on en est", "recap"],
        "CURRENT_STATE",
        "Brody Obsidia etat actuel",
        "STATUS",
    ),
    (
        ["memoire", "mémoire", "souviens", "registre", "rappel", "corpus"],
        "MEMORY_QUERY",
        "Brody mémoire candidate pipeline",
        "MEMORY",
    ),
]


def _is_alternative_memory_route_intent(normalized: str) -> bool:
    """Détecte par analyse morphosyntaxique SENS + traits sémantiques une demande de route mémorielle alternative."""
    tokens = set(re.findall(r"[a-z0-9_]+", normalized))
    lemmas: set[str] = set()
    try:
        from brody.linguistic import parse_utterance
        frame = parse_utterance(normalized, language="fr")
        for tok in (frame.structural_analysis or {}).get("tokens", []):
            for ana in tok.get("nature_analyses") or []:
                lem = fold_accents(str(ana.get("lemma") or "")).lower()
                if lem:
                    lemmas.add(lem)
    except Exception:
        pass
    vocab = tokens | lemmas

    has_proof_or_memory = bool(vocab & {"preuve", "preuves", "proof", "attestation", "ancrage", "evidence", "justificatif", "souvenir", "souvenirs", "memoire", "memoriel", "memoriels", "memorielle", "memorielles", "memory"})
    has_loss_or_failure = bool(vocab & {"perd", "perds", "perdu", "perdue", "perdre", "perte", "manque", "manquer", "manquant", "prive", "privee", "prives", "depourvu", "depourvue", "invalide", "invalidee", "rejet", "rejete", "rejetee", "echoue", "echec", "disparait", "disparu", "efface", "effacee", "casse", "cassee", "douteux", "douteuse", "aucune", "sans", "plus", "fail", "fails", "lost", "missing"})
    has_alt_relation = bool(vocab & {"autre", "autres", "alternatif", "alternative", "alternatives", "restant", "restante", "restantes", "repli", "secondaire", "secondaires", "indirect", "indirecte", "indirectes", "suivant", "suivante", "different", "differents", "deux", "plusieurs", "multiples", "possibles", "fractal", "fractale", "fractales", "other", "remaining"}) and bool(vocab & {"relation", "relations", "chemin", "chemins", "voie", "voies", "route", "routes", "piste", "pistes", "lien", "liens", "liaison", "liaisons", "trajet", "trajets", "branche", "branches", "graphe", "graphes", "arete", "aretes", "noeud", "noeuds", "path", "paths"})
    has_reliability = bool(vocab & {"fiable", "fiabilite", "confiance", "solidite", "tracabilite", "reliable", "reliability", "valide", "verifie", "verifier", "confirme", "prouve", "maintiens", "maintenir", "exploitable", "incertain", "incertaine", "certain", "certaine", "admissible", "recevable"}) and bool(vocab & {"souvenir", "souvenirs", "memoire", "memory", "relation", "relations", "chemin", "chemins", "lien", "liens", "liaison", "trajet", "graphe"})

    return (has_proof_or_memory and has_loss_or_failure and (has_alt_relation or has_reliability)) or (has_alt_relation and has_reliability)


def match_canonical_topic(normalized: str) -> Optional[tuple[str, str, str]]:
    """Identifie un sujet canonique couvert par le corpus natif sans inférence LLM."""
    if _is_alternative_memory_route_intent(normalized):
        return (
            "ALTERNATIVE_GOVERNED_PATH",
            "Recherche chemin alternatif gouverné substitution fractale preuve rejetée Monde",
            "ALTERNATIVE_PATH",
        )
    for triggers, topic, sem_query, role in _TOPIC_ROUTES:
        for trig in triggers:
            trig_fold = fold_accents(trig)
            if trig_fold in normalized:
                return topic, sem_query, role
    # Délégation au routeur sémantique historique complet (FIVE_OS / Reverse OS, History, Education, Navier-Stokes)
    try:
        from brody.orchestration.semantic_query_router import build_semantic_query
        sem = build_semantic_query(normalized)
        if sem.get("is_canonical") and sem.get("topic"):
            return str(sem["topic"]), str(sem.get("semantic_query") or ""), str(sem.get("matched_trigger") or "SEMANTIC_ROUTER")
    except Exception:
        pass
    return None


def determine_candidate_engines(canonical_topic: Optional[str], target_layer: str, intent_type: str) -> list[str]:
    """Détermine la liste des moteurs candidats adaptés à la requête selon le principe JarJar / Obsidia Pre-Inference."""
    base = ["brody.orchestration.router_core"]
    if canonical_topic == "ALTERNATIVE_GOVERNED_PATH":
        return base + ["brody.monde.world_bridge", "brody.memory.fractal", "brody.reasoning.evidence_reasoner"]
    elif canonical_topic in ("CLAIM_CONTRADICTION_ANALYSIS", "CONTRADICTION_GOVERNANCE"):
        return base + ["brody.reasoning.claim_contradiction_engine", "brody.reasoning.evidence_reasoner"]
    elif canonical_topic in ("PRIOR_TURN_INTROSPECTION", "AUDIT_INTROSPECTION", "MULTITURN_AUDIT_FOLLOWUP"):
        return base + ["brody.context.session_followup", "brody.context.working_state_registry"]
    elif canonical_topic == "CROSS_ENGINE_CONTRADICTION":
        return base + ["brody.context.session_followup", "brody.reasoning.evidence_reasoner"]
    elif canonical_topic == "MULTICONCEPT_FRACTAL_TREES_ARS":
        return base + ["brody.cognition.trees", "brody.cognition.shazam", "brody.memory.fractal", "brody.memory.ars_ard", "brody.monde.world_bridge"]
    elif canonical_topic in ("34_ARBRES", "TREES_MEMORY_INTERACTION"):
        return base + ["brody.cognition.trees", "brody.cognition.shazam"]
    elif target_layer == "arithmetic" or intent_type == "arithmetic":
        return base + ["brody.reasoning.arithmetic_engine", "brody.reasoning.evidence_reasoner"]
    elif target_layer == "linguistic" or intent_type == "linguistic_analysis":
        return base + ["brody.linguistic.sens"]
    elif target_layer == "composition" or intent_type == "editorial_request":
        return base + ["brody.composition.local_response_engine"]
    elif target_layer in ("domain", "obsidure"):
        return base + ["brody.reasoning.governance_evaluator"]
    return base + ["brody.context.capabilities"]


class SemanticRouter:
    """Routeur conversationnel Brody unifié et déterministe."""

    def __init__(self, *, allow_fallback: bool = False) -> None:
        self.allow_fallback = allow_fallback

    def decide_route(
        self,
        raw_query: str,
        *,
        session: Optional[Any] = None,
        memory_index: Optional[dict[str, Any]] = None,
    ) -> RouteDecision:
        """Détermine le niveau d'inférence et la route optimale pour une requête."""
        raw = str(raw_query or "").strip()
        ir = build_ir(raw, session=session)
        gate = evaluate_gates(ir)
        topic_match = match_canonical_topic(ir["normalized"])
        topic_name = topic_match[0] if topic_match else None
        followup = ir.get("followup", {})
        if not topic_name and followup.get("is_followup") and followup.get("followup_type") == "EXPLICIT_KEYWORD" and followup.get("resolved_subject"):
            topic_name = followup.get("resolved_subject")

        norm_q = ir["normalized"]
        if topic_name in (None, "PROOF_QUERY", "MEMORY_QUERY", "MONDE_WORLD_BRIDGE"):
            if any(
                k in norm_q
                for k in (
                    "quel moteur", "quels moteurs", "quel module", "quel composant",
                    "quel verificateur", "lequel de tes moteurs", "selectionnes-tu",
                    "solliciter", "doit etre sollicite", "choisir un moteur",
                    "selectionner un moteur", "vas-tu utiliser",
                )
            ) or ("meilleures preuves" in norm_q and any(w in norm_q for w in ("quel", "pourquoi", "comment", "pour quelle raison"))) or (
                any(w in norm_q for w in ("verificateur", "verificateurs", "capacite", "capacites"))
                and "registre" in norm_q
                and any(w in norm_q for w in ("retenu", "choisi", "selectionn"))
            ):
                topic_name = "ENGINE_SELECTION"
            elif topic_name in (None, "TEMPORAL_CONTEXT") and not re.search(r"\bcan\s+we\s+conclude\s+that\s+some\b|\bdepend\s+du\b|\bconstitue\s+une\s+dependance\b|\bne\s+peut\s+pas\s+fonctionner\b", norm_q):
                from brody.reasoning.claim_contradiction_engine import (
                    extract_candidate_claims_from_text,
                    extract_claim_property_value,
                )
                cand_claims = extract_candidate_claims_from_text(raw)
                extracted_pvs = [extract_claim_property_value(c["statement"]) for c in cand_claims]
                valid_pvs = [pv for pv in extracted_pvs if pv is not None]
                if len(valid_pvs) >= 2 or (
                    len(cand_claims) >= 2
                    and any(w in norm_q for w in ("source", "rapport", "capteur", "journaux", "traces", "affirme", "indique", "dit que", "soutient", "contrad"))
                    and any(w in norm_q for w in ("autre", "deux", "seconde", "deuxieme", "pourtant", "alors que", "tandis que", "au meme instant", "simultanement"))
                ):
                    topic_name = "CLAIM_CONTRADICTION_ANALYSIS"

        cand_engines = determine_candidate_engines(topic_name, ir.get("target_layer", "unknown"), ir.get("intent_type", "unknown"))
        admit_engines = list(cand_engines)

        route_id = f"route_{hashlib.md5(raw.encode('utf-8')).hexdigest()[:10]}"

        # 1. Traitement des gardes strictes (DENY / HOLD) -> Niveau 0
        if gate["verdict"] == GATE_DENY:
            proof = hashlib.sha256(f"DENY:{raw}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type=ir["intent_type"],
                target_layer=ir["target_layer"],
                gate_verdict=GATE_DENY,
                gate_reason=gate["reason"],
                inference_level=LEVEL_0_NO_MODEL,
                route_class=ROUTE_HUMAN_AUTHORITY,
                canonical_topic=topic_name,
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=["brody.orchestration.router_core"],
                admitted_engines=[],
            )

        if gate["verdict"] == GATE_HOLD:
            proof = hashlib.sha256(f"HOLD:{raw}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type=ir["intent_type"],
                target_layer=ir["target_layer"],
                gate_verdict=GATE_HOLD,
                gate_reason=gate["reason"],
                inference_level=LEVEL_0_NO_MODEL,
                route_class=ROUTE_HUMAN_AUTHORITY,
                canonical_topic=topic_name,
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=["brody.orchestration.router_core"],
                admitted_engines=["brody.orchestration.router_core"],
            )

        # 1.0 Résolution de reprise anaphorique et audit de session (Foundation B)
        followup = ir.get("followup", {})
        if followup.get("is_followup"):
            ftype = followup.get("followup_type")
            if ftype == "CROSS_ENGINE_CONTRADICTION":
                proof = hashlib.sha256(f"CROSS_CONTRADICTION:{raw}".encode("utf-8")).hexdigest()
                return RouteDecision(
                    route_id=route_id,
                    raw_query=raw,
                    normalized_query=ir["normalized"],
                    intent_type="reasoning",
                    target_layer="proof",
                    gate_verdict=GATE_ALLOW,
                    gate_reason="Vérification formelle de non-contradiction (P88) entre les résultats des moteurs du tour précédent.",
                    inference_level=LEVEL_1_BRODY_NATIVE,
                    route_class=ROUTE_STACK_NATIVE,
                    canonical_topic="CROSS_ENGINE_CONTRADICTION",
                    solver_hit="CrossEngineContradictionVerifier",
                    decision_authority=DECISION_AUTHORITY,
                    proof_hash=proof,
                    candidate_engines=cand_engines,
                    admitted_engines=admit_engines,
                )
            if ftype == "PRIOR_TURN_INTROSPECTION":
                proof = hashlib.sha256(f"PRIOR_INTROSPECTION:{raw}".encode("utf-8")).hexdigest()
                return RouteDecision(
                    route_id=route_id,
                    raw_query=raw,
                    normalized_query=ir["normalized"],
                    intent_type="audit",
                    target_layer="system",
                    gate_verdict=GATE_ALLOW,
                    gate_reason="Introspection déterministe sur les moteurs ayant contribué à la réponse précédente.",
                    inference_level=LEVEL_1_BRODY_NATIVE,
                    route_class=ROUTE_STACK_NATIVE,
                    canonical_topic="PRIOR_TURN_INTROSPECTION",
                    solver_hit="PriorTurnIntrospectionEngine",
                    decision_authority=DECISION_AUTHORITY,
                    proof_hash=proof,
                    candidate_engines=cand_engines,
                    admitted_engines=admit_engines,
                )
            if ftype == "AUDIT_INTROSPECTION_FOLLOWUP" or (
                ftype in ("ANAPHORA_RESOLVED", "EXPLICIT_KEYWORD")
                and any(w in ir["normalized"] for w in ("resultat", "verifie", "verifier", "moteur", "module", "exact", "correct", "tour"))
                and not any(w in ir["normalized"] for w in ("autre voie", "chemin alternatif", "preuve echoue"))
            ):
                proof = hashlib.sha256(f"FOLLOWUP_AUDIT:{raw}".encode("utf-8")).hexdigest()
                return RouteDecision(
                    route_id=route_id,
                    raw_query=raw,
                    normalized_query=ir["normalized"],
                    intent_type="audit",
                    target_layer="system",
                    gate_verdict=GATE_ALLOW,
                    gate_reason="Reprise anaphorique sur l'exécution et la réunion des modules du tour précédent.",
                    inference_level=LEVEL_1_BRODY_NATIVE,
                    route_class=ROUTE_STACK_NATIVE,
                    canonical_topic="MULTITURN_AUDIT_FOLLOWUP",
                    solver_hit="SessionFollowupResolver",
                    decision_authority=DECISION_AUTHORITY,
                    proof_hash=proof,
                    candidate_engines=cand_engines,
                    admitted_engines=admit_engines,
                )

        # 1.1 Détection linguistique native prioritaire sur Studio et X108
        if ir.get("intent_type") == "linguistic_analysis" or ir.get("target_layer") == "linguistic":
            proof = hashlib.sha256(f"LINGUISTIC:{raw}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type="linguistic_analysis",
                target_layer="linguistic",
                gate_verdict=GATE_ALLOW,
                gate_reason="Analyse grammaticale et syntaxique résolue par le moteur natif SENS.",
                inference_level=LEVEL_1_BRODY_NATIVE,
                route_class=ROUTE_STACK_NATIVE,
                canonical_topic="LINGUISTIC_ANALYSIS",
                solver_hit="NativeGrammarParser",
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=cand_engines,
                admitted_engines=admit_engines,
            )

        # 2. Détection de solveurs locaux fermés (Arithmétique exacte directe ou textuelle, Lot 4) -> Niveau 1
        from brody.reasoning.arithmetic_engine import find_embedded_arithmetic_expression
        embedded_math = find_embedded_arithmetic_expression(raw)
        if embedded_math:
            proof = hashlib.sha256(f"SOLVER_ARITH:{embedded_math['expression']}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type="reasoning",
                target_layer="arithmetic",
                gate_verdict=GATE_ALLOW,
                gate_reason="Calcul arithmétique exact ou problème textuel résolu par solveur déterministe.",
                inference_level=LEVEL_1_BRODY_NATIVE,
                route_class=ROUTE_STACK_NATIVE,
                canonical_topic="ARITHMETIC",
                solver_hit="DeterministicArithmeticEngine",
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=cand_engines,
                admitted_engines=admit_engines,
            )

        # 3. Détection de rédaction éditoriale Studio E11 (Lot 5) -> Niveau 1
        from brody.composition import recognize_native_editorial_request
        editorial_intent = recognize_native_editorial_request(raw)
        if editorial_intent:
            proof = hashlib.sha256(f"EDITORIAL:{raw}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type="editorial_request",
                target_layer="composition",
                gate_verdict=GATE_ALLOW,
                gate_reason="Intention éditoriale reconnue : composition native Studio E11.",
                inference_level=LEVEL_1_BRODY_NATIVE,
                route_class=ROUTE_STACK_NATIVE,
                canonical_topic="EDITORIAL_STUDIO_E11",
                solver_hit="StudioEditorialEngine",
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=cand_engines,
                admitted_engines=admit_engines,
            )

        # 4. Clarification si intention ambiguë et pas de sujet canonique
        if gate["verdict"] == GATE_CLARIFY:
            if topic_name:
                # Le sujet canonique résout l'ambiguïté sans inférence
                proof = hashlib.sha256(f"CANONICAL_RESOLVED:{topic_name}".encode("utf-8")).hexdigest()
                return RouteDecision(
                    route_id=route_id,
                    raw_query=raw,
                    normalized_query=ir["normalized"],
                    intent_type="question",
                    target_layer="memory",
                    gate_verdict=GATE_ALLOW,
                    gate_reason=f"Ambiguïté résolue par le sujet canonique '{topic_name}'.",
                    inference_level=LEVEL_2_MEMORY_LOOKUP,
                    route_class=ROUTE_STACK_NATIVE,
                    canonical_topic=topic_name,
                    decision_authority=DECISION_AUTHORITY,
                    proof_hash=proof,
                    candidate_engines=cand_engines,
                    admitted_engines=admit_engines,
                )
            proof = hashlib.sha256(f"CLARIFY:{raw}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type=ir["intent_type"],
                target_layer=ir["target_layer"],
                gate_verdict=GATE_CLARIFY,
                gate_reason=gate["reason"],
                inference_level=LEVEL_0_NO_MODEL,
                route_class=ROUTE_UNKNOWN,
                canonical_topic=None,
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=cand_engines,
                admitted_engines=admit_engines,
            )

        # 5. Sujets canoniques de statut ou mémoire -> Niveau 1 ou 2
        if topic_name in (
            "OBSIDIA_BRODY_ROLE", "CREATOR_CONTEXT", "CURRENT_STATE", "X108",
            "MULTICONCEPT_FRACTAL_TREES_ARS", "CAPABILITY_GOVERNANCE",
            "CONTRADICTION_GOVERNANCE", "AUDIT_INTROSPECTION", "TREES_MEMORY_INTERACTION",
            "MONDE_WORLD_BRIDGE", "EVIDENCE_REASONER_CAUSALITY", "ENGINE_SELECTION",
            "MULTITURN_AUDIT_FOLLOWUP", "PRIOR_TURN_INTROSPECTION", "CROSS_ENGINE_CONTRADICTION",
            "ALTERNATIVE_GOVERNED_PATH", "CLAIM_CONTRADICTION_ANALYSIS",
        ):
            proof = hashlib.sha256(f"CANONICAL_TOPIC:{topic_name}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type=ir["intent_type"],
                target_layer="brody",
                gate_verdict=GATE_ALLOW,
                gate_reason=f"Sujet canonique '{topic_name}' traité par la mémoire et le registre local.",
                inference_level=LEVEL_1_BRODY_NATIVE,
                route_class=ROUTE_STACK_NATIVE,
                canonical_topic=topic_name,
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=cand_engines,
                admitted_engines=admit_engines,
            )

        # 6. Requêtes conversationnelles générales
        # Si le fallback est permis et que la requête exige un modèle externe non couvert
        if self.allow_fallback and ir["target_layer"] == "world_remote":
            proof = hashlib.sha256(f"FALLBACK_QWEN:{raw}".encode("utf-8")).hexdigest()
            return RouteDecision(
                route_id=route_id,
                raw_query=raw,
                normalized_query=ir["normalized"],
                intent_type=ir["intent_type"],
                target_layer=ir["target_layer"],
                gate_verdict=GATE_ALLOW,
                gate_reason="Escalade consultative gouvernée autorisée vers modèle local.",
                inference_level=LEVEL_3_GOVERNED_FALLBACK,
                route_class=ROUTE_LLM_LANGUAGE,
                canonical_topic=topic_name,
                selected_model="qwen_local_consultative",
                decision_authority=DECISION_AUTHORITY,
                proof_hash=proof,
                candidate_engines=cand_engines,
                admitted_engines=admit_engines,
            )

        # Route par défaut : moteur natif Brody (Niveau 1)
        proof = hashlib.sha256(f"NATIVE_PIPELINE:{raw}".encode("utf-8")).hexdigest()
        return RouteDecision(
            route_id=route_id,
            raw_query=raw,
            normalized_query=ir["normalized"],
            intent_type=ir["intent_type"],
            target_layer=ir["target_layer"],
            gate_verdict=GATE_ALLOW,
            gate_reason="Traitement par le pipeline cognitif natif Brody.",
            inference_level=LEVEL_1_BRODY_NATIVE,
            route_class=ROUTE_STACK_NATIVE,
            canonical_topic=topic_name,
            decision_authority=DECISION_AUTHORITY,
            proof_hash=proof,
            candidate_engines=cand_engines,
            admitted_engines=admit_engines,
        )
