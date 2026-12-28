
from copy import deepcopy

from .. import construction

from .x62_complete_realizer import (
    realize_complete_tree,
)

from .x62_native_bridge import (
    _features,
    _parse,
)

from .x62_reference import (
    generation_reference,
    clause_bounds,
    role_reference,
)

from .x62_projection import projected

from .x62_blocked_requirements import REQUIRED


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "candidate_selection": None,
            "execution_authorized": False,
            "memory_write": False,
        }
    )


def x62_complete_generation(tree, language):

    if language not in {"fr", "en"}:

        raise ValueError("LANGUAGE_UNSUPPORTED")

    if not isinstance(tree, dict):

        raise TypeError("TREE_REQUIRED")

    output = realize_complete_tree(
        deepcopy(tree),
        language=language,
    )

    status = (
        "HOLD"
        if output.get("limitation_reason")
        else "REALIZATION_AVAILABLE"
    )

    return _envelope(
        "X62_COMPLETE_GENERATION",
        {
            "status": status,
            "realization": output,
            "request_provenance": "CALLER_SUPPLIED",
            "semantic_equivalence_verified": False,
        }
    )


def x62_generation_contract_evaluate(
    text,
    tree,
    features,
    evaluate_projection=True,
):

    if type(evaluate_projection) is not bool:

        raise TypeError("PROJECTION_FLAG_INVALID")

    tree = deepcopy(tree)
    features = deepcopy(features)

    bounds = _features(
        text, tree, features
    )

    # Compile independent expectations first.

    try:

        reference = generation_reference(
            text,
            tree,
            features,
        )

        roles = role_reference(
            text,
            tree,
            features,
            bounds,
        )

    except ValueError as exc:

        return _envelope(
            "X62_GENERATION_CONTRACT_EVALUATE",
            {
                "status": "HOLD",
                "reason": str(exc),
                "producer_executed": False,
                "reference_complete": False,
            }
        )

    digest = construction._digest({
        "reference": reference,
        "roles": roles,
    })

    # Producer receives only the proposition request.
    # It never receives the expected sentence.

    observed = realize_complete_tree(
        deepcopy(reference["request"]),
        language=tree["lang"],
    )

    errors = []

    expected_leaves = reference["leaves"]

    actual_leaves = observed.get(
        "clauses", []
    )

    if observed.get("limitation_reason"):

        errors.append(
            observed["limitation_reason"]
        )

    if observed.get("text") != reference["expected"]:

        errors.append(
            "WRONG_REALIZATION"
        )

    leaf_checks = []

    for index, (actual, gold) in enumerate(
        zip(actual_leaves, expected_leaves)
    ):

        mismatches = []

        for key, value in gold.items():

            observed_key = (
                "object" if key == "obj" else key
            )

            if actual.get(observed_key) != value:

                mismatches.append({
                    "field": key,
                    "expected": value,
                    "observed": actual.get(
                        observed_key
                    ),
                })

        leaf_checks.append({
            "index": index,
            "matched": not mismatches,
            "mismatches": mismatches,
        })

    if (
        len(actual_leaves) != len(expected_leaves)
        or any(
            not item["matched"]
            for item in leaf_checks
        )
    ):

        errors.append("LEAF_CONSTRAINT_LOSS")

    if (
        observed.get("decision_authority") != "KX108_ONLY"
        or observed.get("is_world_fact_established") is not False
    ):

        raise ValueError("INVALID_AUTHORITY_BOUNDARY")

    projection = {
        "status": "NOT_REQUESTED"
    }

    if evaluate_projection:

        if observed.get("text") != text:

            projection = {
                "status": "HOLD",
                "reason":
                    "GENERATED_SOURCE_SPANS_NOT_EQUIVALENT",
            }

        elif not roles:

            projection = {
                "status": "HOLD",
                "reason":
                    "NO_INDEPENDENT_NOMINAL_REFERENCE",
            }

        else:

            analysis = _parse(
                observed["text"],
                tree["lang"],
            )

            projection_errors, witnessed = projected(
                analysis,
                observed["text"],
                {"nominals": roles},
            )

            projection = {
                "status": (
                    "PASS"
                    if not projection_errors
                    else "PARTIAL"
                    if witnessed
                    else "FAIL"
                ),
                "errors": projection_errors,
                "witnessed": witnessed,
                "reference_count": len(roles),
            }

    if construction._digest({
        "reference": reference,
        "roles": roles,
    }) != digest:

        raise ValueError("INDEPENDENT_REFERENCE_MUTATED")

    status = (
        "PASS" if not errors
        else "HOLD"
        if observed.get("limitation_reason")
        else "PARTIAL"
        if observed.get("text")
        else "FAIL"
    )

    return _envelope(
        "X62_GENERATION_CONTRACT_EVALUATE",
        {
            "status": status,
            "reference": reference,
            "reference_sha256": digest,
            "realization": observed,
            "errors": sorted(set(errors)),
            "leaf_checks": leaf_checks,
            "relational_projection": projection,
            "independent_role_references": roles,
            "oracle_before_producer": True,
            "expected_text_supplied_to_producer": False,
            "full_semantic_equivalence_verified": False,
        }
    )


def x62_blocked_contract_requirements(
    family,
    evidence=None,
):

    if not isinstance(family, str):

        raise TypeError("FAMILY_REQUIRED")

    if evidence is None:

        evidence = {}

    if not isinstance(evidence, dict):

        raise TypeError("EVIDENCE_OBJECT_REQUIRED")

    if family.startswith("cross_depth_"):

        route = (
            "french_grammar.parse_utterance"
        )

        required = [
            "full_morphosyntactic_graph",
            "recursive_scope",
            "acceptable_interclause_attachments",
            "reference_constraints",
        ]

    elif family in REQUIRED:

        route, fields = REQUIRED[family]

        required = fields.split(";")

    else:

        return _envelope(
            "X62_BLOCKED_CONTRACT_REQUIREMENTS",
            {
                "family": family,
                "status": "HOLD",
                "reason": "UNKNOWN_BLOCKED_FAMILY",
            }
        )

    present = [
        key for key in required
        if key in evidence and evidence[key] is not None
    ]

    missing = [
        key for key in required
        if key not in present
    ]

    return _envelope(
        "X62_BLOCKED_CONTRACT_REQUIREMENTS",
        {
            "family": family,
            "native_route": route,
            "required_evidence": required,
            "present_fields": present,
            "missing_fields": missing,
            "field_coverage_complete": not missing,
            "evidence_provenance": "CALLER_SUPPLIED",
            "evidence_semantically_validated": False,
            "status": "HOLD",
            "reason": (
                "INDEPENDENT_EVIDENCE_INCOMPLETE"
                if missing
                else "INDEPENDENT_EVIDENCE_VALIDATION_REQUIRED"
            ),
        }
    )
