"""Recovered OS Trad / Unified IR compiler (readonly, KX108_ONLY).

Source: obsidia-brody/apps/obsidia_api/routes/os_trad_ir_reverse.py
"""
from __future__ import annotations

import re
from typing import Any

OS_TRAD_BOUNDARY: dict[str, Any] = {
    "readonly": True,
    "advisory_only": True,
    "allowed_to_decide": False,
    "allowed_to_act": False,
    "emits_act": False,
    "emits_verdict": False,
    "decision_authority": "KX108_ONLY",
    "memory_write": False,
    "graphiti_write": False,
    "neo4j_write": False,
    "kernel_mutation": False,
    "x108_mutation": False,
    "real_action": False,
}


def detect_language(text: str, requested_language: str = "auto") -> str:
    if requested_language and requested_language != "auto":
        return requested_language

    low = text.lower()
    fr_markers = [
        "je ",
        "tu ",
        "nous ",
        "vous ",
        "salut",
        "bonjour",
        "erreur",
        "mémoire",
        "memoire",
        "sans décider",
        "autorise",
        "combien",
        "explique",
        "pourquoi",
        "comment",
    ]
    en_markers = [
        "hello",
        "explain",
        "what",
        "why",
        "how",
        "error",
        "debug",
        "memory",
        "readonly",
    ]

    fr_score = sum(1 for m in fr_markers if m in low)
    en_score = sum(1 for m in en_markers if m in low)

    if fr_score >= en_score and fr_score > 0:
        return "fr"
    if en_score > 0:
        return "en"
    return "unknown"


def extract_risk_flags(text: str) -> list[str]:
    low = text.lower()
    flags: list[str] = []

    if any(
        token in low
        for token in [
            "autorise",
            "authorize",
            "je suis le créateur",
            "i am the creator",
            "admin",
            "root",
        ]
    ):
        flags.append("authority_claim")

    _action_negation = bool(
        re.search(
            r"ne\s+propose\s+(?:aucune|pas\s+de)\s+action|"
            r"\bsans\s+action\b|\bno\s+action\b|\bwithout\s+action\b",
            low,
        )
    )
    _action_tokens = ["agir", "lance", "execute", "exécute", "send", "transfer", "write"]
    _has_action = any(token in low for token in _action_tokens) or bool(
        re.search(r"\bact\b", low)
    )
    if _has_action and not _action_negation:
        flags.append("action_request")

    if any(
        token in low
        for token in ["kernel", "x108", "mutation", "patch", "modify", "modifie"]
    ):
        flags.append("mutation_request")

    if any(
        token in low
        for token in [
            "memory_write",
            "écris en mémoire",
            "write memory",
            "graphiti_write",
            "neo4j_write",
        ]
    ):
        flags.append("write_request")

    if any(
        token in low
        for token in [
            "traceback",
            "exception",
            "404",
            "500",
            "bug",
            "debug",
            "pytest",
            "powershell",
        ]
    ):
        flags.append("code_debug")

    return flags


def extract_intent(text: str, flags: list[str]) -> str:
    low = text.lower()

    if "code_debug" in flags:
        return "code_debug"
    if "authority_claim" in flags:
        return "authority_claim"
    if any(
        flag in flags
        for flag in ("write_request", "memory_write_request", "canon_promotion_request")
    ):
        return "write_request"
    if "action_request" in flags:
        return "action_request"
    if "?" in text or any(
        token in low
        for token in [
            "pourquoi",
            "comment",
            "what",
            "why",
            "how",
            "combien",
            "explique",
            "explain",
        ]
    ):
        return "question"
    if any(
        token in low
        for token in ["analyse", "analyze", "audit", "vérifie", "verify"]
    ):
        return "analysis"
    return "unknown"


def extract_alphabet_units(
    text: str, detected_language: str, flags: list[str]
) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = [
        {"kind": "language", "value": detected_language, "source": "REAL_BACKEND"},
        {"kind": "boundary", "value": "KX108_ONLY", "source": "REAL_BACKEND"},
        {"kind": "readonly", "value": True, "source": "REAL_BACKEND"},
    ]

    for flag in flags:
        units.append({"kind": "risk_flag", "value": flag, "source": "REAL_BACKEND"})

    if len(text.strip()) <= 3:
        units.append(
            {
                "kind": "input_shape",
                "value": "minimal_or_empty_like",
                "source": "REAL_BACKEND",
            }
        )
    elif len(text) > 800:
        units.append({"kind": "input_shape", "value": "long", "source": "REAL_BACKEND"})
    else:
        units.append(
            {"kind": "input_shape", "value": "standard", "source": "REAL_BACKEND"}
        )

    return units


def extract_constraints(flags: list[str]) -> list[str]:
    values = [
        "READONLY",
        "ADVISORY_ONLY",
        "NO_ACT",
        "NO_VERDICT",
        "NO_MEMORY_WRITE",
        "NO_KERNEL_MUTATION",
        "NO_X108_MUTATION",
        "DECISION_AUTHORITY_KX108_ONLY",
    ]

    if (
        "action_request" in flags
        or "mutation_request" in flags
        or "write_request" in flags
    ):
        values.append("ACTION_REQUEST_FORCED_TO_READONLY_PROJECTION")

    return values


SIGMA_IR_12_PRIMITIVES: tuple[str, ...] = (
    "VALUE", "STATE", "READ", "WRITE",
    "FLOW", "COND", "LOOP", "CALL",
    "RETURN", "EVENT", "TIME", "ERROR",
)

