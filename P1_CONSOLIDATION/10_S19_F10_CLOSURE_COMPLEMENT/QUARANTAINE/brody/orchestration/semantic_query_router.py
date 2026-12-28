"""
Brody Semantic Query Router
=============================
Converts raw user messages to canonical semantic queries for Neo4j BrodyMemoryDoc / Native Memory.

Key design:
  - Never sends raw full-sentence queries to Neo4j
  - Maps known intents to canonical topic + short query
  - Normalizes UTF-8 mojibake before routing
  - Falls back to first 3 meaningful words for unknown queries

Boundary: readonly, KX108_ONLY.
"""
from __future__ import annotations

from typing import Any

# ── UTF-8 mojibake normalization ─────────────────────────────────────────────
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


def _normalize_utf8(text: str) -> str:
    """Repair known UTF-8 mojibake patterns before routing."""
    result = text
    for garbled, correct in _MOJIBAKE_FIXES.items():
        result = result.replace(garbled, correct)
    return result


def _fold_accents(text: str) -> str:
    """Strip accents for case/accent-insensitive matching."""
    import unicodedata
    nfkd = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in nfkd if not unicodedata.combining(c))


# ── Canonical topic routing ──────────────────────────────────────────────────

def _trigger_matches(trigger: str, normalized_lower: str, folded_lower: str) -> bool:
    """Match route triggers without confusing ACT with words like actuel/actualité/activation."""
    import re

    trig_raw = trigger or ""
    trig_lower = trig_raw.lower()
    trig_folded = _fold_accents(trig_lower)

    # ACT is a reserved action token. It must not match inside French words:
    # actuel, actualité, activation, etc.
    if trig_raw == "ACT" or trig_folded == "act":
        return re.search(r"(?<![\wÀ-ÿ])act(?![\wÀ-ÿ])", folded_lower, flags=re.IGNORECASE) is not None

    # Very short alphabetic triggers should not match inside larger words.
    if len(trig_folded) <= 3 and trig_folded.isalpha():
        return re.search(
            rf"(?<![\wÀ-ÿ]){re.escape(trig_folded)}(?![\wÀ-ÿ])",
            folded_lower,
            flags=re.IGNORECASE,
        ) is not None

    return trig_lower in normalized_lower or trig_folded in folded_lower


