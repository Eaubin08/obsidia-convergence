
from copy import deepcopy
from collections import Counter
from pathlib import Path
import ast
import hashlib
import json
import math

from .. import construction

from .x102_historical_revision import (
    apply_x102_op,
    summarize as summarize_x102,
)

from .x103_historical_stabilization import (
    apply_x103_op,
    summarize as summarize_x103,
)

from .x104_historical_metrics import (
    summarize as summarize_x104,
)

from ..x90_x99_learning.x92_x95_native_runtime import (
    _source,
    _target,
    _inventory,
    transform,
)


EN_TARGET = "brody/linguistic/english_grammar.py"

NEGATIVE_KINDS = {
    "NO_EFFECT",
    "REGRESSION",
    "FALSE_ATTACHMENT",
    "AMBIGUITY_LOSS",
    "INCORRECT_REFUSAL",
    "PRECONDITION_FAILURE",
    "TRANSFER_FAILURE",
}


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


def _sha(source):

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _text(value, limit=8192):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):

        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _hash(value):

    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(
            c not in "0123456789abcdef"
            for c in value
        )
    ):

        raise ValueError("SHA256_REQUIRED")

    return value


def _language(language):

    if language not in {"en", "fr"}:

        raise ValueError("LANGUAGE_UNSUPPORTED")


def _references():

    return json.loads(
        (
            Path(__file__).parent
            / "X102_X103_HISTORICAL_OPERATIONS.json"
        ).read_text(encoding="utf-8")
    )


# ==================================================
# X102 - CONSTRUCT A NEGATIVE EXPERIENCE
# ==================================================

def x102_negative_experience(
    mechanism_id,
    language,
    target,
    source_sha256,
    candidate_sha256,
    reference_sha256,
    failure_kind,
    symptom,
    evidence,
):

    _text(mechanism_id, 1024)
    _language(language)
    target = _target(target)

    _hash(source_sha256)
    _hash(candidate_sha256)
    _hash(reference_sha256)

    if failure_kind not in NEGATIVE_KINDS:

        raise ValueError(
            "NEGATIVE_EXPERIENCE_KIND_INVALID"
        )

    _text(symptom)

    if not isinstance(evidence, dict):

        raise TypeError(
            "NEGATIVE_EVIDENCE_REQUIRED"
        )

    evidence = deepcopy(evidence)

    before = evidence.get("before")
    after = evidence.get("after")

    if failure_kind in {
        "REGRESSION",
        "TRANSFER_FAILURE",
    }:

        if (
            before != "PASS"
            or after not in {
                "PARTIAL", "FAIL", "HOLD"
            }
        ):

            raise ValueError(
                "NEGATIVE_TRANSITION_REQUIRED"
            )

    if (
        failure_kind == "NO_EFFECT"
        and source_sha256 != candidate_sha256
    ):

        raise ValueError(
            "NO_EFFECT_SOURCE_HASH_DIVERGENCE"
        )

    if len(
        json.dumps(
            evidence,
            ensure_ascii=False,
            allow_nan=False,
        )
    ) > 65536:

        raise ValueError(
            "NEGATIVE_EVIDENCE_SIZE_LIMIT"
        )

    core = {

        "mechanism_id": mechanism_id,

        "language": language,

        "target": target,

        "source_sha256": source_sha256,

        "candidate_sha256": candidate_sha256,

        "reference_sha256": reference_sha256,

        "failure_kind": failure_kind,

        "symptom": symptom,

        "evidence": evidence,

        "evidence_origin": "CALLER_SUPPLIED",

        "independently_verified": False,

        "scope": "EXACT_EXPERIMENT_CONTEXT",

        "global_method_invalidity_proven": False,
    }

    digest = _digest(core)

    record = {

        "schema":
            "F10_X102_NEGATIVE_EXPERIENCE_V1",

        "experience_id":
            "X102-NEG-" + digest[:24],

        "core": core,

        "integrity_sha256": digest,

        "admitted": False,

        "native_memory_written": False,
    }

    return _envelope(
        "X102_NEGATIVE_EXPERIENCE",
        {
            "status":
                "NEGATIVE_EXPERIENCE_CANDIDATE",

            "record": record,

            "failure_preserved": True,

            "historical_method_deleted": False,

            "causal_origin_verified": False,

            "global_blacklist_created": False,
        }
    )


