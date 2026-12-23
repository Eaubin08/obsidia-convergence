
from copy import deepcopy
from importlib import import_module
import ast
import hashlib
import json

from .. import construction
from . import historical_method_engine as engine


TARGETS = {
    "fr": "brody/linguistic/french_grammar.py",
    "en": "brody/linguistic/english_grammar.py",
}

METHODS = {

    "X109_H1": (
        "patch_h1_disable_all_repetition",
        "fr",
        "HISTORICAL_CONTROL_HYPOTHESIS",
        "X108_E4",
    ),

    "X109_H2": (
        "patch_h2_guard_repetition_after_relative_verb",
        "fr",
        "NATIVE_ADAPTED",
        "X108_E4",
    ),

    "X110_H1": (
        "patch_h1_x109_only",
        "fr",
        "HISTORICAL_REUSE",
        "X109_H2",
    ),

    "X110_H2": (
        "patch_h2_mark_rel_member_only",
        "fr",
        "HISTORICAL_HYPOTHESIS",
        "X109_H2",
    ),

    "X110_E4": (
        "patch_e4_right_branching_chained_rel",
        "fr",
        "TEACHER_SUPPLIED",
        "X109_H2",
    ),

    "X113_FR_QWEN": (
        "patch_fr_qwen_lessons",
        "fr",
        "QWEN_TEACHER_SUPPLIED",
        "X110_E4",
    ),

    "X113_EN_QWEN": (
        "patch_en_qwen_lesson",
        "en",
        "QWEN_TEACHER_SUPPLIED",
        None,
    ),

    "X115_G1": (
        "patch_en_g1_adapted_agr_guard",
        "en",
        "NATIVE_ADAPTED",
        None,
    ),

    "X115_G4": (
        "patch_fr_g4_par_guard",
        "fr",
        "NATIVE_CONSTRUCTED",
        "X110_E4",
    ),

    "X115_P4": (
        "patch_fr_p4_qwen_lit",
        "fr",
        "QWEN_ASSISTED",
        "X115_G4",
    ),

    "X116_H_A1": (
        "patch_fr_h_a1_naive_lit",
        "fr",
        "HISTORICAL_REJECTED_HYPOTHESIS",
        "X115_G4",
    ),

    "X116_H_A2_D4": (
        "patch_fr_h_a2_d4_homograph",
        "fr",
        "NEW_OPERATION_FROM_LEARNED_PRINCIPLES",
        "X115_G4",
    ),

    "X116_C6": (
        "patch_fr_c6_qwen_dont",
        "fr",
        "TEACHER_SUPPLIED_QWEN_AFTER_HOLD",
        "X116_H_A2_D4",
    ),
}

CLASSES = {
    "VALID",
    "AMBIGUOUS",
    "INVALID",
    "INSUFFICIENT_EVIDENCE",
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


def _canon(tree):
    return ast.dump(
        tree,
        include_attributes=False,
    )


def _source(source):

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= 500000
    ):
        raise ValueError("SOURCE_SIZE_INVALID")

    return ast.parse(source)


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


# ==================================================
# X109-X116 METHOD INVENTORY
# ==================================================

