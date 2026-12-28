
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
import ast
import hashlib

from .. import construction

from .x91_error_context import (
    f10_case_to_error_context,
)

from .x91_ast_primitives import (
    _find_nested_function,
    _function_accepts_kwarg,
)


TARGETS = {
    "brody/linguistic/english_grammar.py",
    "brody/linguistic/french_grammar.py",
}

EN_TARGET = (
    "brody/linguistic/english_grammar.py"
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


def _plain(value):

    if isinstance(value, Enum):
        return _plain(value.value)

    if is_dataclass(value):
        return _plain(asdict(value))

    if hasattr(value, "to_dict"):
        return _plain(value.to_dict())

    if isinstance(value, dict):
        return {
            str(k): _plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]

    if isinstance(value, Path):
        return str(value)

    return value


def _sha(source):

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _target(target):

    if not isinstance(target, str):
        raise TypeError("TARGET_INVALID")

    target = target.replace("\\", "/")

    if target not in TARGETS:
        raise ValueError("TARGET_SCOPE_INVALID")

    return target


def _report(case_report):

    if not isinstance(case_report, dict):
        raise TypeError("CASE_REPORT_REQUIRED")

    report = deepcopy(case_report)

    for key in ("case_id", "surface", "status"):

        if (
            not isinstance(report.get(key), str)
            or not report[key]
            or len(report[key]) > 65536
        ):
            raise ValueError(
                "CASE_FIELD_INVALID:" + key
            )

    if report["status"] not in {
        "FAIL",
        "HOLD",
        "PARTIAL",
        "UNRESOLVED",
    }:
        raise ValueError(
            "DIAGNOSTIC_FAILURE_REQUIRED"
        )

    missing = report.get("missing")

    if (
        not isinstance(missing, list)
        or not missing
        or len(missing) > 128
        or any(
            not isinstance(item, str)
            or not item
            for item in missing
        )
    ):
        raise ValueError(
            "MISSING_EVIDENCE_REQUIRED"
        )

    observed = report.get(
        "observed_relations", {}
    )

    if not isinstance(observed, dict):
        raise TypeError(
            "OBSERVED_RELATIONS_INVALID"
        )

    tokens = report.get("tokens", [])

    if (
        not isinstance(tokens, list)
        or len(tokens) > 4096
    ):
        raise ValueError(
            "TOKEN_INVENTORY_INVALID"
        )

    for token in tokens:

        if (
            not isinstance(token, dict)
            or "id" not in token
            or not isinstance(token.get("raw"), str)
        ):
            raise ValueError("TOKEN_INVALID")

        values = token.get(
            "nature_candidates", []
        )

        if (
            not isinstance(values, list)
            or any(
                not isinstance(v, str)
                for v in values
            )
        ):
            raise ValueError(
                "TOKEN_NATURE_INVALID"
            )

    return report


# ==================================================
# X91 OBSIDURE ERROR CONTEXT
# ==================================================

def x91_error_context(
    case_report,
    target=EN_TARGET,
    attempt=1,
):

    target = _target(target)
    report = _report(case_report)

    if (
        type(attempt) is not int
        or not 1 <= attempt <= 1024
    ):
        raise ValueError(
            "ATTEMPT_INVALID"
        )

    context = f10_case_to_error_context(
        report,
        attempt=attempt,
        target_path=target,
    )

    return _envelope(
        "X91_ERROR_CONTEXT",
        {
            "error_context": _plain(context),
            "case_sha256":
                construction._digest(report),
            "historical_context_builder": True,
            "diagnostic_evidence_provenance":
                "CALLER_SUPPLIED",
            "cause_independently_verified": False,
            "repair_executed": False,
        }
    )


# ==================================================
# X91 NATIVE REPAIR REQUEST
# ==================================================

def build_request(
    case_reports,
    target,
):

    from brody.agents.obsidure_repair_contract import (
        FailureMode,
        RepairRequest,
        REPAIR_BOUNDARY,
    )

    target = _target(target)

    if (
        not isinstance(case_reports, list)
        or not 1 <= len(case_reports) <= 64
    ):
        raise ValueError(
            "CASE_INVENTORY_INVALID"
        )

    reports = [
        _report(row)
        for row in case_reports
    ]

    identities = [
        row["case_id"]
        for row in reports
    ]

    if len(set(identities)) != len(identities):
        raise ValueError(
            "DUPLICATE_DIAGNOSTIC_ID"
        )

    contexts = [
        f10_case_to_error_context(
            row,
            attempt=index + 1,
            target_path=target,
        )
        for index, row in enumerate(reports)
    ]

    request = RepairRequest(
        origin="OBSIDURE",
        objective=(
            "Investigate and repair documented "
            "F10 structural divergences in "
            + target
        ),
        failure_mode=(
            FailureMode.SEMANTIC_REPAIR_REQUIRED
        ),
        summary=(
            "F10 diagnostic cases: "
            + ", ".join(identities)
        )[:4096],
        error_contexts=contexts,
        repo_targets=[target],
        tests_hint=[],
        boundary=dict(REPAIR_BOUNDARY),
    )

    return request


def x91_repair_request(
    case_reports,
    target=EN_TARGET,
):

    request = build_request(
        case_reports,
        target,
    )

    return _envelope(
        "X91_REPAIR_REQUEST",
        {
            "repair_request": _plain(request),
            "request_constructed": True,
            "canonical_obsidure_contract": True,
            "diagnostic_provenance":
                "CALLER_SUPPLIED",
            "repair_authorized": False,
            "source_file_written": False,
        }
    )


# ==================================================
# X91 HISTORICAL STRUCTURAL DERIVATION
# ==================================================

def derive_subject_context(
    source,
    report,
):

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= 500000
    ):
        raise ValueError(
            "SOURCE_SIZE_INVALID"
        )

    tree = ast.parse(source)

    if "VERBAL_CHAIN_UNRESOLVED" not in (
        report["missing"]
    ):

        return {
            "status": "HOLD",
            "reason": "HISTORICAL_TRIGGER_ABSENT",
        }

    if not _function_accepts_kwarg(
        tree,
        "_parse_english_single",
        "nominal_extent",
        "in_subject",
    ):

        return {
            "status": "HOLD",
            "reason": "CALLEE_PRECONDITION_MISSING",
        }

    parents = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == "_parse_english_single"
    ]

    if len(parents) != 1:

        return {
            "status": "HOLD",
            "reason": "PARENT_FUNCTION_NOT_UNIQUE",
        }

    subjects = [
        node
        for node in ast.walk(parents[0])
        if isinstance(node, ast.FunctionDef)
        and node.name == "nominal_subject_extent"
    ]

    if len(subjects) != 1:

        return {
            "status": "HOLD",
            "reason": "SUBJECT_FUNCTION_NOT_UNIQUE",
        }

    sites = []

    for node in ast.walk(subjects[0]):

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "nominal_extent"
            and not any(
                kw.arg == "in_subject"
                for kw in node.keywords
            )
        ):

            if any(
                kw.arg is None
                for kw in node.keywords
            ):

                return {
                    "status": "HOLD",
                    "reason": "DYNAMIC_KWARGS_PRESENT",
                }

            sites.append({
                "line": node.lineno,
                "column": node.col_offset,
            })

    if not sites:

        return {
            "status": "HOLD",
            "reason": "NO_MISSING_CALL_CONTEXT",
        }

    return {
        "status": "SEMANTIC_OPERATION_AVAILABLE",
        "operation": {
            "kind":
                "ADD_CALL_KWARG_IN_NESTED_FUNCTION",

            "target_path": EN_TARGET,

            "operation_id":
                "op_f10_subject_context_propagation",

            "payload": {
                "enclosing_function":
                    "_parse_english_single",

                "nested_function":
                    "nominal_subject_extent",

                "callee": "nominal_extent",
                "kwarg": "in_subject",
                "value": True,
                "call_sites_count": len(sites),
            },

            "rationale":
                "Propagate attested subject context "
                "to the bounded nominal extent call.",
        },
        "call_sites": sites,
        "source_sha256": _sha(source),
        "causal_origin_verified": False,
    }