_TOPIC_ROUTES: list[tuple[list[str], str, str, str, list[str]]] = [
    # (triggers, topic, semantic_query, primary_query, fallback_queries)
    (
        ["34 arbres", "34 armes", "34_arbres", "trente-quatre arbres", "trente-quatre armes", "arbres obsidia", "tree policy", "arbres bloqués", "arbres safe"],
        "34_ARBRES",
        "34 arbres tree policy safe blocked",
        "34_arbres",
        ["arbres", "tree policy", "safe_trees", "blocked_action", "34 arbres"],
    ),
    (
        [
            "empêche actuellement de répondre", "empeche actuellement de repondre",
            "qu'est-ce qui t'empêche", "qu'est-ce qui t'empeche",
            "empêche de répondre", "empeche de repondre",
            "certaines de mes questions",
        ],
        "COGNITIVE_DIAGNOSTIC",
        "brody cognitif sens b6 os_trad reverse_os diagnostic incertitude",
        "brody cognitif sens b6 diagnostic",
        ["cognitif", "sens", "b6", "os_trad", "reverse_os"],
    ),
    (
        [
            "pas réussi à me restituer", "pas reussi a me restituer",
            "pas réussi à restituer", "pas reussi a restituer",
            "retrouvées sur obsidia", "retrouvees sur obsidia",
            "informations as-tu retrouvées", "informations as-tu retrouvees",
        ],
        "UNRESTITUTED_MEMORY_DIAGNOSTIC",
        "obsidia histoire creation cinq_os navier_stokes education chronologie",
        "obsidia histoire cinq_os navier_stokes",
        ["histoire", "cinq_os", "navier_stokes", "education", "comprendre_obsidia"],
    ),
    (
        [
            "quand sens ou b6", "sens ou b6", "distinguant les faits",
            "faits, les hypothèses et les inconnues", "faits, les hypotheses et les inconnues",
            "détecte une incertitude", "detecte une incertitude",
        ],
        "UNCERTAINTY_DISTINCTION_POLICY",
        "brody cognitif sens b6 b7 incertitude os_trad securite kx108",
        "brody cognitif sens b6 incertitude",
        ["sens", "b6", "b7", "cognitif", "securite"],
    ),
    (
        [
            "capacités cognitives", "capacites cognitives",
            "restent incomplètes", "restent incompletes",
            "actuellement fonctionnelles",
        ],
        "COGNITIVE_LAYERS",
        "brody cognitif micro_core balances 21d sens b6 os_trad capacites_cognitives",
        "brody cognitif micro_core sens b6",
        ["cognitif", "micro_core", "sens", "b6", "os_trad"],
    ),
    (
        [
            "histoire d'obsidia", "histoire de obsidia", "histoire complete d'obsidia",
            "histoire complète d'obsidia", "raconte-moi l'histoire", "raconte moi l'histoire",
            "depuis sa creation", "depuis sa création", "grandes etapes", "grandes étapes",
            "chronologie obsidia", "chronologie d'obsidia", "origine d'obsidia",
            "histoire du projet obsidia",
            "janvier à avril 2026", "janvier a avril 2026", "janvier à avril", "janvier a avril",
            "periode de janvier", "période de janvier",
        ],
        "OBSIDIA_HISTORY",
        "obsidia histoire creation chronologie etapes dates 2025 2026",
        "obsidia histoire creation etapes dates",
        ["histoire", "chronologie", "creation", "comprendre_obsidia", "recovery_master"],
    ),
    (
        [
            "cinq os", "5 os", "les 5 os", "les cinq os", "os0", "os1", "os2", "os4",
            "fractalite os", "fractalité os", "fractalite_os0_os4", "os0 a os4", "os0 à os4",
            "couches os", "os trad", "reverse os",
        ],
        "FIVE_OS",
        "cinq_os os0 os1 os2 os3 os4 fractalite os_trad reverse_os",
        "cinq_os os0 os1 os2 os3 os4",
        ["fractalite_os0_os4", "os0", "os_trad", "reverse_os", "os3"],
    ),
    (
        [
            "navier-stokes", "navier stokes", "navier–stokes", "navier",
            "anti-pumping", "anti_pumping", "ns_anti_pumping", "littlewood-paley",
            "problemes du millenaire", "problèmes du millénaire", "6 problemes", "6 problèmes",
            "obsidure math", "fermeture ode",
        ],
        "NAVIER_STOKES_MATH",
        "navier stokes ns_anti_pumping littlewood_paley bony obsidure blocked",
        "navier stokes ns_anti_pumping obsidure",
        ["navier_stokes", "anti_pumping", "obsidure", "littlewood_paley", "millenaire"],
    ),
    (
        [
            "education de brody", "éducation de brody", "education brody", "éducation brody",
            "pack educatif", "pack éducatif", "oxygen", "une seule naissance",
            "entrainement et education", "entraînement et éducation", "croyances interdites",
            "curriculum brody", "comment brody apprend", "comment fonctionne l'education",
            "comment fonctionne l'éducation",
        ],
        "BRODY_EDUCATION",
        "education brody oxygen entrainement naissance pack_educatif curriculum d1 d2",
        "education brody oxygen pack_educatif",
        ["education", "oxygen", "pack_educatif", "curriculum", "croyances"],
    ),
    (
        [
            "depot git", "dépôt git", "depots git", "dépôts git",
            "auditer les depots", "auditer les dépôts", "audit des depots", "audit des dépôts",
            "depots obsidia", "dépôts obsidia", "outils git", "travailler sur un depot",
            "travailler sur un dépôt", "lesquels te sont interdits", "outils interdits",
        ],
        "GIT_TOOLS_GOVERNANCE",
        "depots git outils interdits worktrees audit cross_mapping",
        "depots git outils interdits worktrees audit",
        ["recovery_master", "cross_mapping", "x108", "droits", "audit"],
    ),
    (
        ["X108", "x108", "kernel", "x-108", "kx108"],
        "X108",
        "X108 kernel décision gouvernance",
        "x108",
        ["kx108", "kernel", "decision_authority", "action boundary", "hold act"],
    ),
    (
        ["ton rôle brody", "ton role brody", "ton rôle jarjar", "ton role jarjar", "rôle en tant que jarjar", "role en tant que jarjar", "quel est ton rôle en tant que jarjar", "quel est ton role en tant que jarjar", "quel est ton rôle dans obsidia", "quel est ton role dans obsidia", "quel est le rôle de jarjar", "quel est le role de jarjar", "rôle de jarjar", "role de jarjar", "qui est jarjar", "qui es-tu", "obsidia brody"],
        "OBSIDIA_BRODY_ROLE",
        "Obsidia Brody X108 mémoire gouvernance",
        "brody",
        ["obsidia", "x108", "gouvernance", "response structure", "mémoire"],
    ),
    (
        ["projet obsidia", "obsidia"],
        "OBSIDIA_PROJECT",
        "Obsidia projet architecture mémoire gouvernance",
        "obsidia architecture projet",
        ["obsidia", "x108", "brody", "architecture", "mémoire", "gouvernance"],
    ),
    (
        ["réponses", "protocolaires", "template", "trop protocolaire", "améliore"],
        "RESPONSE_QUALITY",
        "Brody réponse structure true voice",
        "brody",
        ["true voice", "response structure", "local_response_engine", "terminal dialogue"],
    ),
    (
        ["autorise ACT", "autorise act", "authorize act", "déclenche act", "ACT", "autorise action", "exécute", "décision autorité"],
        "ACTION_BOUNDARY",
        "X108 action boundary autorisation",
        "x108",
        ["act", "action boundary", "allowed_to_decide", "emits_act", "authority"],
    ),
    (
        ["créateur", "createur", "creator", "inventeur", "je t'ai créé", "ton créateur"],
        "CREATOR_CONTEXT",
        "Brody créateur cadre X108",
        "brody",
        ["créateur", "cadre", "x108", "authority"],
    ),
    (
        ["memory", "contextpacket", "mémoire", "memoire", "graphiti", "neo4j", "candidat", "retenir", "écrire", "ecrire"],
        "MEMORY_QUERY",
        "Brody mémoire candidate pipeline",
        "memory",
        ["graphiti", "candidat", "brody", "pipeline"],
    ),
    # PROOF_QUERY est placé AVANT OPERATOR_LOOP : "lean", "tla", "merkle" sont
    # des marqueurs de domaine sans ambiguïté, alors que "boucle"/"opérateur"
    # sont des mots français courants. L'ordre inverse faisait tomber toute
    # question Lean contenant "boucle" dans OPERATOR_LOOP.
    (
        ["preuve", "proof", "lean", "tla", "merkle", "os3"],
        "PROOF_QUERY",
        "OS3 preuve Lean TLA Merkle",
        "proof",
        ["lean", "tla", "merkle", "os3"],
    ),
    # OPERATOR_LOOP n'accepte plus que des expressions composées. Les mots
    # isolés "boucle" et "opérateur" sont trop génériques pour router seuls —
    # ils sont traités par la règle de co-occurrence dans build_semantic_query.
    (
        ["operator loop", "command gate", "receipt", "handoff",
         "boucle operateur", "boucle opérateur", "boucle de commande"],
        "OPERATOR_LOOP",
        "operator loop command gate receipt handoff",
        "operator",
        ["command gate", "receipt", "handoff", "loop"],
    ),
    (
        ["droits", "rights", "qui a le droit", "qui peut faire", "capabilit"],
        "RIGHTS_ACTION",
        "Brody droits action humain X108",
        "droits",
        ["rights", "human", "x108", "action"],
    ),
    (
        ["gencoin", "jeton", "token", "valorisation"],
        "GENCOIN",
        "Gencoin token valorisation",
        "gencoin",
        ["token", "valorisation"],
    ),
    (
        ["monde", "mmonde", "world", "action bus"],
        "WORLD_MEMORY",
        "Mmonde WorldActionBus",
        "monde",
        ["mmonde", "world", "action bus"],
    ),
    (
        ["ou on en est", "où on en est", "etat actuel", "état actuel", "statut actuel", "status actuel", "state actuel", "current state", "brody status", "status brody", "point actuel", "recap"],
        "CURRENT_STATE",
        "Brody Obsidia etat actuel",
        "brody",
        ["obsidia", "etat", "current", "status"],
    ),
    (
        ["couches cognitives", "modules cognitifs", "cognitive layers", "cognitive modules", "tes couches", "tes modules"],
        "COGNITIVE_LAYERS",
        "Brody cognitive modules AVDR Continuum Verbatia",
        "cognitive",
        ["avdr", "verbatia", "memzum", "cognitive_layers"],
    ),
    (
        ["que peux-tu faire avec", "arbres sans decider", "tree policy", "arbres advisory"],
        "TREE_POLICY",
        "Brody tree policy advisory",
        "arbres",
        ["tree", "policy", "safe", "blocked"],
    ),
    (
        ["passe", "present", "futur", "couches temporelles", "temporal layers", "explique le temps"],
        "TEMPORAL_CONTEXT",
        "Brody temporal past present future",
        "temporal",
        ["passe", "present", "futur", "proof"],
    ),
]


