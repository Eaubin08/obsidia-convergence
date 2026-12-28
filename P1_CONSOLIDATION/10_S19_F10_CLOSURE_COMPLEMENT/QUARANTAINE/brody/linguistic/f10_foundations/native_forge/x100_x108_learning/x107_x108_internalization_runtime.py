
from copy import deepcopy
from pathlib import Path
import ast
import hashlib
import json

from .. import construction

from .x107_relative_transformations import (
    patch_noop,
    patch_preserve_verbless_que,
    patch_flat_split_without_binding,
    patch_e4_nested_relative_stack_and_object_gap,
)

from .x108_native_internalizer import (
    BrodyE4Internalizer,
)

from .x108_historical_metrics import (
    summarize,
)

from .x107_probe_scorer import (
    score_probe,
)


TARGET = "brody/linguistic/french_grammar.py"

PRIMITIVE = (
    "NESTED_RELATIVE_STACK_AND_OBJECT_GAP_BINDER"
)

TRANSFORMATIONS = {

    "E0_BASELINE":
        patch_noop,

    "PRESERVE_VERBLESS_QUE":
        patch_preserve_verbless_que,

    "FLAT_SPLIT_WITHOUT_BINDING":
        patch_flat_split_without_binding,

    "E4_NESTED_RELATIVE_BINDER":
        patch_e4_nested_relative_stack_and_object_gap,
}

CONFIGURATIONS = {

    "C0_NO_EXPERIENCE",

    "C1_TEACHER_MEMORY_INTERNALIZED",

    "C2_PLACEBO",

    "C3_INCOMPATIBLE",

    "C4_DIRECT_TEACHER_PATCH",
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


def _source(source):

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= 500000
    ):

        raise ValueError("SOURCE_SIZE_INVALID")

    return ast.parse(source)


def _canon(tree):

    return ast.dump(
        tree,
        include_attributes=False,
    )


def _top_level(tree):

    definitions = {}

    for node in tree.body:

        if isinstance(
            node,
            (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef,
            )
        ):

            if node.name in definitions:

                raise ValueError(
                    "DUPLICATE_DEFINITION:"
                    + node.name
                )

            definitions[node.name] = node

    return definitions


# ==================================================
# X107 - HISTORICAL HYPOTHESIS INVENTORY
# ==================================================

def x107_relative_hypothesis_inventory():

    cases = json.loads(
        (
            Path(__file__).parent
            / "X107_HISTORICAL_PROBE_CASES.json"
        ).read_text(encoding="utf-8")
    )

    return _envelope(
        "X107_RELATIVE_HYPOTHESIS_INVENTORY",
        {
            "hypotheses": [
                {
                    "mechanism":
                        "E0_BASELINE",

                    "origin":
                        "HISTORICAL_BASELINE",

                    "source_mutation":
                        False,
                },
                {
                    "mechanism":
                        "PRESERVE_VERBLESS_QUE",

                    "origin":
                        "HISTORICAL_HYPOTHESIS",

                    "mechanism_kind":
                        "CLAUSE_PRESERVATION",
                },
                {
                    "mechanism":
                        "FLAT_SPLIT_WITHOUT_BINDING",

                    "origin":
                        "HISTORICAL_HYPOTHESIS",

                    "mechanism_kind":
                        "SEGMENTATION_WITHOUT_BINDING",
                },
                {
                    "mechanism":
                        "E4_NESTED_RELATIVE_BINDER",

                    "origin":
                        "TEACHER_SUPPLIED",

                    "mechanism_kind":
                        PRIMITIVE,
                },
            ],

            "historical_probe_cases":
                cases,

            "probe_count":
                len(cases),

            "probe_reference_sha256":
                _digest(cases),

            "historical_generator_origin_preserved":
                True,

            "all_education_stages_executable":
                False,

            "new_native_methods_discovered":
                0,
        }
    )


# ==================================================
# VERIFY CHANGES REMAIN IN LINGUISTIC FUNCTIONS
# ==================================================

def _structural_changes(before, after):

    old = _source(before)
    new = _source(after)

    a = _top_level(old)
    b = _top_level(new)

    if set(a) != set(b):

        raise ValueError(
            "TOP_LEVEL_DEFINITION_INVENTORY_CHANGED"
        )

    changed = [
        name for name in sorted(a)
        if _canon(a[name]) != _canon(b[name])
    ]

    allowed = {
        "_segment",
        "_split_relative_main",
        "parse_utterance",
        "_f10_x68_original_parse_utterance",
        "_structural_language_projection",
    }

    if not set(changed) <= allowed:

        raise ValueError(
            "UNRELATED_DEFINITION_MUTATION:"
            + repr(
                sorted(set(changed) - allowed)
            )
        )

    def mask(tree):

        tree = deepcopy(tree)

        for node in tree.body:

            if (
                isinstance(node, ast.FunctionDef)
                and node.name in changed
            ):

                node.body = [ast.Pass()]

        return _canon(tree)

    if mask(old) != mask(new):

        raise ValueError(
            "UNRELATED_MODULE_MUTATION"
        )

    compile(
        after,
        "<relative_candidate>",
        "exec",
    )

    return changed


