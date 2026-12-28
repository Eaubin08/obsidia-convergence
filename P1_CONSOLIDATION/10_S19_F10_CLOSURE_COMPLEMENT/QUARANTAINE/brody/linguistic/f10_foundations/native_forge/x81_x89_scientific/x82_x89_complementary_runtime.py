
from copy import deepcopy
from collections import Counter
import hashlib
import json
import random

from .. import construction

from .x82_metamorphic_primitives import (
    _parse,
    _dep_texts,
)

from .x83_adversarial_primitives import (
    _en_clause,
    _fr_clause,
)

from .x89_historical_evaluator import (
    _eval_one,
)

from .x88_topology import (
    _extract_topo_and_edges,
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
            _jsonable(v)
            for v in value
        ]

    if isinstance(value, (set, frozenset)):

        return [
            _jsonable(v)
            for v in sorted(value, key=repr)
        ]

    return value


def _canonical(value):

    return json.dumps(
        _jsonable(value),
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )


def _language(language):

    if language not in {"fr", "en"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )


def _text(text):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):

        raise ValueError(
            "TEXT_INVALID"
        )


def _analysis(text, language):

    _text(text)
    _language(language)

    result = _parse(text, language)

    if not isinstance(result, dict):

        raise TypeError(
            "NATIVE_P1_REQUIRED"
        )

    boundary = result.get(
        "boundary", {}
    )

    if (
        boundary.get("readonly") is not True
        or boundary.get("decision_authority")
            != "KX108_ONLY"
        or result.get("verified_fact") is True
    ):

        raise ValueError(
            "NATIVE_BOUNDARY_INVALID"
        )

    return result


# ==================================================
# X82 METAMORPHIC COMPARISON
# ==================================================

def x82_metamorphic_comparison(
    original,
    transformed,
    language,
    expectation,
):

    allowed = {
        "SUBJECT+DIRECT_OBJECT",
        "MULTI_CLAUSE_SUBJECT",
        "ROLE_INVERSION",
    }

    if expectation not in allowed:

        raise ValueError(
            "METAMORPHIC_EXPECTATION_UNSUPPORTED"
        )

    if original == transformed:

        raise ValueError(
            "TRANSFORMATION_NOT_OBSERVED"
        )

    a = _analysis(
        original,
        language,
    )

    b = _analysis(
        transformed,
        language,
    )

    rb = [
        d["relation"]
        for d in a["dependencies"]
    ]

    rt = [
        d["relation"]
        for d in b["dependencies"]
    ]

    if expectation == "SUBJECT+DIRECT_OBJECT":

        ok = (
            "SUBJECT" in rb
            and "SUBJECT" in rt
            and "DIRECT_OBJECT" in rb
            and "DIRECT_OBJECT" in rt
        )

    elif expectation == "MULTI_CLAUSE_SUBJECT":

        ok = (
            rb.count("SUBJECT") >= 1
            and rt.count("SUBJECT") >= 2
        )

    else:

        ok = (
            "SUBJECT" in rb
            and any(
                relation in rt
                for relation in (
                    "SUBJECT",
                    "VOICE_PATIENT",
                )
            )
        )

    before = Counter(rb)
    after = Counter(rt)

    return _envelope(
        "X82_METAMORPHIC_COMPARISON",
        {
            "status": (
                "HISTORICAL_CONDITION_SATISFIED"
                if ok else "FAIL"
            ),
            "expectation": expectation,
            "before_relations": dict(before),
            "after_relations": dict(after),
            "preserved_relations":
                dict(before & after),
            "removed_relations":
                dict(before - after),
            "added_relations":
                dict(after - before),
            "before_analysis_sha256":
                construction._digest(a),
            "after_analysis_sha256":
                construction._digest(b),
            "historical_comparison_rule": True,
            "full_role_inversion_verified": False,
            "semantic_equivalence_verified": False,
            "complete_metamorphic_certification": "HOLD",
        }
    )


# ==================================================
# X82 DIRECT OBJECT CONTRACT
# ==================================================

