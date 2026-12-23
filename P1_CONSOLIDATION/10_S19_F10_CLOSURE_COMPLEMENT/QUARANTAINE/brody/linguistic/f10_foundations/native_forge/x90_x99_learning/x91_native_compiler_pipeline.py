
from copy import deepcopy
from importlib import import_module
from pathlib import Path
import ast
import hashlib
import json

from .. import construction

from .x91_x98_native_bridge import (
    EN_TARGET,
    _plain,
    _report,
    build_request,
    derive_subject_context,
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


def _sha(raw):

    return hashlib.sha256(raw).hexdigest()


def _canon(tree):

    return ast.dump(
        tree,
        include_attributes=False,
    )


def _repository():

    for parent in Path(__file__).resolve().parents:

        if (
            parent /
            "brody/learning/native_grammar_construction.py"
        ).is_file():

            return parent

    raise RuntimeError(
        "CANONICAL_REPOSITORY_NOT_FOUND"
    )


def _module(stem):

    bindings = json.loads(
        (
            Path(__file__).parent
            / "C06_1C_NATIVE_MODULE_BINDINGS.json"
        ).read_text(encoding="utf-8")
    )

    entry = bindings[stem]["selected"]

    if entry is None:

        raise ImportError(
            "CANONICAL_NATIVE_MODULE_UNRESOLVED:"
            + stem
        )

    root = _repository()

    expected = (
        root / entry["path"]
    ).resolve()

    if not expected.is_file():

        raise ImportError(
            "CANONICAL_NATIVE_SOURCE_MISSING:"
            + stem
        )

    if _sha(
        expected.read_bytes()
    ) != entry["sha256"]:

        raise ImportError(
            "NATIVE_MODULE_SOURCE_DIVERGENCE:"
            + stem
        )

    module = import_module(
        entry["module"]
    )

    actual = Path(
        module.__file__
    ).resolve()

    if actual != expected:

        raise ImportError(
            "NATIVE_MODULE_ORIGIN_DIVERGENCE:"
            + stem
        )

    return module


def _live_source():

    root = _repository()

    path = (
        root / EN_TARGET
    )

    if (
        path.resolve()
        != root.resolve() / EN_TARGET
    ):

        raise ValueError(
            "SOURCE_PATH_REDIRECTION_REJECTED"
        )

    raw = path.read_bytes()

    if len(raw) > 500000:

        raise ValueError(
            "SOURCE_SIZE_LIMIT"
        )

    source = raw.decode(
        "utf-8"
    )

    ast.parse(source)

    return root, path, raw, source


def _unique_function(tree, name):

    matches = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == name
    ]

    if len(matches) != 1:

        raise ValueError(
            "FUNCTION_NOT_UNIQUE:" + name
        )

    return matches[0]


# ==================================================
# X91 - SOURCE-BOUND SEMANTIC ADAPTATION
# ==================================================

def _prepare(case_report):

    report = _report(case_report)

    root, path, raw, source = _live_source()

    derived = derive_subject_context(
        source,
        report,
    )

    if derived["status"] != (
        "SEMANTIC_OPERATION_AVAILABLE"
    ):

        return {
            "status": "HOLD",
            "reason": derived.get(
                "reason",
                "SEMANTIC_DERIVATION_BLOCKED",
            ),
            "source_sha256": _sha(raw),
            "native_delta": None,
        }

    semantic = derived["operation"]

    if semantic["kind"] != (
        "ADD_CALL_KWARG_IN_NESTED_FUNCTION"
    ):

        raise ValueError(
            "SEMANTIC_OPERATION_UNSUPPORTED"
        )

    payload = semantic["payload"]

    if (
        semantic["target_path"] != EN_TARGET
        or payload["enclosing_function"]
            != "_parse_english_single"
        or payload["nested_function"]
            != "nominal_subject_extent"
        or payload["callee"] != "nominal_extent"
        or payload["kwarg"] != "in_subject"
        or payload["value"] is not True
    ):

        raise ValueError(
            "SEMANTIC_SCOPE_DIVERGENCE"
        )

    original = ast.parse(source)

    candidate = deepcopy(original)

    enclosing = _unique_function(
        candidate,
        "_parse_english_single",
    )

    nested = _unique_function(
        enclosing,
        "nominal_subject_extent",
    )

    changes = []

    for node in ast.walk(nested):

        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "nominal_extent"
        ):
            continue

        if any(
            keyword.arg == "in_subject"
            for keyword in node.keywords
        ):
            continue

        if any(
            keyword.arg is None
            for keyword in node.keywords
        ):

            raise ValueError(
                "DYNAMIC_KWARGS_REJECTED"
            )

        node.keywords.append(
            ast.keyword(
                arg="in_subject",
                value=ast.Constant(True),
            )
        )

        changes.append(node)

    if (
        not changes
        or len(changes)
            != payload["call_sites_count"]
    ):

        raise ValueError(
            "SEMANTIC_CALL_SITE_DIVERGENCE"
        )

    candidate = ast.fix_missing_locations(
        candidate
    )

    expected_ast = _canon(candidate)

    function_source = (
        ast.unparse(enclosing) + "\n"
    )

    compile(
        function_source,
        "<native_delta_function>",
        "exec",
    )

    # Verify that reversing exactly the intended
    # keyword additions restores the original AST.

    for node in changes:

        node.keywords.pop()

    if _canon(candidate) != _canon(original):

        raise ValueError(
            "UNRELATED_AST_MUTATION"
        )

    decomposer = _module(
        "obsidure_native_decomposer"
    )

    delta = decomposer.NativeDelta(
        primitive="MODIFY_FUNCTION",

        target_path=EN_TARGET,

        parameters={
            "name": "_parse_english_single",
            "source": function_source,
        },

        rationale=semantic["rationale"],

        delta_id=semantic["operation_id"],
    )

    request = build_request(
        [report],
        EN_TARGET,
    )

    return {
        "status": "NATIVE_DELTA_AVAILABLE",
        "root": root,
        "path": path,
        "original_raw": raw,
        "source_sha256": _sha(raw),
        "semantic_operation": semantic,
        "native_delta": delta,
        "request": request,
        "expected_candidate_ast": expected_ast,
        "modified_call_sites": len(changes),
    }


