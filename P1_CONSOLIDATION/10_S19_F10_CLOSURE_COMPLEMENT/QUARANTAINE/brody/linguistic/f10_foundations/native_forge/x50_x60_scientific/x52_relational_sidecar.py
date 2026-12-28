"""Opt-in, read-only access to a native P1 graph outside the SENS contract."""
import hashlib
from copy import deepcopy
from brody.linguistic.communication import project_communication
from brody.linguistic.primitives import UtteranceFrame
from brody.linguistic.structural_deciphering import _check_boundary

SCHEMAS = {"BRODY_STRUCTURAL_LANGUAGE_V0", "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1"}


def describe(frame: UtteranceFrame, *, context=None) -> dict:
    """Return a descriptive sidecar with native identifiers and no unit synthesis."""
    if not isinstance(frame, UtteranceFrame):
        raise TypeError("NATIVE_UTTERANCE_FRAME_REQUIRED")
    graph = frame.structural_analysis
    if not isinstance(graph, dict) or graph.get("schema") not in SCHEMAS:
        raise ValueError("P1_SCHEMA_UNSUPPORTED")
    raw = frame.raw
    source_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if graph.get("original") != raw or graph.get("provenance", {}).get("source_sha256") != source_hash:
        raise ValueError("P1_SOURCE_MISMATCH")
    _check_boundary(graph.get("boundary"))
    if any(graph.get(name) is True for name in ("verified_fact", "semantic_resolution", "execution_authorized")):
        raise ValueError("P1_AUTHORITY_OR_FACT_PROMOTION_FORBIDDEN")
    references = {}
    for collection in ("tokens", "groups"):
        items = graph.get(collection)
        if not isinstance(items, list):
            raise ValueError("P1_NODE_COLLECTION_REQUIRED")
        for item in items:
            ident = item.get("id")
            span = item.get("span")
            if not isinstance(ident, str) or ident in references:
                raise ValueError("P1_INVALID_OR_DUPLICATE_REF")
            if (not isinstance(span, (tuple, list)) or len(span) != 2
                or not all(type(x) is int for x in span) or not 0 <= span[0] <= span[1] <= len(raw)):
                raise ValueError("P1_INVALID_NODE_SPAN")
            references[ident] = item

    issues = []
    dependencies = graph.get("dependencies")
    if not isinstance(dependencies, list):
        raise ValueError("P1_DEPENDENCIES_REQUIRED")
    for index, edge in enumerate(dependencies):
        for key in ("head", "dependent", "source_clause_ref"):
            value = edge.get(key)
            if key == "source_clause_ref" and value is None:
                continue
            if value not in references:
                issues.append({"dependency_index": index, "field": key, "ref": value})
    result = {
        "schema": "F10_DESCRIPTIVE_P1_SIDECAR_V0",
        "status": "OPEN_REFERENCES" if issues else "PRESERVED",
        "source_sha256": source_hash,
        "p1": deepcopy(graph),
        "unresolved_dependency_refs": issues,
        "boundary": {"readonly": True, "decision_authority": "KX108_ONLY", "memory_write": False,
                     "verified_fact": False, "semantic_resolution": False, "execution_authorized": False},
    }
    if context is not None:
        result["declared_communication"] = project_communication(frame, context=context)
    return result
