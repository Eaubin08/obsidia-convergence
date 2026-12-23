"""Native learning engine composition.

R11, R12, R13 and R15 remain the actual producers.
Results are candidates, not authorized modifications.
"""

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any
import hashlib
import ast

from .method_selection import (
    SelectionContext,
    select_methods_for_context,
)

from .generalization import derive_parametric_guard
from .derivation_discovery import discover_derivations
from .hypothesis_generation import generate_hypotheses


@dataclass
class NativeLearningRequest:

    request_id: str
    diagnostic_symptoms: list[str]
    target_language: str
    parent_method_id: str
    parent_source: str
    target_source: str

    operation: str

    target_structure: str = ""
    ast_constraints: list[str] = field(default_factory=list)
    established_preconditions: set[str] = field(default_factory=set)
    excluded_conflict_scopes: set[str] = field(default_factory=set)
    identifier_bindings: dict[str, str] = field(default_factory=dict)
    parent_operation: dict[str, Any] | None = None

    op_kind: str = "EXTEND_DISJUNCTIVE_GUARD"
    bounds: int = 8


def _digest(source):

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _base_result(request):

    return {
        "schema_version": "BRODY_NATIVE_LEARNING_PIPELINE_V1",
        "request_id": request.request_id,
        "parent_method_id": request.parent_method_id,
        "operation": request.operation,
        "status": "HOLD",
        "selection": None,
        "generalization": None,
        "derivation": None,
        "hypotheses": None,
        "candidate_source": None,
        "executed_engines": [],
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "auto_promotion": False,
        "sigma_guard_pass": False,
        "obsidure_pass": False,
        "independent_proof_established": False,
    }


def run_native_learning(
    request: NativeLearningRequest,
    *,
    method_pool,
):

    result = _base_result(request)

    if request.operation not in {
        "REUSE",
        "ADAPT",
        "DERIVE",
        "DISCOVER_HYPOTHESES",
    }:

        result["hold_reason"] = "OPERATION_CONTRACT_REQUIRED"
        return result

    if type(request.bounds) is not int or not 1 <= request.bounds <= 32:

        result["hold_reason"] = "INVALID_HYPOTHESIS_BOUND"
        return result

    if not request.request_id or not request.parent_method_id:

        result["hold_reason"] = "REQUEST_IDENTITY_REQUIRED"
        return result

    if not isinstance(method_pool, list) or not method_pool:

        result["hold_reason"] = "SOURCE_BOUND_METHOD_POOL_REQUIRED"
        return result

    if not all(
        isinstance(value, str) and value.strip()
        for value in (
            request.parent_source,
            request.target_source,
        )
    ):

        result["hold_reason"] = "ACTUAL_SOURCE_INPUTS_REQUIRED"
        return result

    try:

        ast.parse(request.parent_source)
        ast.parse(request.target_source)

    except SyntaxError as exc:

        result["hold_reason"] = "INVALID_PYTHON_SOURCE"
        result["reason"] = str(exc)
        return result

    result["parent_source_sha256"] = _digest(
        request.parent_source
    )

    result["target_source_sha256"] = _digest(
        request.target_source
    )

    # Only use a parent method whose source identity
    # matches the explicitly provided native contract.

    parent_records = [
        item for item in method_pool
        if isinstance(item, dict)
        and item.get("method_id") == request.parent_method_id
    ]

    if len(parent_records) != 1:

        result["hold_reason"] = "PARENT_METHOD_CONTRACT_NOT_UNIQUE"
        return result

    parent = parent_records[0]

    if (
        parent.get("source_sha256")
        != result["parent_source_sha256"]
    ):

        result["hold_reason"] = "PARENT_SOURCE_IDENTITY_MISMATCH"
        return result

    required = parent.get("preconditions")

    if (
        not isinstance(required, list)
        or not required
        or not all(isinstance(item, str) for item in required)
    ):

        result["hold_reason"] = "PARENT_PRECONDITIONS_REQUIRED"
        return result

    if not set(required).issubset(
        request.established_preconditions
    ):

        result["hold_reason"] = "PARENT_PRECONDITIONS_NOT_ESTABLISHED"
        return result

    # R11: actual contextual method selection.

    context = SelectionContext(
        request_id=request.request_id,
        diagnostic_symptoms=request.diagnostic_symptoms,
        target_language=request.target_language,
        target_structure=request.target_structure,
        ast_constraints=request.ast_constraints,
        excluded_conflict_scopes=request.excluded_conflict_scopes,
        established_preconditions=request.established_preconditions,
        require_explicit_preconditions=True,
        max_results=5,
    )

    selection = select_methods_for_context(
        context,
        method_pool=deepcopy(method_pool),
    )

    result["selection"] = selection.to_dict()

    result["executed_engines"].append(
        "brody.learning.method_selection"
    )

    if request.parent_method_id not in selection.selected_methods:

        result["hold_reason"] = "PARENT_METHOD_NOT_SELECTED"
        return result

    if request.operation == "REUSE":

        result["status"] = "REUSE_CANDIDATE"
        return result

    # R12: actual parametric generalization.

    if request.operation == "ADAPT":

        generalization = derive_parametric_guard(
            request.parent_method_id,
            request.parent_source,
            request.target_source,
            op_kind=request.op_kind,
            identifier_bindings=request.identifier_bindings,
        )

        result["generalization"] = generalization.to_dict()

        result["executed_engines"].append(
            "brody.learning.generalization"
        )

        candidate = generalization.derived_source

        if (
            str(generalization.status).startswith("HOLD")
            or not isinstance(candidate, str)
            or not candidate.strip()
        ):

            result["hold_reason"] = (
                generalization.hold_reason
                or "GENERALIZATION_NO_CANDIDATE"
            )

            return result

        try:
            ast.parse(candidate)
        except SyntaxError as exc:
            result["hold_reason"] = "CANDIDATE_SYNTAX_INVALID"
            result["reason"] = str(exc)
            return result

        result["candidate_source"] = candidate

        result["candidate_source_sha256"] = _digest(
            candidate
        )

        result["status"] = "ADAPTATION_CANDIDATE"

        return result

    # R13: actual structural derivation discovery.

    if request.operation in {
        "DERIVE",
        "DISCOVER_HYPOTHESES",
    }:

        derivation = discover_derivations(
            request.request_id,
            request.parent_method_id,
            request.parent_source,
            request.target_source,
            op_kind=request.op_kind,
            bounds=request.bounds,
        )

        result["derivation"] = derivation.to_dict()

        result["executed_engines"].append(
            "brody.learning.derivation_discovery"
        )

        if request.operation == "DERIVE":

            if derivation.chosen is None:

                result["hold_reason"] = (
                    derivation.hold_reason
                    or "NO_STRUCTURAL_DERIVATION"
                )

                return result

            result["status"] = "DERIVATION_CANDIDATE"
            compiled = _compile_r13_source_bound_derivation(request, derivation)
            result["derivation_compilation"] = compiled
            if compiled["status"] == "COMPILED_DERIVATION_CANDIDATE":
                result["candidate_source"] = compiled["candidate_source"]
                result["candidate_source_sha256"] = compiled["candidate_source_sha256"]
                result["executed_engines"].append("brody.learning.hypothesis_generation")
            return result

    # R15: bounded native hypothesis generation.
    # No operation is synthesized to fill a missing input.

    if not isinstance(request.parent_operation, dict):

        result["hold_reason"] = "PARENT_OPERATION_CONTRACT_REQUIRED"
        return result

    hypotheses = generate_hypotheses(
        request.request_id,
        request.parent_method_id,
        deepcopy(request.parent_operation),
        request.target_source,
        bounds=request.bounds,
    )

    result["hypotheses"] = hypotheses.to_dict()

    result["executed_engines"].append(
        "brody.learning.hypothesis_generation"
    )

    if hypotheses.chosen is None:

        result["hold_reason"] = (
            hypotheses.hold_reason
            or "NO_ADMISSIBLE_HYPOTHESIS"
        )

        return result

    candidate = hypotheses.candidate_source
    if not isinstance(candidate, str) or _digest(candidate) != hypotheses.candidate_source_sha256:
        result["hold_reason"] = "HYPOTHESIS_COMPILED_SOURCE_REQUIRED"
        return result
    result["candidate_source"] = candidate
    result["candidate_source_sha256"] = hypotheses.candidate_source_sha256
    result["generated_python_executed"] = False
    result["status"] = "HYPOTHESIS_CANDIDATE"

    return result


def _compile_r13_source_bound_derivation(request, derivation):
    """Compile an R13 binding using R15 only with an explicit parent operation.

    Never turn an R13 match into proof, arbitrary replacement, or automatic
    promotion. Historical contracts remain the caller's responsibility.
    """
    from .hypothesis_generation import _compile_candidate
    out = dict(status="HOLD", candidate_source=None, candidate_source_sha256=None,
               decision_authority="KX108_ONLY", memory_write=False, execution_authorized=False,
               generated_python_executed=False, independent_proof_established=False)
    def hold(reason):
        out["reason"] = reason
        return out
    op = request.parent_operation
    if (not isinstance(op, dict) or op.get("op_kind") != "EXTEND_DISJUNCTIVE_GUARD"
            or request.op_kind != "EXTEND_DISJUNCTIVE_GUARD"):
        return hold("EXPLICIT_PARENT_GUARD_OPERATION_REQUIRED")
    if len(derivation.candidates) != 1 or derivation.chosen is None:
        return hold("UNIQUE_DERIVATION_REQUIRED")
    anchor = op.get("anchor_substring")
    extra = op.get("extra_predicate")
    if not isinstance(anchor, str) or not isinstance(extra, str) or not extra.strip():
        return hold("PARENT_GUARD_PREDICATE_REQUIRED")
    try:
        tree = ast.parse(request.parent_source)
        if sum(isinstance(n, (ast.If, ast.While)) and ast.get_source_segment(request.parent_source, n.test) == anchor
               for n in ast.walk(tree)) != 1:
            return hold("PARENT_ANCHOR_NOT_UNIQUE")
        src = ast.parse(anchor, mode="eval").body
        target = ast.parse(derivation.chosen.anchor_match, mode="eval").body
        def ids(node):
            if not (isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.In)
                    and isinstance(node.left, ast.Subscript) and isinstance(node.left.value, ast.Name)
                    and isinstance(node.left.slice, ast.Name)):
                raise ValueError("INDEXED_MEMBERSHIP_REQUIRED")
            return node.left.value.id, node.left.slice.id
        old, new = ids(src), ids(target)
        if len(set(old)) != 2 or len(set(new)) != 2 or dict(zip(("value", "index"), new)) != derivation.chosen.bindings:
            return hold("R13_BINDING_DIVERGENCE")
        mapping = dict(zip(old, new))
        predicate = ast.parse(extra, mode="eval")
        # Avoid renaming through nested lexical scopes, or silently capturing
        # an already-existing free variable at the destination.
        if any(isinstance(n, (ast.Lambda, ast.comprehension, ast.NamedExpr)) for n in ast.walk(predicate)):
            return hold("PREDICATE_SCOPE_UNSUPPORTED")
        names = {n.id for n in ast.walk(predicate) if isinstance(n, ast.Name)}
        if (set(new) - set(old)) & names:
            return hold("PREDICATE_CAPTURE_RISK")
        class Rename(ast.NodeTransformer):
            def visit_Name(self, node):
                return ast.copy_location(ast.Name(id=mapping.get(node.id, node.id), ctx=node.ctx), node)
        derived = ast.unparse(Rename().visit(predicate))
        candidate, status = _compile_candidate({"kind": "PARAMETERIZED_PARENT", "operation": {
            "op_kind": request.op_kind, "anchor_substring": derivation.chosen.anchor_match,
            "extra_predicate": derived}}, request.target_source)
        if status != "COMPILED" or not isinstance(candidate, str):
            return hold(status)
        out.update(status="COMPILED_DERIVATION_CANDIDATE", reason=None, candidate_source=candidate,
                   candidate_source_sha256=_digest(candidate), bindings=mapping,
                   parent_operation_explicit=True, semantic_equivalence_proven=False)
        return out
    except (SyntaxError, ValueError, TypeError, AttributeError, RecursionError) as exc:
        return hold(type(exc).__name__ + ":" + str(exc)[:128])


