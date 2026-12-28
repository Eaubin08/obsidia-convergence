
from copy import deepcopy
from collections import Counter
import sqlite3

from .. import construction

from .x65_cross_scorer import (
    observed_facts,
    metrics,
)

from .x66_scope_contract import (
    scope_actual,
)

from .x63_x65_native_bridge import (
    _ordered_facts,
)

from .x66_x68_native_bridge import (
    _validate_turns,
)

from .x68_discourse_references import (
    resolve_contextual_antecedents,
)

from .x69_complete_scorer import (
    gold_facts,
    voice_details,
    context_details,
    FIRST,
)

from .x70_nominal_compiler import annotate

from .x70_nominal_scorer import (
    branch_gold,
    branch_observed,
)

from .x71_structural_diversity import stats

from .x62_native_bridge import (
    _corpus_path,
    _file_sha,
    CORPUS_SHA256,
)

from .x72_native_clause_realization import (
    realize_extended_clause_tree,
)

from .x72_transversal_contracts import (
    build_grammatical_observation_envelope,
    run_isolated_roundtrip,
    build_experience_record_candidate,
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


def _text(text, language):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise ValueError("SOURCE_TEXT_INVALID")


def _span(value, length):

    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or any(type(v) is not int for v in value)
        or not 0 <= value[0] < value[1] <= length
    ):
        raise ValueError("SOURCE_SPAN_INVALID")


def _row(row):

    if not isinstance(row, dict):
        raise TypeError("CASE_REQUIRED")

    row = deepcopy(row)

    text = row.get("text")

    _text(text, row.get("language"))

    plan = row.get("ast")
    clauses = row.get("clauses")
    geometry = row.get("geometry")
    context = row.get("context")

    if not isinstance(plan, dict):
        raise TypeError("INDEPENDENT_AST_REQUIRED")

    if not isinstance(geometry, dict):
        raise TypeError("GEOMETRY_REQUIRED")

    if not isinstance(context, dict):
        raise TypeError("CONTEXT_REQUIRED")

    if (
        not isinstance(clauses, list)
        or not 1 <= len(clauses) <= 32
        or len(plan.get("clauses", []))
            != len(clauses)
    ):
        raise ValueError("CLAUSE_COVERAGE_INVALID")

    if not isinstance(
        row.get("scope_extension"), dict
    ):
        raise TypeError("SCOPE_EXTENSION_REQUIRED")

    bounds = geometry.get(
        "clause_content_spans"
    )

    if (
        not isinstance(bounds, list)
        or len(bounds) != len(clauses)
    ):
        raise ValueError("GEOMETRY_COVERAGE_INVALID")

    previous_end = 0

    for clause, span in zip(
        clauses, bounds, strict=True
    ):

        if not isinstance(clause, dict):
            raise TypeError("CLAUSE_INVALID")

        _span(span, len(text))

        if (
            span[0] < previous_end
            or list(clause["span"]) != list(span)
        ):
            raise ValueError("CLAUSE_GEOMETRY_DIVERGENCE")

        previous_end = span[1]

        for field in ("subject", "predicate"):

            _span(clause[field], len(text))

            a, b = clause[field]

            if not span[0] <= a < b <= span[1]:
                raise ValueError(
                    "CLAUSE_ANCHOR_DIVERGENCE:" + field
                )

        if clause.get("agent_span"):
            _span(clause["agent_span"], len(text))

    if not isinstance(context.get("oracle"), dict):
        raise TypeError("CONTEXT_ORACLE_REQUIRED")

    if type(context.get("inventory_complete")) is not bool:
        raise TypeError("INVENTORY_FLAG_INVALID")

    _text(
        context.get("query"),
        row["language"],
    )

    _validate_turns(
        context["turns"],
        row["language"],
        context["scope_id"],
    )

    q = context["oracle"]

    _span(
        q["mention_span"],
        len(context["query"]),
    )

    candidates = q.get("candidates")

    if (
        not isinstance(candidates, list)
        or any(
            not isinstance(item, str)
            for item in candidates
        )
    ):
        raise ValueError("REFERENCE_CANDIDATES_INVALID")

    if q.get("selected") is not None:

        if (
            not context["inventory_complete"]
            or q.get("exhaustive") is not True
            or candidates != [q["selected"]]
        ):
            raise ValueError("ORACLE_SELECTION_INVALID")

    return row