def x82_direct_object_contract(
    text,
    language,
    expected_objects,
    exact=False,
):

    if (
        not isinstance(expected_objects, list)
        or len(expected_objects) > 128
        or any(
            not isinstance(value, str)
            or not value
            for value in expected_objects
        )
    ):

        raise ValueError(
            "DIRECT_OBJECT_REFERENCE_INVALID"
        )

    if type(exact) is not bool:

        raise TypeError(
            "EXACT_FLAG_INVALID"
        )

    expected = Counter(
        value.lower()
        for value in expected_objects
    )

    analysis = _analysis(
        text,
        language,
    )

    objects = _dep_texts(
        analysis,
        "DIRECT_OBJECT",
    )

    subjects = _dep_texts(
        analysis,
        "SUBJECT",
    )

    observed = Counter(objects)

    missing = expected - observed
    unexpected = observed - expected

    ok = (
        bool(subjects)
        and not missing
        and (
            not unexpected
            if exact or not expected
            else True
        )
    )

    return _envelope(
        "X82_DIRECT_OBJECT_CONTRACT",
        {
            "status": (
                "PASS_BOUNDED_CONTRACT"
                if ok else "FAIL"
            ),
            "expected_objects": dict(expected),
            "observed_objects": dict(observed),
            "observed_subjects": subjects,
            "missing_objects": dict(missing),
            "unexpected_objects": dict(unexpected),
            "exact_multiset_required": exact,
            "historical_surface_extractor": True,
            "dependency_endpoints_verified": False,
            "full_grammar_certification": "HOLD",
        }
    )


# ==================================================
# X83 ADVERSARIAL FORGE
# ==================================================

def x83_adversarial_forge(
    language,
    seed,
    axis="B3_DEEP",
    depth=3,
    count=1,
    excluded_texts=None,
):

    _language(language)

    if (
        type(seed) is not int
        or not 0 <= seed <= 2**64 - 1
        or type(depth) is not int
        or not 2 <= depth <= 6
        or type(count) is not int
        or not 1 <= count <= 128
    ):

        raise ValueError(
            "FORGE_PARAMETERS_INVALID"
        )

    axes = {
        "B1_MORPH",
        "B2_SYNTAX",
        "B3_DEEP",
        "B4_AMBIG",
        "B5_METAMORPHIC",
    }

    if axis not in axes:

        raise ValueError(
            "AXIS_UNSUPPORTED"
        )

    if excluded_texts is None:
        excluded_texts = []

    if (
        not isinstance(excluded_texts, list)
        or len(excluded_texts) > 4096
        or any(
            not isinstance(value, str)
            for value in excluded_texts
        )
    ):

        raise ValueError(
            "EXCLUSION_INVENTORY_INVALID"
        )

    seen = {
        value.casefold()
        for value in excluded_texts
    }

    rng = random.Random(seed)

    generate = (
        _en_clause
        if language == "en"
        else _fr_clause
    )

    rows = []
    attempts = 0

    while (
        len(rows) < count
        and attempts < count * 32
    ):

        index = attempts
        attempts += 1

        expected = {
            "min_subjects": 1,
            "min_objects": 0,
            "readonly": True,
            "authority": "KX108_ONLY",
        }

        tree = {
            "axis": axis,
            "lang": language,
        }

        local_depth = 1

        if axis in {
            "B1_MORPH",
            "B5_METAMORPHIC",
        }:

            negative = (
                axis == "B5_METAMORPHIC"
                or index % 2 == 0
            )

            text, structure = generate(
                rng,
                neg=negative,
                passive=False,
            )

            tree.update(structure)

            expected["min_objects"] = 1

        elif (
            axis == "B2_SYNTAX"
            and index % 3 == 0
        ):

            text, structure = generate(
                rng,
                neg=False,
                passive=True,
            )

            tree.update(structure)

            if language == "en":

                expected["expect_agent"] = True

        else:

            local_depth = (
                depth
                if axis == "B3_DEEP"
                else 2
            )

            surfaces = []
            clauses = []

            for k in range(local_depth):

                passive = (
                    axis == "B3_DEEP"
                    and k == 0
                    and local_depth >= 3
                    and index % 2 == 0
                )

                negative = (
                    axis == "B3_DEEP"
                    and k % 3 == 1
                )

                surface, clause = generate(
                    rng,
                    neg=negative,
                    passive=passive,
                )

                surfaces.append(surface)
                clauses.append(clause)

            if axis == "B4_AMBIG":

                connector = rng.choice(
                    ["when", "because", "if"]
                    if language == "en"
                    else [
                        "lorsque",
                        "quand",
                        "parce que",
                    ]
                )

                tree["regime"] = "OPEN_ATTACHMENT"

            elif axis == "B2_SYNTAX":

                connector = rng.choice(
                    ["and", "but"]
                    if language == "en"
                    else ["et", "mais"]
                )

                expected["min_objects"] = 2

            else:

                connector = (
                    "and"
                    if language == "en"
                    else "et"
                )

            text = (
                " " + connector + " "
            ).join(surfaces)

            tree.update({
                "clauses": clauses,
                "join": connector,
                "depth": local_depth,
            })

            expected["min_subjects"] = (
                local_depth
            )

        text = text[0].upper() + text[1:] + "."

        if text.casefold() in seen:
            continue

        seen.add(text.casefold())

        rows.append({
            "id":
                "X83-NATIVE-"
                + str(seed)
                + "-"
                + str(index),
            "language": language,
            "axis": axis,
            "depth": local_depth,
            "text": text,
            "ast": tree,
            "ast_signature": hashlib.sha256(
                json.dumps(
                    tree,
                    sort_keys=True,
                ).encode("utf-8")
            ).hexdigest()[:16],
            "expected": expected,
        })

    return _envelope(
        "X83_ADVERSARIAL_FORGE",
        {
            "status": (
                "CANDIDATES_AVAILABLE"
                if len(rows) == count
                else "PARTIAL"
                if rows
                else "HOLD"
            ),
            "rows": rows,
            "requested_count": count,
            "generated_count": len(rows),
            "attempts": attempts,
            "seed": seed,
            "historical_clause_primitives": True,
            "native_bounded_generator_adaptation": True,
            "globally_unseen_verified": False,
            "oracle_completeness_verified": False,
            "producer_executed": False,
        }
    )