# T07B - Source-bound procedural learning connection.

def resolve_learning_parent(
    method_id: str,
    *,
    registry_sha256: str | None = None,
):
    """Resolve a historical method against the existing native source.

    A source match is not a proof of semantic equivalence.
    """

    from pathlib import Path

    from brody.math.scientific_callable_bridge import (
        resolve_method_contract,
    )

    root = Path(__file__).resolve().parents[2]

    resolution = resolve_method_contract(
        method_id,
        registry_sha256=registry_sha256,
    )

    if resolution.get("status") not in (
        "LOCAL_SOURCE_RESOLVED",
        "EXPLICIT_HISTORICAL_VERSION_RESOLVED",
    ):

        return {
            "status": "HOLD_PARENT_CONTRACT_UNRESOLVED",
            "method_id": method_id,
            "resolution": resolution,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }

    contracts = resolution.get("contracts") or []

    if not contracts:

        return {
            "status": "HOLD_PARENT_CONTRACT_REQUIRED",
            "method_id": method_id,
        }

    identities = {
        (
            item["resolved_callable"],
            item["local_source"]["source_sha256"],
            item["local_source"]["function_sha256"],
        )
        for item in contracts
    }

    if len(identities) != 1:

        return {
            "status": "HOLD_PARENT_SOURCE_AMBIGUOUS",
            "method_id": method_id,
        }

    # Multiple identical declarations do not create
    # multiple independent methods.

    binding = contracts[0]
    local = binding["local_source"]
    historical = binding["historical_contract"]

    path = (
        root / local["source_path"]
    ).resolve(strict=True)

    if root not in path.parents:
        raise ValueError("PARENT_SOURCE_PATH_ESCAPE")

    raw = path.read_bytes()

    if hashlib.sha256(raw).hexdigest() != local["source_sha256"]:

        return {
            "status": "HOLD_PARENT_SOURCE_CHANGED",
            "method_id": method_id,
        }

    source = raw.decode("utf-8-sig")
    tree = ast.parse(source)

    definitions = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == local["symbol"]
    ]

    if len(definitions) != 1:

        return {
            "status": "HOLD_PARENT_FUNCTION_NOT_UNIQUE",
            "method_id": method_id,
        }

    function_source = ast.get_source_segment(
        source,
        definitions[0],
    )

    if not function_source:

        return {
            "status": "HOLD_PARENT_SOURCE_EXTRACTION_FAILED",
            "method_id": method_id,
        }

    if _digest(function_source) != local["function_sha256"]:

        return {
            "status": "HOLD_PARENT_FUNCTION_HASH_MISMATCH",
            "method_id": method_id,
        }

    # Keep module identity and function identity distinct.

    from brody.learning.scientific_genealogy import (
        resolve_historical_genealogy,
    )

    try:
        historical_genealogy = (
            resolve_historical_genealogy(method_id)
        )
    except (ValueError, KeyError, OSError) as exc:
        return {
            "status": "HOLD_HISTORICAL_GENEALOGY_INVALID",
            "method_id": method_id,
            "error_type": type(exc).__name__,
            "execution_authorized": False,
        }

    return {
        "historical_genealogy": historical_genealogy,
        "status": "NATIVE_PARENT_SOURCE_RESOLVED",
        "method_id": method_id,
        "registry_sha256": binding["registry_sha256"],
        "historical_contract": historical,
        "parent_source": function_source,
        "parent_source_sha256": _digest(function_source),
        "module_source_sha256": local["source_sha256"],
        "source_path": local["source_path"],
        "resolved_callable": binding["resolved_callable"],
        "historical_equivalence_proven": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "execution_authorized": False,
    }


def run_learning_from_scientific_contract(
    *,
    request_id: str,
    method_id: str,
    target_source: str,
    operation: str,
    diagnostic_symptoms: list[str],
    target_language: str,
    established_preconditions: set[str],
    registry_sha256: str | None = None,
    target_structure: str = "",
    ast_constraints: list[str] | None = None,
    excluded_conflict_scopes: set[str] | None = None,
    identifier_bindings: dict[str, str] | None = None,
    parent_operation: dict[str, Any] | None = None,
    op_kind: str = "EXTEND_DISJUNCTIVE_GUARD",
    bounds: int = 8,
):
    """Connect historical procedural contracts to R11-R15.

    No dynamic code execution, repository mutation or promotion.
    """

    boundary = {
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "auto_promotion": False,
    }

    def hold(reason, **extra):

        return {
            **boundary,
            "status": "HOLD",
            "request_id": request_id,
            "method_id": method_id,
            "hold_reason": reason,
            **extra,
        }

    if not isinstance(established_preconditions, set):

        return hold(
            "ESTABLISHED_PRECONDITIONS_SET_REQUIRED"
        )

    if not isinstance(diagnostic_symptoms, list):

        return hold(
            "STRUCTURAL_DIAGNOSTICS_REQUIRED"
        )

    parent = resolve_learning_parent(
        method_id,
        registry_sha256=registry_sha256,
    )

    if parent["status"] != "NATIVE_PARENT_SOURCE_RESOLVED":

        return hold(
            "PARENT_RESOLUTION_HOLD",
            parent_resolution=parent,
        )

    contract = parent["historical_contract"]

    # Extract actual historical preconditions.
    # Do not manufacture a precondition list.

    payload = contract.get("method_payload")

    if not isinstance(payload, dict):
        payload = {}

    required = contract.get("preconditions")

    if required is None:
        required = payload.get("preconditions")

    if (
        not isinstance(required, list)
        or not required
        or not all(isinstance(item, str) for item in required)
    ):

        return hold(
            "HISTORICAL_PRECONDITION_CONTRACT_REQUIRED",
            parent_resolution=parent,
        )

    if not set(required).issubset(
        established_preconditions
    ):

        return hold(
            "HISTORICAL_PRECONDITIONS_NOT_ESTABLISHED",
            missing_preconditions=sorted(
                set(required) - established_preconditions
            ),
        )

    # Do not silently reinterpret historical language
    # declarations as universal method compatibility.

    languages = (
        contract.get("languages")
        or payload.get("languages")
    )

    if languages is None:

        language = (
            contract.get("language")
            or payload.get("language")
        )

        if isinstance(language, str):
            languages = [language]

    if (
        not isinstance(languages, list)
        or target_language not in languages
    ):

        return hold(
            "HISTORICAL_LANGUAGE_CONTRACT_REQUIRED",
            declared_languages=languages,
        )

    keywords = (
        contract.get("keywords")
        or payload.get("keywords")
    )

    if (
        not isinstance(keywords, list)
        or not keywords
        or not all(isinstance(item, str) for item in keywords)
    ):

        return hold(
            "HISTORICAL_SELECTION_KEYWORDS_REQUIRED",
            parent_resolution=parent,
        )

    conflict_scopes = contract.get("conflict_scopes")

    if conflict_scopes is None:
        conflict_scopes = payload.get("conflict_scopes")

    if not isinstance(conflict_scopes, list):

        return hold(
            "HISTORICAL_CONFLICT_SCOPE_CONTRACT_REQUIRED",
            parent_resolution=parent,
        )

    # Caller-supplied preconditions remain declarations,
    # not independently authenticated proof.

    method_record = {
        "method_id": method_id,
        "source_sha256": parent["parent_source_sha256"],
        "registry_sha256": parent["registry_sha256"],
        "preconditions": list(required),
        "languages": list(languages),
        "keywords": list(keywords),
        "conflict_scopes": list(conflict_scopes),
        "execution_status": "HISTORICAL_CONTRACT_CANDIDATE",
        "status": "HISTORICAL_CONTRACT_CANDIDATE",
        "historical_contract": contract,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
    }

    request = NativeLearningRequest(
        request_id=request_id,
        diagnostic_symptoms=diagnostic_symptoms,
        target_language=target_language,
        parent_method_id=method_id,
        parent_source=parent["parent_source"],
        target_source=target_source,
        operation=operation,
        target_structure=target_structure,
        ast_constraints=ast_constraints or [],
        established_preconditions=established_preconditions,
        excluded_conflict_scopes=excluded_conflict_scopes or set(),
        identifier_bindings=identifier_bindings or {},
        parent_operation=parent_operation,
        op_kind=op_kind,
        bounds=bounds,
    )

    result = run_native_learning(
        request,
        method_pool=[method_record],
    )

    result["parent_resolution"] = {
        key: value
        for key, value in parent.items()
        if key != "parent_source"
    }

    result["historical_contract_used"] = True
    result["precondition_authentication"] = "NOT_ESTABLISHED"
    result["historical_equivalence_proven"] = False
    result["independent_proof_established"] = False

    return result


# T07C - General method operations.
# These are distinct from X115 grammar method identifiers.

GENERAL_METHOD_OPERATIONS = {
    "GM01": "REUSE",
    "GM02": "ADAPT",
    "GM03": "COMPOSE",
    "GM04": "DERIVE",
    "GM05": "INVENT",
    "GM06": "TRANSFER",
}