def _parse(text, language):

    from brody.linguistic.french_grammar import (
        parse_utterance,
    )

    frame = parse_utterance(
        text,
        language=language,
    )

    analysis = frame.structural_analysis

    if not isinstance(analysis, dict):
        raise TypeError("NATIVE_P1_REQUIRED")

    return analysis


def _resolve_context(
    turns,
    *,
    current_text,
    language,
    scope_id,
    inventory_complete,
):

    result = resolve_contextual_antecedents(
        deepcopy(turns),
        current_text=current_text,
        language=language,
        scope_id=scope_id,
        inventory_complete=inventory_complete,
    )

    if (
        result.get("authority") != "KX108_ONLY"
        or result.get("memory_write") is not False
        or result.get("verified_fact") is not False
    ):
        raise ValueError("CONTEXT_BOUNDARY_INVALID")

    return result


def _comparison(
    row,
    expected,
    observed,
):

    matched = expected & observed
    missing = expected - observed
    extra = observed - expected

    tp = len(matched)
    fp = len(extra)
    fn = len(missing)

    divergence = Counter(
        item[0]
        for item in missing | extra
    )

    status = (
        "HOLD" if not expected
        else "PASS" if fp == fn == 0
        else "PARTIAL" if tp
        else "FAIL"
    )

    return {
        "status": status,
        "expected_fact_count": len(expected),
        "observed_fact_count": len(observed),
        "matched_facts": _ordered_facts(matched),
        "missing_facts": _ordered_facts(missing),
        "unexpected_facts": _ordered_facts(extra),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "metrics": metrics(tp, fp, fn),
        "divergence_by_relation": dict(
            sorted(divergence.items())
        ),
        "affected_stages": sorted({
            FIRST.get(k, "RELATIONS_OU_VOIX")
            for k in divergence
        }),
        "oracle_before_producer": True,
        "full_family_certification": "HOLD",
    }


def _observed(row):

    analysis = _parse(
        row["text"],
        row["language"],
    )

    facts = (
        observed_facts(row, analysis)
        | scope_actual(row, analysis)
        | context_details(
            row,
            _resolve_context,
            {},
        )
    )

    voice_details(
        row,
        analysis,
        facts,
    )

    return analysis, facts


def x69_complete_crossed_oracle(row):

    row = _row(row)

    expected = gold_facts(row)

    return _envelope(
        "X69_COMPLETE_CROSSED_ORACLE",
        {
            "status": (
                "REFERENCE_AVAILABLE"
                if expected else "HOLD"
            ),
            "reference": row,
            "reference_sha256":
                construction._digest(row),
            "expected_facts":
                _ordered_facts(expected),
            "expected_fact_count": len(expected),
            "producer_executed": False,
            "oracle_provenance":
                "CALLER_SUPPLIED_INDEPENDENT_CONTRACT",
        },
    )


def x69_complete_crossed_evaluate(row):

    row = _row(row)

    digest = construction._digest(row)

    expected = gold_facts(row)

    if not expected:

        return _envelope(
            "X69_COMPLETE_CROSSED_EVALUATE",
            {
                "status": "HOLD",
                "reason": "EMPTY_REFERENCE",
            },
        )

    analysis, observed = _observed(row)

    if construction._digest(row) != digest:
        raise ValueError("REFERENCE_MUTATED")

    return _envelope(
        "X69_COMPLETE_CROSSED_EVALUATE",
        {
            **_comparison(
                row, expected, observed
            ),
            "reference_sha256": digest,
            "producer_executed": True,
            "native_analysis_sha256":
                construction._digest(analysis),
        },
    )


def _nominal_reference(row):

    row = _row(row)

    path = _corpus_path()

    if _file_sha(path) != CORPUS_SHA256:

        raise ValueError(
            "HISTORICAL_CORPUS_HASH_DIVERGENCE"
        )

    connection = sqlite3.connect(
        path.as_uri() + "?mode=ro&immutable=1",
        uri=True,
    )

    try:

        if not __debug__:
            raise ValueError(
                "HISTORICAL_ASSERTIONS_DISABLED"
            )

        annotate(row, connection)

    finally:

        connection.close()

    return row


