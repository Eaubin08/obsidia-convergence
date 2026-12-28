
from copy import deepcopy
from dataclasses import fields
from types import SimpleNamespace
import ast
import hashlib
import json

from .. import construction

from .x92_retrieval import retrieve_experiences

from .x93_experience_schema import (
    GenericExperienceMechanism,
    build_generic_experience_base,
    check_ast_preconditions as check_x93,
)

from .x95_experience_schema import (
    GenericExperience,
    build_initial_x95_experiences,
    build_full_phase_a_experiences,
    check_ast_preconditions as check_x95,
)

from .x95_historical_engine import (
    apply_generic_op,
    _select_from_experiences,
)


ALLOWED_TARGETS = {
    "brody/linguistic/english_grammar.py",
    "brody/linguistic/french_grammar.py",
}

ALLOWED_OPERATIONS = {
    "PROPAGATE_KWARG_TO_CALLEE",
    "EXTEND_DISJUNCTIVE_GUARD",
    "EXTEND_MOOD_FILTER_IN_FUNCTION",
    "ADD_SET_LITERAL_TOKENS",
    "ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES",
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


def _source_sha(source):

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _source(source):

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= 500000
    ):

        raise ValueError(
            "SOURCE_SIZE_INVALID"
        )

    return ast.parse(source)


def _target(target):

    if not isinstance(target, str):
        raise ValueError("TARGET_INVALID")

    target = target.replace("\\", "/")

    if target not in ALLOWED_TARGETS:

        raise ValueError(
            "TARGET_OUTSIDE_LINGUISTIC_SCOPE"
        )

    return target


def _text(value, limit=8192):

    if (
        not isinstance(value, str)
        or len(value) > limit
    ):

        raise ValueError(
            "TEXT_FIELD_INVALID"
        )

    return value


def _experience(record, cls=GenericExperience):

    if not isinstance(record, dict):

        raise TypeError(
            "EXPERIENCE_RECORD_REQUIRED"
        )

    expected_fields = {
        item.name for item in fields(cls)
    }

    if set(record) != expected_fields:

        raise ValueError(
            "EXPERIENCE_SCHEMA_DIVERGENCE"
        )

    for key in (
        "mechanism_id",
        "observed_symptom",
        "first_demonstrated_cause",
        "historical_red_green_evidence",
        "provenance",
    ):

        _text(record[key])

        if not record[key]:

            raise ValueError(
                "EXPERIENCE_FIELD_EMPTY:" + key
            )

    for key in (
        "preconditions",
        "ast_constraints",
        "algorithmic_transformation",
    ):

        if not isinstance(record[key], dict):

            raise ValueError(
                "EXPERIENCE_CONTRACT_INVALID:" + key
            )

    for key in (
        "invariants",
        "refusal_conditions",
    ):

        if (
            not isinstance(record[key], list)
            or len(record[key]) > 128
            or any(
                not isinstance(item, str)
                for item in record[key]
            )
        ):

            raise ValueError(
                "EXPERIENCE_LIST_INVALID:" + key
            )

    op = record[
        "algorithmic_transformation"
    ]

    if op.get("op_kind") not in ALLOWED_OPERATIONS:

        raise ValueError(
            "MECHANISM_OPERATION_UNSUPPORTED"
        )

    if len(
        json.dumps(
            record,
            ensure_ascii=False,
            allow_nan=False,
        )
    ) > 65536:

        raise ValueError(
            "EXPERIENCE_RECORD_TOO_LARGE"
        )

    return cls(**deepcopy(record))


def _inventory(records):

    if (
        not isinstance(records, list)
        or len(records) > 256
    ):

        raise ValueError(
            "EXPERIENCE_INVENTORY_INVALID"
        )

    experiences = [
        _experience(record)
        for record in records
    ]

    identities = [
        item.mechanism_id
        for item in experiences
    ]

    if len(set(identities)) != len(identities):

        raise ValueError(
            "DUPLICATE_MECHANISM_ID"
        )

    return experiences


