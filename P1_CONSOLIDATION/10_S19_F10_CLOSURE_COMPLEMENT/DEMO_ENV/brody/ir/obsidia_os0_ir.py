"""Canonical Σ_IR Typed AST & Text-to-Event Translator (V9 recovery).

Historical source:
  Eaubin08/Obsidia-lab-trad::bank-proof/V18_3_1_ROOT_SEAL_REFERENCE/engine_buildable_0_9_3_1/modules/os_trad/vendor/obsidia_os0/ir.py
  & translate.py (text_to_event)

Preserves the 12 L2 Alphabet symbols:
  VALUE, STATE, READ, WRITE, FLOW, COND, LOOP, CALL, RETURN, EVENT, TIME, ERROR
plus readonly AST projection helpers for Brody OS Trad/IR without side-effect execution.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass
from typing import Any, List, Optional


# ===== L2 Alphabet (12 symbols) =====

@dataclass(frozen=True)
class VALUE:
    v: Any


@dataclass(frozen=True)
class STATE:
    name: str


@dataclass(frozen=True)
class READ:
    state: STATE


@dataclass(frozen=True)
class WRITE:
    state: STATE
    value: Any


@dataclass(frozen=True)
class FLOW:
    steps: List[Any]


@dataclass(frozen=True)
class COND:
    expr: Any


@dataclass(frozen=True)
class LOOP:
    cond: COND
    body: List[Any]
    max_iters: int = 10_000


@dataclass(frozen=True)
class CALL:
    fn: str
    args: List[Any]


@dataclass(frozen=True)
class RETURN:
    value: Any


@dataclass(frozen=True)
class EVENT:
    name: str
    payload: Any = None
    t: Optional[int] = None


@dataclass(frozen=True)
class TIME:
    t: int


@dataclass(frozen=True)
class ERROR(Exception):
    message: str
    code: str = "ERROR"


def text_to_event(text: str, t: int = 0) -> EVENT:
    """Canonical obsidia_os0 translate.text_to_event wrapper."""
    return EVENT("text_input", payload=text, t=t)


def serialize_os0_node(node: Any) -> dict[str, Any]:
    """Deterministically serialize an obsidia_os0 AST node."""
    if isinstance(node, ERROR):
        return {"node": "ERROR", "message": node.message, "code": node.code}
    if is_dataclass(node) and not isinstance(node, type):
        data = {}
        for k, v in vars(node).items():
            if isinstance(v, list):
                data[k] = [serialize_os0_node(x) if is_dataclass(x) or isinstance(x, ERROR) else x for x in v]
            elif is_dataclass(v) or isinstance(v, ERROR):
                data[k] = serialize_os0_node(v)
            else:
                data[k] = v
        return {"node": type(node).__name__, **data}
    return {"node": "LITERAL", "value": node}


def utterance_to_os0_flow(
    text: str,
    *,
    intent: str,
    flags: list[str],
    turn_t: int = 0,
) -> FLOW:
    """Build a canonical readonly obsidia_os0 FLOW AST for a Brody utterance."""
    ev = text_to_event(text, t=turn_t)
    steps: List[Any] = [
        ev,
        TIME(t=turn_t),
        READ(state=STATE(name="brody_context")),
    ]
    low = (text or "").lower()
    if any(k in low for k in ("si ", "contrad", "incompat", "cond", "actif", "arrêté", "arrete", "ouverte", "fermée", "fermee", "disponible", "indisponible", "en ligne", "hors ligne")):
        steps.append(COND(expr=("intent_or_conflict", intent)))
    if any(k in low for k in ("moteur", "sigma", "monde", "studio", "solliciter")):
        steps.append(CALL(fn="consultative_bridge", args=[VALUE(v=intent)]))
    if "write_request" in flags or "mutation_request" in flags:
        steps.append(ERROR(message="WRITE_BLOCKED_KX108_ONLY", code="READONLY_BOUNDARY"))
    steps.append(RETURN(value=VALUE(v=intent)))
    return FLOW(steps=steps)


def extract_os0_primitive_names(flow: FLOW) -> list[str]:
    """Extract canonical L2 symbol names from an obsidia_os0 FLOW AST."""
    names: list[str] = ["FLOW"]
    for step in flow.steps:
        sname = type(step).__name__
        if sname not in names:
            names.append(sname)
        if isinstance(step, READ) and "STATE" not in names:
            names.append("STATE")
        if isinstance(step, (CALL, RETURN)) and "VALUE" not in names:
            names.append("VALUE")
    return names


def inspect_os0_ast(flow_node: Any) -> dict[str, Any]:
    """Extract readonly structural AST relations, types, and boundary flags from an obsidia_os0 FLOW."""
    serialized = serialize_os0_node(flow_node) if is_dataclass(flow_node) else (
        flow_node if isinstance(flow_node, dict) else {}
    )
    steps = serialized.get("steps") if isinstance(serialized, dict) else []
    if not isinstance(steps, list):
        steps = []
    node_types: list[str] = []
    relations: list[str] = []
    has_cond = False
    has_time = False
    has_error = False
    has_call = False
    has_write = False
    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            continue
        ntype = str(step.get("node") or "UNKNOWN")
        if ntype not in node_types:
            node_types.append(ntype)
        relations.append(f"FLOW->step[{idx}]:{ntype}")
        if ntype == "COND":
            has_cond = True
        elif ntype == "TIME":
            has_time = True
        elif ntype == "ERROR":
            has_error = True
        elif ntype == "CALL":
            has_call = True
        elif ntype == "WRITE":
            has_write = True
        if isinstance(step.get("state"), dict):
            relations.append(f"{ntype}->STATE:{step['state'].get('name', 'unknown')}")
        if isinstance(step.get("value"), dict):
            relations.append(f"{ntype}->VALUE")
    return {
        "root": str(serialized.get("node") or "FLOW") if isinstance(serialized, dict) else "FLOW",
        "step_count": len(steps),
        "node_types": node_types,
        "relations": relations,
        "has_cond": has_cond,
        "has_time": has_time,
        "has_error": has_error,
        "has_call": has_call,
        "has_write": has_write,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


__all__ = [
    "VALUE", "STATE", "READ", "WRITE", "FLOW", "COND",
    "LOOP", "CALL", "RETURN", "EVENT", "TIME", "ERROR",
    "text_to_event", "serialize_os0_node", "utterance_to_os0_flow",
    "extract_os0_primitive_names", "inspect_os0_ast",
]