# ==================================================
# X102 - READ-ONLY NEGATIVE EXPERIENCE CONSULTATION
# ==================================================

def _negative_inventory(records):

    if (
        not isinstance(records, list)
        or len(records) > 1024
    ):

        raise ValueError(
            "NEGATIVE_INVENTORY_INVALID"
        )

    valid = []
    seen = set()

    for record in records:

        if not isinstance(record, dict):

            raise TypeError(
                "NEGATIVE_RECORD_INVALID"
            )

        if record.get("schema") != (
            "F10_X102_NEGATIVE_EXPERIENCE_V1"
        ):

            raise ValueError(
                "NEGATIVE_SCHEMA_INVALID"
            )

        core = record.get("core")

        if not isinstance(core, dict):

            raise ValueError(
                "NEGATIVE_CORE_REQUIRED"
            )

        digest = _digest(core)

        if (
            digest != record.get(
                "integrity_sha256"
            )
            or record.get("experience_id") !=
                "X102-NEG-" + digest[:24]
        ):

            raise ValueError(
                "NEGATIVE_RECORD_INTEGRITY_FAILURE"
            )

        if record["experience_id"] in seen:

            raise ValueError(
                "DUPLICATE_NEGATIVE_EXPERIENCE"
            )

        seen.add(record["experience_id"])

        if (
            record.get("admitted") is not False
            or record.get("native_memory_written")
                is not False
            or core.get("independently_verified")
                is not False
            or core.get(
                "global_method_invalidity_proven"
            ) is not False
        ):

            raise ValueError(
                "NEGATIVE_AUTHORITY_CLAIM_REJECTED"
            )

        if core.get("failure_kind") not in (
            NEGATIVE_KINDS
        ):

            raise ValueError(
                "NEGATIVE_KIND_INVALID"
            )

        _text(core.get("mechanism_id"), 1024)
        _text(core.get("symptom"))

        _language(core.get("language"))
        _target(core.get("target"))

        for field in (
            "source_sha256",
            "candidate_sha256",
            "reference_sha256",
        ):

            _hash(core.get(field))

        valid.append(deepcopy(record))

    return valid


def _negative_matches(
    records,
    mechanism_id,
    language,
    target,
    source_sha256,
    reference_sha256,
    symptom,
):

    exact = []
    related = []

    for record in records:

        core = record["core"]

        if (
            core["mechanism_id"] != mechanism_id
            or core["target"] != target
            or core["language"] != language
        ):

            continue

        if (
            core["source_sha256"] == source_sha256
            and core["reference_sha256"]
                == reference_sha256
            and core["symptom"].casefold()
                == symptom.casefold()
        ):

            exact.append(record)

        else:

            related.append(record)

    return exact, related


def x102_negative_memory_filter(
    records,
    mechanism_id,
    language,
    target,
    source_sha256,
    reference_sha256,
    symptom,
):

    records = _negative_inventory(records)

    _text(mechanism_id, 1024)
    _text(symptom)
    _language(language)

    target = _target(target)

    _hash(source_sha256)
    _hash(reference_sha256)

    exact, related = _negative_matches(
        records,
        mechanism_id,
        language,
        target,
        source_sha256,
        reference_sha256,
        symptom,
    )

    return _envelope(
        "X102_NEGATIVE_MEMORY_FILTER",
        {
            "status":
                "REVIEW_REQUIRED"
                if exact
                else "NO_EXACT_NEGATIVE_MATCH",

            "exact_context_matches": exact,

            "related_experiences": related,

            "exact_match_count": len(exact),

            "related_count": len(related),

            "inventory_sha256":
                _digest(records),

            "permanent_method_exclusion": False,

            "independent_evidence_verified": False,

            "memory_mutated": False,
        }
    )


# ==================================================
# X102/X103 - HISTORICAL SOURCE-BOUND TRANSFORMATION
# ==================================================