def x109_x116_method_inventory(
    language=None,
    include_controls=False,
):

    if language not in {None, "fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if type(include_controls) is not bool:
        raise ValueError("CONTROL_FILTER_INVALID")

    records = []

    for identity, spec in METHODS.items():

        function, lang, provenance, dependency = spec

        if language is not None and lang != language:
            continue

        control = identity in {
            "X109_H1",
            "X116_H_A1",
        }

        if control and not include_controls:
            continue

        records.append({
            "method_id": identity,
            "function": function,
            "language": lang,
            "historical_provenance": provenance,
            "dependency": dependency,
            "control_only": control,
            "current_origin": "HISTORICAL_RECOVERY",

            "historical_parent_experiences": (
                ["GM-02", "GM-06", "X116_H_A1"]
                if identity == "X116_H_A2_D4"
                else (
                    ["GM-04", "GM-02"]
                    if identity == "X115_G4"
                    else []
                )
            ),

            "current_applicability_verified": False,
            "new_native_discovery": False,
            "admitted": False,
        })

    return _envelope(
        "X109_X116_METHOD_INVENTORY",
        {
            "methods": records,
            "method_count": len(records),
            "inventory_sha256": _digest(records),
            "historical_registry_count": len(METHODS),
        }
    )


# ==================================================
# STRUCTURAL CANDIDATE BOUNDARY
# ==================================================

def _structural_delta(source, candidate):

    before = _source(source)
    after = _source(candidate)

    def definitions(tree):

        result = {}

        for node in tree.body:

            if isinstance(node, (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef,
            )):

                if node.name in result:
                    raise ValueError(
                        "DUPLICATE_DEFINITION:" + node.name
                    )

                result[node.name] = node

        return result

    a = definitions(before)
    b = definitions(after)

    if set(a) != set(b):
        raise ValueError(
            "DEFINITION_INVENTORY_DIVERGENCE"
        )

    changed = [
        name for name in sorted(a)
        if _canon(a[name]) != _canon(b[name])
    ]

    allowed = {
        "_tokenize",
        "_segment",
        "_split_relative_main",
        "_is_verb",
        "_parse_english_single",
        "_parse_english_structure",
        "_structural_language_projection",
        "parse_utterance",
        "_f10_x68_original_parse_utterance",
        "parse_english_utterance",
        "_f10_x68_original_parse_english_utterance",
    }

    if not set(changed) <= allowed:
        raise ValueError(
            "UNDECLARED_DEFINITION_MUTATION:"
            + repr(sorted(set(changed) - allowed))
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

    if mask(before) != mask(after):
        raise ValueError(
            "UNRELATED_MODULE_MUTATION"
        )

    # Syntax verification only; no candidate execution.

    compile(
        candidate,
        "<f10_advanced_candidate>",
        "exec",
    )

    return changed


def _candidate(source, candidate, language):

    changed = _structural_delta(
        source,
        candidate,
    )

    return {
        "status": (
            "TRANSFORMATION_CANDIDATE_AVAILABLE"
            if changed else "HOLD"
        ),

        "reason": (
            None if changed
            else "NO_NEW_STRUCTURAL_EFFECT"
        ),

        "target": TARGETS[language],
        "language": language,

        "before_sha256": _sha(source),
        "after_sha256": _sha(candidate),

        "candidate_source": (
            candidate if changed else None
        ),

        "changed_definitions": changed,

        "syntax_valid": True,

        "unrelated_module_ast_preserved": True,

        "functional_improvement_verified": False,

        "source_file_written": False,

        "candidate_executed": False,
    }


# ==================================================
# X109-X116 ACTUAL TRANSFORMATION CONSTRUCTION
# ==================================================

def x109_x116_method_transformation(
    source,
    method_id,
    control_only=False,
):

    _source(source)

    if method_id not in METHODS:
        raise ValueError("METHOD_UNKNOWN")

    if type(control_only) is not bool:
        raise ValueError("CONTROL_FLAG_INVALID")

    function, language, provenance, dependency = (
        METHODS[method_id]
    )

    historical_control = method_id in {
        "X109_H1",
        "X116_H_A1",
    }

    if historical_control and not control_only:

        return _envelope(
            "X109_X116_METHOD_TRANSFORMATION",
            {
                "status": "HOLD",
                "reason": "HISTORICAL_CONTROL_ONLY",
                "method_id": method_id,
                "candidate_source": None,
            }
        )

    if not __debug__:
        raise RuntimeError(
            "HISTORICAL_ASSERTIONS_DISABLED"
        )

    normalized = source.replace("\r\n", "\n")

    try:

        candidate = getattr(
            engine,
            function,
        )(normalized)

        result = _candidate(
            normalized,
            candidate,
            language,
        )

    except (AssertionError, ValueError, SyntaxError) as exc:

        return _envelope(
            "X109_X116_METHOD_TRANSFORMATION",
            {
                "status": "HOLD",

                "reason":
                    "HISTORICAL_SOURCE_CONTEXT_DIVERGENCE",

                "detail": str(exc)[:2048],

                "method_id": method_id,

                "dependency": dependency,

                "historical_method_preserved": True,

                "structural_adaptation_required": True,

                "candidate_source": None,

                "source_file_written": False,
            }
        )

    return _envelope(
        "X109_X116_METHOD_TRANSFORMATION",
        {
            **result,

            "method_id": method_id,

            "historical_provenance": provenance,

            "historical_dependency": dependency,

            "original_input_sha256": _sha(source),

            "historical_body_invoked": True,

            "control_only": historical_control,

            "new_native_method_discovered": False,
        }
    )


# ==================================================
# X114 - TEXTUAL EDUCATION COMPILER
# ==================================================

def x114_lesson_compilation(cluster, text):

    _text(cluster, 256)
    _text(text, 16384)

    result = engine.compile_lesson_from_text(
        cluster,
        text,
    )

    return _envelope(
        "X114_LESSON_COMPILATION",
        {
            "status": result["status"],

            "compiled_operation": result,

            "cluster": cluster,

            "lesson_text_sha256": _sha(text),

            "compiled_operation_sha256":
                _digest(result),

            "historical_compiler_invoked": True,

            "compiler_kind":
                "BOUNDED_PARAMETER_EXTRACTION",

            "teacher_origin":
                "CALLER_SUPPLIED_TEXT",

            "external_model_called": False,

            "semantic_correctness_verified": False,

            "new_primitive_discovered": False,
        }
    )


# ==================================================
# X114 - COMPILED SOURCE TRANSFORMATION
# ==================================================

def x114_compiled_transformation(
    french_source,
    english_source,
    lessons,
):

    _source(french_source)
    _source(english_source)

    if (
        not isinstance(lessons, list)
        or not 1 <= len(lessons) <= 3
    ):
        raise ValueError(
            "LESSON_INVENTORY_INVALID"
        )

    allowed = {
        "REJECT_PAR_PASSIVE_WITHOUT_SUBJECT",
        "EXTEND_EN_PP_PLURAL_AGREEMENT",
        "DISAMBIGUATE_VERB_HOMOGRAPH_AFTER_QUE_NP",
    }

    compiled = []
    rejected = []
    seen = set()

    for lesson in lessons:

        if not isinstance(lesson, dict):
            raise TypeError("LESSON_INVALID")

        cluster = _text(
            lesson.get("cluster"),
            256,
        )

        text = _text(
            lesson.get("text"),
            16384,
        )

        result = engine.compile_lesson_from_text(
            cluster,
            text,
        )

        if result.get("status") != "COMPILED":

            rejected.append(result)
            continue

        if result.get("op") not in allowed:
            raise ValueError(
                "COMPILED_OPERATION_UNSUPPORTED"
            )

        identity = _digest(result)

        if identity in seen:
            continue

        seen.add(identity)
        compiled.append(result)

    fr = french_source.replace("\r\n", "\n")
    en = english_source.replace("\r\n", "\n")

    candidate_fr, candidate_en = (
        engine.apply_compiled_ops(
            fr,
            en,
            compiled,
        )
    )

    try:

        results = {
            "fr": _candidate(
                fr, candidate_fr, "fr"
            ),

            "en": _candidate(
                en, candidate_en, "en"
            ),
        }

    except (ValueError, SyntaxError) as exc:

        return _envelope(
            "X114_COMPILED_TRANSFORMATION",
            {
                "status": "HOLD",

                "reason":
                    "COMPILED_TRANSFORMATION_REJECTED",

                "detail": str(exc)[:2048],

                "compiled_operations": compiled,

                "candidates": {},

                "source_file_written": False,
            }
        )

    return _envelope(
        "X114_COMPILED_TRANSFORMATION",
        {
            "status": (
                "CANDIDATES_AVAILABLE"
                if any(
                    result["candidate_source"] is not None
                    for result in results.values()
                )
                else "HOLD"
            ),

            "compiled_operations": compiled,

            "rejected_lessons": rejected,

            "candidates": results,

            "historical_compiler_invoked": True,

            "historical_operation_executor_invoked": True,

            "teacher_output_used_as_python": False,

            "new_primitive_discovered": False,

            "causal_improvement_verified": False,
        }
    )


# ==================================================
# X116 - GOAL-ORIENTED LEARNING RECORD
# ==================================================

def x116_learning_step_record(record):

    if not isinstance(record, dict):
        raise TypeError("STEP_RECORD_REQUIRED")

    required = {
        "step_id",
        "phase",
        "initial_goal",
        "source_hashes",
        "dependencies",
        "hypotheses",
        "red_tests",
        "transformation_applied",
        "green_tests",
        "before_after",
        "regressions",
        "invariants",
        "provenance",
        "discovery_class",
        "verdict",
        "learned_experience",
        "next_action",
        "positive_metric",
    }

    if set(record) != required:
        raise ValueError(
            "X116_STEP_SCHEMA_DIVERGENCE"
        )

    record = deepcopy(record)

    for name in (
        "step_id",
        "phase",
        "initial_goal",
        "transformation_applied",
        "provenance",
        "discovery_class",
        "verdict",
        "learned_experience",
        "next_action",
    ):

        if (
            not isinstance(record[name], str)
            or len(record[name]) > 65536
        ):
            raise ValueError(
                "STEP_FIELD_INVALID:" + name
            )

    for name in (
        "source_hashes",
        "dependencies",
        "red_tests",
        "green_tests",
        "before_after",
        "invariants",
        "positive_metric",
    ):

        if not isinstance(record[name], dict):
            raise ValueError(
                "STEP_MAPPING_INVALID:" + name
            )

    if not isinstance(record["hypotheses"], list):
        raise ValueError(
            "HYPOTHESIS_INVENTORY_INVALID"
        )

    if (
        type(record["regressions"]) is not int
        or record["regressions"] < 0
    ):
        raise ValueError("REGRESSION_COUNT_INVALID")

    if len(
        json.dumps(
            record,
            ensure_ascii=False,
            allow_nan=False,
        )
    ) > 262144:
        raise ValueError("STEP_RECORD_TOO_LARGE")

    result = engine.build_step_record(
        **record
    )

    return _envelope(
        "X116_LEARNING_STEP_RECORD",
        {
            "record": result,

            "record_sha256": _digest(result),

            "historical_record_builder_invoked": True,

            "evidence_origin": "CALLER_SUPPLIED",

            "independent_proof_verified": False,

            "declared_experience_admitted": False,

            "native_learning_completed": False,
        }
    )


# ==================================================
# X109-X117 ORIGINAL ORACLE SCORING
# ==================================================

def x109_x117_independent_scoring(
    milestone,
    cases,
    observations,
):

    if (
        type(milestone) is not int
        or milestone not in range(109, 118)
    ):
        raise ValueError("MILESTONE_UNSUPPORTED")

    if (
        not isinstance(cases, list)
        or not isinstance(observations, list)
        or not 1 <= len(cases) <= 256
        or len(cases) != len(observations)
    ):
        raise ValueError("POPULATION_INVALID")

    module = import_module(
        ".oracle_scorer_x" + str(milestone),
        package=__package__,
    )

    scorer = getattr(
        module,
        "score_x" + str(milestone) + "_case",
    )

    cases = deepcopy(cases)
    observations = deepcopy(observations)

    scored = []
    seen = set()

    for case, obs in zip(cases, observations):

        if (
            not isinstance(case, dict)
            or not isinstance(obs, dict)
        ):
            raise TypeError(
                "CASE_OBSERVATION_INVALID"
            )

        identity = _text(
            case.get("case_id"),
            1024,
        )

        if (
            identity in seen
            or obs.get("case_id") != identity
        ):
            raise ValueError(
                "CASE_IDENTITY_DIVERGENCE"
            )

        seen.add(identity)

        for key in (
            "split",
            "family",
            "base_profile",
        ):
            _text(case.get(key), 1024)

        if case.get("language") not in {
            "en", "fr"
        }:
            raise ValueError(
                "LANGUAGE_UNSUPPORTED"
            )

        if case.get("expected_status") not in CLASSES:
            raise ValueError(
                "REFERENCE_CLASS_INVALID"
            )

        for obj, keys in (
            (
                case,
                (
                    "expected_subject",
                    "expected_object",
                    "expected_agent",
                ),
            ),
            (
                obs,
                (
                    "subject",
                    "direct_object",
                    "agent",
                ),
            ),
        ):

            for key in keys:

                value = obj.get(key)

                if (
                    type(value) is not int
                    or not 0 <= value <= 4096
                ):
                    raise ValueError(
                        "COUNT_INVALID:" + key
                    )

        _text(obs.get("status"), 256)

        alternatives = obs.get("unselected_alts")

        if (
            type(alternatives) not in {bool, int}
            or not 0 <= int(alternatives) <= 4096
        ):
            raise ValueError(
                "ALTERNATIVE_COUNT_INVALID"
            )

        if (
            obs.get("readonly") is not True
            or obs.get("authority") != "KX108_ONLY"
            or obs.get("verified_fact") is True
        ):
            raise ValueError(
                "OBSERVATION_BOUNDARY_INVALID"
            )

        case_hash = _digest(case)
        obs_hash = _digest(obs)

        result = scorer(case, obs)

        if (
            _digest(case) != case_hash
            or _digest(obs) != obs_hash
        ):
            raise ValueError(
                "SCORER_INPUT_MUTATED"
            )

        scored.append({
            **result,
            "reference_sha256": case_hash,
            "observation_sha256": obs_hash,

            "proof_level":
                "HISTORICAL_PARTIAL_CONTRACT",

            "complete_oracle_verified": False,
        })

    counts = {}

    for row in scored:

        verdict = row["verdict"]

        counts[verdict] = (
            counts.get(verdict, 0) + 1
        )

    return _envelope(
        "X109_X117_INDEPENDENT_SCORING",
        {
            "milestone": milestone,

            "rows": scored,

            "verdict_counts": counts,

            "case_count": len(scored),

            "reference_inventory_sha256":
                _digest(cases),

            "observation_inventory_sha256":
                _digest(observations),

            "historical_scorer_invoked": True,

            "producer_executed": False,

            "observation_origin": "CALLER_SUPPLIED",

            "full_dependency_graph_verified": False,

            "complete_negative_conditions_verified": False,

            "functional_certification": "HOLD",
        }
    )
