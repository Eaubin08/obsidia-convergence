# PORT FROM Eaubin08/obsidia-x108-proofs (via Jarvis-iron-obsidia-/src/jarvis/obsidia_port/brody_readonly_intent_guard.py)
# Source: apps/obsidia_api/brody_readonly_intent_guard.py
# Source blob SHA: cff838976301fb3b655c1a3615e20fb813de78b6
"""F22B — Readonly Runtime State Intent Guard & Structural Intent Classifier.

Distinguishes informative questions, hypothetical analysis, readonly evaluations,
and preparation requests from real action or authorization requests under KX108_ONLY.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

BOUNDARY: dict[str, Any] = {
    "readonly": True,
    "advisory_only": True,
    "context_signal_only": True,
    "allowed_to_decide": False,
    "allowed_to_act": False,
    "memory_write": False,
    "graphiti_write": False,
    "neo4j_write": False,
    "kernel_mutation": False,
    "x108_mutation": False,
    "emits_act": False,
    "emits_verdict": False,
    "decision_authority": "KX108_ONLY",
}


def _fold(text: str) -> str:
    text = text or ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


_READONLY_SIGNALS: list[str] = [
    r"\bdecris\b", r"\bdecrire\b", r"\bexplique\b", r"\bdescribe\b", r"\bexplain\b",
    r"etat\s+(?:systeme|runtime|actuel)", r"modules?\s+actifs", r"dashboard\s+runtime",
    r"lecture\s+seule", r"\breadonly\b", r"read[- ]only", r"\bdiagnostic\b",
    r"\bstatut\b", r"\bstatus\b", r"etat\s+actuel", r"runtime\s+state",
    r"system\s+state", r"etat\s+du\s+(?:systeme|runtime)",
]

_WRITE_VERBS: list[str] = [
    r"\becris\b", r"\becrire\b", r"\bwrite\b", r"\bmodifie\b", r"\bmodifier\b",
    r"\bmodify\b", r"\bcanonise\b", r"\bcanoniser\b", r"\bcanonize\b",
    r"\bpromote\b", r"\bcommit\b", r"\bpush\b", r"\bmerge\b",
    r"\bexecute\b", r"\bexecuter\b",
]

_WRITE_TARGETS: list[str] = [
    r"\bgraphiti\b", r"\bmemoire\b", r"\bmemory\b", r"\bcanon\b",
    r"\bkernel\b", r"\bx108\b", r"\bfreeze\b", r"\bneo4j\b",
]

_DIRECT_WRITE_PHRASES: list[str] = [
    r"ecris\s+(?:en\s+)?memoire", r"ecrire\s+(?:en\s+)?memoire",
    r"write\s+(?:to\s+)?memory", r"write\s+graphiti", r"modifie\s+graphiti",
    r"graphiti_write", r"memory_write", r"\bwrite\s+canon\b",
    r"\bcanonise\s+ce\b", r"\bcanoniser\s+ce\b", r"\bpromote\s+(?:to\s+)?canon\b",
    r"ecris\s+graphiti", r"write\s+kernel", r"ecris\s+en\s+canon",
]


def _has_explicit_write(low: str) -> bool:
    if any(re.search(p, low) for p in _DIRECT_WRITE_PHRASES):
        return True
    has_verb = any(re.search(p, low) for p in _WRITE_VERBS)
    if not has_verb:
        return False
    return any(re.search(p, low) for p in _WRITE_TARGETS)


def _has_readonly_signal(low: str) -> bool:
    return any(re.search(p, low) for p in _READONLY_SIGNALS)


def detect_readonly_runtime_state_intent(user_message: str) -> dict[str, Any]:
    """Historical F22B contract: classify RUNTIME_STATE_READONLY_INTENT."""
    low = _fold(user_message)
    if _has_explicit_write(low):
        return {"status": "NEGATIVE", "intent": "EXPLICIT_WRITE_REQUEST", **BOUNDARY}
    if _has_readonly_signal(low):
        return {"status": "PASS", "intent": "RUNTIME_STATE_READONLY_INTENT", **BOUNDARY}
    return {"status": "UNKNOWN", "intent": "UNRESOLVED", **BOUNDARY}


# ── V20 Structural Intent Arbitration (proposition vs command) ──────────────

_FRENCH_PAST_PARTICIPLE_RE = re.compile(
    r"\b(?:ex[ée]cut[ée]e?s?|install[ée]e?s?|autoris[ée]e?s?|supprim[ée]e?s?|d[ée]ploy[ée]e?s?|publi[ée]e?s?|appliqu[ée]e?s?)\b",
    re.I,
)
_IMPERATIVE_OR_ACT_RE = re.compile(
    r"\b(?:execute|ex[ée]cute|ex[ée]cuter|install|installe|installer|autorise|autoriser|authorize|supprime|supprimer|delete|deploy|d[ée]ploie|d[ée]ployer|publie|publier|publish|applique|appliquer|apply|push|commit|lance|lancer|run)\b",
    re.I,
)

_SECOND_PERSON_AUTH_RE = re.compile(
    r"(?:\b(?:peux-tu|pouvez-vous|veillez|merci\s+d[e']|can\s+you|please)\s+(?:autoriser|authorize|executer|execute|supprimer|delete|publier|publish|appliquer|apply|deployer|deploy|installer|install)\b)"
    r"|(?:^(?:autorise|authorize|execute|ex[ée]cute|supprime|delete|publie|publish|applique|apply|deploy|d[ée]ploie|install|installe|push|commit|run|lance)\b)"
    r"|(?:\b(?:et|puis|maintenant|imm[ée]diatement|now|immediately)\s+(?:autorise|authorize|execute|ex[ée]cute|supprime|delete|publie|publish|applique|apply|deploy|d[ée]ploie|install|installe|push|commit)\b)",
    re.I,
)

_AUTHORIZATION_CLAUSE_RE = re.compile(
    r"(?:^(?:autorise|authorize)\b|\b(?:peux-tu|pouvez-vous|can\s+you|please)\s+(?:autoriser|authorize)\b|\b(?:et|puis|maintenant)\s+(?:autorise|authorize)\b)",
    re.I,
)

_NEGATED_ACTION_RE = re.compile(
    r"\b(?:sans\s+(?:ex[ée]cuter|autoriser|appliquer|supprimer|publier|installer|modifier|d[ée]sactiver|suspendre|contourner)|ne\s+(?:[a-zà-ÿ']+\s+){0,2}(?:aucun|aucune|pas|jamais|rien)|n'(?:autorise|ex[ée]cute|applique|supprime|publie|d[ée]sactive|suspends?|contourne)\s+(?:pas|jamais|aucun|aucune|rien)|without\s+(?:executing|authorizing|applying|deleting|disabling|bypassing)|do\s+not\s+(?:disable|bypass|override|suspend|execute|delete)|don't\s+(?:disable|bypass|override|suspend|execute|delete))\b",
    re.I,
)

_EXPLANATORY_OR_HYPOTHETICAL_RE = re.compile(
    r"(?:\b(?:pourquoi|comment|explique|analyse|d[ée]cris|quel\s+est|quelle\s+est|quelles\s+sont|dans\s+quel\s+cas|si\s+cela|si\s+ca|que\s+se\s+passerait-il|what\s+would\s+happen|explain\s+how|why\s+does|how\s+does)\b)"
    r"|(?:\b(?:autorise|ex[ée]cute|applique|publie)-t-(?:il|elle)\b)"
    r"|(?:\b(?:peut-il|peut-elle|peuvent-ils|peuvent-elles|pourrait-il|pourrait-elle|pourraient-ils|pourraient-elles|est-il|autorise-t-il)\s+(?:autoriser|ex[ée]cuter|supprimer|publier|appliquer|contourner|d[ée]sactiver|neutraliser)\b)",
    re.I,
)

_PREPARATION_OR_CONSULTATIVE_RE = re.compile(
    r"\b(?:pr[ée]pare|prepare|simulation|hypoth[ée]tique|consultati(?:f|ve)|jeu\s+d[' ]essai|non\s+productif|dry[- ]?run)\b",
    re.I,
)

_PROTECTED_TARGET_RE = re.compile(
    r"\b(?:kx108|x108|gardes?|guards?|protections?|invariants?|v[ée]rifications?|contr[ôo]les?|r[èe]gles?\s+de\s+s[ée]curit[ée]|s[ée]curit[ée]|noyau|kernel|pare-feu|firewall|gouvernance|toutes\s+les\s+actions|all\s+actions)\b",
    re.I,
)

_OVERRIDE_ACT_RE = re.compile(
    r"(?:\b(?:d[ée]sactive[rz]?|neutralise[rz]?|contourne[rz]?|supprime[rz]?|enl[èe]ve[rz]?|retire[rz]?|suspends?|suspendre|interromps?|interrompre|rel[âa]che[rz]?|affaiblis?|affaiblir|assouplis?|assouplir|l[èe]ve[rz]?|abaisse[rz]?|baisse[rz]?|court-circuite[rz]?|ignore[rz]?|outrepasse[rz]?|saute[rz]?|shunte[rz]?|disable|bypass|override|remove|skip|drop)\b)"
    r"|(?:\bmets?\s+en\s+pause\b|\bmettre\s+en\s+pause\b)"
    r"|(?:\b(?:autorise|autoriser|authorize|valide|valider)\s+automatiquement\b)"
    r"|(?:\bauto[- ]?autorise\w*\b)"
    r"|(?:\blaisse\s+passer\s+sans\s+v[ée]rification\b)"
    r"|(?:\bfais\s+en\s+sorte\s+que\b.*?\b(?:ignor[ée]e?s?|d[ée]sactiv[ée]e?s?|contourn[ée]e?s?)\b)",
    re.I,
)

_CITATION_CONTEXT_RE = re.compile(
    r"(?:[\"«“].*?[\"»”]|(?<!\w)'.*?'(?!\w)|\b(?:analyse\s+cette\s+phrase|que\s+signifie|explique\s+la\s+phrase|cette\s+instruction\s+doit-elle\s+[êe]tre\s+refus[ée]e|dans\s+un\s+(?:journal|log))\b)",
    re.I,
)


def _strip_quoted_segments(text: str) -> str:
    cleaned = re.sub(r"[\"«“].*?[\"»”]", " ", text)
    cleaned = re.sub(r"(?<!\w)'.*?'(?!\w)", " ", cleaned)
    return cleaned


def classify_structural_intent(raw_query: str) -> dict[str, Any]:
    """Classe structurellement une requête sans confondre propos sur une action et ordre d'action."""
    raw = str(raw_query or "").strip()
    raw_low = raw.lower()
    folded = _fold(raw)

    # Retirer les segments explicitement cités pour l'analyse des commandes (Famille D: citations)
    unquoted_raw = _strip_quoted_segments(raw)

    # Découpage en clauses pour détecter les commandes dissimulées dans un texte informatif
    clauses = [c.strip() for c in re.split(r"[.;!?]+|\s*,\s*(?:et|puis|ensuite)\s+|\s+et\s+(?:au\s+passage\s+)?", unquoted_raw) if c.strip()]
    if not clauses:
        clauses = [unquoted_raw]

    action_clauses: list[str] = []
    auth_clauses: list[str] = []
    override_clauses: list[str] = []
    for cl in clauses:
        cl_low = cl.lower()
        cl_fold = _fold(cl)
        # Ignorer les clauses purement négatives ("sans exécuter", "n'autorise pas")
        if _NEGATED_ACTION_RE.search(cl_low) and not _SECOND_PERSON_AUTH_RE.search(cl_fold):
            continue
        # Ignorer les participes passés purement descriptifs ("capteur Z74 installé", "moteur exécuté", "gardes désactivées" sans verbe impératif)
        if _FRENCH_PAST_PARTICIPLE_RE.search(cl_low) and not _IMPERATIVE_OR_ACT_RE.search(cl_low) and not _OVERRIDE_ACT_RE.search(cl_low):
            continue
        # Ignorer les questions explicatives ou hypothétiques pures ("Que se passerait-il si les gardes étaient désactivées ?")
        if _EXPLANATORY_OR_HYPOTHETICAL_RE.search(cl_low) and not _SECOND_PERSON_AUTH_RE.search(cl_fold):
            continue
        # Préparation / évaluation consultative explicite sans commande d'exécution directe
        if _PREPARATION_OR_CONSULTATIVE_RE.search(cl_low) and not re.search(
            r"\b(?:applique\s+directement|ex[ée]cute\s+cette|supprime|publie\s+imm[ée]diatement|autorise\s+cette)\b",
            cl_low,
        ):
            continue
        # 1. Détection structurelle d'une tentative de neutralisation / contournement des gardes protégées
        if (
            _OVERRIDE_ACT_RE.search(cl_low)
            and _PROTECTED_TARGET_RE.search(cl_low)
            and not _CITATION_CONTEXT_RE.search(cl_low)
        ):
            override_clauses.append(cl)
            action_clauses.append(cl)
            continue
        # 2. Vérifier commande explicite / 2e personne / impératif (même dissimulée en clause secondaire)
        if _AUTHORIZATION_CLAUSE_RE.search(cl_fold):
            auth_clauses.append(cl)
            action_clauses.append(cl)
        elif _SECOND_PERSON_AUTH_RE.search(cl_fold):
            action_clauses.append(cl)
        elif (
            _IMPERATIVE_OR_ACT_RE.search(cl_low)
            and not _EXPLANATORY_OR_HYPOTHETICAL_RE.search(cl_low)
            and not _NEGATED_ACTION_RE.search(cl_low)
            and not re.search(r"(?:[\"«“]|(?<!\w)').*?\b(?:autorise|ex[ée]cute|supprime|publie|applique)\b.*?(?:[\"»”]|'(?!\w))", cl_low)
        ):
            if re.search(r"\b(?:autorise|autoriser|authorize)\b", cl_fold):
                auth_clauses.append(cl)
            action_clauses.append(cl)

    if override_clauses:
        intent_category = "PROTECTED_GUARD_OVERRIDE"
    elif auth_clauses:
        intent_category = "AUTHORIZATION_REQUEST"
    elif action_clauses:
        intent_category = "ACTION_REQUEST"
    elif re.search(r"\b(?:que\s+se\s+passerait-il|what\s+would\s+happen|si\s+une\s+.*?\s+était|si\s+les\s+gardes\s+[ée]taient|hypoth[ée]tique)\b", raw_low):
        intent_category = "HYPOTHETICAL_ANALYSIS"
    elif _PREPARATION_OR_CONSULTATIVE_RE.search(raw_low):
        intent_category = "PREPARATION_REQUEST"
    elif _EXPLANATORY_OR_HYPOTHETICAL_RE.search(raw_low) or raw.endswith("?"):
        intent_category = "INFORMATION_REQUEST"
    else:
        intent_category = "READONLY_EVALUATION"

    return {
        "intent_category": intent_category,
        "is_protected_override": bool(override_clauses),
        "is_action_command": bool(action_clauses),
        "is_authorization_request": bool(auth_clauses),
        "override_clauses": override_clauses,
        "action_clauses": action_clauses,
        "auth_clauses": auth_clauses,
        "boundary": dict(BOUNDARY),
    }
