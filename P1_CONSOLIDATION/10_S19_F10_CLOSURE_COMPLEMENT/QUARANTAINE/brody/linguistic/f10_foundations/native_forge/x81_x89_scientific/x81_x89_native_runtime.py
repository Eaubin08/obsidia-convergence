
from copy import deepcopy
from collections import Counter
import hashlib
import json
import random

from .. import construction

from .x81_diversity import (
    _extract_individual_dims,
    _extract_crossed_dims,
)

from .x84_clause_forge import (
    _en_clause,
    _fr_clause,
)

from .x85_residuals import (
    _eval_chunk as extract_residuals,
)

from .x86_batch_evaluation import (
    _eval_chunk as evaluate_batch,
)

from .x88_topology import (
    _extract_topo_and_edges,
)

from .x88_hard_forge import (
    _make_case,
    CLASSES,
    AXES,
)

from .x88_hard_evaluation import (
    _eval_one,
)

from .x89_fresh_forge import (
    _gen_valid,
    _gen_ambiguous,
    _gen_invalid,
    _gen_insufficient,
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


def _jsonable(value):

    if isinstance(value, dict):

        return {
            str(k): _jsonable(v)
            for k, v in value.items()
        }

    if isinstance(value, (tuple, list)):

        return [
            _jsonable(v) for v in value
        ]

    if isinstance(value, set):

        return [
            _jsonable(v)
            for v in sorted(value, key=repr)
        ]

    return value


def _language(language):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")


def _seed(seed):

    if (
        type(seed) is not int
        or not 0 <= seed <= 2**64 - 1
    ):
        raise ValueError("SEED_INVALID")


def _text(text):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise ValueError("TEXT_INVALID")


def _parse(text, language):

    _text(text)
    _language(language)

    from brody.linguistic.french_grammar import (
        parse_utterance,
    )

    result = parse_utterance(
        text,
        language=language,
    ).structural_analysis

    if not isinstance(result, dict):
        raise TypeError("NATIVE_P1_REQUIRED")

    return result


def _topology(analysis, language):

    groups = analysis.get("groups", [])
    dependencies = analysis.get("dependencies", [])

    if not all(
        isinstance(value, list)
        for value in (groups, dependencies)
    ):
        raise ValueError("P1_COLLECTION_INVALID")

    if (
        len(groups) > 4096
        or len(dependencies) > 16384
    ):
        raise ValueError("P1_COLLECTION_LIMIT")

    topo, edges = _extract_topo_and_edges(
        analysis,
        language,
    )

    return {
        "topology": _jsonable(topo),
        "edge_signatures": _jsonable(edges),
        "topology_sha256":
            construction._digest(_jsonable(topo)),
        "edge_count": len(dependencies),
        "unique_edge_types": len(edges),
        "complete_graph_isomorphism_verified": False,
        "endpoint_identity_preserved": False,
    }


# ==================================================
# X81 DIVERSITY DIMENSIONS
# ==================================================

def x81_diversity_dimensions(
    rows,
    crossed=False,
):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 256
    ):
        raise ValueError("COHORT_SIZE_INVALID")

    if type(crossed) is not bool:
        raise TypeError("CROSSED_FLAG_INVALID")

    rows = deepcopy(rows)
    digest = construction._digest(rows)

    extractor = (
        _extract_crossed_dims
        if crossed
        else _extract_individual_dims
    )

    dimensions = []

    for row in rows:

        if not isinstance(row, dict):
            raise TypeError("COHORT_ROW_INVALID")

        _text(row.get("text"))

        dimensions.append(
            extractor(row)
        )

    counts = {}

    for name in dimensions[0]:

        values = {
            json.dumps(
                row[name],
                sort_keys=True,
                ensure_ascii=False,
            )
            for row in dimensions
        }

        counts[name] = len(values)

    if construction._digest(rows) != digest:
        raise ValueError("COHORT_MUTATED")

    return _envelope(
        "X81_DIVERSITY_DIMENSIONS",
        {
            "row_count": len(rows),
            "dimensions": dimensions,
            "unique_values_by_dimension": counts,
            "cohort_sha256": digest,
            "crossed": crossed,
            "historical_extractor": True,
            "semantic_diversity_verified": False,
        }
    )


# ==================================================
# X82 DEEP RELATIONAL COMPOSITION
# ==================================================