def x70_nominal_branch_compile(row):

    row = _nominal_reference(row)

    contracts = row["nominal_contracts"]

    return _envelope(
        "X70_NOMINAL_BRANCH_COMPILE",
        {
            "status": (
                "REFERENCE_AVAILABLE"
                if contracts else "HOLD"
            ),
            "reference": row,
            "reference_sha256":
                construction._digest(row),
            "nominal_contracts": contracts,
            "nominal_contract_count": len(contracts),
            "branch_count": sum(
                len(item["branches"])
                for item in contracts
            ),
            "corpus_sha256": CORPUS_SHA256,
            "corpus_mutation": False,
            "selected": None,
            "producer_executed": False,
        },
    )


def x70_nominal_branch_evaluate(row):

    row = _nominal_reference(row)

    if not row["nominal_contracts"]:

        return _envelope(
            "X70_NOMINAL_BRANCH_EVALUATE",
            {
                "status": "HOLD",
                "reason":
                    "NO_HISTORICAL_NOMINAL_BRANCH_CONTRACT",
            },
        )

    digest = construction._digest(row)

    expected = branch_gold(row)

    analysis, observed = _observed(row)

    branch_observed(
        row,
        analysis,
        observed,
    )

    if construction._digest(row) != digest:
        raise ValueError("REFERENCE_MUTATED")

    return _envelope(
        "X70_NOMINAL_BRANCH_EVALUATE",
        {
            **_comparison(
                row, expected, observed
            ),
            "reference_sha256": digest,
            "nominal_contracts":
                row["nominal_contracts"],
            "corpus_sha256": CORPUS_SHA256,
            "branch_selection": None,
            "producer_executed": True,
        },
    )


def x71_structural_diversity(
    rows,
    cohort="NATIVE_CONSTRUCTION",
    language="FR_EN",
    scope="ALL",
):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 4096
    ):
        raise ValueError("COHORT_SIZE_INVALID")

    if not all(
        isinstance(value, str)
        and 1 <= len(value) <= 256
        for value in (cohort, language, scope)
    ):
        raise ValueError("COHORT_LABEL_INVALID")

    if any(
        not isinstance(row, dict)
        for row in rows
    ):
        raise TypeError("COHORT_ROW_INVALID")

    rows = deepcopy(rows)

    digest = construction._digest(rows)

    result = stats(
        cohort,
        rows,
        language,
        scope,
    )

    if construction._digest(rows) != digest:
        raise ValueError("COHORT_MUTATED")

    return _envelope(
        "X71_STRUCTURAL_DIVERSITY",
        {
            "statistics": result,
            "cohort_sha256": digest,
            "structural_diversity_measured": True,
            "semantic_diversity_verified": False,
            "fingerprint_equality_is_not_meaning_equality":
                True,
        },
    )


def _validate_tree(tree):

    stack = [(tree, 1)]
    count = 0

    while stack:

        node, depth = stack.pop()

        count += 1

        if (
            count > 256
            or depth > 16
            or not isinstance(node, dict)
        ):
            raise ValueError("CLAUSE_TREE_LIMIT")

        if "connector" in node:

            if set(node) != {
                "connector", "left", "right"
            }:
                raise ValueError("BINARY_CLAUSE_INVALID")

            stack.append(
                (node["left"], depth + 1)
            )

            stack.append(
                (node["right"], depth + 1)
            )

        elif any(
            not isinstance(value, str)
            or len(value) > 8192
            for value in node.values()
        ):
            raise ValueError("LEAF_VALUE_INVALID")


def _boundary(result):

    boundary = result.get("boundary")

    if not isinstance(boundary, dict):
        raise ValueError("TRANSVERSAL_BOUNDARY_REQUIRED")

    if (
        boundary.get("readonly") is not True
        or boundary.get("decision_authority")
            != "KX108_ONLY"
    ):
        raise ValueError("TRANSVERSAL_BOUNDARY_INVALID")

    for key in (
        "runtime_activated",
        "emits_act",
        "memory_write",
        "kernel_mutation",
        "verified_fact",
    ):

        if boundary.get(key) is not False:

            raise ValueError(
                "TRANSVERSAL_BOUNDARY_INVALID:" + key
            )