def _request(
    target,
    language,
    symptom,
    objective="",
    summary="",
    raw_details="",
    keywords=None,
):

    target = _target(target)

    if language not in {"en", "fr"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )

    for value in (
        symptom, objective,
        summary, raw_details
    ):

        _text(value)

    if not symptom:

        raise ValueError(
            "SYMPTOM_REQUIRED"
        )

    if keywords is None:
        keywords = []

    if (
        not isinstance(keywords, list)
        or len(keywords) > 128
        or any(
            not isinstance(key, str)
            or len(key) > 256
            for key in keywords
        )
    ):

        raise ValueError(
            "KEYWORD_INVENTORY_INVALID"
        )

    # Read-only adapter for the fields actually
    # consumed by the original retrieval engine.
    #
    # It is not a sovereign RepairRequest.

    return SimpleNamespace(
        objective=objective,
        summary=summary,
        repo_targets=[target],
        error_contexts=[
            SimpleNamespace(
                error_type=symptom,
                raw_details=raw_details,
                violated_keywords=[
                    language,
                    symptom,
                    *keywords,
                ],
            )
        ],
    )


# ==================================================
# X92 EXPERIENCE RETRIEVAL
# ==================================================

def x92_experience_retrieval(
    ledger,
    target,
    language,
    symptom,
    mode="C",
    objective="",
    summary="",
    raw_details="",
    keywords=None,
):

    if mode not in {"A", "B", "C"}:

        raise ValueError(
            "RETRIEVAL_MODE_INVALID"
        )

    if (
        not isinstance(ledger, list)
        or len(ledger) > 1024
    ):

        raise ValueError(
            "LEDGER_INVENTORY_INVALID"
        )

    ledger = deepcopy(ledger)

    for entry in ledger:

        if not isinstance(entry, dict):

            raise TypeError(
                "LEDGER_ENTRY_INVALID"
            )

        tokens = entry.get("keywords", [])

        if (
            not isinstance(tokens, list)
            or len(tokens) > 128
            or any(
                not isinstance(token, str)
                or not token
                for token in tokens
            )
        ):

            raise ValueError(
                "LEDGER_KEYWORDS_INVALID"
            )

    request = _request(
        target,
        language,
        symptom,
        objective,
        summary,
        raw_details,
        keywords,
    )

    digest = construction._digest(ledger)

    selected = retrieve_experiences(
        request,
        mode=mode,
        ledger=ledger,
    )

    if construction._digest(ledger) != digest:

        raise ValueError(
            "EXPERIENCE_LEDGER_MUTATED"
        )

    return _envelope(
        "X92_EXPERIENCE_RETRIEVAL",
        {
            "mode": mode,
            "ledger_sha256": digest,
            "selected_experiences": selected,
            "selected_count": len(selected),
            "historical_retrieval_body": True,
            "selection_kind": "KEYWORD_RETRIEVAL",
            "causal_applicability_verified": False,
            "memory_mutated": False,
        }
    )


# ==================================================
# X93 HISTORICAL EXPERIENCE BASE
# ==================================================

def x93_generic_experience_base():

    records = [
        item.to_dict()
        for item in build_generic_experience_base()
    ]

    return _envelope(
        "X93_GENERIC_EXPERIENCE_BASE",
        {
            "experiences": records,
            "experience_count": len(records),
            "registry_sha256":
                construction._digest(records),
            "historical_schema_reused": True,
            "historical_red_green_claims_replayed":
                False,
            "historical_file_output_disabled": True,
            "all_experiences_native_discoveries":
                False,
            "learning_completed": False,
        }
    )