def _candidate(source, mechanism):

    _source(source)

    if mechanism not in TRANSFORMATIONS:

        raise ValueError(
            "HYPOTHESIS_UNSUPPORTED"
        )

    if not __debug__:

        raise RuntimeError(
            "HISTORICAL_ASSERTIONS_DISABLED"
        )

    normalized = source.replace(
        "\r\n", "\n"
    )

    try:

        candidate = TRANSFORMATIONS[
            mechanism
        ](normalized)

    except AssertionError:

        return {
            "status": "HOLD",

            "reason":
                "HISTORICAL_ANCHOR_DIVERGENCE",

            "mechanism": mechanism,

            "before_sha256": _sha(source),

            "candidate_source": None,

            "historical_method_preserved":
                True,

            "structural_adaptation_required":
                True,
        }

    changed = _structural_changes(
        normalized,
        candidate,
    )

    return {
        "status": (
            "TRANSFORMATION_CANDIDATE_AVAILABLE"
            if changed
            else "BASELINE_OR_NO_NEW_EFFECT"
        ),

        "mechanism": mechanism,

        "target": TARGET,

        "language": "fr",

        "before_sha256": _sha(source),

        "normalized_before_sha256":
            _sha(normalized),

        "after_sha256": _sha(candidate),

        "candidate_source": candidate,

        "changed_definitions": changed,

        "historical_body_reused": True,

        "source_changed":
            candidate != source,

        "ast_changed":
            bool(changed),

        "syntax_valid": True,

        "unrelated_ast_preserved": True,

        "functional_improvement_verified": False,

        "source_file_written": False,

        "origin": (
            "TEACHER_SUPPLIED"
            if mechanism
                == "E4_NESTED_RELATIVE_BINDER"
            else "HISTORICAL_HYPOTHESIS"
        ),
    }


def x107_relative_transformation(
    source,
    mechanism,
):

    return _envelope(
        "X107_RELATIVE_TRANSFORMATION",
        _candidate(
            source,
            mechanism,
        )
    )


# ==================================================
# X108 - DECLARATIVE EXPERIENCE INTERNALIZATION
# ==================================================

def _experience(record):

    if not isinstance(record, dict):

        raise TypeError(
            "EXPERIENCE_REQUIRED"
        )

    record = deepcopy(record)

    if record.get("primitive_name") != PRIMITIVE:

        raise ValueError(
            "HISTORICAL_PRIMITIVE_MISMATCH"
        )

    if record.get("experience_id") != (
        "EXP-X107-E4-NESTED-REL"
    ):

        raise ValueError(
            "EXPERIENCE_ID_MISMATCH"
        )

    if "preconditions" not in record:

        raise ValueError(
            "EXPERIENCE_PRECONDITIONS_REQUIRED"
        )

    if "negative_counterexamples" not in record:

        raise ValueError(
            "NEGATIVE_COUNTEREXAMPLES_REQUIRED"
        )

    if len(
        json.dumps(
            record,
            ensure_ascii=False,
            allow_nan=False,
        )
    ) > 65536:

        raise ValueError(
            "EXPERIENCE_SIZE_LIMIT"
        )

    return record