def _canon(tree):

    return ast.dump(
        tree,
        include_attributes=False,
    )


def _owner(tree, line):

    candidates = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.lineno <= line <= node.end_lineno
    ]

    if not candidates:

        raise ValueError(
            "HISTORICAL_FUNCTION_SCOPE_MISSING"
        )

    return min(
        candidates,
        key=lambda node:
            node.end_lineno - node.lineno,
    )


def _masked(tree, name):

    tree = deepcopy(tree)

    matches = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == name
    ]

    if len(matches) != 1:

        raise ValueError(
            "TRANSFORMATION_SCOPE_NOT_UNIQUE"
        )

    matches[0].body = [ast.Pass()]

    return _canon(tree)


def _historical_transform(
    source,
    target,
    reference_name,
):

    tree = _source(source)

    target = _target(target)

    if target != EN_TARGET:

        return {
            "status": "HOLD",
            "reason": "HISTORICAL_ENGLISH_SCOPE_ONLY",
        }

    op = _references()[reference_name]

    anchor = op["anchor_substring"]

    if source.count(anchor) != 1:

        return {
            "status": "HOLD",
            "reason": "HISTORICAL_ANCHOR_NOT_UNIQUE",
            "source_sha256": _sha(source),
            "candidate_source": None,
        }

    anchor_line = (
        source[:source.index(anchor)]
        .count("\n") + 1
    )

    owner = _owner(tree, anchor_line)

    if reference_name == "agreement_guard":

        candidate = apply_x102_op(
            source,
            deepcopy(op),
        )

    elif reference_name == "trailing_digit_guard":

        candidate = apply_x103_op(
            source,
            deepcopy(op),
        )

    else:

        raise ValueError(
            "HISTORICAL_OPERATION_UNSUPPORTED"
        )

    if candidate == source:

        return {
            "status": "HOLD",
            "reason": "NO_NEW_TRANSFORMATION",
            "source_sha256": _sha(source),
            "candidate_source": None,
        }

    candidate_tree = ast.parse(candidate)

    if _masked(
        tree,
        owner.name,
    ) != _masked(
        candidate_tree,
        owner.name,
    ):

        return {
            "status": "HOLD",
            "reason": "UNRELATED_AST_MUTATION",
            "candidate_source": None,
        }

    # Verify the exact historical intervention
    # can be reversed to the original source.

    if reference_name == "agreement_guard":

        inserted = (
            anchor + "\n" + op["guard_code"]
        )

    else:

        inserted = op["replacement"]

    if candidate.count(inserted) != 1:

        raise ValueError(
            "CANDIDATE_REVERSE_ANCHOR_INVALID"
        )

    reversed_source = candidate.replace(
        inserted,
        anchor,
        1,
    )

    if reversed_source != source:

        raise ValueError(
            "EXACT_REVERSAL_FAILED"
        )

    compile(
        candidate,
        "<f10_stabilization_candidate>",
        "exec",
    )

    return {
        "status":
            "TRANSFORMATION_CANDIDATE_AVAILABLE",

        "historical_operation": op,

        "target": target,

        "target_function": owner.name,

        "before_sha256": _sha(source),

        "after_sha256": _sha(candidate),

        "candidate_source": candidate,

        "syntax_valid": True,

        "unrelated_ast_preserved": True,

        "exact_source_reversal_verified": True,

        "historical_body_reused": True,

        "functional_improvement_verified": False,

        "source_file_written": False,
    }


def x102_method_revision(
    source,
    target=EN_TARGET,
):

    result = _historical_transform(
        source,
        target,
        "agreement_guard",
    )

    return _envelope(
        "X102_METHOD_REVISION",
        result,
    )


def x103_method_stabilization(
    source,
    target=EN_TARGET,
):

    result = _historical_transform(
        source,
        target,
        "trailing_digit_guard",
    )

    return _envelope(
        "X103_METHOD_STABILIZATION",
        result,
    )


# ==================================================
# X103 - HISTORICAL STABILIZATION METRICS
# ==================================================

