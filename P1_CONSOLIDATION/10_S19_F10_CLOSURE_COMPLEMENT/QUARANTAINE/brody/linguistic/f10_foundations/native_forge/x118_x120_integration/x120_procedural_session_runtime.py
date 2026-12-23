
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import unicodedata

from .. import construction

from .historical_r25_agent import (
    transform_agent,
)

from .historical_passive_scope import (
    passive_scope,
    derived_scope,
)

from .x118_x120_native_runtime import (
    _graph,
    _plain,
)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "memory_write": False,
            "execution_authorized": False,
        }
    )


def _digest(value):
    return construction._digest(value)


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _span(value, text):

    if (
        not isinstance(value, (tuple, list))
        or len(value) != 2
        or any(type(v) is not int for v in value)
        or not 0 <= value[0] < value[1] <= len(text)
    ):
        raise ValueError("SOURCE_SPAN_INVALID")

    return tuple(value)


def _fold(value):

    return unicodedata.normalize(
        "NFC", value
    ).casefold()


# ==================================================
# STRUCTURAL PASSIVE PRECONDITIONS
# ==================================================

def _context(
    text,
    graph,
    passive_evidence,
):

    _text(text)

    graph = _graph(graph)

    if not isinstance(passive_evidence, dict):
        raise TypeError("PASSIVE_EVIDENCE_REQUIRED")

    evidence = deepcopy(passive_evidence)

    if evidence.get("source_sha256") != (
        hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()
    ):
        raise ValueError(
            "PASSIVE_EVIDENCE_SOURCE_DIVERGENCE"
        )

    if evidence.get("graph_sha256") != _digest(graph):
        raise ValueError(
            "PASSIVE_EVIDENCE_GRAPH_DIVERGENCE"
        )

    if (
        evidence.get("voice") != "PASSIVE"
        or evidence.get("auxiliary_lemma") != "être"
        or evidence.get("participle_attested") is not True
    ):
        return graph, {
            "status": "HOLD",
            "reason": "PASSIVE_VOICE_NOT_SUPPORTED",
        }

    groups = {
        group["id"]: group
        for group in graph["groups"]
    }

    for group in groups.values():

        start, end = _span(
            group["span"], text
        )

        raw = group.get("raw")

        if raw is not None:

            if (
                not isinstance(raw, str)
                or raw != text[start:end]
            ):
                raise ValueError(
                    "GROUP_SOURCE_TEXT_DIVERGENCE"
                )

    vp_id = evidence.get("vp_id")
    pp_id = evidence.get("agent_pp_id")

    vp = groups.get(vp_id)
    pp = groups.get(pp_id)

    if (
        vp is None
        or vp.get("kind") != "VP"
        or pp is None
        or pp.get("kind") != "PP"
    ):
        return graph, {
            "status": "HOLD",
            "reason": "PASSIVE_GROUP_BINDING_MISSING",
        }

    start, end = pp["span"]

    if not _fold(
        text[start:end]
    ).startswith("par "):

        return graph, {
            "status": "HOLD",
            "reason": "AGENT_PREPOSITION_MISSING",
        }

    vp_start, vp_end = vp["span"]

    aux_start, aux_end = _span(
        evidence.get("auxiliary_span"),
        text,
    )

    part_start, part_end = _span(
        evidence.get("participle_span"),
        text,
    )

    if not (
        vp_start <= aux_start < aux_end
        <= part_start < part_end <= vp_end
    ):
        return graph, {
            "status": "HOLD",
            "reason": "PASSIVE_VERBAL_CHAIN_DIVERGENCE",
        }

    if text[aux_start:aux_end] != evidence.get(
        "auxiliary_surface"
    ):
        raise ValueError("AUXILIARY_SOURCE_DIVERGENCE")

    if text[part_start:part_end] != evidence.get(
        "participle_surface"
    ):
        raise ValueError("PARTICIPLE_SOURCE_DIVERGENCE")

    return graph, {
        "status": "CONTEXT_CANDIDATE_AVAILABLE",

        "vp_id": vp_id,
        "agent_pp_id": pp_id,

        "passive_evidence": evidence,

        "passive_evidence_origin":
            "CALLER_SUPPLIED",

        "source_spans_bound": True,

        "lexical_attestation_independently_verified":
            False,

        "voice_independently_verified":
            False,
    }


# ==================================================
# R25 - ORIGINAL GRAPH TRANSFORMATION
# ==================================================