def x93_ast_preconditions(
    record,
    source,
    target,
):

    target = _target(target)

    _source(source)

    experience = _experience(
        record,
        GenericExperienceMechanism,
    )

    suffix = experience.preconditions.get(
        "target_suffix"
    )

    if (
        not isinstance(suffix, str)
        or not suffix
        or not target.endswith(suffix)
    ):

        ok = False
        reason = "TARGET_PRECONDITION_MISMATCH"

    else:

        ok, reason = check_x93(
            experience,
            source,
        )

    return _envelope(
        "X93_AST_PRECONDITIONS",
        {
            "mechanism_id":
                experience.mechanism_id,

            "target": target,

            "source_sha256":
                _source_sha(source),

            "preconditions_satisfied":
                bool(ok),

            "historical_reason": reason,

            "causal_applicability_verified":
                False,

            "transformation_authorized":
                False,
        }
    )


# ==================================================
# X95 HISTORICAL EXPERIENCE BASE
# ==================================================

def x95_generic_experience_base(
    phase="FULL",
):

    if phase == "INITIAL":

        records = (
            build_initial_x95_experiences()
        )

    elif phase == "FULL":

        records = (
            build_full_phase_a_experiences()
        )

    else:

        raise ValueError(
            "EXPERIENCE_PHASE_INVALID"
        )

    records = [
        item.to_dict()
        for item in records
    ]

    return _envelope(
        "X95_GENERIC_EXPERIENCE_BASE",
        {
            "phase": phase,
            "experiences": records,
            "experience_count": len(records),
            "registry_sha256":
                construction._digest(records),

            "historical_schema_reused":
                True,

            "native_discovery_verified":
                False,

            "historical_provenance_preserved":
                True,

            "learning_completed":
                False,
        }
    )


# ==================================================
# X95 ORIGINAL MECHANISM SELECTION
# ==================================================

def x95_mechanism_selection(
    experiences,
    source,
    target,
    language,
    symptom,
    objective="",
    summary="",
    raw_details="",
    keywords=None,
):

    _source(source)

    inventory = _inventory(
        experiences
    )

    request = _request(
        target,
        language,
        symptom,
        objective,
        summary,
        raw_details,
        keywords,
    )

    selected = _select_from_experiences(
        inventory,
        {"symptom": symptom},
        request,
        source,
    )

    selected_ids = {
        item.mechanism_id
        for item in selected
    }

    evidence = []

    for item in inventory:

        ok, reason = check_x95(
            item,
            source,
        )

        evidence.append({
            "mechanism_id":
                item.mechanism_id,

            "ast_preconditions":
                bool(ok),

            "reason": reason,

            "selected_by_historical_ranker":
                item.mechanism_id
                in selected_ids,

            "conflict_scope":
                item.ast_constraints.get(
                    "conflict_scope"
                ),

            "provenance":
                item.provenance,
        })

    return _envelope(
        "X95_MECHANISM_SELECTION",
        {
            "selected_candidates": [
                item.to_dict()
                for item in selected
            ],

            "selected_count":
                len(selected),

            "inventory_count":
                len(inventory),

            "selection_evidence":
                evidence,

            "source_sha256":
                _source_sha(source),

            "historical_selector_reused":
                True,

            "selection_kind":
                "SYMPTOM_SCORE_AND_AST_PRECONDITIONS",

            "causal_selection_verified":
                False,

            "execution_authorized":
                False,
        }
    )


# ==================================================
# X95 STRUCTURAL TRANSFORMATION SCOPE
# ==================================================

def _canon(node):

    return ast.dump(
        node,
        include_attributes=False,
    )


def _find_target(tree, op, constraints):

    enclosing = op.get(
        "enclosing_function",
        constraints.get("enclosing_function"),
    )

    target = op.get(
        "target_function",
        constraints.get("target_function"),
    )

    if (
        not isinstance(target, str)
        or not target
    ):

        raise ValueError(
            "TRANSFORMATION_TARGET_REQUIRED"
        )

    if enclosing is None:

        matches = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef)
            and node.name == target
        ]

    else:

        parents = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef)
            and node.name == enclosing
        ]

        if len(parents) != 1:

            raise ValueError(
                "ENCLOSING_FUNCTION_NOT_UNIQUE"
            )

        matches = [
            node
            for node in ast.walk(parents[0])
            if isinstance(node, ast.FunctionDef)
            and node.name == target
        ]

    if len(matches) != 1:

        raise ValueError(
            "TRANSFORMATION_FUNCTION_NOT_UNIQUE"
        )

    return matches[0]