def _compose_source_bound_derivations(*, result, resolved_parents, target_source,
                                      diagnostic_symptoms, target_language,
                                      established_preconditions, operation_inputs):
    """GM03: atomic candidate composition on distinct top-level functions.

    Order and parent operation contracts are explicitly supplied. This is not
    autonomous method discovery, proof, execution or cross-domain transfer.
    """
    def hold(reason):
        result["hold_reason"] = reason
        return result
    steps = operation_inputs.get("composition_steps")
    if set(operation_inputs) != {"composition_steps"}:
        return hold("EXPLICIT_COMPOSITION_STEPS_REQUIRED")
    if not isinstance(steps, list) or not 2 <= len(steps) <= 8 or len(steps) != len(resolved_parents):
        return hold("COMPOSITION_STEP_CARDINALITY_INVALID")
    if len(target_source.encode("utf-8")) > 2_000_000:
        return hold("COMPOSITION_SOURCE_BOUND_EXCEEDED")
    if not isinstance(established_preconditions, set) or not isinstance(diagnostic_symptoms, list):
        return hold("COMPOSITION_CONTEXT_INVALID")
    try:
        tree = ast.parse(target_source)
        compile(target_source, "<gm03-base>", "exec")
    except (SyntaxError, ValueError, RecursionError):
        return hold("COMPOSITION_BASE_COMPILE_FAILED")
    expected = deepcopy(tree)
    replacements = []
    receipts = []
    seen_functions = set()
    seen_parents = set()
    engines = []
    parent_map = {p["method_id"]: p for p in resolved_parents}
    if len(parent_map) != len(resolved_parents):
        return hold("COMPOSITION_PARENT_ID_AMBIGUOUS")
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or set(step) != {"method_id", "target_function", "target_function_sha256", "parent_operation"}:
            return hold("COMPOSITION_STEP_CONTRACT_INVALID")
        method_id = step["method_id"]
        name = step["target_function"]
        op = step["parent_operation"]
        if (not isinstance(method_id, str) or method_id not in parent_map or method_id in seen_parents
                or not isinstance(name, str) or not name.isidentifier() or name in seen_functions):
            return hold("COMPOSITION_PARENT_OR_TARGET_CONFLICT")
        if not isinstance(op, dict) or set(op) != {"op_kind", "anchor_substring", "extra_predicate"} or op.get("op_kind") != "EXTEND_DISJUNCTIVE_GUARD":
            return hold("COMPOSITION_PARENT_OPERATION_UNSUPPORTED")
        matches = [(i, n) for i, n in enumerate(tree.body) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
        if len(matches) != 1 or not isinstance(matches[0][1], ast.FunctionDef) or matches[0][1].decorator_list:
            return hold("COMPOSITION_UNIQUE_PLAIN_FUNCTION_REQUIRED")
        position, node = matches[0]
        fragment = ast.get_source_segment(target_source, node)
        if not fragment or target_source.count(fragment) != 1 or _digest(fragment) != step["target_function_sha256"]:
            return hold("COMPOSITION_TARGET_FRAGMENT_HASH_INVALID")
        parent = parent_map[method_id]
        native = run_learning_from_scientific_contract(
            request_id=f"{result['request_id']}:GM03:{index}",
            method_id=method_id, registry_sha256=parent["registry_sha256"],
            target_source=fragment, operation="DERIVE",
            diagnostic_symptoms=diagnostic_symptoms, target_language=target_language,
            established_preconditions=established_preconditions,
            parent_operation=deepcopy(op), op_kind=op["op_kind"], bounds=8,
        )
        candidate = native.get("candidate_source")
        if (native.get("status") != "DERIVATION_CANDIDATE"
                or (native.get("derivation_compilation") or {}).get("status") != "COMPILED_DERIVATION_CANDIDATE"
                or native.get("parent_source_sha256") != parent["parent_source_sha256"]
                or native.get("target_source_sha256") != _digest(fragment)
                or native.get("decision_authority") != "KX108_ONLY"
                or any(native.get(k) is not False for k in ("memory_write", "canonical_write", "kernel_mutation", "emits_act", "auto_promotion"))
                or not isinstance(candidate, str) or native.get("candidate_source_sha256") != _digest(candidate)):
            result["failed_step"] = index
            result["failed_step_reason"] = native.get("hold_reason") or (native.get("derivation_compilation") or {}).get("reason")
            return hold("COMPOSITION_NATIVE_DERIVATION_HOLD")
        try:
            candidate_tree = ast.parse(candidate)
            if (len(candidate_tree.body) != 1 or not isinstance(candidate_tree.body[0], ast.FunctionDef)
                    or candidate_tree.body[0].name != name or ast.dump(candidate_tree.body[0], include_attributes=False) == ast.dump(node, include_attributes=False)):
                return hold("COMPOSITION_CANDIDATE_SCOPE_INVALID")
            compile(candidate, "<gm03-fragment>", "exec")
        except (SyntaxError, ValueError, RecursionError):
            return hold("COMPOSITION_FRAGMENT_COMPILE_FAILED")
        start = target_source.index(fragment)
        replacements.append((start, start + len(fragment), candidate))
        expected.body[position] = candidate_tree.body[0]
        seen_functions.add(name)
        seen_parents.add(method_id)
        engines.extend(native.get("executed_engines", []))
        receipts.append({"method_id": method_id, "target_function": name,
                         "parent_source_sha256": parent["parent_source_sha256"],
                         "before_sha256": _digest(fragment), "after_sha256": _digest(candidate),
                         "derivation_compilation": "COMPILED_DERIVATION_CANDIDATE"})
    composed = target_source
    previous_start = len(target_source)
    for start, end, candidate in sorted(replacements, reverse=True):
        if end > previous_start:
            return hold("COMPOSITION_OVERLAPPING_REPLACEMENTS")
        composed = composed[:start] + candidate + composed[end:]
        previous_start = start
    try:
        if ast.dump(ast.parse(composed), include_attributes=False) != ast.dump(expected, include_attributes=False):
            return hold("COMPOSITION_FINAL_AST_DIVERGENCE")
        compile(composed, "<gm03-composed>", "exec")
    except (SyntaxError, ValueError, RecursionError):
        return hold("COMPOSITION_FINAL_COMPILE_FAILED")
    result.update(status="COMPOSITION_CANDIDATE", candidate_source=composed,
                  candidate_source_sha256=_digest(composed), composition_receipts=receipts,
                  executed_engines=list(dict.fromkeys(engines)), generated_python_executed=False,
                  semantic_equivalence_proven=False, autonomous_discovery_proven=False,
                  precondition_authentication="NOT_ESTABLISHED", execution_authorized=False,
                  genealogy={"operation":"COMPOSE", "parents":list(result["parent_lineage"]),
                             "candidate_source_sha256":_digest(composed), "new_method_certified":False,
                             "memory_promotion":False})
    return result


def run_general_method_operation(
    *,
    request_id,
    gm_id,
    parents,
    target_source,
    diagnostic_symptoms,
    target_language,
    established_preconditions,
    **operation_inputs,
):
    """Route general method operations to existing native engines.

    Preserve parent lineage. Never infer equivalence,
    independent discovery or authorized promotion.
    """

    result = {
        "schema_version": "BRODY_GENERAL_METHOD_OPERATION_V1",
        "request_id": request_id,
        "gm_id": gm_id,
        "operation": GENERAL_METHOD_OPERATIONS.get(gm_id),
        "status": "HOLD",
        "parent_lineage": [],
        "native_result": None,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "auto_promotion": False,
        "independent_proof_established": False,
    }

    def hold(reason):
        result["hold_reason"] = reason
        return result

    operation = result["operation"]

    if operation is None:
        return hold("UNKNOWN_GENERAL_METHOD_OPERATION")

    if not isinstance(request_id, str) or not request_id:
        return hold("REQUEST_ID_REQUIRED")

    if operation == "INVENT":
        return hold("INVENTION_REQUIRES_NATIVE_GOVERNED_CONTRACT")

    if not isinstance(parents, list) or not parents:
        return hold("PARENT_CONTRACTS_REQUIRED")

    if len(parents) > 16:
        return hold("PARENT_BOUND_EXCEEDED")

    if not isinstance(target_source, str) or not target_source.strip():
        return hold("TARGET_SOURCE_REQUIRED")

    try:
        ast.parse(target_source)
    except SyntaxError:
        return hold("TARGET_SOURCE_SYNTAX_INVALID")

    result["target_source_sha256"] = _digest(target_source)

    resolved_parents = []
    seen = set()

    for parent in parents:

        if not isinstance(parent, dict):
            return hold("PARENT_DESCRIPTOR_INVALID")

        method_id = parent.get("method_id")
        registry_sha256 = parent.get("registry_sha256")

        if not isinstance(method_id, str) or not method_id:
            return hold("PARENT_METHOD_ID_REQUIRED")

        if registry_sha256 is not None and (
            not isinstance(registry_sha256, str)
            or len(registry_sha256) != 64
            or any(
                c not in "0123456789abcdef"
                for c in registry_sha256
            )
        ):
            return hold("PARENT_REGISTRY_HASH_INVALID")

        try:

            resolved = resolve_learning_parent(
                method_id,
                registry_sha256=registry_sha256,
            )

        except (ValueError, KeyError, OSError) as exc:

            result["resolution_error"] = str(exc)
            return hold("PARENT_RESOLUTION_ERROR")

        if resolved.get("status") != "NATIVE_PARENT_SOURCE_RESOLVED":

            result["parent_resolution_hold"] = resolved
            return hold("PARENT_RESOLUTION_HOLD")

        identity = (
            resolved["method_id"],
            resolved["registry_sha256"],
            resolved["parent_source_sha256"],
        )

        if identity in seen:
            return hold("DUPLICATE_PARENT_IDENTITY")

        seen.add(identity)

        result["parent_lineage"].append({
            "method_id": resolved["method_id"],
            "registry_sha256": resolved["registry_sha256"],
            "source_path": resolved["source_path"],
            "resolved_callable": resolved["resolved_callable"],
            "parent_source_sha256": resolved["parent_source_sha256"],
            "module_source_sha256": resolved["module_source_sha256"],
            "historical_equivalence_proven": False,
            "historical_genealogy": resolved.get(
                "historical_genealogy"
            ),
        })

        resolved_parents.append(resolved)

    if operation == "COMPOSE":

        if len(resolved_parents) < 2:
            return hold("COMPOSITION_REQUIRES_MULTIPLE_PARENTS")

        return _compose_source_bound_derivations(
            result=result, resolved_parents=resolved_parents, target_source=target_source,
            diagnostic_symptoms=diagnostic_symptoms, target_language=target_language,
            established_preconditions=established_preconditions, operation_inputs=operation_inputs,
        )

    if operation == "TRANSFER":

        return hold("NATIVE_CROSS_DOMAIN_TRANSFER_CONTRACT_REQUIRED")

    if len(resolved_parents) != 1:
        return hold("SINGLE_PARENT_REQUIRED")

    parent = resolved_parents[0]

    native = run_learning_from_scientific_contract(
        request_id=request_id,
        method_id=parent["method_id"],
        registry_sha256=parent["registry_sha256"],
        target_source=target_source,
        operation=operation,
        diagnostic_symptoms=diagnostic_symptoms,
        target_language=target_language,
        established_preconditions=established_preconditions,
        **operation_inputs,
    )

    result["native_result"] = native
    result["status"] = native.get("status", "HOLD")
    result["executed_engines"] = native.get(
        "executed_engines", []
    )

    if native.get("hold_reason"):
        result["hold_reason"] = native["hold_reason"]

    candidate_hash = native.get(
        "candidate_source_sha256"
    )

    if candidate_hash:

        result["candidate_source_sha256"] = candidate_hash

    result["genealogy"] = {
        "operation": operation,
        "parents": list(result["parent_lineage"]),
        "candidate_source_sha256": candidate_hash,
        "provenance": "NATIVE_PIPELINE_CANDIDATE",
        "new_method_certified": False,
        "autonomous_discovery_proven": False,
        "memory_promotion": False,
    }

    return result


# T07E - Native learning and engineering orchestration.

def run_native_learning_engineering(
    *,
    request_id,
    gm_id,
    parents,
    target_path,
    current_source,
    diagnostic_symptoms,
    target_language,
    established_preconditions,
    **operation_inputs,
):
    """Produce an advisory learning and engineering candidate.

    No generated Python execution.
    No repository writes.
    No memory promotion.
    """

    from brody.agents.obsidure_native_engineering_consumer import (
        consume_native_learning_candidate,
    )

    output = {
        "schema_version": "BRODY_NATIVE_LEARNING_ENGINEERING_V1",
        "request_id": request_id,
        "gm_id": gm_id,
        "target_path": target_path,
        "status": "HOLD",
        "learning_result": None,
        "engineering_result": None,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "repository_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "auto_promotion": False,
        "generated_python_executed": False,
        "sigma_guard_pass": False,
        "independent_proof_established": False,
    }

    def hold(reason):
        output["hold_reason"] = reason
        return output

    if not isinstance(current_source, str):
        return hold("CURRENT_SOURCE_REQUIRED")

    if not current_source.strip():
        return hold("CURRENT_SOURCE_EMPTY")

    if len(current_source.encode("utf-8")) > 2_000_000:
        return hold("CURRENT_SOURCE_BOUND_EXCEEDED")

    if gm_id not in GENERAL_METHOD_OPERATIONS:
        return hold("GENERAL_METHOD_OPERATION_UNKNOWN")

    # T08A_SOURCE_BOUND_CERTIFICATION

    from pathlib import Path, PurePosixPath

    if not isinstance(target_path, str):
        return hold("TARGET_PATH_REQUIRED")

    root = Path(__file__).resolve().parents[2]

    relative = PurePosixPath(
        target_path.replace(chr(92), "/")
    )

    if (
        relative.is_absolute()
        or ".." in relative.parts
        or ":" in str(relative)
        or relative.suffix != ".py"
        or not relative.parts
        or relative.parts[0] != "brody"
    ):

        return hold("TARGET_OUTSIDE_DECLARED_SCOPE")

    protected_markers = (
        "kx108", "kernel", "sigma",
        "governance", "authority",
        "os0", "os1", "os2", "os3", "os4",
    )

    if any(
        marker in component.lower()
        for component in relative.parts
        for marker in protected_markers
    ):

        return hold("PROTECTED_TARGET")

    try:

        actual_path = (
            root / Path(str(relative))
        ).resolve(strict=True)

        if root not in actual_path.parents:

            return hold("TARGET_PATH_ESCAPE")

        actual_relative = actual_path.relative_to(root)

        from brody.agents.obsidure_repair_contract import (
            is_protected_repair_path,
        )

        if (
            not actual_relative.parts
            or actual_relative.parts[0] != "brody"
            or is_protected_repair_path(str(relative))
            or is_protected_repair_path(str(actual_relative))
        ):

            return hold("CANONICAL_PROTECTED_TARGET")

        if any(
            marker in component.lower()
            for component in actual_relative.parts
            for marker in protected_markers
        ):

            return hold("RESOLVED_TARGET_PROTECTED")

        if not actual_path.is_file():

            return hold("TARGET_SOURCE_NOT_FILE")

        if actual_path.stat().st_size > 2_000_000:

            return hold("LOCAL_SOURCE_BOUND_EXCEEDED")

        actual_raw = actual_path.read_bytes()
        actual_source = actual_raw.decode("utf-8-sig")

    except (OSError, UnicodeError, ValueError) as exc:

        output["source_error"] = str(exc)

        return hold("LOCAL_TARGET_SOURCE_UNAVAILABLE")

    normalized_actual = actual_source.replace(
        chr(13) + chr(10), chr(10)
    )

    normalized_input = current_source.replace(
        chr(13) + chr(10), chr(10)
    )

    if normalized_actual != normalized_input:

        return hold("DECLARED_SOURCE_DIFFERS_FROM_LOCAL_TARGET")

    output["current_source_sha256"] = _digest(
        current_source
    )

    output["local_source_binding"] = {
        "relative_path": str(relative),
        "raw_sha256": hashlib.sha256(
            actual_raw
        ).hexdigest(),
        "normalized_sha256": _digest(
            normalized_actual
        ),
        "source_match": True,
        "read_only": True,
        "decision_authority": "KX108_ONLY",
    }

    learning = run_general_method_operation(
        request_id=request_id,
        gm_id=gm_id,
        parents=parents,
        target_source=current_source,
        diagnostic_symptoms=diagnostic_symptoms,
        target_language=target_language,
        established_preconditions=established_preconditions,
        **operation_inputs,
    )

    output["learning_result"] = learning

    output["executed_engines"] = list(
        learning.get("executed_engines") or []
    )

    if learning.get("status", "HOLD").startswith("HOLD"):

        return hold(
            learning.get("hold_reason")
            or "NATIVE_LEARNING_HELD"
        )

    # Reuse and derivation candidates remain available
    # without pretending that they are compiled patches.

    if learning.get("status") != "ADAPTATION_CANDIDATE":

        output["status"] = "LEARNING_CANDIDATE_AVAILABLE"
        output["engineering_status"] = (
            "SOURCE_COMPILATION_REQUIRED"
        )

        return output

    engineering = consume_native_learning_candidate(
        learning,
        target_path=target_path,
        current_source=current_source,
    )

    output["engineering_result"] = engineering

    if engineering.get("native_executor_used") is True:

        output["executed_engines"].append(
            "brody.agents.obsidure_native_executor"
        )

    if engineering.get("status") != (
        "OBSIDURE_SOURCE_CANDIDATE_READY"
    ):

        return hold(
            engineering.get("hold_reason")
            or "OBSIDURE_ENGINEERING_HELD"
        )

    output["status"] = "LEARNING_ENGINEERING_CANDIDATE_READY"

    output["generated_source_sha256"] = engineering[
        "generated_source_sha256"
    ]

    output["genealogy"] = learning.get("genealogy")

    # Detect a source change during candidate generation.

    try:

        final_source_hash = hashlib.sha256(
            actual_path.read_bytes()
        ).hexdigest()

    except OSError:

        return hold("SOURCE_RECHECK_FAILED")

    if final_source_hash != output[
        "local_source_binding"
    ]["raw_sha256"]:

        return hold("LOCAL_SOURCE_CHANGED_DURING_GENERATION")

    generated_source = engineering.get(
        "generated_source"
    )

    if not isinstance(generated_source, str):

        return hold("GENERATED_SOURCE_REQUIRED")

    if _digest(generated_source) != engineering.get(
        "generated_source_sha256"
    ):

        return hold("GENERATED_SOURCE_HASH_MISMATCH")

    # This is certification input, not a Sigma certificate.

    output["sigma_candidate_inputs"] = {
        "request_id": request_id,
        "target_path": str(relative),
        "source_binding": output["local_source_binding"],
        "generated_source_sha256": _digest(
            generated_source
        ),
        "primitive": engineering.get("primitive"),
        "target_function": engineering.get("target_function"),
        "parent_lineage": learning.get(
            "parent_lineage", []
        ),
        "genealogy": learning.get("genealogy"),
        "syntax_valid": engineering.get(
            "syntax_valid"
        ) is True,
        "functional_validation": "NOT_EXECUTED",
        "sigma_certificate": None,
        "sigma_guard_pass": False,
        "kx108_decision": None,
        "execution_authorized": False,
        "advisory_only": True,
        "memory_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "decision_authority": "KX108_ONLY",
    }

    # Native Sigma discovery and proof routing.
    # Actual certification remains pending.

    try:

        sigma_result = consult_native_sigma_for_candidate(
            output["sigma_candidate_inputs"],
        )

        output["sigma_consultation"] = sigma_result

        output["native_tooling_build"] = (
            prepare_native_tooling_build_state(
                output["sigma_candidate_inputs"],
            )
        )

        output["native_technical_observations"] = (
            observe_native_technical_agents(
                output["sigma_candidate_inputs"],
            )
        )

        output["canonical_remediation_candidate"] = (
            prepare_canonical_remediation_candidate(
                engineering,
                output["sigma_candidate_inputs"],
            )
        )

        output["native_governed_prepare_inputs"] = (
            build_governed_prepare_inputs(
                engineering,
                output["sigma_candidate_inputs"],
            )
        )





        output["kernel_router_proof"] = (
            route_native_learning_proof(
                output["sigma_candidate_inputs"],
                sigma_result,
            )
        )

    except Exception as exc:

        output["governance_connection_error"] = (
            type(exc).__name__ + ":" + str(exc)
        )

    output["certification_status"] = (
        "PENDING_SIGMA_AND_KX108"
    )

    output["execution_authorized"] = False

    return output


# T08A2_NATIVE_SIGMA_CONSULTATION

def consult_native_sigma_for_candidate(
    candidate_inputs,
    *,
    sigma_domain=None,
):
    """Preserve the boundary between sectorial Sigma F63
    and engineering candidate certification.
    """

    # T08A3_SIGMA_ORGAN_SEPARATION

    from dataclasses import asdict

    from brody.reasoning.sigma_readonly_signal import (
        build_sigma_readonly_signal,
    )

    from brody.reasoning.sigma_service_bridge import (
        SIGMA_DOMAIN_CATALOG,
    )

    if not isinstance(candidate_inputs, dict):
        raise ValueError("SIGMA_CANDIDATE_INPUT_REQUIRED")

    if (
        candidate_inputs.get("advisory_only") is not True
        or candidate_inputs.get("decision_authority") != "KX108_ONLY"
        or candidate_inputs.get("emits_act") is not False
        or candidate_inputs.get("execution_authorized") is not False
    ):
        raise ValueError("SIGMA_INPUT_BOUNDARY_INVALID")

    digest = candidate_inputs.get("generated_source_sha256")

    if (
        not isinstance(digest, str)
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
    ):
        raise ValueError("SIGMA_CANDIDATE_HASH_REQUIRED")

    sectorial_domains = [
        item["domain"] for item in SIGMA_DOMAIN_CATALOG
    ]

    signal = build_sigma_readonly_signal(
        signal_id="engineering_candidate_" + digest,
        contradictions=[],
        proof_status="UNKNOWN",
        missing_context=[
            "ENGINEERING_CERTIFIER_REQUIRED",
            "FUNCTIONAL_VALIDATION_NOT_EXECUTED",
            "SIGMA_CERTIFICATE_NOT_ESTABLISHED",
        ],
    )

    return {
        "status": "HOLD",
        "hold_reason": "NATIVE_ENGINEERING_CERTIFIER_REQUIRED",
        "candidate_sha256": digest,
        "sectorial_domains": sectorial_domains,
        "sectorial_service_compatible": False,
        "sectorial_service_called": False,
        "sigma_service_called": False,
        "sigma_response": None,
        "sigma_readonly_signal": asdict(signal),
        "signal_origin": "LOCAL_MISSING_CERTIFICATION_CONTEXT",
        "sigma_certificate": None,
        "sigma_guard_pass": False,
        "sigma_response_bound": False,
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "emits_act": False,
        "kernel_mutation": False,
        "memory_write": False,
        "canonical_write": False,
        "execution_authorized": False,
    }



def route_native_learning_proof(
    candidate_inputs,
    sigma_result,
):
    """Use the native Kernel Router for proof routing.

    The router is advisory and never replaces KX108.
    """

    from brody.reasoning.kernel_router import (
        RouterRequest,
        route_to_os_layer,
    )

    if not isinstance(candidate_inputs, dict):
        raise ValueError("CANDIDATE_INPUT_REQUIRED")

    request_id = candidate_inputs.get("request_id")

    if not isinstance(request_id, str) or not request_id:
        raise ValueError("CANDIDATE_REQUEST_ID_REQUIRED")

    request = RouterRequest(
        action_id=request_id,
        domain="engineering",
        intent_family="MODIFY",
        has_ast_target=True,
        has_proof_requirement=True,
    )

    routing = route_to_os_layer(request)

    return {
        "router_result": routing.to_dict(),
        "sigma_status": sigma_result.get("status"),
        "sigma_guard_pass": False,
        "certificate_verified": False,
        "kx108_invoked": False,
        "kx108_decision": None,
        "freeze": "HOLD",
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "emits_act": False,
        "kernel_mutation": False,
        "memory_write": False,
        "canonical_write": False,
    }


# T08B1_NATIVE_TOOLING_BUILD

def prepare_native_tooling_build_state(
    candidate_inputs,
    *,
    build_evidence=None,
):
    """Prepare a source-bound ToolingBuildState.

    Caller declarations are not independent build evidence.
    No approval, isolation status or successful test is invented.
    """

    output = {
        "status": "HOLD",
        "tooling_build_state": None,
        "missing_evidence": [],
        "candidate_sha256": None,
        "evidence_authenticated": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "emits_act": False,
        "kernel_mutation": False,
        "memory_write": False,
        "canonical_write": False,
        "execution_authorized": False,
    }

    def hold(reason):
        output["hold_reason"] = reason
        return output

    if not isinstance(candidate_inputs, dict):
        return hold("CANDIDATE_INPUT_REQUIRED")

    if (
        candidate_inputs.get("decision_authority") != "KX108_ONLY"
        or candidate_inputs.get("advisory_only") is not True
        or candidate_inputs.get("execution_authorized") is not False
        or candidate_inputs.get("emits_act") is not False
    ):
        return hold("CANDIDATE_BOUNDARY_INVALID")

    candidate_hash = candidate_inputs.get(
        "generated_source_sha256"
    )

    output["candidate_sha256"] = candidate_hash

    def valid_hash(value):
        return (
            isinstance(value, str)
            and len(value) == 64
            and all(c in "0123456789abcdef" for c in value)
        )

    if not valid_hash(candidate_hash):
        return hold("CANDIDATE_HASH_REQUIRED")

    from sigma.run_pipeline import (
        REQUIRED_TOOLING_BUILD_FIELDS,
        validate_tooling_build_payload,
    )

    from sigma.contracts import ToolingBuildState

    if build_evidence is None:

        output["missing_evidence"] = sorted(
            REQUIRED_TOOLING_BUILD_FIELDS
        )

        return hold("NATIVE_BUILD_EVIDENCE_REQUIRED")

    if not isinstance(build_evidence, dict):
        return hold("BUILD_EVIDENCE_MAPPING_REQUIRED")

    if build_evidence.get("candidate_sha256") != candidate_hash:
        return hold("BUILD_EVIDENCE_CANDIDATE_MISMATCH")

    state = build_evidence.get("state")

    if not isinstance(state, dict):
        return hold("TOOLING_BUILD_STATE_REQUIRED")

    required = set(REQUIRED_TOOLING_BUILD_FIELDS) | {
        "diff_hash",
        "approved_scope",
        "actual_touched_files",
        "new_files",
        "deleted_files",
        "protected_scope_status",
        "obsidure_status",
    }

    missing = sorted(required - set(state))

    if missing:

        output["missing_evidence"] = missing

        return hold("TOOLING_BUILD_FIELDS_REQUIRED")

    try:
        validate_tooling_build_payload(state)
    except (ValueError, TypeError) as exc:
        output["contract_error"] = str(exc)
        return hold("NATIVE_BUILD_CONTRACT_REJECTED")

    target = candidate_inputs.get("target_path")

    if not isinstance(target, str) or not target:
        return hold("CANDIDATE_TARGET_REQUIRED")

    if state["session_id"] != candidate_inputs.get("request_id"):
        return hold("BUILD_SESSION_IDENTITY_MISMATCH")

    for field in ("manifest_hash", "diff_hash"):

        if not valid_hash(state[field]):
            return hold("INVALID_BUILD_HASH:" + field)

    for field in (
        "approved_scope",
        "actual_touched_files",
        "new_files",
        "deleted_files",
    ):

        if not all(
            isinstance(item, str) and item
            for item in state[field]
        ):
            return hold("INVALID_BUILD_SCOPE:" + field)

    if target not in state["approved_scope"]:
        return hold("TARGET_NOT_IN_APPROVED_SCOPE")

    if set(state["actual_touched_files"]) != {target}:
        return hold("CANDIDATE_SCOPE_MISMATCH")

    if state["new_files"] or state["deleted_files"]:
        return hold("UNEXPECTED_FILE_CREATION_OR_DELETION")

    for flag in (
        "auto_commit_disabled",
        "auto_push_disabled",
        "auto_merge_disabled",
    ):

        if state[flag] is not True:
            return hold("GIT_BOUNDARY_VIOLATION:" + flag)

    # Preserve the native contract without turning
    # caller claims into authenticated observations.

    native_state = ToolingBuildState(**deepcopy(state))

    output["tooling_build_state"] = dict(vars(native_state))

    output["status"] = "TOOLING_BUILD_CONTRACT_PREPARED"

    output["hold_reason"] = (
        "INDEPENDENT_BUILD_EVIDENCE_VERIFICATION_REQUIRED"
    )

    return output


def evaluate_native_tooling_build_preview(
    candidate_inputs,
    *,
    build_evidence,
):
    """Use the original technical pipeline in advisory preview.

    The legacy GuardX108 result is not a sealed KX108 receipt.
    No candidate code is executed here.
    """

    prepared = prepare_native_tooling_build_state(
        candidate_inputs,
        build_evidence=build_evidence,
    )

    result = {
        "status": "HOLD",
        "preparation": prepared,
        "native_pipeline_result": None,
        "sigma_stability": None,
        "sigma_certificate": None,
        "sigma_guard_pass": False,
        "kx108_invoked": False,
        "kx108_decision": None,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    if prepared["status"] != (
        "TOOLING_BUILD_CONTRACT_PREPARED"
    ):

        result["hold_reason"] = prepared.get(
            "hold_reason"
        )

        return result

    result["native_technical_observations"] = (
        observe_native_technical_agents(
            candidate_inputs,
            build_evidence=build_evidence,
        )
    )

    # No declared PASS or human approval can be used
    # as a substitute for an independent evidence producer.

    if prepared["evidence_authenticated"] is not True:

        result["hold_reason"] = (
            "AUTHENTICATED_BUILD_EVIDENCE_REQUIRED"
        )

        return result

    return result


# T08B2_NATIVE_TECHNICAL_AGENTS

def observe_native_technical_agents(
    candidate_inputs,
    *,
    build_evidence=None,
):
    """Evaluate native technical agents when inputs exist.

    Observations remain advisory and unauthenticated.
    No generated code execution or sovereign decision.
    """

    from dataclasses import asdict

    from sigma.contracts import ToolingBuildState

    from sigma.domains.tooling_build_agents import (
        build_tooling_build_agents,
    )

    from sigma.aggregation import aggregate_tooling_build

    from brody.reasoning.sigma_readonly_signal import (
        build_sigma_readonly_signal,
    )

    from brody.agents.obsidure_repair_contract import (
        is_protected_repair_path,
    )

    result = {
        "schema_version": "BRODY_TOOLING_BUILD_OBSERVATIONS_V1",
        "status": "HOLD",
        "agent_observations": [],
        "skipped_agents": [],
        "native_aggregate": None,
        "sigma_readonly_signal": None,
        "evidence_authenticated": False,
        "certification_established": False,
        "sigma_guard_pass": False,
        "kx108_invoked": False,
        "kx108_decision": None,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def hold(reason):
        result["hold_reason"] = reason
        return result

    if not isinstance(candidate_inputs, dict):
        return hold("CANDIDATE_INPUT_REQUIRED")

    if (
        candidate_inputs.get("advisory_only") is not True
        or candidate_inputs.get("decision_authority") != "KX108_ONLY"
        or candidate_inputs.get("execution_authorized") is not False
        or candidate_inputs.get("emits_act") is not False
    ):
        return hold("CANDIDATE_BOUNDARY_INVALID")

    candidate_hash = candidate_inputs.get(
        "generated_source_sha256"
    )

    if (
        not isinstance(candidate_hash, str)
        or len(candidate_hash) != 64
        or any(c not in "0123456789abcdef" for c in candidate_hash)
    ):
        return hold("CANDIDATE_HASH_REQUIRED")

    target = candidate_inputs.get("target_path")

    if not isinstance(target, str) or not target:
        return hold("CANDIDATE_TARGET_REQUIRED")

    result["candidate_sha256"] = candidate_hash

    # No claimed isolation, approval or successful test
    # is inferred from candidate construction.

    if build_evidence is None:

        missing = [
            "ACTUAL_SANDBOX_SCOPE_REQUIRED",
            "FUNCTIONAL_VALIDATION_NOT_EXECUTED",
            "GATE_VALIDATION_NOT_EXECUTED",
            "HUMAN_APPROVAL_EVIDENCE_REQUIRED",
            "WORKTREE_ISOLATION_EVIDENCE_REQUIRED",
            "GIT_OPERATION_EVIDENCE_REQUIRED",
        ]

        if is_protected_repair_path(target):

            missing.append("PROTECTED_TARGET_REQUIRES_HOLD")

        result["missing_evidence"] = missing

        result["sigma_readonly_signal"] = asdict(
            build_sigma_readonly_signal(
                signal_id="tooling_build_" + candidate_hash,
                contradictions=[],
                proof_status="UNKNOWN",
                missing_context=missing,
            )
        )

        return hold("BUILD_EVIDENCE_REQUIRED")

    prepared = prepare_native_tooling_build_state(
        candidate_inputs,
        build_evidence=build_evidence,
    )

    result["preparation"] = prepared

    if prepared["status"] != "TOOLING_BUILD_CONTRACT_PREPARED":

        return hold(
            prepared.get("hold_reason")
            or "NATIVE_BUILD_PREPARATION_HELD"
        )

    state = ToolingBuildState(
        **deepcopy(prepared["tooling_build_state"])
    )

    eligibility = {
        "ScopeIntegrityAgent": (
            state.protected_scope_status in (
                "CLEAN", "VIOLATED"
            )
            and bool(state.approved_scope)
            and bool(state.actual_touched_files)
        ),

        "TestGateAgent": (
            state.tests_results in (
                "PASS", "FAIL", "PARTIAL"
            )
            and state.gates_results in (
                "PASS", "FAIL", "PARTIAL"
            )
        ),

        "SessionIntegrityAgent": (
            state.human_approval_status in (
                "APPROVED", "PENDING", "MISSING"
            )
            and bool(state.base_sha)
            and bool(state.manifest_hash)
            and type(state.worktree_isolated) is bool
            and type(state.branch_isolated) is bool
        ),

        "CommitGuardAgent": (
            state.commit_status == "NOT_COMMITTED"
            and state.push_status == "NOT_PUSHED"
            and state.merge_status == "NOT_MERGED"
        ),
    }

    votes = []

    for agent in build_tooling_build_agents():

        agent_id = agent.agent_id

        if eligibility.get(agent_id) is not True:

            result["skipped_agents"].append({
                "agent_id": agent_id,
                "reason": "REQUIRED_OBSERVATIONS_MISSING",
            })

            continue

        vote = agent.evaluate(state)

        votes.append(vote)

        result["agent_observations"].append({
            "agent_id": agent_id,
            "vote": str(vote.proposed_verdict),
            "confidence": vote.confidence,
            "contradictions": list(vote.contradictions),
            "unknowns": list(vote.unknowns),
            "risk_flags": list(vote.risk_flags),
            "evidence_authenticated": False,
            "decision_authority": "KX108_ONLY",
        })

    contradictions = sorted({
        item
        for vote in votes
        for item in vote.contradictions
        if isinstance(item, str)
    })

    missing = [
        item["agent_id"] + ":INPUT_REQUIRED"
        for item in result["skipped_agents"]
    ]

    missing.extend([
        "INDEPENDENT_EVIDENCE_AUTHENTICATION_REQUIRED",
        "SEALED_KX108_RECEIPT_REQUIRED",
    ])

    # Aggregate only the complete native four-agent set.
    # This aggregate is explicitly an untrusted preview.

    expected = {
        "ScopeIntegrityAgent",
        "TestGateAgent",
        "SessionIntegrityAgent",
        "CommitGuardAgent",
    }

    if (
        len(votes) == 4
        and {vote.agent_id for vote in votes} == expected
    ):

        aggregate = aggregate_tooling_build(votes)

        result["native_aggregate"] = {
            "market_verdict": str(aggregate.market_verdict),
            "confidence": aggregate.confidence,
            "contradictions": list(aggregate.contradictions),
            "unknowns": list(aggregate.unknowns),
            "risk_flags": list(aggregate.risk_flags),
            "advisory_preview": True,
            "evidence_authenticated": False,
            "execution_authorized": False,
        }

    result["sigma_readonly_signal"] = asdict(
        build_sigma_readonly_signal(
            signal_id="tooling_build_" + candidate_hash,
            contradictions=contradictions,
            proof_status="UNKNOWN",
            missing_context=missing,
        )
    )

    result["native_agents_executed"] = len(votes)

    result["status"] = (
        "TECHNICAL_OBSERVATIONS_AVAILABLE"
        if votes else "HOLD"
    )

    result["hold_reason"] = (
        "AUTHENTICATED_BUILD_EVIDENCE_REQUIRED"
    )

    return result


# T08B3_CANONICAL_REMEDIATION_BINDING

def prepare_canonical_remediation_candidate(
    engineering_result,
    candidate_inputs,
):
    """Prepare a source-bound handoff to the existing remediation rail.

    This handoff is not an ExecutionEnvelope, HumanApproval,
    KX108 decision record or permission to apply a patch.
    """

    import hashlib
    import difflib
    import json

    from pathlib import Path, PurePosixPath

    from brody.agents.obsidure_repair_contract import (
        is_protected_repair_path,
    )

    result = {
        "schema_version": "BRODY_REMEDIATION_HANDOFF_V1",
        "status": "HOLD",
        "selected_rail": "CONTENT_REMEDIATION",
        "agent_execution_rail_applicable": False,
        "execution_envelope": None,
        "human_approval": None,
        "kx108_pre_decision": None,
        "kx108_post_decision": None,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "canonical_write": False,
        "repository_write": False,
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "auto_promotion": False,
    }

    def hold(reason):
        result["hold_reason"] = reason
        return result

    if not isinstance(engineering_result, dict):
        return hold("ENGINEERING_RESULT_REQUIRED")

    if not isinstance(candidate_inputs, dict):
        return hold("CANDIDATE_INPUT_REQUIRED")

    for obj in (engineering_result, candidate_inputs):

        if (
            obj.get("advisory_only") is not True
            or obj.get("decision_authority") != "KX108_ONLY"
            or obj.get("emits_act") is not False
            or obj.get("memory_write") is not False
            or obj.get("kernel_mutation") is not False
            or obj.get("canonical_write") is not False
        ):

            return hold("NON_SOVEREIGN_BOUNDARY_INVALID")

    if engineering_result.get("status") != (
        "OBSIDURE_SOURCE_CANDIDATE_READY"
    ):

        return hold("OBSIDURE_SOURCE_CANDIDATE_REQUIRED")

    target = candidate_inputs.get("target_path")

    if not isinstance(target, str):
        return hold("TARGET_PATH_REQUIRED")

    relative = PurePosixPath(
        target.replace(chr(92), "/")
    )

    if (
        relative.is_absolute()
        or ".." in relative.parts
        or ":" in str(relative)
        or relative.suffix != ".py"
        or not relative.parts
        or relative.parts[0] != "brody"
    ):

        return hold("TARGET_OUTSIDE_DECLARED_SCOPE")

    protected = (
        "kx108", "kernel", "sigma",
        "governance", "authority",
        "os0", "os1", "os2", "os3", "os4",
    )

    if any(
        marker in component.lower()
        for marker in protected
        for component in relative.parts
    ):

        return hold("PROTECTED_TARGET")

    if is_protected_repair_path(str(relative)):
        return hold("CANONICAL_PROTECTED_TARGET")

    root = Path(__file__).resolve().parents[2]

    try:

        actual = (
            root / Path(str(relative))
        ).resolve(strict=True)

        if root not in actual.parents:
            return hold("TARGET_PATH_ESCAPE")

        actual_relative = actual.relative_to(root)

        if actual_relative.parts[0] != "brody":
            return hold("RESOLVED_TARGET_OUTSIDE_SCOPE")

        if is_protected_repair_path(str(actual_relative)):
            return hold("RESOLVED_TARGET_PROTECTED")

        if any(
            marker in component.lower()
            for marker in protected
            for component in actual_relative.parts
        ):
            return hold("RESOLVED_TARGET_PROTECTED")

        if actual.stat().st_size > 2_000_000:
            return hold("SOURCE_BOUND_EXCEEDED")

        original_bytes = actual.read_bytes()

        original_source = original_bytes.decode(
            "utf-8-sig"
        )

    except (OSError, UnicodeError, ValueError) as exc:

        result["source_error"] = str(exc)

        return hold("LOCAL_SOURCE_UNAVAILABLE")

    binding = candidate_inputs.get("source_binding")

    if not isinstance(binding, dict):
        return hold("SOURCE_BINDING_REQUIRED")

    original_hash = hashlib.sha256(
        original_bytes
    ).hexdigest()

    if binding.get("raw_sha256") != original_hash:

        return hold("ORIGINAL_SOURCE_HASH_MISMATCH")

    if binding.get("relative_path") != str(relative):

        return hold("SOURCE_PATH_BINDING_MISMATCH")

    candidate = engineering_result.get(
        "generated_source"
    )

    if not isinstance(candidate, str):

        return hold("CANDIDATE_SOURCE_REQUIRED")

    candidate_bytes = candidate.encode("utf-8")

    if len(candidate_bytes) > 2_000_000:

        return hold("CANDIDATE_SOURCE_BOUND_EXCEEDED")

    candidate_hash = hashlib.sha256(
        candidate_bytes
    ).hexdigest()

    if (
        candidate_hash
        != candidate_inputs.get("generated_source_sha256")
        or candidate_hash
        != engineering_result.get("generated_source_sha256")
    ):

        return hold("CANDIDATE_HASH_MISMATCH")

    request_id = candidate_inputs.get("request_id")

    if (
        not isinstance(request_id, str)
        or not request_id
        or request_id != engineering_result.get("request_id")
    ):

        return hold("REQUEST_IDENTITY_MISMATCH")

    # Preserve the actual candidate, not a generated
    # replacement for the canonical ExecutionEnvelope.

    before = original_source.replace(
        chr(13) + chr(10), chr(10)
    )

    after = candidate.replace(
        chr(13) + chr(10), chr(10)
    )

    if before == after:

        return hold("NO_EFFECTIVE_SOURCE_CHANGE")

    diff = "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile="a/" + str(relative),
            tofile="b/" + str(relative),
        )
    )

    if not diff:

        return hold("CANDIDATE_DIFF_REQUIRED")

    # This digest identifies the advisory diff only.
    # It is not the canonical execution_authority_hash.

    diff_hash = hashlib.sha256(
        diff.encode("utf-8")
    ).hexdigest()

    handoff = {
        "request_id": request_id,
        "target_path": str(relative),
        "original_raw_sha256": original_hash,
        "candidate_utf8_sha256": candidate_hash,
        "advisory_diff_sha256": diff_hash,
        "primitive": engineering_result.get("primitive"),
        "target_function": engineering_result.get(
            "target_function"
        ),
        "parent_lineage": engineering_result.get(
            "parent_lineage", []
        ),
        "candidate_only": True,
        "functional_validation": "NOT_EXECUTED",
    }

    handoff_hash = hashlib.sha256(
        json.dumps(
            handoff,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()

    result.update({
        "status": "REMEDIATION_CANDIDATE_PREPARED",
        "handoff": handoff,
        "handoff_sha256": handoff_hash,
        "candidate_diff": diff,
        "hold_reason": (
            "CANONICAL_EXECUTION_ENVELOPE_REQUIRED"
        ),
        "required_rail": [
            "CandidatePatchSpec",
            "ExecutionEnvelope",
            "HumanApproval",
            "KX108_PRE_EXECUTION",
            "GuardedApply",
            "TestContractResult",
            "KX108_POST_EXECUTION",
        ],
    })

    return result


# T08B4_NATIVE_CANDIDATE_PATCH

def validate_native_remediation_patch(
    engineering_result,
    candidate_inputs,
):
    """Validate an Obsidure candidate through CandidatePatchSpec.

    No patch application, approval, Git commit or kernel decision.
    """

    import hashlib
    import tempfile
    import subprocess

    from pathlib import Path

    from scripts.obsidia_candidate_patch_v1 import (
        load_candidate_patch_file,
        check_candidate_patch,
        bind_candidate_to_objective,
    )

    result = {
        "schema_version": "BRODY_NATIVE_CANDIDATE_PATCH_V1",
        "status": "HOLD",
        "candidate_patch_spec": None,
        "governed_prepare_result": None,
        "execution_envelope": None,
        "human_approval": None,
        "kx108_decision": None,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "repository_write": False,
        "canonical_write": False,
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "auto_promotion": False,
    }

    def hold(reason):
        result["hold_reason"] = reason
        return result

    # Recompute the handoff from the actual source.
    # Do not accept an independently supplied diff.

    prepared = prepare_canonical_remediation_candidate(
        engineering_result,
        candidate_inputs,
    )

    if prepared.get("status") != (
        "REMEDIATION_CANDIDATE_PREPARED"
    ):

        return hold(
            prepared.get("hold_reason")
            or "REMEDIATION_HANDOFF_REQUIRED"
        )

    handoff = prepared["handoff"]

    target = handoff["target_path"]

    root = Path(__file__).resolve().parents[2]

    patch = prepared["candidate_diff"]

    raw = patch.encode("utf-8")

    digest = hashlib.sha256(raw).hexdigest()

    if digest != handoff["advisory_diff_sha256"]:

        return hold("CANDIDATE_DIFF_HASH_MISMATCH")

    # Native patch loader consumes an actual UTF-8 file.
    # Temporary transport remains outside the repository.

    temp_root = Path(tempfile.gettempdir()).resolve()

    if temp_root == root or root in temp_root.parents:

        return hold("EXTERNAL_TEMP_DIRECTORY_REQUIRED")

    try:

        with tempfile.TemporaryDirectory(
            prefix="obsidia_candidate_",
            dir=temp_root,
        ) as directory:

            candidate_file = (
                Path(directory) / "candidate.patch"
            )

            candidate_file.write_bytes(raw)

            spec = load_candidate_patch_file(
                candidate_file,
                root,
            )

            if spec.sha256 != digest:

                return hold("NATIVE_PATCH_HASH_MISMATCH")

            if tuple(spec.files) != (target,):

                return hold("NATIVE_PATCH_SCOPE_MISMATCH")

            if spec.text != patch:

                return hold("NATIVE_PATCH_CONTENT_MISMATCH")

            applicable, message = check_candidate_patch(
                spec,
                root,
            )

            if not applicable:

                result["native_validation_message"] = message

                return hold("NATIVE_PATCH_NOT_APPLICABLE")

            objective = (
                "Review native Obsidure learning candidate "
                + handoff["request_id"]
                + " for "
                + target
            )

            bound_objective = bind_candidate_to_objective(
                objective,
                spec,
            )

            result["candidate_patch_spec"] = {
                "mode": spec.mode,
                "sha256": spec.sha256,
                "files": list(spec.files),
                "text": spec.text,
                "temporary_source_removed": True,
            }

            result["bound_objective"] = bound_objective

    except (
        ValueError,
        OSError,
        UnicodeError,
        subprocess.SubprocessError,
    ) as exc:

        result["native_validation_error"] = (
            type(exc).__name__ + ":" + str(exc)
        )

        return hold("NATIVE_PATCH_VALIDATION_FAILED")

    # Recheck source identity after native validation.

    try:

        current_hash = hashlib.sha256(
            (root / target).read_bytes()
        ).hexdigest()

    except OSError:

        return hold("SOURCE_RECHECK_FAILED")

    if current_hash != handoff["original_raw_sha256"]:

        return hold("SOURCE_CHANGED_DURING_PATCH_VALIDATION")

    result.update({
        "status": "NATIVE_PATCH_VALIDATED_ADVISORY",
        "handoff": handoff,
        "handoff_sha256": prepared["handoff_sha256"],
        "candidate_patch_sha256": digest,
        "native_patch_loader_used": True,
        "native_git_apply_check_used": True,
        "target_patch_applied": False,
        "functional_validation": "NOT_EXECUTED",
        "hold_reason": (
            "EXPLICIT_GOVERNED_PREPARATION_REQUIRED"
        ),
        "next_native_builder": (
            "scripts.obsidia_jarvis_governed_prepare_builder_v0"
            ".prepare_governed_candidate"
        ),
    })

    return result


def build_governed_prepare_inputs(
    engineering_result,
    candidate_inputs,
):
    """Construct the native prepare input from a validated patch.

    This function prepares the handoff, not the work unit.
    """

    validated = validate_native_remediation_patch(
        engineering_result,
        candidate_inputs,
    )

    result = {
        "status": "HOLD",
        "patch_validation": validated,
        "native_builder_invoked": False,
        "execution_authorized": False,
        "human_approval_created": False,
        "kx108_invocations": 0,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    if validated.get("status") != (
        "NATIVE_PATCH_VALIDATED_ADVISORY"
    ):

        result["hold_reason"] = validated.get(
            "hold_reason"
        )

        return result

    result["native_prepare_inputs"] = {
        "requested_outcome": validated["bound_objective"],
        "operation_key": (
            "brody_learning_"
            + validated["handoff_sha256"]
        ),
        "candidate_patch_sha256": validated[
            "candidate_patch_sha256"
        ],
        "candidate_patch_text": validated[
            "candidate_patch_spec"
        ]["text"],
        "target_path": validated[
            "handoff"
        ]["target_path"],
        "original_raw_sha256": validated[
            "handoff"
        ]["original_raw_sha256"],
        "required_explicit_inputs": [
            "candidate_patch_path",
            "repo_root",
            "relay_store_dir",
            "runtime_root",
        ],
    }

    result["status"] = "NATIVE_PREPARE_INPUTS_READY"

    result["hold_reason"] = (
        "EXPLICIT_WORK_UNIT_PREPARATION_REQUIRED"
    )

    return result


# T09C-C02.6B: native F10 structural generalization input, not a learned method.
def consume_f10_generalization(*, request, context, f10_context, r11_selection=None):
    from brody.linguistic.f10_foundations.native_forge import construction as native
    from brody.linguistic.f10_foundations.native_forge import independent_construction as x26
    import json
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             allow_nan=False).encode("utf-8")).hexdigest()
    result = dict(schema="BRODY_F10_GENERALIZATION_INPUT_V1", status="HOLD",
                  advisory_only=True, decision_authority="KX108_ONLY", verified_fact=False,
                  memory_write=False, canonical_write=False, execution_authorized=False,
                  auto_promotion=False, method_learned=False, method_discovered=False,
                  independent_proof_established=False, native_learning_executed=False)
    def hold(reason):
        result["reason"] = reason
        return result
    if not isinstance(request,str) or not isinstance(context,dict) or not isinstance(f10_context,dict):
        return hold("CONTEXT_REQUIRED")
    raw_hash = hashlib.sha256(request.encode("utf-8")).hexdigest()
    graph=context.get("structural_graph")
    if (not isinstance(graph,dict) or graph.get("original_expression")!=request
        or f10_context.get("schema")!="BRODY_F10_COGNITIVE_CONTEXT_V1"
        or f10_context.get("status")!="CONTEXT_AVAILABLE"
        or f10_context.get("source_sha256")!=raw_hash or f10_context.get("graph_sha256")!=digest(graph)
        or f10_context.get("decision_authority")!="KX108_ONLY"
        or any(f10_context.get(k) is not False for k in ("verified_fact","memory_write","execution_authorized","probe_is_user_oracle","probe_is_user_graph"))):
        return hold("F10_SOURCE_OR_BOUNDARY_INVALID")
    diag=context.get("structural_diagnostics") or {}
    if not (diag.get("ambiguity_count",0)>0 or f10_context.get("exploration_status")=="EXPLORATORY_GRAPH_AVAILABLE"):
        return hold("NO_GENERALIZATION_TRIGGER")
    families=f10_context.get("selected_exploration_families") or []
    evidence=f10_context.get("structural_evidence") or []
    if not families or not isinstance(families[0],str):
        return hold("SOURCE_BOUND_FAMILY_REQUIRED")
    family=families[0]
    if not any(isinstance(e,dict) and e.get("family")==family for e in evidence):
        return hold("SOURCE_BOUND_EVIDENCE_REQUIRED")
    language=context.get("language")
    if language not in ("fr","en"):
        return hold("LANGUAGE_INVALID")
    probe=x26.independent_construct(language=language,seed=int(raw_hash[:16],16),family=family,count=1,attempt_limit=256)
    if (not isinstance(probe,dict) or probe.get("status")!="STRUCTURAL_RESULT_AVAILABLE"
        or probe.get("operation")!="NATIVE_X26_INDEPENDENT_CONSTRUCTION"
        or probe.get("decision_authority")!="KX108_ONLY"
        or any(probe.get(k) is not False for k in ("verified_fact","memory_write","execution_authorized"))):
        return hold("X26_CANDIDATE_UNAVAILABLE")
    payload=probe.get("result")
    if not isinstance(payload,dict) or native._digest(payload)!=probe.get("result_sha256"):
        return hold("X26_HASH_INVALID")
    rows=payload.get("cases")
    if not isinstance(rows,list) or len(rows)!=1:
        return hold("X26_CASE_COUNT_INVALID")
    row=rows[0]
    if not isinstance(row,dict) or row.get("family")!=family or row.get("language")!=language or row.get("development_only") is not True:
        return hold("X26_CASE_CONTRACT_INVALID")
    from brody.linguistic.f10_foundations.native_forge import generate_x24_suite as x24
    sig=hashlib.sha256(x24.signature(row["tree"]).encode()).hexdigest()
    if sig!=row.get("tree_signature_sha256"):
        return hold("X26_SIGNATURE_INVALID")
    if any((family,language,sig) in keys for keys in x26._index().values()):
        return hold("X26_HISTORICAL_COLLISION")
    result.update(status="STRUCTURAL_GENERALIZATION_CANDIDATE",reason="METHOD_PARENT_AND_TARGET_CONTRACT_REQUIRED",
                  source_sha256=raw_hash, graph_sha256=digest(graph), family=family,
                  candidate=probe, candidate_sha256=probe["result_sha256"],
                  r11_selected_methods=list((r11_selection or {}).get("selected_methods",[])),
                  candidate_is_user_oracle=False, semantic_novelty_certified=False,
                  structural_exclusion_verified=True, next_native_stage="run_native_learning")
    # C02.6E: historical structural adaptation and composition are not code learning.
    try:
        from brody.linguistic.f10_foundations.native_forge.structural_transformations import consume_structural_transformations
        result["structural_transformations"] = consume_structural_transformations(result, context, f10_context)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, RuntimeError) as exc:
        result["structural_transformations"] = dict(status="HOLD", reason="STRUCTURAL_TRANSFORMATION_UNAVAILABLE", error_type=type(exc).__name__, decision_authority="KX108_ONLY", verified_fact=False, memory_write=False, execution_authorized=False)
    result["method_resolution"] = resolve_f10_method_handoff(result, context, r11_selection)
    result["native_learning_executed"] = result["method_resolution"].get("native_learning_executed", False)
    return result


# T09C-C02.6C: resolve actual selected parents and bind explicit target source.
def resolve_f10_method_handoff(candidate, context, selection):
    from pathlib import Path
    out = dict(status="HOLD", decision_authority="KX108_ONLY", advisory_only=True,
               memory_write=False, canonical_write=False, execution_authorized=False,
               auto_promotion=False, native_learning_executed=False, parents=[])
    def hold(reason):
        out["reason"] = reason
        return out
    if candidate.get("status") != "STRUCTURAL_GENERALIZATION_CANDIDATE" or candidate.get("structural_exclusion_verified") is not True:
        return hold("INDEPENDENT_CANDIDATE_REQUIRED")
    if not isinstance(selection, dict) or selection.get("status") != "CANDIDATES_SELECTED":
        return hold("R11_SELECTION_REQUIRED")
    diag = context.get("structural_diagnostics") or {}
    def strings(value):
        return isinstance(value, list) and all(isinstance(x, str) for x in value)
    pre = diag.get("established_preconditions")
    symptoms = diag.get("symptoms")
    excluded = diag.get("excluded_conflict_scopes", [])
    if not diag.get("provenance") or not all(strings(v) for v in (pre, symptoms, excluded)):
        return hold("NATIVE_DIAGNOSTIC_CONTRACT_REQUIRED")
    ids = selection.get("selected_methods")
    if not strings(ids) or not ids or len(ids) > 5:
        return hold("R11_PARENT_IDENTITIES_REQUIRED")
    resolved = {}
    for mid in dict.fromkeys(ids):
        try:
            parent = resolve_learning_parent(mid)
        except (ValueError, KeyError, OSError, TypeError) as exc:
            out["parents"].append(dict(method_id=mid, status="HOLD_RESOLUTION_ERROR", error_type=type(exc).__name__))
            continue
        record = {k: parent.get(k) for k in ("method_id", "status", "source_path", "parent_source_sha256", "registry_sha256", "module_source_sha256")}
        if parent.get("status") == "NATIVE_PARENT_SOURCE_RESOLVED":
            contract = parent["historical_contract"]
            payload = contract.get("method_payload") or {}
            required = contract.get("preconditions", payload.get("preconditions"))
            if strings(required) and required and set(required).issubset(pre):
                resolved[mid] = parent
                record["preconditions_match"] = True
            else:
                record["preconditions_match"] = False
        out["parents"].append(record)
    if not resolved:
        return hold("NO_SOURCE_BOUND_PARENT_WITH_MATCHING_PRECONDITIONS")
    # Explicit targets retain precedence. Otherwise resolve an exact native
    # reuse target from the already selected, source-bound parents.
    target = context.get("native_learning_target_contract")
    if target is None:
        production = produce_f10_reuse_target(candidate, resolved, ids)
        out["target_production"] = production
        target = production.get("target_contract")
        if target is None:
            return hold(production["reason"])
    elif not isinstance(target, dict):
        return hold("EXPLICIT_TARGET_SOURCE_CONTRACT_INVALID")
    if target.get("candidate_sha256") != candidate.get("candidate_sha256"):
        return hold("TARGET_CANDIDATE_IDENTITY_MISMATCH")
    mid = target.get("method_id")
    if not isinstance(mid, str) or mid not in resolved:
        return hold("TARGET_PARENT_NOT_RESOLVED")
    operation = target.get("operation")
    if operation not in ("REUSE", "ADAPT", "DERIVE"):
        return hold("EXPLICIT_OPERATION_REQUIRED")
    path_value = target.get("source_path")
    symbol = target.get("symbol")
    if not isinstance(path_value, str) or not isinstance(symbol, str):
        return hold("TARGET_PATH_AND_SYMBOL_REQUIRED")
    root = Path(__file__).resolve().parents[2]
    path = (root / path_value).resolve()
    allowed = root / "brody" / "linguistic"
    if allowed not in path.parents or path.suffix != ".py":
        return hold("TARGET_SCOPE_INVALID")
    raw = path.read_bytes()
    if len(raw) > 2_000_000 or hashlib.sha256(raw).hexdigest() != target.get("module_sha256"):
        return hold("TARGET_MODULE_IDENTITY_MISMATCH")
    source = raw.decode("utf-8-sig")
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == symbol]
    if len(nodes) != 1:
        return hold("TARGET_FUNCTION_NOT_UNIQUE")
    target_source = ast.get_source_segment(source, nodes[0])
    if not target_source or _digest(target_source) != target.get("function_sha256"):
        return hold("TARGET_FUNCTION_IDENTITY_MISMATCH")
    bindings = target.get("identifier_bindings", {})
    if not isinstance(bindings, dict) or not all(isinstance(k,str) and isinstance(v,str) for k,v in bindings.items()):
        return hold("IDENTIFIER_BINDINGS_INVALID")
    result = run_learning_from_scientific_contract(
        request_id=str(context.get("request_id") or candidate["source_sha256"]),
        method_id=mid, target_source=target_source, operation=operation,
        diagnostic_symptoms=symptoms, target_language=context["language"],
        established_preconditions=set(pre), excluded_conflict_scopes=set(excluded),
        registry_sha256=resolved[mid]["registry_sha256"], identifier_bindings=bindings,
        bounds=8)
    engines = result.get("executed_engines") or []
    out.update(status="NATIVE_PIPELINE_RETURNED", reason=result.get("hold_reason"),
               native_learning_executed=any(e in engines for e in (
                   "brody.learning.generalization", "brody.learning.derivation_discovery",
                   "brody.learning.hypothesis_generation")),
               native_selection_executed="brody.learning.method_selection" in engines,
               native_result=result)
    # COG-10C: consume actual source-bound learning returns, not selection alone.
    # This is a bounded candidate preparation rail, never promotion or execution.
    try:
        out["candidate_followthrough"] = _followthrough_source_bound_learning(
            result=result, target=target, parent=resolved[mid], context=context,
            module_path=path, module_raw=raw, target_source=target_source,
            diagnostic_preconditions=pre)
    except Exception as exc:
        out["candidate_followthrough"] = dict(status="HOLD", reason=type(exc).__name__,
            decision_authority="KX108_ONLY", memory_write=False, execution_authorized=False,
            auto_promotion=False, learning_completed=False)
    return out