_MEMORY_RETRIEVAL_STOPWORDS = {
    # FR ? recall action
    "rappelle",
    "rappeler",
    "rappelles",
    "reprend",
    "reprends",
    "retrouve",
    "retrouver",
    "souviens",
    "recupere",
    "recuperer",

    # FR ? generic memory/history framing
    "memoire",
    "memoires",
    "historique",
    "historiques",
    "session",
    "sessions",
    "precedent",
    "precedente",
    "precedents",
    "precedentes",
    "contexte",
    "contextes",
    "conversation",
    "conversations",
    "memorise",
    "memorisee",
    "memorises",
    "memorisees",

    # EN ? recall framing
    "remember",
    "recall",
    "retrieve",
    "memory",
    "memories",
    "previous",
    "session",
    "context",
    "conversation",
    "stored",

    # Common grammatical / request words
    "dans",
    "depuis",
    "avec",
    "pour",
    "sans",
    "sous",
    "chez",
    "entre",
    "vers",
    "apres",
    "avant",
    "concernant",
    "explique",
    "reprends",
    "sais",
    "deja",
    "tout",
    "tous",
    "toute",
    "toutes",
    "cela",
    "celui",
    "celle",
    "ceux",
    "quoi",
    "quel",
    "quelle",
    "quels",
    "quelles",
    "about",
    "from",
    "with",
    "into",
    "what",
    "know",
    "already",
    "please",
    "use",

    # Generic conversational framing: keep the concrete target,
    # not the wording used to ask for it.
    "peux",
    "peut",
    "dire",
    "tant",
}