def x108_method_internalization(
    source,
    experience,
    expected_experience_sha256,
):

    _source(source)

    if not __debug__:

        raise RuntimeError(
            "HISTORICAL_ASSERTIONS_DISABLED"
        )

    experience = _experience(
        experience
    )

    _hash(
        expected_experience_sha256
    )

    if _digest(experience) != (
        expected_experience_sha256
    ):

        raise ValueError(
            "EXPERIENCE_HASH_DIVERGENCE"
        )

    normalized = source.replace(
        "\r\n", "\n"
    )

    internalizer = BrodyE4Internalizer(
        experience
    )

    try:

        candidate, trace = (
            internalizer.inspect_and_reconstruct(
                normalized
            )
        )

    except AssertionError as exc:

        return _envelope(
            "X108_METHOD_INTERNALIZATION",
            {
                "status": "HOLD",

                "reason":
                    "HISTORICAL_PRECONDITION_DIVERGENCE",

                "detail":
                    str(exc)[:2048],

                "experience_sha256":
                    expected_experience_sha256,

                "experience_preserved":
                    True,

                "candidate_source": None,

                "internalization_verified":
                    False,

                "structural_adaptation_required":
                    True,
            }
        )

    changed = _structural_changes(
        normalized,
        candidate,
    )

    if trace["reconstructed_sha256"] != (
        _sha(candidate)
    ):

        raise ValueError(
            "RECONSTRUCTION_HASH_DIVERGENCE"
        )

    return _envelope(
        "X108_METHOD_INTERNALIZATION",
        {
            "status":
                "INTERNALIZED_CANDIDATE_AVAILABLE"
                if changed
                else "HOLD",

            "target": TARGET,

            "origin":
                "INTERNALIZED_FROM_TEACHER_E4",

            "experience_id":
                experience["experience_id"],

            "experience_sha256":
                expected_experience_sha256,

            "experience_origin":
                "CALLER_SUPPLIED_RECORD",

            "historical_record_authenticity_verified":
                False,

            "before_sha256":
                _sha(source),

            "after_sha256":
                _sha(candidate),

            "candidate_source":
                candidate,

            "changed_definitions":
                changed,

            "internalization_trace":
                trace,

            "historical_internalizer_invoked":
                True,

            "unrelated_ast_preserved":
                True,

            "syntax_valid":
                True,

            "fresh_process_reload_verified":
                False,

            "independent_transfer_verified":
                False,

            "new_native_method_discovered":
                False,

            "internalization_certified":
                False,

            "source_file_written":
                False,
        }
    )


# ==================================================
# X108 - TRANSFER METRICS
# ==================================================

def _score_rows(rows):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 256
    ):

        raise ValueError(
            "TRANSFER_POPULATION_INVALID"
        )

    rows = deepcopy(rows)
    identities = set()

    for row in rows:

        if not isinstance(row, dict):

            raise TypeError(
                "SCORE_ROW_INVALID"
            )

        identity = row.get("case_id")

        if (
            not isinstance(identity, str)
            or not identity
            or identity in identities
        ):

            raise ValueError(
                "CASE_ID_INVALID"
            )

        identities.add(identity)

        _hash(
            row.get("reference_sha256")
        )

        if row.get("verdict") not in {
            "PASS",
            "PARTIAL",
            "FAIL",
            "HOLD",
        }:

            raise ValueError(
                "VERDICT_INVALID"
            )

        for field in (
            "tp",
            "fp",
            "fn",
            "false_attachment",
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


def x108_transfer_metrics(
    configurations,
):

    if (
        not isinstance(configurations, dict)
        or set(configurations) != CONFIGURATIONS
    ):

        raise ValueError(
            "FIVE_X108_CONFIGURATIONS_REQUIRED"
        )

    cohorts = {
        name: _score_rows(rows)
        for name, rows
        in configurations.items()
    }

    maps = {
        name: {
            row["case_id"]: row
            for row in rows
        }
        for name, rows
        in cohorts.items()
    }

    baseline = maps[
        "C0_NO_EXPERIENCE"
    ]

    internalized = maps[
        "C1_TEACHER_MEMORY_INTERNALIZED"
    ]

    for name, rows in maps.items():

        if set(rows) != set(baseline):

            raise ValueError(
                "TRANSFER_POPULATION_DIVERGENCE:"
                + name
            )

        for identity in baseline:

            if rows[identity]["reference_sha256"] != (
                baseline[identity]["reference_sha256"]
            ):

                raise ValueError(
                    "TRANSFER_REFERENCE_DIVERGENCE"
                )

    metrics = {}

    for name, rows in cohorts.items():

        result = summarize(
            name,
            rows,
            0.0, 0.0, 0.0,
        )

        for field in (
            "wall_s",
            "cpu_s",
            "peak_kb",
        ):

            result.pop(field, None)

        metrics[name] = result

    comparisons = {}

    for name, rows in maps.items():

        if name == (
            "C1_TEACHER_MEMORY_INTERNALIZED"
        ):
            continue

        gains = []
        regressions = []

        for identity in sorted(baseline):

            a = rows[identity]
            b = internalized[identity]

            if (
                a["verdict"] != "PASS"
                and b["verdict"] == "PASS"
            ):

                gains.append(identity)

            if (
                a["verdict"] == "PASS"
                and b["verdict"] != "PASS"
            ):

                regressions.append(identity)

        comparisons[name] = {
            "gains": gains,
            "regressions": regressions,
            "gain_count": len(gains),
            "regression_count":
                len(regressions),
        }

    teacher = maps[
        "C4_DIRECT_TEACHER_PATCH"
    ]

    equivalent_outcomes = all(
        all(
            teacher[identity][field]
            == internalized[identity][field]
            for field in (
                "verdict",
                "tp",
                "fp",
                "fn",
                "false_attachment",
            )
        )
        for identity in baseline
    )

    return _envelope(
        "X108_TRANSFER_METRICS",
        {
            "metrics": metrics,

            "comparisons": comparisons,

            "population_size":
                len(baseline),

            "same_reference_hashes":
                True,

            "declared_teacher_outcome_equivalence":
                equivalent_outcomes,

            "historical_metrics_reused":
                True,

            "observation_origin":
                "CALLER_SUPPLIED",

            "performance_measured":
                False,

            "actual_profile_execution_verified":
                False,

            "semantic_method_equivalence_verified":
                False,

            "independent_transfer_verified":
                False,

            "internalization_certified":
                False,
        }
    )


# ==================================================
# X108 - DELAYED RELOAD CONTRACT
# ==================================================

def _reference_population(rows):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 256
    ):

        raise ValueError(
            "REFERENCE_POPULATION_INVALID"
        )

    rows = deepcopy(rows)

    ids = set()
    surfaces = set()

    for row in rows:

        if not isinstance(row, dict):

            raise TypeError(
                "REFERENCE_ROW_INVALID"
            )

        identity = row.get("case_id")

        text = row.get("surface")

        if (
            not isinstance(identity, str)
            or not identity
            or identity in ids
        ):

            raise ValueError(
                "REFERENCE_ID_INVALID"
            )

        if (
            not isinstance(text, str)
            or not text
            or len(text) > 65536
        ):

            raise ValueError(
                "REFERENCE_SURFACE_INVALID"
            )

        language = row.get("language")

        if language not in {"en", "fr"}:

            raise ValueError(
                "LANGUAGE_UNSUPPORTED"
            )

        if row.get("expected_status") not in {
            "VALID",
            "AMBIGUOUS",
            "INVALID",
            "INSUFFICIENT_EVIDENCE",
        }:

            raise ValueError(
                "REFERENCE_CLASS_INVALID"
            )

        for field in (
            "expected_subject",
            "expected_object",
            "expected_agent",
        ):

            value = row.get(field)

            if (
                type(value) is not int
                or not 0 <= value <= 4096
            ):

                raise ValueError(
                    "REFERENCE_COUNT_INVALID:"
                    + field
                )

        ids.add(identity)

        surfaces.add(
            language + ":" + text.casefold()
        )

    return rows, ids, surfaces