def _followthrough_source_bound_learning(*, result, target, parent, context,
        module_path, module_raw, target_source, diagnostic_preconditions):
    out = dict(status="HOLD", decision_authority="KX108_ONLY", advisory_only=True,
               memory_write=False, canonical_write=False, execution_authorized=False,
               auto_promotion=False, independent_proof_established=False,
               generated_python_executed=False, learning_completed=False)
    def hold(reason):
        out["reason"] = reason
        return out
    if (result.get("decision_authority")!="KX108_ONLY" or result.get("advisory_only") is not True
            or result.get("memory_write") is not False or result.get("emits_act") is not False
            or result.get("auto_promotion") is not False):
        return hold("NATIVE_LEARNING_BOUNDARY_INVALID")
    mid=parent["method_id"]
    if result.get("parent_method_id")!=mid or target.get("method_id")!=mid:
        return hold("PARENT_IDENTITY_DIVERGENCE")
    prior=context.get("x117_prior_turn_feedback")
    if isinstance(prior,dict) and prior.get("status")=="EXACT_PRIOR_TURN_FEEDBACK_AVAILABLE":
        body=prior.get("body") or {}
        matches=[r for r in body.get("executed_method_receipts",[]) if r.get("method_id")==mid]
        if matches:
            out["prior_turn_feedback_reference"]={"feedback_sha256":prior.get("feedback_sha256"),
                "method_receipts":matches,"scope":"TURN_LEVEL_COOCCURRENCE_NOT_CAUSAL",
                "ranking_changed":False,"learning_outcome_inferred":False}
    status=result.get("status")
    if status=="REUSE_CANDIDATE" and target.get("operation")=="REUSE":
        out.update(status="REUSE_SELECTION_BOUND",reason=None,
                   method_id=mid,source_sha256=target["function_sha256"],
                   new_method_created=False,source_construction_required=False)
        return out
    if status!="ADAPTATION_CANDIDATE" or target.get("operation")!="ADAPT":
        return hold("NATIVE_COMPILED_ADAPTATION_REQUIRED")
    if result.get("target_source_sha256")!=_digest(target_source):
        return hold("LEARNING_TARGET_FRAGMENT_DIVERGENCE")
    candidate=result.get("candidate_source")
    if not isinstance(candidate,str) or _digest(candidate)!=result.get("candidate_source_sha256"):
        return hold("LEARNING_CANDIDATE_IDENTITY_INVALID")
    try:
        from brody.agents.obsidure_repair_contract import is_protected_repair_path
        from brody.agents.obsidure_native_engineering_consumer import consume_native_learning_candidate
        if is_protected_repair_path(target["source_path"]):
            return hold("CANONICAL_PROTECTED_TARGET")
        if hashlib.sha256(module_raw).hexdigest()!=target["module_sha256"] or module_path.read_bytes()!=module_raw:
            return hold("TARGET_MODULE_CHANGED")
        # The existing consumer now accepts an explicitly bound function hash.
        engineering=consume_native_learning_candidate(result,target_path=target["source_path"],
            current_source=module_raw.decode("utf-8-sig"),target_function=target["symbol"])
        if module_path.read_bytes()!=module_raw:
            return hold("TARGET_MODULE_CHANGED_DURING_PREPARATION")
        out["engineering_result"]=engineering
        if engineering.get("status")!="OBSIDURE_SOURCE_CANDIDATE_READY":
            return hold(engineering.get("hold_reason") or "OBSIDURE_CANDIDATE_HELD")
        out.update(status="SOURCE_BOUND_OBSIDURE_CANDIDATE_READY",reason=None,
                   native_executor_used=engineering.get("native_executor_used") is True,
                   candidate_source_sha256=result["candidate_source_sha256"],
                   generated_source_sha256=engineering["generated_source_sha256"])
        # X117 lifecycle uses only actual declared domains and preconditions.
        contract=parent.get("historical_contract") or {}
        payload=contract.get("method_payload") or {}
        domain=contract.get("applicability_domain") or payload.get("applicability_domain")
        required=contract.get("preconditions",payload.get("preconditions"))
        if not (isinstance(domain,list) and domain and all(isinstance(x,str) and x for x in domain)
                and isinstance(required,list) and required and all(isinstance(x,str) and x for x in required)
                and set(required).issubset(diagnostic_preconditions)):
            out["lifecycle_status"]="HOLD_HISTORICAL_DOMAIN_OR_PRECONDITIONS_REQUIRED"
            return out
        try:
            from brody.linguistic.f10_foundations.native_forge.x109_x117_learning.x117_governed_learning_runtime import x117_method_lifecycle_record
            cid="COG10C_ADAPT_"+result["candidate_source_sha256"]
            lifecycle=x117_method_lifecycle_record(cid,"COG10C",candidate,domain,required,
                "NATIVE_R12_SOURCE_BOUND_CANDIDATE",parent_method_ids=[mid])
            from brody.linguistic.f10_foundations.native_forge.x109_x117_learning.x117_governed_learning_runtime import _result as validate_x117_result
            lifecycle_body=validate_x117_result(lifecycle)
            record=lifecycle_body.get("record") or {}
            if (record.get("method_id")!=cid or record.get("source_sha256")!=result["candidate_source_sha256"]
                    or record.get("parent_method_ids")!=[mid] or lifecycle_body.get("method_admitted") is not False):
                out["lifecycle_status"]="HOLD_X117_LIFECYCLE_CONTRACT_INVALID"
                return out
            out["x117_lifecycle_candidate"]=lifecycle
            out["lifecycle_status"]="CANDIDATE_RECORD_RETURNED_NOT_ADMITTED"
        except Exception as exc:
            out["lifecycle_status"]="HOLD_"+type(exc).__name__
        return out
    except Exception as exc:
        return hold("NATIVE_CANDIDATE_FOLLOWTHROUGH_"+type(exc).__name__)