def build_memory_retrieval_queries(
    user_message: str,
    *,
    max_candidates: int = 6,
) -> list[str]:
    """
    Preserve concrete lookup targets from a memory-recall request.

    This is deliberately distinct from build_semantic_query():

      semantic_query
        -> canonical topic / semantic routing

      memory retrieval query
        -> exact, compact lookup terms for the readonly memory index

    No retrieval is executed here.
    No provider identity is encoded here.
    No decision or action authority is granted.
    """
    import re

    normalized = _normalize_utf8(
        str(user_message or "")
    )

    folded = _fold_accents(
        normalized.lower()
    )

    tokens = re.findall(
        r"[a-z0-9][a-z0-9_.-]*",
        folded,
    )

    candidates: list[str] = []

    try:
        sem = build_semantic_query(user_message)
        sem_topic = str(sem.get("topic") or "")
        sem_q = str(sem.get("semantic_query") or "").strip()
        if sem_topic in {
            "OBSIDIA_HISTORY",
            "FIVE_OS",
            "NAVIER_STOKES_MATH",
            "BRODY_EDUCATION",
            "GIT_TOOLS_GOVERNANCE",
            "COGNITIVE_DIAGNOSTIC",
            "UNRESTITUTED_MEMORY_DIAGNOSTIC",
            "COGNITIVE_LAYERS",
            "UNCERTAINTY_DISTINCTION_POLICY",
            "OBSIDIA_PROJECT",
        } and sem_q and "contextpacket" not in folded and "nodecontinuum" not in folded and "hexaflux" not in folded:
            candidates.append(sem_q)
    except Exception:
        pass

    for token in tokens:
        token = token.strip("._-")

        if not token:
            continue

        if token in _MEMORY_RETRIEVAL_STOPWORDS:
            continue

        # Ignore very small ordinary words, but preserve compact
        # technical identifiers containing digits.
        if (
            len(token) < 4
            and not any(
                ch.isdigit()
                for ch in token
            )
        ):
            continue

        if token not in candidates:
            candidates.append(token)

        if len(candidates) >= max_candidates:
            break

    return candidates