def x91_semantic_operation(
    source,
    case_report,
):

    report = _report(case_report)

    result = derive_subject_context(
        source,
        report,
    )

    return _envelope(
        "X91_SEMANTIC_OPERATION",
        {
            **result,
            "historical_x91_mechanism": True,
            "operation_executed": False,
            "source_file_written": False,
        }
    )


# ==================================================
# X91 REPAIR PROPOSAL
# ==================================================

def x91_repair_proposal(
    source,
    case_report,
):

    from brody.agents.obsidure_repair_contract import (
        REPAIR_BOUNDARY,
        RepairCandidateFile,
        RepairProposal,
        validate_repair_proposal,
    )

    report = _report(case_report)

    result = derive_subject_context(
        source,
        report,
    )

    if result["status"] != (
        "SEMANTIC_OPERATION_AVAILABLE"
    ):

        return _envelope(
            "X91_REPAIR_PROPOSAL",
            result,
        )

    request = build_request(
        [report],
        EN_TARGET,
    )

    tree = ast.parse(source)

    subject = _find_nested_function(
        tree,
        "_parse_english_single",
        "nominal_subject_extent",
    )

    # AST transformation in memory.
    # No historical byte-offset insertion.

    if subject is None:
        raise RuntimeError(
            "SUBJECT_FUNCTION_MISSING"
        )

    changed = 0

    for node in ast.walk(subject):

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "nominal_extent"
            and not any(
                kw.arg == "in_subject"
                for kw in node.keywords
            )
        ):

            node.keywords.append(
                ast.keyword(
                    arg="in_subject",
                    value=ast.Constant(True),
                )
            )

            changed += 1

    expected_count = result[
        "operation"
    ]["payload"]["call_sites_count"]

    if changed != expected_count:
        raise RuntimeError(
            "TRANSFORMATION_SITE_COUNT_DIVERGENCE"
        )

    # Verify that reversing exactly these additions
    # restores the original AST.

    candidate_tree = deepcopy(tree)

    candidate = (
        ast.unparse(
            ast.fix_missing_locations(candidate_tree)
        ) + "\n"
    )

    compile(
        candidate,
        "<x91_candidate>",
        "exec",
    )

    reverse = ast.parse(candidate)
    reverse_subject = _find_nested_function(
        reverse,
        "_parse_english_single",
        "nominal_subject_extent",
    )

    original = ast.parse(source)

    original_subject = _find_nested_function(
        original,
        "_parse_english_single",
        "nominal_subject_extent",
    )

    original_calls = [
        node for node in ast.walk(original_subject)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "nominal_extent"
    ]

    reverse_calls = [
        node for node in ast.walk(reverse_subject)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "nominal_extent"
    ]

    if len(original_calls) != len(reverse_calls):
        raise RuntimeError(
            "CALL_INVENTORY_DIVERGENCE"
        )

    for before, after in zip(
        original_calls,
        reverse_calls,
    ):

        if not any(
            kw.arg == "in_subject"
            for kw in before.keywords
        ):

            after.keywords = [
                kw
                for kw in after.keywords
                if kw.arg != "in_subject"
            ]

    if ast.dump(
        original,
        include_attributes=False,
    ) != ast.dump(
        reverse,
        include_attributes=False,
    ):

        raise RuntimeError(
            "UNRELATED_AST_MUTATION"
        )

    proposal = RepairProposal(
        request_id=request.request_id,
        engine="OBSIDURE_F10_X91_CANDIDATE",
        rationale=result["operation"]["rationale"],
        candidate_files=[
            RepairCandidateFile(
                path=EN_TARGET,
                full_content=candidate,
                change_kind="MODIFY",
                base_sha256=_sha(source),
                rationale=result["operation"]["rationale"],
            )
        ],
        tests_to_run=[],
        confidence="LOW",
        boundary=dict(REPAIR_BOUNDARY),
    )

    violations = validate_repair_proposal(
        proposal
    )

    if violations:

        return _envelope(
            "X91_REPAIR_PROPOSAL",
            {
                "status": "HOLD",
                "reason": "CANONICAL_CONTRACT_REJECTED",
                "violations": _plain(violations),
                "scope_override": False,
                "proposal_admitted": False,
                "source_file_written": False,
            }
        )

    return _envelope(
        "X91_REPAIR_PROPOSAL",
        {
            "status": "PROPOSAL_CANDIDATE_AVAILABLE",
            "request": _plain(request),
            "semantic_operation":
                result["operation"],
            "proposal": _plain(proposal),
            "source_sha256": _sha(source),
            "candidate_sha256": _sha(candidate),
            "modified_call_sites": changed,
            "unrelated_ast_preserved": True,
            "canonical_contract_validated": True,
            "source_matches_live_repository":
                False,
            "native_delta_compiler_invoked": False,
            "native_plan_compiler_invoked": False,
            "sandbox_executed": False,
            "causal_improvement_verified": False,
            "source_file_written": False,
        }
    )