def _scored(rows):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 1024
    ):

        raise ValueError(
            "STABILIZATION_COHORT_INVALID"
        )

    rows = deepcopy(rows)

    identities = set()

    for row in rows:

        if not isinstance(row, dict):

            raise TypeError(
                "SCORED_ROW_INVALID"
            )

        identity = _text(
            row.get("case_id"),
            1024,
        )

        if identity in identities:

            raise ValueError(
                "DUPLICATE_CASE_ID"
            )

        identities.add(identity)

        _hash(row.get("reference_sha256"))

        _text(row.get("f10_family"), 1024)

        if row.get("verdict") not in {
            "PASS", "PARTIAL", "FAIL", "HOLD"
        }:

            raise ValueError(
                "VERDICT_INVALID"
            )

        for field in (
            "tp",
            "fp",
            "fn",
            "false_attachment",
            "depth",
        ):

            value = row.get(field)

            if (
                type(value) is not int
                or not 0 <= value <= 1000000
            ):

                raise ValueError(
                    "METRIC_INVALID:" + field
                )

    return rows


def x103_stabilization_metrics(
    before,
    after,
    metric_profile="X103",
):

    profiles = {
        "X102": summarize_x102,
        "X103": summarize_x103,
        "X104": summarize_x104,
    }

    if metric_profile not in profiles:

        raise ValueError(
            "METRIC_PROFILE_UNSUPPORTED"
        )

    before = _scored(before)
    after = _scored(after)

    red = {
        row["case_id"]: row
        for row in before
    }

    green = {
        row["case_id"]: row
        for row in after
    }

    if set(red) != set(green):

        raise ValueError(
            "CASE_POPULATION_DIVERGENCE"
        )

    improved = []
    regressed = []
    false_attachment_increases = []

    for identity in sorted(red):

        a = red[identity]
        b = green[identity]

        if (
            a["reference_sha256"]
            != b["reference_sha256"]
            or a["f10_family"] != b["f10_family"]
            or a["depth"] != b["depth"]
        ):

            raise ValueError(
                "CASE_REFERENCE_DIVERGENCE"
            )

        if (
            a["verdict"] != "PASS"
            and b["verdict"] == "PASS"
        ):

            improved.append(identity)

        if (
            a["verdict"] == "PASS"
            and b["verdict"] != "PASS"
        ):

            regressed.append(identity)

        if (
            b["false_attachment"]
            > a["false_attachment"]
        ):

            false_attachment_increases.append(
                identity
            )

    summarize = profiles[metric_profile]

    before_metrics = summarize(
        "BEFORE",
        before,
        0.0, 0.0, 0.0,
    )

    after_metrics = summarize(
        "AFTER",
        after,
        0.0, 0.0, 0.0,
    )

    # No performance measurements were taken.

    for metrics in (
        before_metrics,
        after_metrics,
    ):

        for key in (
            "wall_s",
            "cpu_s",
            "peak_kb",
        ):

            metrics.pop(key, None)

    return _envelope(
        "X103_STABILIZATION_METRICS",
        {
            "metric_profile": metric_profile,

            "before": before_metrics,

            "after": after_metrics,

            "improved_cases": improved,

            "regressed_cases": regressed,

            "false_attachment_increases":
                false_attachment_increases,

            "before_sha256": _digest(before),

            "after_sha256": _digest(after),

            "same_declared_reference_population":
                True,

            "historical_metrics_reused": True,

            "performance_measured": False,

            "observation_origin": "CALLER_SUPPLIED",

            "independent_execution_verified": False,

            "stabilization_certified": False,
        }
    )


# ==================================================
# X104 - CONTINUOUS LEARNING STEP
# ==================================================