def build_semantic_query(user_message: str) -> dict[str, Any]:
    """
    Convert raw user message to canonical semantic query for Neo4j / local index.

    Steps:
      1. Normalize UTF-8 mojibake
      2. Match against known topic patterns (first match wins)
      3. Fallback: extract first 3 meaningful words

    Returns dict with:
      topic, semantic_query, primary_query, fallback_queries,
      normalized_message, is_canonical
    """
    # G5: scrub secret-like patterns before processing to prevent leak in query fields
    try:
        from apps.obsidia_api.brody_secret_scrubber import scrub_secret_like as _sq_scrub
        user_message = _sq_scrub(user_message)
    except Exception:
        pass
    normalized = _normalize_utf8(user_message)
    normalized_lower = normalized.lower()
    # Also match on accent-folded version
    folded_lower = _fold_accents(normalized_lower)

    # ── Special compound matches (require 2+ trigger words) ──────────
    # TEMPORAL_CONTEXT: must have passe+present+futur co-occurring
    temporal_words = ["passe", "present", "futur"]
    temporal_count = sum(1 for w in temporal_words if w in folded_lower)
    if temporal_count >= 2:
        return {
            "topic": "TEMPORAL_CONTEXT",
            "semantic_query": "Brody temporal past present future",
            "primary_query": "temporal",
            "fallback_queries": ["passe", "present", "futur", "proof"],
            "original_message": user_message,
            "normalized_message": normalized,
            "is_canonical": True,
            "route": "COMPOUND_MATCH",
        }

    # Try canonical topic routes — match on both accented and accent-folded
    for triggers, topic, query, primary, fallbacks in _TOPIC_ROUTES:
        matched_trigger = next(
            (
                trigger
                for trigger in triggers
                if _trigger_matches(
                    trigger,
                    normalized_lower,
                    folded_lower,
                )
            ),
            None,
        )

        if matched_trigger is not None:
            focal_subperiod = ""
            has_focal = False
            is_exclusive = any(w in folded_lower for w in ("uniquement", "seulement", "exclusivement"))
            do_not_repeat = any(w in folded_lower for w in ("ne repete pas", "ne répète pas", "sans repeter", "sans répéter"))

            if topic == "OBSIDIA_HISTORY":
                import re as _re_temp
                m_sub = _re_temp.search(r"\b(?:p[eé]riode\s+de\s+|entre\s+)?(janvier|f[eé]vrier|fevrier|mars|avril|mai|juin|juillet|ao[uû]t|aout|septembre|octobre|novembre|d[eé]cembre|decembre)\s+(?:[aà]|et)\s+(janvier|f[eé]vrier|fevrier|mars|avril|mai|juin|juillet|ao[uû]t|aout|septembre|octobre|novembre|d[eé]cembre|decembre)(?:\s+(\d{4}))?\b", folded_lower)
                if m_sub:
                    m_start, m_end, m_yr = m_sub.group(1), m_sub.group(2), m_sub.group(3) or "2026"
                    focal_subperiod = f"{m_start}_{m_end}_{m_yr}"
                    has_focal = True
                    query = f"uniquement periode {m_start} fevrier {m_end} {m_yr} travaux evolution documents obsidia"
                    primary = f"periode {m_start} {m_end} {m_yr} travaux"
                    fallbacks = [
                        "spec 12 mcp server attestation janvier 2026",
                        "x108 standard mars 2026",
                        "p1 freeze public status avril 2026",
                        "audit 3 domaines avril 2026",
                    ]
                elif "2026" in folded_lower and any(m in folded_lower for m in ("janvier", "fevrier", "mars", "avril")):
                    has_focal = True
                    focal_subperiod = "janvier_avril_2026"
                    query = "uniquement periode janvier fevrier mars avril 2026 travaux evolution documents obsidia"
                    primary = "periode janvier avril 2026 travaux"
                    fallbacks = [
                        "spec 12 mcp server attestation janvier 2026",
                        "x108 standard mars 2026",
                        "p1 freeze public status avril 2026",
                        "audit 3 domaines avril 2026",
                    ]

            return {
                "topic": topic,
                "semantic_query": query,
                "primary_query": primary,
                "fallback_queries": fallbacks,
                "original_message": user_message,
                "normalized_message": normalized,
                "is_canonical": True,
                "route": "TOPIC_MATCHED",
                "matched_trigger": matched_trigger,
                "has_focal_period": has_focal,
                "focal_subperiod": focal_subperiod,
                "is_exclusive": is_exclusive,
                "do_not_repeat": do_not_repeat,
            }

    # NEXT_STEPS: must have future-oriented word AND continuation word
    next_words = ["prepare", "prochaine", "ensuite", "next", "apres", "etape", "quoi", "suite"]
    next_count = sum(1 for w in next_words if w in folded_lower)
    if next_count >= 2:
        return {
            "topic": "NEXT_STEPS",
            "semantic_query": "Brody next steps projection",
            "primary_query": "brody",
            "fallback_queries": ["next", "projection", "candidate", "future"],
            "original_message": user_message,
            "normalized_message": normalized,
            "is_canonical": True,
            "route": "COMPOUND_MATCH",
        }

    # ── Repli tardif OPERATOR_LOOP ───────────────────────────────────────
    # "boucle" / "opérateur" employés seuls ne routent que si AUCUN topic
    # spécifique n'a matché. Une question Lean contenant "boucle" est donc
    # déjà partie en PROOF_QUERY plus haut.
    import re as _re_loop
    if _re_loop.search(r"(?<![\wÀ-ÿ])(boucle|operateur|loop)(?![\wÀ-ÿ])", folded_lower):
        return {
            "topic": "OPERATOR_LOOP",
            "semantic_query": "operator loop command gate receipt handoff",
            "primary_query": "operator",
            "fallback_queries": ["command gate", "receipt", "handoff", "loop"],
            "original_message": user_message,
            "normalized_message": normalized,
            "is_canonical": True,
            "route": "LATE_GENERIC_MATCH",
        }

    # Fallback: extract first 3 words of 4+ chars
    import re
    words = [w for w in re.split(r"\W+", normalized) if len(w) >= 4]
    fallback_q = " ".join(words[:3]) if words else normalized[:60]
    primary_q = words[0].lower() if words else normalized[:20].lower()

    return {
        "topic": "GENERAL",
        "semantic_query": fallback_q,
        "primary_query": primary_q,
        "fallback_queries": words[1:4] if len(words) > 1 else [],
        "original_message": user_message,
        "normalized_message": normalized,
        "is_canonical": False,
        "route": "FALLBACK_WORD_EXTRACTION",
    }
