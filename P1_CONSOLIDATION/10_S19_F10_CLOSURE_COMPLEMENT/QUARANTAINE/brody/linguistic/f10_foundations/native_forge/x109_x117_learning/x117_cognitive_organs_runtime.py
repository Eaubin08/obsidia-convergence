
from copy import deepcopy
from importlib import import_module
from pathlib import Path
from dataclasses import asdict, is_dataclass
from enum import Enum
import hashlib
import json
import math

from .. import construction

from .x117_sigma_structural import (
    build_f10_structural_signal,
)

from .x117_b6_projection import (
    adapt_method_to_b6_doc,
)

from .x117_causal_primitives import (
    check_method_admissibility,
)

from .x115_x117_routing_runtime import (
    _generalized,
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


def _integer(value, limit=1000000):

    if (
        type(value) is not int
        or not 0 <= value <= limit
    ):

        raise ValueError("INTEGER_FIELD_INVALID")

    return value


def _ratio(value):

    if (
        type(value) not in {int, float}
        or not math.isfinite(value)
        or not 0 <= value <= 1
    ):

        raise ValueError("RATIO_INVALID")

    return float(value)


def _strings(values, limit=1024):

    if (
        not isinstance(values, list)
        or len(values) > limit
        or any(
            not isinstance(item, str)
            or not item
            or len(item) > 8192
            for item in values
        )
    ):

        raise ValueError("STRING_INVENTORY_INVALID")

    return deepcopy(values)


def _plain(value):

    if isinstance(value, Enum):
        return _plain(value.value)

    if is_dataclass(value):
        return _plain(asdict(value))

    if isinstance(value, dict):
        return {
            str(k): _plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]

    if isinstance(value, (str, int, float, bool)):
        return value

    if value is None:
        return None

    raise TypeError(
        "NON_SERIALIZABLE_NATIVE_RESULT:"
        + type(value).__name__
    )


def _blocked(operation, exc):

    return _envelope(
        operation,
        {
            "status": "HOLD",
            "reason": "NATIVE_DEPENDENCY_UNAVAILABLE",
            "error_type": type(exc).__name__,
            "detail": str(exc)[:2048],
            "fallback_engine_used": False,
        }
    )


# ==================================================
# THERMO AND GENCOIN SHADOW
# ==================================================

def thermo_observation(
    *,
    session_id,
    truth_score,
    mismatch_score,
    sigma_pressure,
    memory_hits,
    answer_text,
):

    _text(session_id, 256)
    truth_score = _ratio(truth_score)
    mismatch_score = _ratio(mismatch_score)

    if sigma_pressure not in {
        "LOW", "MEDIUM", "HIGH"
    }:

        raise ValueError("SIGMA_PRESSURE_INVALID")

    _integer(memory_hits)

    if (
        not isinstance(answer_text, str)
        or len(answer_text) > 65536
    ):

        raise ValueError("ANSWER_TEXT_INVALID")

    from apps.obsidia_api.brody_thermodynamics_signal import (
        build_thermodynamics_packet,
    )

    from apps.obsidia_api.brody_thermo_coherence_time_unified import (
        build_unified_thermo_coherence_time_packet,
    )

    from apps.obsidia_api.brody_gencoin_shadow_value import (
        build_gencoin_shadow_value_packet,
    )

    sigma_packet = {
        "version": "SIGMA_CALIBRATION_PACKET_V1",
        "calibration_status": "CALLER_SUPPLIED_UNCERTIFIED",
        "usable_for_thermodynamics": True,
        "truth_score": round(truth_score, 4),
        "sigma_score": round(truth_score, 4),
        "sigma_pressure": sigma_pressure,

        # Caller-supplied scores are not certified.
        "usable_for_gencoin": False,
    }

    anti_mismatch_packet = {
        "version": "ANTI_MISMATCH_SIGNAL_V1",
        "mismatch_score": round(mismatch_score, 4),

        "risk_level": (
            "HIGH" if mismatch_score >= 0.5
            else "MEDIUM" if mismatch_score >= 0.2
            else "LOW"
        ),
    }

    memory_chain = {
        "present": memory_hits > 0,
        "hit_count": memory_hits,
    }

    true_voice = {
        "final_answer": answer_text,
    }

    wrapped = build_thermodynamics_packet(
        sigma_packet=sigma_packet,
        anti_mismatch_packet=anti_mismatch_packet,
        true_voice_snapshot=true_voice,
        memory_chain=memory_chain,
    )

    thermo = wrapped.get(
        "thermodynamics_packet",
        wrapped,
    )

    unified = (
        build_unified_thermo_coherence_time_packet(
            payload={
                "thermodynamics_packet": thermo,

                "sigma_packet": sigma_packet,

                "anti_mismatch_packet":
                    anti_mismatch_packet,

                "memory_response_chain_snapshot":
                    memory_chain,

                # A session identifier is not temporal or replay evidence.
                "temporal_context_snapshot": {},

                "action_risk":
                    "readonly_cognitive_loop_probe",
            }
        )
    )

    shadow_wrap = build_gencoin_shadow_value_packet(
        sigma_packet=sigma_packet,
        anti_mismatch_packet=anti_mismatch_packet,
        thermodynamics_packet=thermo,
        true_voice_snapshot=true_voice,
        memory_chain=memory_chain,
        has_proof_readonly=False,
    )

    shadow = shadow_wrap.get(
        "gencoin_shadow_packet",
        shadow_wrap,
    )

    ts = thermo.get("scores", {})
    us = unified.get("scores", {})
    ss = shadow.get("shadow_scores", {})

    return {
        "authority": "KX108_ONLY",
        "readonly": True,
        "auto_apply": False,

        "stability_state":
            thermo.get("stability_state"),

        "dissipation_score":
            ts.get("dissipation_score"),

        "coherence_temperature":
            ts.get("coherence_temperature"),

        "energy_efficiency":
            us.get("energy_efficiency"),

        "thermo_debt":
            us.get("thermo_debt"),

        "composite_temperature":
            unified.get("composite_temperature"),

        "cognitive_value":
            ss.get("cognitive_value"),

        "thermodynamics_packet": _plain(thermo),
        "unified_packet": _plain(unified),
        "shadow_packet": _plain(shadow),

        "ledger_invoked": False,
        "shadow_value_eligibility_granted": False,
        "memory_material_quality_established": False,
        "temporal_replay_inputs_established": False,

        "scores_origin":
            "CALLER_SUPPLIED_UNCERTIFIED",

        "proof_present": False,

        "current_physical_cost_measured": False,

        "sovereign_decision": False,
    }


def x117_thermo_observation(
    session_id,
    truth_score,
    mismatch_score,
    sigma_pressure,
    memory_hits,
    answer_text="",
):

    operation = "X117_THERMO_OBSERVATION"

    try:

        result = thermo_observation(
            session_id=session_id,
            truth_score=truth_score,
            mismatch_score=mismatch_score,
            sigma_pressure=sigma_pressure,
            memory_hits=memory_hits,
            answer_text=answer_text,
        )

    except ImportError as exc:

        return _blocked(operation, exc)

    return _envelope(
        operation,
        {
            "status": "TELEMETRY_AVAILABLE",
            "telemetry": result,
            "native_thermo_invoked": True,
            "native_shadow_invoked": True,
            "ledger_binding": "PENDING",
            "independent_truth_verified": False,
            "effective_gate": "HOLD",
        }
    )


# ==================================================
# SIGMA STRUCTURAL SIGNAL
# ==================================================

def x117_sigma_structural_signal(
    case,
    observation,
    method_id,
    method_version,
    provenance,
    relevant_experiences,
    contradictions,
    unknowns,
    truth_score,
    mismatch_score,
):

    operation = "X117_SIGMA_STRUCTURAL_SIGNAL"

    if (
        not isinstance(case, dict)
        or not isinstance(observation, dict)
    ):

        raise TypeError("CASE_OBSERVATION_REQUIRED")

    case = deepcopy(case)
    observation = deepcopy(observation)

    identity = _text(case.get("case_id"), 1024)

    _text(case.get("surface"))

    if case.get("language") not in {"en", "fr"}:

        raise ValueError("LANGUAGE_UNSUPPORTED")

    if observation.get("case_id") != identity:

        raise ValueError("CASE_IDENTITY_DIVERGENCE")

    if (
        observation.get("readonly") is not True
        or observation.get("authority") != "KX108_ONLY"
        or observation.get("verified_fact") is True
    ):

        raise ValueError("OBSERVATION_BOUNDARY_INVALID")

    for field in (
        "subject", "direct_object", "agent"
    ):

        _integer(observation.get(field), 4096)

    _text(observation.get("status"), 256)

    for value in (
        method_id, method_version, provenance
    ):

        _text(value, 1024)

    if truth_score is not None:

        truth_score = _ratio(truth_score)

    mismatch_score = _ratio(mismatch_score)

    result = build_f10_structural_signal(
        case=case,
        obs=observation,
        method_id=method_id,
        method_version=method_version,
        provenance=provenance,

        relevant_experiences=
            _strings(relevant_experiences),

        contradictions=
            _strings(contradictions),

        unknowns=
            _strings(unknowns),

        truth_score=truth_score,
        mismatch_score=mismatch_score,
    )

    return _envelope(
        operation,
        {
            "status": "STRUCTURAL_SIGNAL_AVAILABLE",

            "signal": result,

            "signal_sha256": _digest(result),

            "reference_sha256": _digest(case),

            "observation_sha256":
                _digest(observation),

            "full_surface_sha256":
                hashlib.sha256(
                    case["surface"].encode("utf-8")
                ).hexdigest(),

            "historical_signal_builder_invoked": True,

            "observation_origin": "CALLER_SUPPLIED",

            "independent_truth_verified": False,

            "relations_modified": False,
        }
    )


# ==================================================
# SIGMA REAL MEMORY PROMOTION GUARD
# ==================================================

def x117_sigma_guard_review(
    signal,
    expected_signal_sha256,
):

    operation = "X117_SIGMA_GUARD_REVIEW"

    if not isinstance(signal, dict):

        raise TypeError("SIGNAL_REQUIRED")

    signal = deepcopy(signal)

    if _digest(signal) != expected_signal_sha256:

        raise ValueError("SIGNAL_HASH_DIVERGENCE")

    reliability = signal["evidence_reliability"]

    truth = reliability["truth_score"]

    if truth is not None:

        truth = _ratio(truth)

    mismatch = _ratio(
        reliability["mismatch_score"]
    )

    contradictions = _strings(
        signal["identified_contradictions"]
    )

    unknowns = _strings(
        signal["unknowns"]
    )

    relations = signal["relations"]

    for field in (
        "subject", "direct_object", "agent"
    ):

        _integer(relations[field], 4096)

    if (
        signal["family"] == "C_LEGITIMATE_AMBIGUITY"
        and not signal["preserved_ambiguities"]
    ):

        contradictions.append(
            "AMBIGUITY_ERASED"
        )

    if (
        signal["family"] == "D_FALSE_GAIN"
        and (
            relations["subject"] > 0
            or relations["direct_object"] > 0
        )
    ):

        contradictions.append(
            "FALSE_ATTACHMENT_ON_INVALID"
        )

    try:

        from apps.obsidia_api.brody_memory_promotion_guard import (
            build_memory_promotion_guard_packet,
        )

    except ImportError as exc:

        return _blocked(operation, exc)

    result = build_memory_promotion_guard_packet(
        request_text="F10 readonly structural review",

        sigma_packet={
            "version":
                "SIGMA_CALIBRATION_PACKET_V1",

            "truth_score": truth,
            "sigma_score": truth,

            "usable_for_thermodynamics": False,
            "usable_for_gencoin": False,
        },

        anti_mismatch_packet={
            "version": "ANTI_MISMATCH_SIGNAL_V1",
            "mismatch_score": mismatch,

            "risk_level": (
                "HIGH" if mismatch >= 0.5
                else "LOW"
            ),
        },
    )

    guard = result[
        "memory_promotion_guard_packet"
    ]

    return _envelope(
        operation,
        {
            "status": "GUARD_OBSERVATION_AVAILABLE",

            "guard_packet": _plain(guard),

            "signal_sha256":
                expected_signal_sha256,

            "contradictions": contradictions,

            "unknowns": unknowns,

            "guard_invoked": True,

            "sigma_bus_certified": False,

            "independent_observation_verified": False,

            "synthetic_repair_proposal_created": False,

            "fake_base_sha256_used": False,

            "kx108_ticket_requested": False,

            "effective_gate": "HOLD",

            "memory_promotion_authorized": False,
        }
    )


# ==================================================
# WORLD IMAGE STRUCTURAL HYPOTHESIS
# ==================================================

def x117_world_image_hypothesis(
    hypothesis_id,
    family,
    antecedent_node,
    rel_verb_node,
    proposed_edges,
    missing_nodes=None,
):

    operation = "X117_WORLD_IMAGE_HYPOTHESIS"

    for value in (
        hypothesis_id,
        family,
        antecedent_node,
        rel_verb_node,
    ):

        _text(value, 1024)

    if antecedent_node == rel_verb_node:

        raise ValueError("NODE_IDENTITIES_NOT_DISTINCT")

    if (
        not isinstance(proposed_edges, list)
        or len(proposed_edges) > 256
    ):

        raise ValueError("EDGE_INVENTORY_INVALID")

    edges = []

    for row in proposed_edges:

        if (
            not isinstance(row, (list, tuple))
            or len(row) != 3
        ):

            raise ValueError("EDGE_CONTRACT_INVALID")

        a, b, relation = row

        for value in (a, b, relation):

            _text(value, 1024)

        edges.append(
            (a, b, relation)
        )

    missing = _strings(
        missing_nodes or [],
        limit=256,
    )

    try:

        from .x117_world_image_bridge import (
            evaluate_hypothesis_with_world_image,
        )

    except ImportError as exc:

        return _blocked(operation, exc)

    result = evaluate_hypothesis_with_world_image(
        hypothesis_id=hypothesis_id,
        family=family,
        antecedent_node=antecedent_node,
        rel_verb_node=rel_verb_node,
        proposed_edges=edges,
        missing_nodes=missing,
    )

    return _envelope(
        operation,
        {
            "status":
                "WORLD_IMAGE_OBSERVATION_AVAILABLE",

            "world_image_observation":
                _plain(result),

            "historical_bridge_invoked": True,

            "native_scene_graph_invoked": True,

            "native_m41_representation_invoked": True,

            "evidence_origin": "SIMULATED_HYPOTHESIS",

            "world_fact_verified": False,

            "grammar_parser_replaced": False,

            "alternative_selected": False,

            "sandbox_authorized": False,

            "effective_gate": "HOLD",
        }
    )


# ==================================================
# MULTIDIMENSIONAL COGNITIVE MEMORY
# ==================================================

def x117_multidimensional_memory():

    operation = "X117_MULTIDIMENSIONAL_MEMORY"

    try:

        from .x117_cognitive_memory import (
            build_f10_cognitive_memory,
            run_all_7_intents,
            CANONICAL_34_TREES,
        )

    except ImportError as exc:

        return _blocked(operation, exc)

    if len(CANONICAL_34_TREES) != 34:

        raise ValueError("CANONICAL_TREE_COUNT_DIVERGENCE")

    # Historical in-memory reconstruction.
    # This is not a write into the live memory store.

    index, engine = build_f10_cognitive_memory()

    results = run_all_7_intents(engine)

    if len(results) != 7:

        raise ValueError("MEANING_INTENT_COUNT_DIVERGENCE")

    return _envelope(
        operation,
        {
            "status":
                "HISTORICAL_MEMORY_QUERY_AVAILABLE",

            "meaning_queries": _plain(results),

            "meaning_query_count": len(results),

            "canonical_tree_count":
                len(CANONICAL_34_TREES),

            "historical_memory_builder_invoked": True,

            "multidimensional_engine_invoked": True,

            "historical_experiences_reconstructed": True,

            "historical_causal_claims_replayed":
                True,

            "historical_claims_independently_reverified":
                False,

            "memory_scope":
                "ISOLATED_HISTORICAL_RECONSTRUCTION",

            "live_fractal_memory_connected": False,

            "live_memory_store_written": False,

            "native_memory_promotion_authorized":
                False,
        }
    )


# ==================================================
# B6 PROCEDURAL PROJECTION
# ==================================================

def x117_b6_procedural_projection(
    method_id=None,
):

    operation = "X117_B6_PROCEDURAL_PROJECTION"

    records = _generalized()

    if method_id is not None:

        _text(method_id, 256)

        records = [
            row for row in records
            if row["method_id"] == method_id
        ]

    projected = []

    for record in records:

        document = adapt_method_to_b6_doc(
            deepcopy(record)
        )

        if (
            document.get("readonly") is not True
            or document.get("decision_authority")
                != "KX108_ONLY"
            or document.get("emits_act") is not False
            or document.get("memory_write") is not False
        ):

            raise ValueError(
                "B6_PROJECTION_BOUNDARY_INVALID"
            )

        projected.append({
            **document,

            "historical_method_sha256":
                _digest(record),

            "projection_origin":
                "HISTORICAL_PROCEDURAL_MEMORY",

            "current_proof_verified": False,

            "current_memory_admitted": False,
        })

    return _envelope(
        operation,
        {
            "status": (
                "B6_PROJECTIONS_AVAILABLE"
                if projected else "HOLD"
            ),

            "documents": projected,

            "document_count": len(projected),

            "historical_adapter_invoked": True,

            "method_payload_preserved": True,

            "native_memory_ingestion_invoked": False,

            "document_projection_only": True,

            "multidimensional_memory_replaced": False,

            "live_memory_written": False,
        }
    )


# ==================================================
# CAUSAL ADMISSIBILITY
# ==================================================

def x117_causal_admissibility(
    method_id,
    target_family,
    baseline_pass,
    candidate_pass,
    regressions,
):

    _text(method_id, 256)
    _text(target_family, 1024)

    _integer(baseline_pass)
    _integer(candidate_pass)

    regressions = _strings(regressions)

    result = check_method_admissibility(
        method_id=method_id,
        target_family=target_family,
        baseline_pass=baseline_pass,
        candidate_pass=candidate_pass,
        regressions=regressions,
    )

    return _envelope(
        "X117_CAUSAL_ADMISSIBILITY",
        {
            "historical_advisory_result":
                _plain(result),

            "historical_gate_invoked": True,

            "measurement_origin": "CALLER_SUPPLIED",

            "causal_improvement_verified": False,

            "complete_preconditions_verified": False,

            "independent_regression_verified": False,

            "method_admitted": False,

            "effective_gate": "HOLD",
        }
    )
