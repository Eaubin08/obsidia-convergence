"""Strict forensic adapter: observed SENS evidence -> method request.

This is not a selector or a replacement engine. It refuses selection when
the observed frame lacks verified relations, spans, or an executable method
contract. It never receives an expected method id or certification oracle.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MethodRequest:
    router_verdict: str
    language: str
    units: tuple[Any, ...]
    relations: tuple[Any, ...]
    spans: tuple[Any, ...]
    memory_items: tuple[Any, ...]
    provenance: tuple[str, ...]
    status: str
    missing: tuple[str, ...]


def build_request(*, router: dict[str, Any], frame: Any, memory: dict[str, Any]) -> MethodRequest:
    units = tuple(getattr(frame, "units", ()) or ())
    relations = tuple(getattr(frame, "relations", ()) or ())
    spans = tuple(getattr(frame, "spans", ()) or ())
    selected = tuple(memory.get("selected_items", ()) or ())
    executable = tuple(
        item for item in selected
        if isinstance(item, dict) and item.get("method_id") and item.get("callable_path")
    )
    missing: list[str] = []
    verdict = str(router.get("gate", {}).get("verdict", "UNKNOWN"))
    if verdict != "ALLOW":
        missing.append("router_allow")
    if not units:
        missing.append("observed_units")
    if not relations:
        missing.append("observed_relations")
    if not spans:
        missing.append("observed_spans")
    if not executable:
        missing.append("executable_method_contract")
    status = "ADMISSIBLE_NO_METHOD_SELECTED" if not missing else "HOLD_STRUCTURAL_OR_METHOD_EVIDENCE"
    return MethodRequest(
        router_verdict=verdict,
        language=str(router.get("ir", {}).get("language", "unknown")),
        units=units,
        relations=relations,
        spans=spans,
        memory_items=executable,
        provenance=("CURRENT_ROUTER", "CURRENT_SENS", "CURRENT_NATIVE_MEMORY_READONLY"),
        status=status,
        missing=tuple(missing),
    )


def select_method(_: MethodRequest) -> dict[str, Any]:
    return {"status": "HOLD_NO_COMPATIBLE_EXECUTABLE_METHOD", "selected_method": None}


def build_request_from_sens_entries(*, router, entries, raw_query, memory):
    """Consume the current B6 SENS_FRAME, not a P4 projection or a document.

    This is transport only. No selection, execution or proof authentication.
    Missing relations or method contracts remain missing.
    """
    from types import SimpleNamespace
    from brody.context.contracts import StateEntry, StateStatus
    from brody.linguistic.primitives import BOUNDARY

    source = 'brody.linguistic.french_grammar.parse_utterance'
    current = [entry for entry in entries if isinstance(entry, StateEntry)
               and entry.state_type == 'SENS_FRAME'
               and entry.source_ref == source
               and source in entry.provenance
               and entry.status in (StateStatus.KNOWN, StateStatus.OPEN)]
    frame = None
    frame_status = 'CURRENT_SENS_FRAME_NOT_AVAILABLE'
    entry_digest = None
    if len(current) == 1:
        entry = current[0]
        payload = entry.payload
        native = payload.get('semantic_frame') if isinstance(payload, dict) else None
        if (isinstance(native, dict) and payload.get('raw') == raw_query
                and native.get('raw') == raw_query
                and isinstance(native.get('boundary'), dict)
                and all(native['boundary'].get(key) == value for key, value in BOUNDARY.items())
                and all(native['boundary'].get(key) is not True for key in ('execution_authorized', 'allowed_to_act', 'allowed_to_decide', 'canonical_write'))
                and isinstance(native.get('units'), list)
                and isinstance(native.get('relations'), list)
                and all(isinstance(unit, dict) for unit in native['units'])
                and all(isinstance(relation, dict) for relation in native['relations'])):
            spans = []
            valid = True
            for unit in native['units']:
                span = unit.get('span')
                if (not isinstance(span, list) or len(span) != 2
                        or any(type(pos) is not int for pos in span)
                        or not 0 <= span[0] < span[1] <= len(raw_query)):
                    valid = False
                    break
                spans.append(tuple(span))
            if valid:
                frame = SimpleNamespace(units=tuple(native['units']), relations=tuple(native['relations']), spans=tuple(spans))
                frame_status = 'CURRENT_SENS_FRAME_TRANSPORTED'
                entry_digest = entry.content_digest
            else:
                frame_status = 'HOLD_NATIVE_SPAN_INVALID'
        else:
            frame_status = 'HOLD_NATIVE_FRAME_CONTRACT_INVALID'
    elif len(current) > 1:
        frame_status = 'HOLD_AMBIGUOUS_CURRENT_SENS_FRAME'

    safe_memory = (isinstance(memory, dict)
                   and memory.get('readonly') is True
                   and memory.get('decision_authority') == 'KX108_ONLY'
                   and memory.get('memory_write') is False
                   and memory.get('emits_act') is False
                   and memory.get('status') == 'MEMORY_USABLE'
                   and router.get('gate', {}).get('verdict') == 'ALLOW')
    request = build_request(router=router, frame=frame, memory=memory if safe_memory else {})
    return {
        'status': request.status, 'missing': list(request.missing),
        'router_verdict': request.router_verdict, 'language': request.language,
        'memory_items_count': len(request.memory_items),
        'units_count': len(request.units), 'relations_count': len(request.relations),
        'spans_count': len(request.spans), 'frame_transport': frame_status,
        'frame_entry_digest': entry_digest,
        'memory_snapshot_admitted_for_request': bool(safe_memory),
        'method_selection_executed': False, 'method_execution_authorized': False,
        'decision_authority': 'KX108_ONLY', 'advisory_only': True,
        'memory_write': False, 'emits_act': False,
    }