def x104_continuous_learning_step(
    source,
    target,
    language,
    symptom,
    reference_sha256,
    experiences,
    negative_experiences,
    budget=8,
):

    _source(source)

    target = _target(target)

    _language(language)
    _text(symptom)
    _hash(reference_sha256)

    if (
        type(budget) is not int
        or not 1 <= budget <= 32
    ):

        raise ValueError(
            "LEARNING_BUDGET_INVALID"
        )

    methods = _inventory(experiences)

    negatives = _negative_inventory(
        negative_experiences
    )

    source_hash = _sha(source)

    candidates = []
    rejected = []
    deferred = []
    attempted = 0

    seen = set()

    for method in methods:

        pre = method.preconditions

        suffix = pre.get("target_suffix")

        if (
            pre.get("language") != language
            or not isinstance(suffix, str)
            or not suffix
            or not target.endswith(suffix)
        ):

            rejected.append({
                "mechanism_id": method.mechanism_id,
                "reason": "CONTEXT_INCOMPATIBLE",
            })

            continue

        symptom_tokens = {

            value.casefold()

            for value in pre.get(
                "symptom_tokens", []
            )
        }

        symptom_tokens.add(
            method.observed_symptom.casefold()
        )

        if symptom.casefold() not in symptom_tokens:

            rejected.append({
                "mechanism_id": method.mechanism_id,
                "reason": "SYMPTOM_INCOMPATIBLE",
            })

            continue

        exact, related = _negative_matches(
            negatives,
            method.mechanism_id,
            language,
            target,
            source_hash,
            reference_sha256,
            symptom,
        )

        if exact:

            deferred.append({
                "mechanism_id": method.mechanism_id,
                "reason": "NEGATIVE_CONTEXT_REVIEW",
                "negative_experience_ids": [
                    item["experience_id"]
                    for item in exact
                ],
                "globally_rejected": False,
            })

            continue

        if attempted >= budget:
            break

        attempted += 1

        try:

            result = transform(
                source,
                target,
                method,
            )

        except Exception as exc:

            rejected.append({
                "mechanism_id": method.mechanism_id,
                "reason": "TRANSFORMATION_REJECTED",
                "error_type": type(exc).__name__,
                "detail": str(exc)[:1024],
            })

            continue

        if result.get("status") != (
            "TRANSFORMATION_CANDIDATE_AVAILABLE"
        ):

            rejected.append({
                "mechanism_id": method.mechanism_id,
                "reason": result.get("reason"),
            })

            continue

        digest = result["after_sha256"]

        if digest in seen:

            rejected.append({
                "mechanism_id": method.mechanism_id,
                "reason": "DUPLICATE_CANDIDATE",
            })

            continue

        seen.add(digest)

        candidates.append({

            **result,

            "mechanism_id": method.mechanism_id,

            "related_negative_experience_ids": [

                item["experience_id"]

                for item in related
            ],

            "independent_retest_required": True,

            "admitted": False,
        })

    # The historical X102/X103 operations remain
    # separate candidate mechanisms.

    historical_candidates = []

    if language == "en" and target == EN_TARGET:

        for reference_name in (
            "agreement_guard",
            "trailing_digit_guard",
        ):

            try:

                result = _historical_transform(
                    source,
                    target,
                    reference_name,
                )

            except Exception as exc:

                result = {
                    "status": "HOLD",
                    "reason": type(exc).__name__,
                    "detail": str(exc)[:1024],
                }

            historical_candidates.append({
                "mechanism": reference_name,
                "result": result,
                "symptom_applicability_verified": False,
                "selected": False,
                "admitted": False,
            })

    return _envelope(
        "X104_CONTINUOUS_LEARNING_STEP",
        {
            "status":
                "CANDIDATES_AVAILABLE"
                if candidates
                else "HOLD",

            "source_sha256": source_hash,

            "reference_sha256": reference_sha256,

            "candidate_count": len(candidates),

            "candidates": candidates,

            "historical_candidates":
                historical_candidates,

            "rejected": rejected,

            "deferred_for_negative_review":
                deferred,

            "attempted_count": attempted,

            "negative_inventory_sha256":
                _digest(negatives),

            "remaining_budget":
                budget - attempted,

            "method_inventory_preserved": True,

            "negative_experiences_preserved": True,

            "global_blacklist_created": False,

            "functional_retests_executed": False,

            "new_native_methods_discovered": 0,

            "native_learning_completed": False,

            "checkpoint_written": False,

            "native_memory_written": False,
        }
    )