def x82_relational_composition(
    text,
    language,
    minimum_relations,
):

    _text(text)
    _language(language)

    if (
        not isinstance(minimum_relations, dict)
        or not 1 <= len(minimum_relations) <= 64
    ):
        raise ValueError("RELATION_CONTRACT_REQUIRED")

    for relation, count in minimum_relations.items():

        if (
            not isinstance(relation, str)
            or not relation
            or type(count) is not int
            or not 1 <= count <= 4096
        ):
            raise ValueError("RELATION_CONTRACT_INVALID")

    oracle = deepcopy(minimum_relations)

    oracle_sha = construction._digest(
        oracle
    )

    analysis = _parse(text, language)

    counts = Counter(
        dep["relation"]
        for dep in analysis.get(
            "dependencies", []
        )
    )

    missing = {
        relation: required - counts[relation]
        for relation, required in oracle.items()
        if counts[relation] < required
    }

    return _envelope(
        "X82_RELATIONAL_COMPOSITION",
        {
            "status": (
                "FAIL" if missing
                else "LOWER_BOUND_SATISFIED"
            ),
            "expected_minimum": oracle,
            "observed_counts": dict(counts),
            "missing_relations": missing,
            "oracle_sha256": oracle_sha,
            "oracle_before_producer": True,
            "topology": _topology(
                analysis, language
            ),
            "contract_kind":
                "RELATION_MULTIPLICITY_LOWER_BOUND",
            "complete_relational_correctness":
                "HOLD",
            "metamorphic_equivalence_verified":
                False,
        }
    )


# ==================================================
# X84 CLAUSE GENERATION
# ==================================================

def x84_clause_forge(
    language,
    seed,
    count=1,
    negative=False,
    passive=False,
):

    _language(language)
    _seed(seed)

    if (
        type(count) is not int
        or not 1 <= count <= 128
    ):
        raise ValueError("COUNT_INVALID")

    if not all(
        type(value) is bool
        for value in (negative, passive)
    ):
        raise TypeError("CLAUSE_FLAGS_INVALID")

    if negative and passive:
        raise ValueError(
            "COMBINED_NEGATIVE_PASSIVE_NOT_SUPPORTED"
        )

    rng = random.Random(seed)

    generate = (
        _en_clause
        if language == "en"
        else _fr_clause
    )

    rows = []

    for index in range(count):

        surface, structure = generate(
            rng,
            neg=negative,
            passive=passive,
        )

        surface = (
            surface[0].upper()
            + surface[1:]
            + "."
        )

        rows.append({
            "id": "X84-NATIVE-" + str(index),
            "text": surface,
            "language": language,
            "source_ast": structure,
        })

    return _envelope(
        "X84_CLAUSE_FORGE",
        {
            "clauses": rows,
            "count": len(rows),
            "seed": seed,
            "unique_surface_count": len({
                row["text"] for row in rows
            }),
            "historical_generator_body": True,
            "grammar_verified": False,
            "lexical_attestation_verified": False,
            "producer_executed": False,
        }
    )


# ==================================================
# X85/X86 BOUNDED BATCH INPUTS
# ==================================================

def _batch_rows(rows):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 128
    ):
        raise ValueError("BATCH_SIZE_INVALID")

    seen = set()

    for row in rows:

        if not isinstance(row, dict):
            raise TypeError("BATCH_ROW_INVALID")

        _language(row.get("language"))
        _text(row.get("text"))

        identity = row.get("id")

        if (
            not isinstance(identity, str)
            or not identity
            or identity in seen
        ):
            raise ValueError("BATCH_ID_INVALID")

        seen.add(identity)

        if not isinstance(row.get("axis"), str):
            raise ValueError("AXIS_INVALID")

        depth = row.get("depth")

        if (
            type(depth) is not int
            or not 1 <= depth <= 32
        ):
            raise ValueError("DEPTH_INVALID")

        expected = row.get("expected")

        if not isinstance(expected, dict):
            raise ValueError("REFERENCE_REQUIRED")

        for key in ("min_subjects", "min_objects"):

            value = expected.get(key)

            if (
                type(value) is not int
                or not 0 <= value <= 4096
            ):
                raise ValueError(
                    "REFERENCE_COUNT_INVALID:" + key
                )

        if (
            "expect_agent" in expected
            and type(expected["expect_agent"]) is not bool
        ):
            raise TypeError("AGENT_FLAG_INVALID")

    return deepcopy(rows)


def x85_residual_extraction(rows):

    rows = _batch_rows(rows)

    digest = construction._digest(rows)

    failures = extract_residuals(rows)

    if construction._digest(rows) != digest:
        raise ValueError("REFERENCE_MUTATED")

    return _envelope(
        "X85_RESIDUAL_EXTRACTION",
        {
            "input_count": len(rows),
            "residual_count": len(failures),
            "residuals": failures,
            "batch_sha256": digest,
            "historical_extractor": True,
            "causal_origin_verified": False,
            "complete_contract_coverage": False,
        }
    )