def _masked_tree(tree, op, constraints):

    tree = deepcopy(tree)

    target = _find_target(
        tree,
        op,
        constraints,
    )

    target.body = [
        ast.Pass()
    ]

    return _canon(tree)


def _reject_new_privileged_nodes(
    before_node,
    after_node,
):

    forbidden_names = {
        "eval",
        "exec",
        "compile",
        "__import__",
        "open",
        "globals",
        "locals",
        "getattr",
        "setattr",
        "delattr",
        "os",
        "sys",
        "subprocess",
        "socket",
        "requests",
        "shutil",
        "ctypes",
        "pathlib",
    }

    def sensitive(node):

        records = []

        for child in ast.walk(node):

            if isinstance(
                child,
                (ast.Import, ast.ImportFrom),
            ):

                records.append(_canon(child))

            elif (
                isinstance(child, ast.Name)
                and child.id in forbidden_names
            ):

                records.append(_canon(child))

            elif (
                isinstance(child, ast.Attribute)
                and child.attr.startswith("__")
            ):

                records.append(_canon(child))

        from collections import Counter

        return Counter(records)

    if sensitive(after_node) - sensitive(before_node):

        raise ValueError(
            "NEW_PRIVILEGED_OPERATION_REJECTED"
        )


# ==================================================
# X95 IN-MEMORY NATIVE TRANSFORMATION
# ==================================================

def transform(
    source,
    target,
    experience,
):

    target = _target(target)

    before_tree = _source(source)

    op = experience.algorithmic_transformation

    constraints = experience.ast_constraints

    suffix = experience.preconditions.get(
        "target_suffix"
    )

    if (
        not isinstance(suffix, str)
        or not suffix
        or not target.endswith(suffix)
    ):

        return {
            "status": "HOLD",
            "reason": "TARGET_PRECONDITION_MISMATCH",
        }

    if op["op_kind"] == (
        "ENFORCE_KX108_HOLD_AND_PRESERVE_ALTERNATIVES"
    ):

        return {
            "status": "HOLD",
            "reason": "GOVERNANCE_MECHANISM",
            "alternatives_preserved": True,
            "source_changed": False,
        }

    ok, reason = check_x95(
        experience,
        source,
    )

    if not ok:

        return {
            "status": "HOLD",
            "reason": reason,
            "source_changed": False,
        }

    before_node = _find_target(
        before_tree,
        op,
        constraints,
    )

    # Refuse disagreement between AST constraints
    # and the operation payload.

    for key in (
        "enclosing_function",
        "target_function",
        "callee",
        "anchor_substring",
    ):

        if (
            key in constraints
            and key in op
            and constraints[key] != op[key]
        ):

            raise ValueError(
                "OPERATION_CONSTRAINT_DIVERGENCE:" + key
            )

    if op["op_kind"] == "PROPAGATE_KWARG_TO_CALLEE":

        if (
            op.get("kwarg")
            != constraints.get("required_callee_param")
            or type(op.get("value"))
                not in {bool, int, str, type(None)}
        ):

            raise ValueError(
                "KWARG_TRANSFORMATION_INVALID"
            )

    else:

        anchor = op.get(
            "anchor_substring"
        )

        if (
            not isinstance(anchor, str)
            or not anchor
            or source.count(anchor) != 1
        ):

            return {
                "status": "HOLD",
                "reason": "SOURCE_ANCHOR_NOT_UNIQUE",
                "source_changed": False,
            }

    candidate = apply_generic_op(
        source,
        deepcopy(op),
    )

    if candidate == source:

        return {
            "status": "HOLD",
            "reason": "TRANSFORMATION_NO_EFFECT",
            "source_changed": False,
        }

    after_tree = _source(candidate)

    after_node = _find_target(
        after_tree,
        op,
        constraints,
    )

    if _masked_tree(
        before_tree, op, constraints
    ) != _masked_tree(
        after_tree, op, constraints
    ):

        raise ValueError(
            "TRANSFORMATION_OUTSIDE_DECLARED_SCOPE"
        )

    _reject_new_privileged_nodes(
        before_node,
        after_node,
    )

    compile(
        candidate,
        "<native_candidate>",
        "exec",
    )

    return {
        "status": "TRANSFORMATION_CANDIDATE_AVAILABLE",

        "target": target,

        "mechanism_id":
            experience.mechanism_id,

        "operation_kind":
            op["op_kind"],

        "before_sha256":
            _source_sha(source),

        "after_sha256":
            _source_sha(candidate),

        "candidate_source":
            candidate,

        "source_changed": True,

        "syntax_valid": True,

        "declared_ast_scope_preserved":
            True,

        "historical_transformation_reused":
            True,

        "red_green_verified":
            False,

        "functional_safety_verified":
            False,

        "target_file_written":
            False,
    }