# ==================================================
# X89 VALIDATE HISTORICAL CONTRACT SHAPE
# ==================================================

def _contract(row):

    if not isinstance(row, dict):

        raise TypeError(
            "CONTRACT_REQUIRED"
        )

    row = deepcopy(row)

    _language(row.get("language"))
    _text(row.get("surface"))

    if row.get("class") not in {
        "VALID",
        "AMBIGUOUS",
        "INVALID",
        "INSUFFICIENT_EVIDENCE",
    }:

        raise ValueError(
            "CLASS_UNSUPPORTED"
        )

    for field in (
        "case_id",
        "stress_axis",
        "mutation_family",
    ):

        if (
            not isinstance(row.get(field), str)
            or not row[field]
        ):

            raise ValueError(
                "CONTRACT_FIELD_INVALID:" + field
            )

    if (
        type(row.get("depth")) is not int
        or not 1 <= row["depth"] <= 32
    ):

        raise ValueError(
            "CONTRACT_DEPTH_INVALID"
        )

    fields = (
        "expected_relations",
        "admissible_alternatives",
        "expected_invalidity",
        "expected_unknowns",
    )

    for field in fields:

        values = row.get(field)

        if (
            not isinstance(values, list)
            or len(values) > 128
            or any(
                not isinstance(value, str)
                or not value
                for value in values
            )
        ):

            raise ValueError(
                "CONTRACT_FIELD_INVALID:" + field
            )

    expected_field = {
        "VALID": "expected_relations",
        "AMBIGUOUS": "admissible_alternatives",
        "INVALID": "expected_invalidity",
        "INSUFFICIENT_EVIDENCE": "expected_unknowns",
    }[row["class"]]

    if not row[expected_field]:

        raise ValueError(
            "EMPTY_CLASS_REFERENCE"
        )

    if any(
        row[field]
        for field in fields
        if field != expected_field
    ):

        raise ValueError(
            "MIXED_CLASS_REFERENCE"
        )

    for condition in row[
        "expected_relations"
    ]:

        relation, separator, value = (
            condition.partition(">=")
        )

        if (
            not relation
            or not separator
            or not value.isdigit()
            or not 1 <= int(value) <= 4096
        ):

            raise ValueError(
                "RELATION_CONDITION_INVALID"
            )

    if "sha256" in row:

        core = {
            key: value
            for key, value in row.items()
            if key != "sha256"
        }

        calculated = hashlib.sha256(
            json.dumps(
                core,
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()[:16]

        if calculated != row["sha256"]:

            raise ValueError(
                "CONTRACT_HASH_MISMATCH"
            )

    return row


# ==================================================
# X89 BOUNDED HISTORICAL EVALUATION
# ==================================================

def _evaluate(row):

    row = _contract(row)

    digest = construction._digest(row)

    observed = _eval_one(row)

    if construction._digest(row) != digest:

        raise ValueError(
            "CONTRACT_MUTATED"
        )

    historical_status = observed.get(
        "status"
    )

    if historical_status not in {
        "PASS", "FAIL"
    }:

        raise ValueError(
            "HISTORICAL_STATUS_UNKNOWN"
        )

    return {
        "case_id": row["case_id"],
        "class": row["class"],
        "contract_sha256": digest,
        "status": (
            "PARTIAL_EVIDENCE_AVAILABLE"
            if historical_status == "PASS"
            else "FAIL"
        ),
        "historical_status": historical_status,
        "observed": _jsonable(observed),
        "alternative_inventory_verified": False,
        "invalidity_exhaustiveness_verified": False,
        "unknown_inventory_verified": False,
        "complete_contract_certification": "HOLD",
    }


def x89_four_class_evaluation(row):

    return _envelope(
        "X89_FOUR_CLASS_EVALUATION",
        _evaluate(row)
    )


def _rows(rows, limit=1024):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= limit
    ):

        raise ValueError(
            "BATCH_SIZE_INVALID"
        )

    validated = [
        _contract(row)
        for row in rows
    ]

    ids = [
        row["case_id"]
        for row in validated
    ]

    if len(set(ids)) != len(ids):

        raise ValueError(
            "DUPLICATE_CASE_ID"
        )

    return validated


def x89_contract_batch_evaluation(rows):

    rows = _rows(
        rows,
        limit=128,
    )

    digest = construction._digest(rows)

    observations = [
        _evaluate(row)
        for row in rows
    ]

    return _envelope(
        "X89_CONTRACT_BATCH_EVALUATION",
        {
            "input_count": len(rows),
            "batch_sha256": digest,
            "observations": observations,
            "status_counts": dict(
                Counter(
                    item["status"]
                    for item in observations
                )
            ),
            "historical_campaign_executed": False,
            "complete_certification": "HOLD",
        }
    )


# ==================================================
# X87 RESUMABLE BATCH
# ==================================================

def x87_resumable_batch(
    rows,
    cursor=None,
    limit=32,
):

    rows = _rows(rows)

    if (
        type(limit) is not int
        or not 1 <= limit <= 128
    ):

        raise ValueError(
            "BATCH_WINDOW_INVALID"
        )

    digest = construction._digest(rows)

    if cursor is None:

        start = 0

    else:

        if (
            not isinstance(cursor, dict)
            or cursor.get("batch_sha256") != digest
            or type(cursor.get("offset")) is not int
            or not 0 <= cursor["offset"] <= len(rows)
        ):

            raise ValueError(
                "CURSOR_BATCH_IDENTITY_INVALID"
            )

        start = cursor["offset"]

    stop = min(
        start + limit,
        len(rows),
    )

    observations = []

    for row in rows[start:stop]:

        try:

            result = _evaluate(row)

        except Exception as exc:

            result = {
                "case_id": row["case_id"],
                "status": "HOLD",
                "reason": "EVALUATION_EXCEPTION",
                "error_type": type(exc).__name__,
                "detail": str(exc)[:1024],
                "certification": "HOLD",
            }

        observations.append(result)

    return _envelope(
        "X87_RESUMABLE_BATCH",
        {
            "batch_sha256": digest,
            "total_count": len(rows),
            "start": start,
            "stop": stop,
            "processed_count": len(observations),
            "remaining_count": len(rows) - stop,
            "observations": observations,
            "cursor": {
                "batch_sha256": digest,
                "offset": stop,
            },
            "complete": stop == len(rows),
            "all_previous_windows_verified": False,
            "all_cases_successful": False,
            "status_counts": dict(
                Counter(
                    item["status"]
                    for item in observations
                )
            ),
            "historical_campaign_executed": False,
            "native_cursor_adaptation": True,
            "checkpoint_written": False,
            "complete_certification": "HOLD",
        }
    )


# ==================================================
# X88 TOPOLOGICAL NOVELTY
# ==================================================

def x88_topological_novelty(
    text,
    language,
    prior_topologies,
    prior_edges,
):

    if (
        not isinstance(prior_topologies, list)
        or not isinstance(prior_edges, list)
        or len(prior_topologies) > 4096
        or len(prior_edges) > 16384
    ):

        raise ValueError(
            "NOVELTY_REGISTRY_INVALID"
        )

    topology_registry = {
        _canonical(item)
        for item in prior_topologies
    }

    edge_registry = {
        _canonical(item)
        for item in prior_edges
    }

    reference_hash = construction._digest({
        "topologies": prior_topologies,
        "edges": prior_edges,
    })

    analysis = _analysis(
        text,
        language,
    )

    topology, edges = (
        _extract_topo_and_edges(
            analysis,
            language,
        )
    )

    new_edges = [
        _jsonable(edge)
        for edge in sorted(
            edges,
            key=repr,
        )
        if _canonical(edge)
            not in edge_registry
    ]

    return _envelope(
        "X88_TOPOLOGICAL_NOVELTY",
        {
            "topology": _jsonable(topology),
            "edge_signatures": _jsonable(edges),
            "topology_unseen_in_supplied_registry":
                _canonical(topology)
                not in topology_registry,
            "new_edges": new_edges,
            "new_edge_count": len(new_edges),
            "prior_topology_count":
                len(topology_registry),
            "prior_edge_count":
                len(edge_registry),
            "reference_sha256": reference_hash,
            "reference_provenance":
                "CALLER_SUPPLIED_REGISTRY",
            "registry_complete": False,
            "global_novelty_verified": False,
            "semantic_novelty_verified": False,
            "new_method_discovered": False,
            "registry_mutated": False,
        }
    )