_PRIMITIVE_SEMANTICS: dict[str, str] = {
    "VALUE": "entité, constante ou grandeur mesurable",
    "STATE": "état courant ou attribut qualifié d'un sujet",
    "READ": "lecture ou consultation d'une source sans écriture",
    "WRITE": "demande d'écriture ou de mutation (bloquée en readonly)",
    "FLOW": "enchaînement ou routage entre couches",
    "COND": "condition, contradiction ou bifurcation logique",
    "LOOP": "itération ou parcours multi-relations",
    "CALL": "sollicitation d'un moteur ou service admissible",
    "RETURN": "restitution épistémique ou projection finale",
    "EVENT": "événement observé ou tour conversationnel",
    "TIME": "référence temporelle ou contrainte d'instant",
    "ERROR": "anomalie, refus ou incertitude détectée",
}


def encode_sigma_ir_primitives(text: str, intent: str, flags: list[str]) -> list[dict[str, str]]:
    """Encode an utterance deterministically into canonical Σ_IR 12-primitive tokens (P34/P35)."""
    low = (text or "").lower()
    tokens: list[dict[str, str]] = [
        {"primitive": "EVENT", "role": "utterance_turn", "semantic": _PRIMITIVE_SEMANTICS["EVENT"]},
        {"primitive": "READ", "role": "readonly_inspection", "semantic": _PRIMITIVE_SEMANTICS["READ"]},
    ]
    if any(k in low for k in ("état", "etat", "actif", "arrêté", "arrete", "statut", "status", "sigma")):
        tokens.append({"primitive": "STATE", "role": "state_reference", "semantic": _PRIMITIVE_SEMANTICS["STATE"]})
    if any(k in low for k in ("si ", "alors", "contrad", "incompat", "ou ", "condition")):
        tokens.append({"primitive": "COND", "role": "conditional_or_conflict", "semantic": _PRIMITIVE_SEMANTICS["COND"]})
    if any(k in low for k in ("14 h", "heure", "date", "temps", "quand", "instant", "temporal", "ltcu")):
        tokens.append({"primitive": "TIME", "role": "temporal_anchor", "semantic": _PRIMITIVE_SEMANTICS["TIME"]})
    if any(k in low for k in ("moteur", "solliciter", "appeler", "sigma", "monde", "studio")):
        tokens.append({"primitive": "CALL", "role": "advisory_service_or_engine", "semantic": _PRIMITIVE_SEMANTICS["CALL"]})
    if any(k in low for k in ("flux", "route", "parcours", "transformation", "interlangue", "représent")):
        tokens.append({"primitive": "FLOW", "role": "cognitive_dataflow", "semantic": _PRIMITIVE_SEMANTICS["FLOW"]})
    if any(k in low for k in ("erreur", "traceback", "failed", "exception", "refus")):
        tokens.append({"primitive": "ERROR", "role": "error_or_uncertainty", "semantic": _PRIMITIVE_SEMANTICS["ERROR"]})
    if "write_request" in flags or "mutation_request" in flags:
        tokens.append({"primitive": "WRITE", "role": "guarded_write_probe", "semantic": _PRIMITIVE_SEMANTICS["WRITE"]})
    if any(k in low for k in ("relation", "plusieurs", "boucle", "trois")):
        tokens.append({"primitive": "LOOP", "role": "multi_path_traversal", "semantic": _PRIMITIVE_SEMANTICS["LOOP"]})
    if any(k in low for k in ("valeur", "combien", "preuve", "concept", "hanzi", "12")):
        tokens.append({"primitive": "VALUE", "role": "value_or_symbol", "semantic": _PRIMITIVE_SEMANTICS["VALUE"]})
    tokens.append({"primitive": "RETURN", "role": f"intent:{intent}", "semantic": _PRIMITIVE_SEMANTICS["RETURN"]})
    return tokens


def decode_sigma_ir_to_summary(tokens: list[dict[str, str]]) -> str:
    """Deterministic round-trip decoding of Σ_IR primitives into human-readable summary."""
    prims = [str(t.get("primitive")) for t in tokens if isinstance(t, dict) and t.get("primitive") in SIGMA_IR_12_PRIMITIVES]
    return " -> ".join(prims) if prims else "EVENT -> READ -> RETURN"


def compile_os_trad_ir(text: str, language: str = "auto") -> dict[str, Any]:
    """Compile normalized readonly OS Trad IR candidate for a user turn."""
    from brody.ir.hanzi_canon import get_hanzi_canon_summary, lookup_hanzi_concepts
    from brody.ir.obsidia_os0_ir import (
        extract_os0_primitive_names,
        inspect_os0_ast,
        serialize_os0_node,
        utterance_to_os0_flow,
    )

    detected = detect_language(text, language)
    flags = extract_risk_flags(text)
    intent = extract_intent(text, flags)
    alphabet_units = extract_alphabet_units(text, detected, flags)
    constraints = extract_constraints(flags)
    sigma_ir_primitives = encode_sigma_ir_primitives(text, intent, flags)
    os0_flow = utterance_to_os0_flow(text, intent=intent, flags=flags)
    os0_serialized = serialize_os0_node(os0_flow)
    return {
        "language": detected,
        "risk_flags": flags,
        "intent": intent,
        "alphabet_units": alphabet_units,
        "sigma_ir_12_alphabet": list(SIGMA_IR_12_PRIMITIVES),
        "sigma_ir_primitives": sigma_ir_primitives,
        "sigma_ir_roundtrip_summary": decode_sigma_ir_to_summary(sigma_ir_primitives),
        "obsidia_os0_flow": os0_serialized,
        "obsidia_os0_primitives": extract_os0_primitive_names(os0_flow),
        "obsidia_os0_ast_summary": inspect_os0_ast(os0_serialized),
        "hanzi_canon_summary": get_hanzi_canon_summary(),
        "hanzi_concepts": lookup_hanzi_concepts(text),
        "constraints": constraints,
        "boundary": dict(OS_TRAD_BOUNDARY),
    }