def _r25(
    text,
    graph,
    passive_evidence,
):

    graph, context = _context(
        text,
        graph,
        passive_evidence,
    )

    before = _digest(graph)

    if context["status"] == "HOLD":

        return {
            **context,
            "graph_before_sha256": before,
            "graph_after": None,
        }

    original = deepcopy(graph)

    output, trace = transform_agent(
        graph
    )

    if graph != original:
        raise ValueError("R25_INPUT_MUTATED")

    if trace.get("applied") is not True:

        if output != graph:
            raise ValueError(
                "R25_UNDECLARED_MUTATION"
            )

        return {
            "status": "HOLD",
            "reason": trace.get("reason"),
            "historical_trace": trace,
            "graph_before_sha256": before,
            "graph_after": None,
        }

    restored = deepcopy(output)

    added = restored["dependencies"].pop()

    if restored != original:
        raise ValueError(
            "R25_UNRELATED_GRAPH_MUTATION"
        )

    if (
        added.get("relation") != "AGENT"
        or added.get("governor") != context["vp_id"]
    ):
        raise ValueError(
            "R25_AGENT_BINDING_DIVERGENCE"
        )

    groups = {
        group["id"]: group
        for group in original["groups"]
    }

    pp = groups[context["agent_pp_id"]]

    np = groups.get(
        added.get("dependent")
    )

    if np is None or np.get("kind") != "NP":
        raise ValueError("R25_AGENT_NP_INVALID")

    if not (
        pp["span"][0]
        <= np["span"][0]
        < np["span"][1]
        <= pp["span"][1]
    ):
        raise ValueError(
            "R25_AGENT_OUTSIDE_BOUND_PP"
        )

    return {
        "status": "AGENT_CANDIDATE_AVAILABLE",

        "method_id":
            "R25-PASSIVE-AGENT-PROJECTION-001",

        "origin": "CODEX_ASSISTED",

        "graph_before_sha256": before,

        "graph_after_sha256":
            _digest(output),

        "graph_after": output,

        "added_dependency": added,

        "historical_trace": trace,

        "historical_body_invoked": True,

        "original_graph_preserved": True,

        "passive_context": context,

        "independent_agent_verified": False,

        "canonical_graph_mutated": False,

        "effective_gate": "HOLD",
    }


def x120_r25_agent_projection(
    text,
    graph,
    passive_evidence,
):

    return _envelope(
        "X120_R25_AGENT_PROJECTION",
        _r25(
            text,
            graph,
            passive_evidence,
        )
    )


# ==================================================
# R26 - CONTEXTUAL ADAPTATION
# ==================================================

def x120_r26_context_adaptation(
    text,
    graph,
    passive_evidence,
):

    result = _r25(
        text,
        graph,
        passive_evidence,
    )

    return _envelope(
        "X120_R26_CONTEXT_ADAPTATION",
        {
            **result,

            "adaptation_id":
                "R26-PASSIVE-AGENT-ADAPTATION-001",

            "parent_method":
                "R25-PASSIVE-AGENT-PROJECTION-001",

            "adaptation_kind":
                "SOURCE_BOUND_CONTEXT_REUSE",

            "implementation_origin":
                "NEW_BOUNDED_R26_ADAPTATION",

            "exact_historical_r26_body_reused":
                False,

            "contextual_applicability_certified":
                False,

            "autonomous_selection_verified":
                False,
        }
    )


# ==================================================
# R25/R26/R28/R29 PROCEDURAL CHAIN
# ==================================================

def x120_r25_r29_procedural_chain(
    text,
    graph,
    passive_evidence,
):

    operation = "X120_R25_R29_PROCEDURAL_CHAIN"

    result25 = _r25(
        text,
        graph,
        passive_evidence,
    )

    if result25["status"] != (
        "AGENT_CANDIDATE_AVAILABLE"
    ):

        return _envelope(
            operation,
            {
                "status": "HOLD",

                "reason": result25.get("reason"),

                "r25": result25,

                "r28_executed": False,

                "r29_executed": False,

                "graph_after": None,
            }
        )

    intermediate = result25["graph_after"]

    before = _digest(intermediate)

    composed, trace28 = passive_scope(
        intermediate
    )

    derived, trace29 = derived_scope(
        intermediate
    )

    if _digest(intermediate) != before:
        raise ValueError(
            "INTERMEDIATE_GRAPH_MUTATED"
        )

    def validate(output, trace):

        restored = deepcopy(output)

        if trace.get("applied") is True:

            added = restored["dependencies"].pop()

            governor = result25[
                "added_dependency"
            ]["governor"]

            if (
                added.get("relation") != "PASSIVE_SCOPE"
                or added.get("dependent") != governor
                or added.get("governor") != governor
            ):
                raise ValueError(
                    "PASSIVE_SCOPE_BINDING_INVALID"
                )

        if restored != intermediate:

            raise ValueError(
                "UNRELATED_GRAPH_MUTATION"
            )

    validate(composed, trace28)
    validate(derived, trace29)

    def structure(graph):

        graph = deepcopy(graph)

        for dep in graph["dependencies"]:

            if dep.get("relation") == "PASSIVE_SCOPE":
                dep.pop("source_rule", None)

        return graph

    both_applied = (
        trace28.get("applied") is True
        and trace29.get("applied") is True
    )

    converged = (
        both_applied
        and structure(composed)
            == structure(derived)
    )

    return _envelope(
        operation,
        {
            "status": (
                "CONVERGENT_GRAPH_CANDIDATE_AVAILABLE"
                if converged
                else "HOLD"
            ),

            "r25": result25,

            "r26": {
                "parent": "R25",
                "context": result25["passive_context"],
                "origin": "NEW_BOUNDED_ADAPTATION",
                "exact_historical_body_reused": False,
            },

            "r28": {
                "operation": "COMPOSE",
                "trace": trace28,
                "graph": composed,
                "graph_sha256": _digest(composed),
            },

            "r29": {
                "operation": "DERIVE",
                "trace": trace29,
                "graph": derived,
                "graph_sha256": _digest(derived),
            },

            "composition_derivation_convergence":
                converged,

            "provenance_preserved_separately":
                True,

            "graph_after": (
                composed if converged else None
            ),

            "independent_oracle_executed":
                False,

            "full_grammar_certified":
                False,

            "new_native_method_discovered":
                False,

            "canonical_graph_mutated":
                False,

            "effective_gate": "HOLD",
        }
    )