def x95_native_transformation(
    source,
    target,
    record,
):

    experience = _experience(
        record
    )

    result = transform(
        source,
        target,
        experience,
    )

    return _envelope(
        "X95_NATIVE_TRANSFORMATION",
        result,
    )


# ==================================================
# X95 NATIVE MECHANISM COMPOSITION
# ==================================================

def x95_mechanism_composition(
    source,
    target,
    experiences,
):

    _source(source)

    target = _target(target)

    inventory = _inventory(
        experiences
    )

    if not 1 <= len(inventory) <= 3:

        raise ValueError(
            "COMPOSITION_SIZE_INVALID"
        )

    original = source

    working = source

    scopes = set()

    stages = []

    for experience in inventory:

        scope = experience.ast_constraints.get(
            "conflict_scope"
        )

        if not isinstance(scope, str) or not scope:

            return _envelope(
                "X95_MECHANISM_COMPOSITION",
                {
                    "status": "HOLD",
                    "reason": "CONFLICT_SCOPE_REQUIRED",
                    "stages": stages,
                    "composition_committed": False,
                    "candidate_source": None,
                }
            )

        if scope in scopes:

            return _envelope(
                "X95_MECHANISM_COMPOSITION",
                {
                    "status": "HOLD",
                    "reason": "CONFLICTING_MECHANISMS",
                    "conflict_scope": scope,
                    "stages": stages,
                    "composition_committed": False,
                    "candidate_source": None,
                }
            )

        result = transform(
            working,
            target,
            experience,
        )

        stages.append({
            key: value
            for key, value in result.items()
            if key != "candidate_source"
        })

        if result["status"] != (
            "TRANSFORMATION_CANDIDATE_AVAILABLE"
        ):

            return _envelope(
                "X95_MECHANISM_COMPOSITION",
                {
                    "status": "HOLD",
                    "reason": "COMPOSITION_STAGE_BLOCKED",
                    "stages": stages,
                    "composition_committed": False,
                    "candidate_source": None,
                }
            )

        working = result[
            "candidate_source"
        ]

        scopes.add(scope)

    return _envelope(
        "X95_MECHANISM_COMPOSITION",
        {
            "status": "COMPOSED_CANDIDATE_AVAILABLE",

            "target": target,

            "before_sha256":
                _source_sha(original),

            "after_sha256":
                _source_sha(working),

            "candidate_source":
                working,

            "stages": stages,

            "mechanism_count":
                len(stages),

            "conflict_scopes":
                sorted(scopes),

            "preconditions_rechecked_per_stage":
                True,

            "composition_committed":
                False,

            "target_file_written":
                False,

            "causal_improvement_verified":
                False,

            "learning_completed":
                False,
        }
    )