def x108_delayed_reload_contract(
    experience,
    source_sha256,
    candidate_sha256,
    transfer_cases,
    delayed_cases,
):

    experience = _experience(
        experience
    )

    _hash(source_sha256)
    _hash(candidate_sha256)

    transfer, transfer_ids, transfer_texts = (
        _reference_population(
            transfer_cases
        )
    )

    delayed, delayed_ids, delayed_texts = (
        _reference_population(
            delayed_cases
        )
    )

    if transfer_ids & delayed_ids:

        raise ValueError(
            "DELAYED_CASE_ID_LEAKAGE"
        )

    if transfer_texts & delayed_texts:

        raise ValueError(
            "DELAYED_SURFACE_LEAKAGE"
        )

    core = {
        "schema":
            "F10_X108_DELAYED_RELOAD_CONTRACT_V1",

        "experience":
            experience,

        "experience_sha256":
            _digest(experience),

        "source_sha256":
            source_sha256,

        "candidate_sha256":
            candidate_sha256,

        "target":
            TARGET,

        "transfer_cases":
            transfer,

        "delayed_cases":
            delayed,

        "transfer_reference_sha256":
            _digest(transfer),

        "delayed_reference_sha256":
            _digest(delayed),

        "required_controls": [
            "C0_DELAYED_60",
            "C1_DELAYED_RELOADED_60",
        ],

        "requires_fresh_process":
            True,

        "requires_reconstruction":
            True,

        "requires_independent_scoring":
            True,

        "requires_no_teacher_intervention":
            True,

        "oracle_origin":
            "CALLER_SUPPLIED",
    }

    return _envelope(
        "X108_DELAYED_RELOAD_CONTRACT",
        {
            "contract": core,

            "contract_sha256":
                _digest(core),

            "transfer_count":
                len(transfer),

            "delayed_count":
                len(delayed),

            "cross_population_exact_leakage":
                False,

            "semantic_leakage_verified":
                False,

            "fresh_process_started":
                False,

            "reload_executed":
                False,

            "native_learning_completed":
                False,

            "native_memory_written":
                False,
        }
    )