# ==================================================
# X98 SIGMA EVIDENCE ADAPTER
# ==================================================

def x98_sigma_evidence(case, observation):

    if not isinstance(case, dict):
        raise TypeError("CASE_REQUIRED")

    if not isinstance(observation, dict):
        raise TypeError("OBSERVATION_REQUIRED")

    case = deepcopy(case)
    observation = deepcopy(observation)

    if (
        not isinstance(case.get("case_id"), str)
        or not case["case_id"]
        or observation.get("case_id")
            != case["case_id"]
    ):
        raise ValueError(
            "CASE_IDENTITY_DIVERGENCE"
        )

    if case.get("expected_status") not in {
        "VALID",
        "AMBIGUOUS",
        "INVALID",
        "INSUFFICIENT_EVIDENCE",
    }:
        raise ValueError(
            "EXPECTED_STATUS_INVALID"
        )

    for key in (
        "expected_subject",
        "expected_object",
        "expected_agent",
    ):

        value = case.get(key)

        if (
            type(value) is not int
            or not 0 <= value <= 4096
        ):
            raise ValueError(
                "REFERENCE_COUNT_INVALID:" + key
            )

    for key in (
        "subject",
        "direct_object",
        "agent",
    ):

        value = observation.get(key)

        if (
            type(value) is not int
            or not 0 <= value <= 4096
        ):
            raise ValueError(
                "OBSERVED_COUNT_INVALID:" + key
            )

    for key in (
        "missing",
        "unresolved",
    ):

        values = observation.get(key)

        if (
            not isinstance(values, list)
            or len(values) > 1024
            or any(
                not isinstance(value, str)
                for value in values
            )
        ):
            raise ValueError(
                "OBSERVATION_FIELD_INVALID:" + key
            )

    if type(observation.get("readonly")) is not bool:
        raise ValueError(
            "READONLY_EVIDENCE_REQUIRED"
        )

    if not isinstance(observation.get("authority"), str):
        raise ValueError(
            "AUTHORITY_EVIDENCE_REQUIRED"
        )

    if not isinstance(observation.get("status"), str):
        raise ValueError(
            "STATUS_EVIDENCE_REQUIRED"
        )

    # Historical Sigma interface remains advisory.
    # A missing dependency produces HOLD, not a stub.

    try:

        from .x98_sigma_adapter import (
            sigma_evaluate_case,
        )

    except ImportError as exc:

        return _envelope(
            "X98_SIGMA_EVIDENCE",
            {
                "status": "HOLD",
                "reason": "SIGMA_DEPENDENCY_UNAVAILABLE",
                "detail": str(exc),
                "sigma_invoked": False,
            }
        )

    if (
        observation["authority"] != "KX108_ONLY"
        or not observation["readonly"]
        or observation.get("verified_fact") is True
    ):

        return _envelope(
            "X98_SIGMA_EVIDENCE",
            {
                "status": "HOLD",
                "reason": "OBSERVATION_BOUNDARY_VIOLATION",
                "sigma_invoked": False,
            }
        )

    result = sigma_evaluate_case(
        case,
        observation,
    )

    return _envelope(
        "X98_SIGMA_EVIDENCE",
        {
            "status": "ADVISORY_EVIDENCE_AVAILABLE",
            "historical_sigma_observation":
                _plain(result),
            "case_sha256":
                construction._digest(case),
            "observation_sha256":
                construction._digest(observation),
            "sigma_invoked": True,
            "observation_provenance":
                "CALLER_SUPPLIED",
            "effective_gate": "HOLD",
            "can_emit_act": False,
            "sovereign_decision": False,
            "causal_certification": "HOLD",
        }
    )