# T09C-C02.6D: exact reuse target production, not an inferred adaptation.
def produce_f10_reuse_target(candidate, resolved, ranked_ids):
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    allowed = (root / "brody" / "linguistic").resolve()
    result = dict(status="HOLD", reason="NO_ELIGIBLE_NATIVE_REUSE_TARGET",
                  target_contract=None, rejected=[], advisory_only=True,
                  decision_authority="KX108_ONLY", execution_authorized=False,
                  memory_write=False, auto_promotion=False,
                  adaptation_target_inferred=False)
    digest = candidate.get("candidate_sha256")
    if not isinstance(digest, str) or len(digest) != 64:
        result["reason"] = "CANDIDATE_IDENTITY_REQUIRED"
        return result
    # Preserve R11 ordering; never search for an unrelated function by name.
    for mid in ranked_ids:
        parent = resolved.get(mid)
        if not parent:
            continue
        try:
            path = (root / parent["source_path"]).resolve(strict=True)
            if allowed not in path.parents or path.suffix != ".py":
                raise ValueError("TARGET_OUTSIDE_LINGUISTIC_SCOPE")
            if path.stat().st_size > 2_000_000:
                raise ValueError("TARGET_TOO_LARGE")
            raw = path.read_bytes()
            module_hash = hashlib.sha256(raw).hexdigest()
            if module_hash != parent["module_source_sha256"]:
                raise ValueError("PARENT_MODULE_CHANGED")
            source = raw.decode("utf-8-sig")
            parent_source = parent["parent_source"]
            parent_hash = parent["parent_source_sha256"]
            if _digest(parent_source) != parent_hash:
                raise ValueError("PARENT_SOURCE_IDENTITY_MISMATCH")
            nodes = [n for n in ast.parse(source).body
                     if isinstance(n, ast.FunctionDef)
                     and ast.get_source_segment(source, n) == parent_source]
            if len(nodes) != 1:
                raise ValueError("REUSE_TARGET_NOT_UNIQUE")
            node = nodes[0]
            if sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                   and n.name == node.name for n in ast.parse(source).body) != 1:
                raise ValueError("TARGET_SYMBOL_NOT_UNIQUE")
            target = dict(candidate_sha256=digest, method_id=mid,
                          operation="REUSE", source_path=path.relative_to(root).as_posix(),
                          symbol=node.name, module_sha256=module_hash,
                          function_sha256=parent_hash, identifier_bindings={})
            result.update(status="SOURCE_BOUND_REUSE_TARGET", reason=None,
                          target_contract=target, registry_sha256=parent["registry_sha256"])
            return result
        except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
            result["rejected"].append(dict(method_id=mid, reason=type(exc).__name__ + ":" + str(exc)))
    return result