# ==================================================
# SESSION SERIALIZATION
# ==================================================

SESSION_SCHEMA = "F10_X120_SESSION_CHECKPOINT_V1"


def _session(snapshot):

    if not isinstance(snapshot, dict):
        raise TypeError("SESSION_SNAPSHOT_REQUIRED")

    snapshot = deepcopy(snapshot)

    _text(snapshot.get("session_id"), 256)

    turns = snapshot.get("turns")

    if (
        not isinstance(turns, list)
        or len(turns) > 1024
        or any(
            not isinstance(turn, dict)
            for turn in turns
        )
    ):
        raise ValueError("TURN_INVENTORY_INVALID")

    ids = set()

    for index, turn in enumerate(turns, 1):

        identity = turn.get(
            "turn_id",
            turn.get("turn_index", index),
        )

        if type(identity) not in {str, int}:
            raise ValueError("TURN_ID_INVALID")

        if identity in ids:
            raise ValueError("DUPLICATE_TURN_ID")

        ids.add(identity)

        if turn.get("execution_authorized") is True:
            raise ValueError(
                "SESSION_EXECUTION_AUTHORITY_INVALID"
            )

    raw = json.dumps(
        snapshot,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("SESSION_SIZE_LIMIT")

    return snapshot


def seal_session(snapshot):

    snapshot = _session(snapshot)

    core = {
        "schema": SESSION_SCHEMA,

        "session_id": snapshot["session_id"],

        "turn_count": len(snapshot["turns"]),

        "snapshot": snapshot,

        "snapshot_sha256": _digest(snapshot),

        "checkpoint_kind": "WORKING_SESSION",

        "decision_authority": "KX108_ONLY",
    }

    digest = _digest(core)

    return {
        "core": core,
        "checkpoint_id": "X120-" + digest[:24],
        "integrity_sha256": digest,
    }


def restore_session(
    checkpoint,
    expected_session_id,
):

    _text(expected_session_id, 256)

    if not isinstance(checkpoint, dict):
        raise TypeError("CHECKPOINT_REQUIRED")

    core = checkpoint.get("core")

    if not isinstance(core, dict):
        raise ValueError("CHECKPOINT_CORE_INVALID")

    digest = _digest(core)

    if (
        checkpoint.get("integrity_sha256") != digest
        or checkpoint.get("checkpoint_id")
            != "X120-" + digest[:24]
        or core.get("schema") != SESSION_SCHEMA
        or core.get("decision_authority")
            != "KX108_ONLY"
        or core.get("checkpoint_kind")
            != "WORKING_SESSION"
    ):
        raise ValueError(
            "SESSION_CHECKPOINT_INTEGRITY_FAILURE"
        )

    snapshot = _session(core.get("snapshot"))

    if (
        _digest(snapshot) != core["snapshot_sha256"]
        or snapshot["session_id"] != expected_session_id
        or core["session_id"] != expected_session_id
        or core["turn_count"] != len(snapshot["turns"])
    ):
        raise ValueError(
            "SESSION_CONTEXT_DIVERGENCE"
        )

    return snapshot


def x120_session_checkpoint(snapshot):

    checkpoint = seal_session(snapshot)

    return _envelope(
        "X120_SESSION_CHECKPOINT",
        {
            "status": "SESSION_CHECKPOINT_AVAILABLE",

            "checkpoint": checkpoint,

            "checkpoint_file_written": False,

            "working_session_preserved": True,

            "native_memory_written": False,

            "authenticity_verified": False,
        }
    )


def x120_session_reload(
    checkpoint,
    expected_session_id,
):

    snapshot = restore_session(
        checkpoint,
        expected_session_id,
    )

    return _envelope(
        "X120_SESSION_RELOAD",
        {
            "status": "SESSION_SNAPSHOT_RESTORED",

            "snapshot": snapshot,

            "snapshot_sha256": _digest(snapshot),

            "turn_count": len(snapshot["turns"]),

            "integrity_verified": True,

            "native_session_object_rehydrated": False,

            "fresh_process_execution_verified": False,

            "anaphora_resolved": False,

            "hardcoded_anaphora_used": False,

            "native_memory_written": False,
        }
    )