def _public_delta(prepared):

    return {
        "status": prepared["status"],

        "source_sha256":
            prepared["source_sha256"],

        "semantic_operation":
            prepared["semantic_operation"],

        "native_delta":
            _plain(prepared["native_delta"]),

        "modified_call_sites":
            prepared["modified_call_sites"],

        "source_bound": True,

        "historical_x91_mechanism": True,

        "semantic_compiler_invoked": False,

        "specialized_ast_lowering": True,

        "native_delta_constructed": True,

        "source_file_written": False,
    }


def _blocked(operation, exc):

    return _envelope(
        operation,
        {
            "status": "HOLD",
            "reason": "NATIVE_PIPELINE_DEPENDENCY_BLOCKED",
            "error_type": type(exc).__name__,
            "detail": str(exc)[:2048],
            "fallback_engine_used": False,
            "source_file_written": False,
        }
    )


# ==================================================
# X91 - NATIVE DELTA
# ==================================================

def x91_native_delta(case_report):

    try:

        prepared = _prepare(case_report)

    except ImportError as exc:

        return _blocked(
            "X91_NATIVE_DELTA",
            exc,
        )

    if prepared["status"] != (
        "NATIVE_DELTA_AVAILABLE"
    ):

        return _envelope(
            "X91_NATIVE_DELTA",
            prepared,
        )

    return _envelope(
        "X91_NATIVE_DELTA",
        _public_delta(prepared),
    )


# ==================================================
# X91 - NATIVE PLAN
# ==================================================

def _plan(prepared):

    decomposer = _module(
        "obsidure_native_decomposer"
    )

    request = prepared["request"]

    spec_id = (
        "F10-X91-"
        + prepared["source_sha256"][:16]
    )

    plan = decomposer.compile_native_deltas_to_plan(
        request_id=request.request_id,
        spec_id=spec_id,
        objective=request.objective,

        deltas=[
            prepared["native_delta"]
        ],

        acceptance_criteria=[],
    )

    plain = _plain(plan)

    if not isinstance(plain, dict):

        raise TypeError(
            "NATIVE_PLAN_SERIALIZATION_INVALID"
        )

    steps = plain.get("steps")

    if (
        not isinstance(steps, list)
        or len(steps) != 1
        or steps[0].get("primitive")
            != "MODIFY_FUNCTION"
        or steps[0].get("target_path")
            != EN_TARGET
    ):

        raise ValueError(
            "NATIVE_PLAN_SCOPE_DIVERGENCE"
        )

    return plan


def x91_native_plan(case_report):

    try:

        prepared = _prepare(case_report)

        if prepared["status"] != (
            "NATIVE_DELTA_AVAILABLE"
        ):

            return _envelope(
                "X91_NATIVE_PLAN",
                prepared,
            )

        plan = _plan(prepared)

    except ImportError as exc:

        return _blocked(
            "X91_NATIVE_PLAN",
            exc,
        )

    plain = _plain(plan)

    return _envelope(
        "X91_NATIVE_PLAN",
        {
            **_public_delta(prepared),

            "status": "NATIVE_PLAN_AVAILABLE",

            "native_plan": plain,

            "native_plan_sha256":
                construction._digest(plain),

            "native_plan_compiler_invoked":
                True,

            "acceptance_tests_verified":
                False,

            "plan_execution_authorized":
                False,
        }
    )


# ==================================================
# X91 - NATIVE REPAIR PROPOSAL PIPELINE
# ==================================================