def x86_batch_relational_evaluation(rows):

    rows = _batch_rows(rows)

    digest = construction._digest(rows)

    (
        passed,
        failed,
        tp,
        fp,
        fn,
        graphs,
        by_lang,
        by_depth,
    ) = evaluate_batch(rows)

    if construction._digest(rows) != digest:
        raise ValueError("REFERENCE_MUTATED")

    return _envelope(
        "X86_BATCH_RELATIONAL_EVALUATION",
        {
            "input_count": len(rows),
            "historical_pass_count": passed,
            "historical_fail_count": failed,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "relation_signatures":
                _jsonable(graphs),
            "by_language": [
                {
                    "language": key[0],
                    "status": key[1],
                    "count": count,
                }
                for key, count in sorted(
                    by_lang.items()
                )
            ],
            "by_depth": [
                {
                    "depth": key[0],
                    "status": key[1],
                    "count": count,
                }
                for key, count in sorted(
                    by_depth.items()
                )
            ],
            "batch_sha256": digest,
            "metric_scope":
                "HISTORICAL_PARTIAL_RELATION_COUNTS",
            "full_precision_recall_verified": False,
            "complete_grammar_certification":
                "HOLD",
        }
    )


# ==================================================
# X88 TOPOLOGY
# ==================================================

def x88_topological_signature(
    text,
    language,
):

    analysis = _parse(text, language)

    return _envelope(
        "X88_TOPOLOGICAL_SIGNATURE",
        {
            **_topology(
                analysis,
                language,
            ),
            "source_sha256":
                hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest(),
            "analysis_sha256":
                construction._digest(analysis),
            "historical_topology_mechanism": True,
            "semantic_identity_verified": False,
        }
    )


# ==================================================
# X88 HARD CONTRACT GENERATION
# ==================================================

def x88_hard_contract_forge(
    language,
    case_class,
    axis,
    seed,
    index=0,
):

    _language(language)
    _seed(seed)

    if case_class not in CLASSES:
        raise ValueError("CLASS_UNSUPPORTED")

    if axis not in AXES:
        raise ValueError("AXIS_UNSUPPORTED")

    if (
        type(index) is not int
        or not 0 <= index <= 1000000
    ):
        raise ValueError("INDEX_INVALID")

    result = _make_case(
        "native",
        case_class,
        language,
        axis,
        index,
        random.Random(seed),
        seed,
    )

    return _envelope(
        "X88_HARD_CONTRACT_FORGE",
        {
            "contract": result,
            "contract_sha256":
                construction._digest(result),
            "oracle_before_producer": True,
            "historical_oracle_completeness_claim":
                result.get("oracle_completeness"),
            "oracle_completeness_independently_verified":
                False,
            "producer_executed": False,
        }
    )


# ==================================================
# X88 HARD CONTRACT EVALUATION
# ==================================================

def x88_hard_contract_evaluation(row):

    if not isinstance(row, dict):
        raise TypeError("CONTRACT_REQUIRED")

    row = deepcopy(row)

    _language(row.get("language"))
    _text(row.get("surface"))

    if row.get("class") not in CLASSES:
        raise ValueError("CLASS_UNSUPPORTED")

    if row.get("stress_axis") not in AXES:
        raise ValueError("AXIS_UNSUPPORTED")

    depth = row.get("depth")

    if (
        type(depth) is not int
        or not 1 <= depth <= 32
    ):
        raise ValueError("DEPTH_INVALID")

    if not isinstance(row.get("case_id"), str):
        raise ValueError("CASE_ID_INVALID")

    for field in (
        "expected_relations",
        "expected_invalidity",
        "expected_unknowns",
        "admissible_alternatives",
    ):

        values = row.get(field)

        if (
            not isinstance(values, list)
            or len(values) > 64
            or any(
                not isinstance(value, str)
                for value in values
            )
        ):
            raise ValueError(
                "CONTRACT_FIELD_INVALID:" + field
            )

    for condition in row["expected_relations"]:

        relation, separator, count = (
            condition.partition(">=")
        )

        if (
            not separator
            or not relation
            or not count.isdigit()
            or not 1 <= int(count) <= 4096
        ):
            raise ValueError(
                "RELATION_CONDITION_INVALID"
            )

    original_hash = row.get("sha256")

    if original_hash is not None:

        core = {
            k: v
            for k, v in row.items()
            if k != "sha256"
        }

        calculated = hashlib.sha256(
            json.dumps(
                core,
                sort_keys=True,
            ).encode("utf8")
        ).hexdigest()[:16]

        if original_hash != calculated:
            raise ValueError(
                "HISTORICAL_CONTRACT_HASH_MISMATCH"
            )

    digest = construction._digest(row)

    observed = _eval_one(row)

    if construction._digest(row) != digest:
        raise ValueError("REFERENCE_MUTATED")

    historical_status = observed.get("status")

    # The original evaluator does not prove that
    # every required ambiguity is present.
    #
    # Nor does it establish every possible type
    # of invalidity or insufficient evidence.

    return _envelope(
        "X88_HARD_CONTRACT_EVALUATION",
        {
            "status": (
                "FAIL"
                if historical_status == "FAIL"
                else "PARTIAL_EVIDENCE_AVAILABLE"
            ),
            "historical_status": historical_status,
            "observed": _jsonable(observed),
            "contract_sha256": digest,
            "historical_evaluator": True,
            "required_alternative_presence_verified":
                False,
            "all_invalidity_conditions_verified":
                False,
            "complete_contract_certification":
                "HOLD",
        }
    )


