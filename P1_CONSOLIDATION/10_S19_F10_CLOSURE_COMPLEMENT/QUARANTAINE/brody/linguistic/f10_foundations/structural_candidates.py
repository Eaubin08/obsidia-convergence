
"""Native F10 X02/X03 structural candidate interface.

Historical transformations operate on actual P1 evidence.
No candidate is selected or promoted here.
"""

from copy import deepcopy
import hashlib

from .rsc_complement_adapter import (
    reconstruct_complement_candidates,
)

from .existing_rule_reconstructor import (
    reconstruct_existing_rule_relations,
)


def reconstruct_f10_structural_candidates(frame):

    raw = getattr(frame, "raw", None)
    analysis = getattr(
        frame, "structural_analysis", None
    )

    if not isinstance(raw, str):
        raise ValueError("NATIVE_FRAME_REQUIRED")

    if not isinstance(analysis, dict):
        raise ValueError("NATIVE_ANALYSIS_REQUIRED")

    digest = hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()

    if analysis.get("original") != raw:
        raise ValueError("P1_ORIGINAL_MISMATCH")

    if analysis.get(
        "provenance", {}
    ).get("source_sha256") != digest:
        raise ValueError("P1_SOURCE_HASH_MISMATCH")

    language = analysis.get("language")

    expected = {
        "fr": "BRODY_STRUCTURAL_LANGUAGE_V0",
        "en": "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1",
    }

    if expected.get(language) != analysis.get("schema"):
        raise ValueError("P1_SCHEMA_UNSUPPORTED")

    if language not in expected:
        raise ValueError("P1_LANGUAGE_UNSUPPORTED")

    before = deepcopy(analysis)

    results = {}
    errors = {}

    for name, engine in (
        ("X02", reconstruct_complement_candidates),
        ("X03", reconstruct_existing_rule_relations),
    ):

        try:

            result = engine(deepcopy(frame))

            if not isinstance(result, dict):
                raise ValueError(
                    "INVALID_NATIVE_RESULT"
                )

            if result.get("source_sha256") != digest:
                raise ValueError(
                    "RESULT_SOURCE_HASH_MISMATCH"
                )

            if result.get(
                "decision_authority"
            ) != "KX108_ONLY":
                raise ValueError(
                    "INVALID_DECISION_BOUNDARY"
                )

            if result.get("verified_fact") is not False:
                raise ValueError(
                    "VERIFIED_FACT_FORBIDDEN"
                )

            if result.get("memory_write") is not False:
                raise ValueError(
                    "MEMORY_WRITE_FORBIDDEN"
                )

            if result.get("action_authorized") is not False:
                raise ValueError(
                    "ACTION_AUTHORIZATION_FORBIDDEN"
                )

            results[name] = result

        except Exception as exc:

            errors[name] = {
                "error_type": type(exc).__name__,
                "status": "HOLD_NATIVE_CONTRACT",
            }

    if frame.structural_analysis != before:
        raise RuntimeError("P1_SOURCE_MUTATION")

    usable = {
        name: record
        for name, record in results.items()
        if record.get("status") != "HOLD"
    }

    return {
        "schema": "F10_STRUCTURAL_CANDIDATES_V1",
        "source_sha256": digest,
        "language": language,
        "p1_schema": analysis.get("schema"),
        "status": (
            "HISTORICAL_CANDIDATES_AVAILABLE"
            if usable else "HOLD"
        ),
        "native_results": results,
        "native_errors": errors,
        "native_statuses": {
            name: record.get("status")
            for name, record in results.items()
        },
        "p1_unresolved": deepcopy(
            analysis.get("unresolved", [])
        ),
        "selected_relation": None,
        "verified_fact": False,
        "memory_write": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def merge_f10_candidate_diagnostics(diagnostics, candidates):
    """Preserve native candidate evidence without promoting it."""

    if not isinstance(diagnostics, dict):
        raise ValueError("NATIVE_DIAGNOSTICS_REQUIRED")

    merged = deepcopy(diagnostics)

    if not isinstance(candidates, dict):
        return merged

    if candidates.get("decision_authority") != "KX108_ONLY":
        return merged

    if candidates.get("verified_fact") is not False:
        return merged

    if candidates.get("memory_write") is not False:
        return merged

    if candidates.get("execution_authorized") is not False:
        return merged

    native_results = candidates.get("native_results", {})

    if not isinstance(native_results, dict):
        return merged

    evidence = []

    for milestone in ("X02", "X03"):

        result = native_results.get(milestone)

        if not isinstance(result, dict):
            continue

        if result.get("source_sha256") != candidates.get(
            "source_sha256"
        ):
            continue

        evidence.append({
            "milestone": milestone,
            "schema": result.get("schema"),
            "status": result.get("status"),
            "source_sha256": result.get("source_sha256"),
            "native_candidate_record": deepcopy(result),
            "candidate_only": True,
            "verified_fact": False,
        })

    merged["f10_candidate_evidence"] = evidence

    merged["f10_native_statuses"] = deepcopy(
        candidates.get("native_statuses", {})
    )

    merged["f10_native_errors"] = deepcopy(
        candidates.get("native_errors", {})
    )

    merged["f10_candidate_selection_authorized"] = False

    # Existing symptoms and established preconditions
    # remain unchanged until the native method contract
    # explicitly defines how these records are consumed.


    observed_symptoms = set()

    expected_schemas = {
        "X02": "F10_X2_RSC_COMPLEMENT_CANDIDATES_V1",
        "X03": "F10_X3_EXISTING_RULE_RELATIONS_V1",
    }

    for item in evidence:

        milestone = item["milestone"]
        result = item["native_candidate_record"]

        if result.get("schema") != expected_schemas.get(
            milestone
        ):
            continue

        if result.get("decision_authority") != "KX108_ONLY":
            continue

        if result.get("verified_fact") is not False:
            continue

        if result.get("memory_write") is not False:
            continue

        if result.get("action_authorized") is not False:
            continue

        if result.get("selected_relation") is not None:
            continue

        status = result.get("status")

        if status == "HOLD" or result.get("truncated"):
            continue

        if status not in {
            "UNKNOWN",
            "AMBIGUOUS",
            "SOURCE_BOUND_CANDIDATES",
        }:
            continue

        if status == "AMBIGUOUS":
            observed_symptoms.add("ambiguity")

        if status == "UNKNOWN":
            observed_symptoms.add("insufficient")
            observed_symptoms.add("evidence")

        if milestone == "X02":

            unresolved = result.get("unresolved", [])

        else:

            unresolved = result.get(
                "unresolved_preserved", []
            )

            if result.get("ambiguities_preserved"):
                observed_symptoms.add("ambiguity")

            if result.get("token_ambiguities_preserved"):
                observed_symptoms.add("ambiguity")

        if isinstance(unresolved, list) and unresolved:
            observed_symptoms.add("unresolved")
            observed_symptoms.add("evidence")

    previous_symptoms = merged.get("symptoms")

    if not isinstance(previous_symptoms, list):
        raise ValueError("NATIVE_SYMPTOM_CONTRACT_INVALID")

    if not all(
        isinstance(value, str)
        for value in previous_symptoms
    ):
        raise ValueError("NATIVE_SYMPTOM_TYPE_INVALID")

    merged["symptoms"] = list(dict.fromkeys(
        previous_symptoms + sorted(observed_symptoms)
    ))

    merged["f10_observed_diagnostic_symptoms"] = sorted(
        observed_symptoms
    )

    merged["f10_diagnostic_symptom_additions"] = sorted(
        observed_symptoms - set(previous_symptoms)
    )

    merged["f10_diagnostic_input_status"] = (
        "OBSERVED_SYMPTOMS_AVAILABLE"
        if observed_symptoms
        else "NO_ADDITIONAL_SYMPTOMS"
    )

    merged["f10_relation_promotion"] = False
    merged["f10_preconditions_modified"] = False

    return merged