def x91_native_repair_pipeline(case_report):

    operation = "X91_NATIVE_REPAIR_PIPELINE"

    try:

        prepared = _prepare(case_report)

        if prepared["status"] != (
            "NATIVE_DELTA_AVAILABLE"
        ):

            return _envelope(
                operation,
                prepared,
            )

        plan = _plan(prepared)

        builder = _module(
            "obsidure_native_repair_proposal"
        )

        _module(
            "obsidure_native_program_executor"
        )

        from brody.agents.obsidure_repair_contract import (
            validate_repair_proposal,
        )

    except ImportError as exc:

        return _blocked(operation, exc)

    path = prepared["path"]
    raw = prepared["original_raw"]

    if path.read_bytes() != raw:

        raise RuntimeError(
            "SOURCE_CHANGED_BEFORE_NATIVE_BUILD"
        )

    # Execute the existing Obsidure native plan
    # in memory through its own proposal builder.
    #
    # No shell command, external engine or tests
    # are supplied by the caller.

    result = builder.build_native_repair_proposal(
        plan,
        request=prepared["request"],
        repo_root=prepared["root"],
        confidence="LOW",
    )

    if path.read_bytes() != raw:

        raise RuntimeError(
            "SOURCE_MUTATION_DURING_NATIVE_BUILD"
        )

    plain = _plain(result)

    forbidden = (
        "emits_act",
        "kernel_mutation",
        "memory_write",
        "canonical_write",
        "repository_write",
        "auto_apply",
        "external_engine_called",
    )

    for field in forbidden:

        if plain.get(field) is not False:

            raise ValueError(
                "NATIVE_BUILDER_BOUNDARY_INVALID:"
                + field
            )

    if plain.get("decision_authority") != (
        "KX108_ONLY"
    ):

        raise ValueError(
            "NATIVE_BUILDER_AUTHORITY_DIVERGENCE"
        )

    if result.status != (
        "REPAIR_PROPOSAL_READY"
    ):

        return _envelope(
            operation,
            {
                "status": "HOLD",

                "reason":
                    "NATIVE_PROPOSAL_NOT_READY",

                "builder_result": plain,

                "source_sha256":
                    prepared["source_sha256"],

                "native_builder_invoked": True,

                "proposal_admitted": False,

                "source_file_written": False,
            }
        )

    proposal = result.proposal

    if proposal is None:

        raise ValueError(
            "NATIVE_PROPOSAL_MISSING"
        )

    violations = validate_repair_proposal(
        proposal
    )

    if violations:

        return _envelope(
            operation,
            {
                "status": "HOLD",
                "reason": "REPAIR_CONTRACT_REJECTED",
                "violations": _plain(violations),
                "scope_override": False,
                "proposal_admitted": False,
            }
        )

    candidate_files = proposal.candidate_files

    if len(candidate_files) != 1:

        raise ValueError(
            "PROPOSAL_TARGET_COUNT_DIVERGENCE"
        )

    candidate = candidate_files[0]

    if (
        candidate.path != EN_TARGET
        or candidate.change_kind != "MODIFY"
        or candidate.base_sha256
            != prepared["source_sha256"]
    ):

        raise ValueError(
            "PROPOSAL_SOURCE_BINDING_INVALID"
        )

    generated = candidate.full_content

    compile(
        generated,
        "<obsidure_generated_candidate>",
        "exec",
    )

    generated_ast = _canon(
        ast.parse(generated)
    )

    if generated_ast != prepared[
        "expected_candidate_ast"
    ]:

        return _envelope(
            operation,
            {
                "status": "HOLD",

                "reason":
                    "NATIVE_EXECUTOR_AST_DIVERGENCE",

                "source_sha256":
                    prepared["source_sha256"],

                "candidate_sha256":
                    _sha(generated.encode("utf-8")),

                "native_builder_invoked": True,

                "proposal_admitted": False,

                "source_file_written": False,
            }
        )

    if path.read_bytes() != raw:

        raise RuntimeError(
            "SOURCE_CHANGED_AFTER_NATIVE_BUILD"
        )

    return _envelope(
        operation,
        {
            **_public_delta(prepared),

            "status":
                "NATIVE_REPAIR_PROPOSAL_AVAILABLE",

            "native_plan":
                _plain(plan),

            "repair_proposal":
                _plain(proposal),

            "native_execution":
                plain.get("execution"),

            "native_plan_compiler_invoked":
                True,

            "native_proposal_builder_invoked":
                True,

            "native_in_memory_execution":
                True,

            "candidate_sha256":
                _sha(generated.encode("utf-8")),

            "expected_ast_reproduced":
                True,

            "canonical_contract_validated":
                True,

            "source_binding_verified":
                True,

            "live_source_unchanged":
                True,

            "external_sandbox_executed":
                False,

            "functional_repair_verified":
                False,

            "causal_improvement_verified":
                False,

            "proposal_admitted":
                False,

            "repair_applied":
                False,
        }
    )