# ==================================================
# X89 FRESH FOUR-CLASS CONTRACTS
# ==================================================

def x89_fresh_contract_forge(
    language,
    case_class,
    axis,
    seed,
    count=1,
    start_index=0,
    excluded_texts=None,
):

    _language(language)
    _seed(seed)

    if case_class not in CLASSES:
        raise ValueError("CLASS_UNSUPPORTED")

    if axis not in AXES:
        raise ValueError("AXIS_UNSUPPORTED")

    if (
        type(count) is not int
        or not 1 <= count <= 128
        or type(start_index) is not int
        or not 0 <= start_index <= 1000000
    ):
        raise ValueError("GENERATION_WINDOW_INVALID")

    if excluded_texts is None:
        excluded_texts = []

    if (
        not isinstance(excluded_texts, list)
        or len(excluded_texts) > 4096
        or any(
            not isinstance(text, str)
            or len(text) > 65536
            for text in excluded_texts
        )
    ):
        raise ValueError("EXCLUSION_LIST_INVALID")

    seen = {
        text.casefold()
        for text in excluded_texts
    }

    rng = random.Random(seed)

    generators = {
        "VALID": _gen_valid,
        "AMBIGUOUS": _gen_ambiguous,
        "INVALID": _gen_invalid,
        "INSUFFICIENT_EVIDENCE": _gen_insufficient,
    }

    generator = generators[case_class]

    rows = []
    attempts = 0

    while (
        len(rows) < count
        and attempts < count * 32
    ):

        index = start_index + attempts
        attempts += 1

        if case_class == "VALID":

            text, conditions, depth, mutation = (
                generator(
                    rng, language, axis, index
                )
            )

        else:

            text, conditions, depth, mutation = (
                generator(
                    rng, language, axis
                )
            )

        identity = text.casefold()

        if identity in seen:
            continue

        seen.add(identity)

        row = {
            "case_id":
                "X89-NATIVE-"
                + str(seed)
                + "-"
                + str(index),

            "language": language,
            "class": case_class,
            "stress_axis": axis,
            "depth": depth,
            "mutation_family": mutation,
            "surface": text,

            "expected_relations":
                conditions
                if case_class == "VALID"
                else [],

            "admissible_alternatives":
                conditions
                if case_class == "AMBIGUOUS"
                else [],

            "expected_invalidity":
                conditions
                if case_class == "INVALID"
                else [],

            "expected_unknowns":
                conditions
                if case_class == "INSUFFICIENT_EVIDENCE"
                else [],

            "oracle_provenance":
                "HISTORICAL_X89_GENERATOR",
        }

        row["sha256"] = hashlib.sha256(
            json.dumps(
                row,
                sort_keys=True,
            ).encode("utf8")
        ).hexdigest()[:16]

        rows.append(row)

    return _envelope(
        "X89_FRESH_CONTRACT_FORGE",
        {
            "status": (
                "REFERENCE_AVAILABLE"
                if len(rows) == count
                else "PARTIAL_REFERENCE_AVAILABLE"
                if rows
                else "HOLD"
            ),
            "contracts": rows,
            "requested_count": count,
            "generated_count": len(rows),
            "attempts": attempts,
            "seed": seed,
            "declared_exclusions_respected": True,
            "globally_unseen_verified": False,
            "oracle_completeness_verified": False,
            "producer_executed": False,
            "historical_campaign_executed": False,
        }
    )