def x72_extended_realization(
    tree,
    language,
):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    _validate_tree(tree)

    result = realize_extended_clause_tree(
        deepcopy(tree),
        language=language,
    )

    if (
        result.get("decision_authority")
            != "KX108_ONLY"
        or result.get("is_world_fact_established")
            is not False
    ):
        raise ValueError("REALIZER_BOUNDARY_INVALID")

    return _envelope(
        "X72_EXTENDED_REALIZATION",
        {
            "status": (
                "HOLD"
                if result.get("limitation_reason")
                else "REALIZATION_AVAILABLE"
            ),
            "realization": result,
            "semantic_equivalence_verified": False,
        },
    )


def x72_grammatical_observation(
    text,
    language,
):

    _text(text, language)

    result = build_grammatical_observation_envelope(
        text,
        language=language,
    )

    _boundary(result)

    if result.get("source_original") != text:
        raise ValueError("SOURCE_MUTATION")

    if (
        result["compact_feature_index"]
        .get("transformation_lossless")
        is not False
    ):
        raise ValueError("LOSSY_INDEX_BOUNDARY_INVALID")

    return _envelope(
        "X72_GRAMMATICAL_OBSERVATION",
        {
            "observation": result,
            "observation_sha256":
                construction._digest(result),
            "observation_preservation":
                "HISTORICAL_X72_ENVELOPE",
            "complete_losslessness_verified": False,
            "native_memory_written": False,
        },
    )


def x72_isolated_roundtrip(
    text,
    realization_request,
    language,
):

    _text(text, language)

    _validate_tree(realization_request)

    result = run_isolated_roundtrip(
        text,
        deepcopy(realization_request),
        language=language,
    )

    _boundary(result)

    if (
        result.get("semantic_equivalence_claimed")
        is not False
    ):
        raise ValueError("SEMANTIC_EQUIVALENCE_UNSUPPORTED")

    return _envelope(
        "X72_ISOLATED_ROUNDTRIP",
        {
            "roundtrip": result,
            "historical_status": result.get("status"),
            "added_relations": result.get(
                "added_relations", []
            ),
            "relation_multiplicity_verified": False,
            "dependency_endpoints_verified": False,
            "semantic_equivalence_verified": False,
            "complete_structural_equivalence": "HOLD",
        },
    )


def x72_experience_candidate(
    observation_original,
    language,
    rule_or_mechanism,
    measured_result,
    observed_error,
    first_demonstrated_cause,
    candidate_fix,
    retest_result,
    component_versions,
):

    _text(
        observation_original,
        language,
    )

    values = (
        rule_or_mechanism,
        measured_result,
        observed_error,
        first_demonstrated_cause,
        candidate_fix,
        retest_result,
    )

    if any(
        not isinstance(value, str)
        or len(value) > 65536
        for value in values
    ):
        raise ValueError("EXPERIENCE_FIELD_INVALID")

    if (
        not isinstance(component_versions, dict)
        or len(component_versions) > 256
        or any(
            not isinstance(key, str)
            or not isinstance(value, str)
            for key, value in component_versions.items()
        )
    ):
        raise ValueError("COMPONENT_PROVENANCE_INVALID")

    result = build_experience_record_candidate(
        observation_original=observation_original,
        language=language,
        rule_or_mechanism=rule_or_mechanism,
        measured_result=measured_result,
        observed_error=observed_error,
        first_demonstrated_cause=first_demonstrated_cause,
        candidate_fix=candidate_fix,
        retest_result=retest_result,
        component_versions=deepcopy(component_versions),
    )

    _boundary(result)

    return _envelope(
        "X72_EXPERIENCE_CANDIDATE",
        {
            "experience": result,
            "experience_sha256":
                construction._digest(result),
            "experience_status": "CANDIDATE_ONLY",
            "measurement_provenance":
                "CALLER_SUPPLIED",
            "measurement_independently_verified": False,
            "cause_independently_verified": False,
            "retest_executed": False,
            "native_memory_written": False,
            "learning_completed": False,
            "promotion_authorized": False,
        },
    )
