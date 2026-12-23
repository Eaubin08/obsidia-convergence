
"""Generic Brody -> Obsidure native construction.

Explicit semantic operations become candidate source.
No free-text code inference.
No candidate execution or automatic repository write.
"""

from pathlib import Path, PurePosixPath
from importlib import import_module
from copy import deepcopy
from dataclasses import asdict, is_dataclass

import ast
import hashlib
import json
import re


HERE = Path(__file__).resolve().parent

CONTRACT_HASH = "5492aaac3a54deb21b9a7cda38db2b5c5a702780749f62524a6275aded12ad97"

MAX_OPERATIONS = 64
MAX_TARGETS = 16
MAX_REQUEST_BYTES = 2 * 1024 * 1024
MAX_CANDIDATE_BYTES = 4 * 1024 * 1024


def _encode(value):

    return json.dumps(

        value,

        sort_keys=True,

        ensure_ascii=False,

        allow_nan=False,

        separators=(",", ":"),

    ).encode("utf-8")


def _digest(value):

    return hashlib.sha256(
        _encode(value)
    ).hexdigest()


def _sha(raw):

    return hashlib.sha256(raw).hexdigest()


def _hold(reason, **details):

    return {

        "status": "HOLD",

        "reason": reason,

        **details,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "candidate_source_applied": False,

        "canonical_write": False,

        "memory_write": False,

        "method_promotion": False,
    }


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent.resolve()

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _plain(value):

    if is_dataclass(value):

        return asdict(value)

    if hasattr(value, "to_dict"):

        return value.to_dict()

    if isinstance(value, dict):

        return deepcopy(value)

    raise TypeError("NATIVE_SERIALIZATION_UNAVAILABLE")


# ==================================================
# 4. RESOLVE SOURCE-PINNED NATIVE ORGANS
# ==================================================

def load_obsidure_bindings():

    raw = (
        HERE / "GENERIC_NATIVE_OBSIDURE_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != CONTRACT_HASH:

        raise ValueError("OBSIDURE_BINDING_HASH_INVALID")

    return json.loads(raw)


def resolve_obsidure_organ(name):

    binding = load_obsidure_bindings()[
        "native_organs"
    ][name]

    expected = (
        _root() / binding["path"]
    ).resolve()

    if _sha(expected.read_bytes()) != binding["sha256"]:

        raise ValueError(
            "OBSIDURE_NATIVE_SOURCE_CHANGED:" + name
        )

    module = import_module(
        "periphery.agents." + name
    )

    actual = Path(module.__file__).resolve()

    if actual != expected:

        raise ValueError(
            "OBSIDURE_IMPORT_ORIGIN_DIVERGENCE:" + name
        )

    for definition in binding["definitions"]:

        if not hasattr(module, definition):

            raise ValueError(
                "OBSIDURE_NATIVE_DEFINITION_MISSING:"
                + definition
            )

    return module


# ==================================================
# 5. CANONICAL TARGET SCOPE
# ==================================================

def validate_target_path(target):

    if not isinstance(target, str) or not target:

        raise ValueError("TARGET_PATH_REQUIRED")

    if len(target) > 1024:

        raise ValueError("TARGET_PATH_TOO_LONG")

    if "\\" in target or ":" in target:

        raise ValueError("TARGET_PATH_NOT_CANONICAL")

    path = PurePosixPath(target)

    if path.is_absolute():

        raise ValueError("ABSOLUTE_TARGET_PATH")

    if ".." in path.parts:

        raise ValueError("TARGET_PATH_ESCAPE")

    if path.as_posix() != target:

        raise ValueError("TARGET_PATH_NORMALIZATION_REQUIRED")

    if any(

        part.casefold() in {

            ".git",

            ".github",

            ".venv",

            "__pycache__",

            "secrets",

            "credentials",

            ".ssh",

            "node_modules",
        }

        for part in path.parts
    ):

        raise ValueError("TARGET_PATH_FORBIDDEN")

    if path.suffix.casefold() != ".py":

        raise ValueError("PYTHON_TARGET_REQUIRED")

    repair = resolve_obsidure_organ(
        "obsidure_repair_contract"
    )

    if repair.is_protected_repair_path(target):

        raise ValueError(
            "NATIVE_PROTECTED_REPAIR_PATH:" + target
        )

    prefixes = getattr(
        repair,
        "ALLOWED_REPAIR_PREFIXES",
        (),
    )

    if not prefixes or not target.startswith(prefixes):

        raise ValueError(
            "TARGET_OUTSIDE_NATIVE_REPAIR_SCOPE:" + target
        )

    root = _root()

    actual = (root / target).resolve()

    if not actual.is_relative_to(root):

        raise ValueError("TARGET_RESOLUTION_ESCAPE")

    # Refuse symlink targets and symlink ancestors.

    current = root

    for part in path.parts:

        current = current / part

        if current.is_symlink():

            raise ValueError("SYMLINK_REPAIR_TARGET")

    return actual


def snapshot_target(target):

    path = validate_target_path(target)

    if not path.exists():

        return {

            "target_path": target,

            "exists": False,

            "sha256": None,

            "source": None,
        }

    if not path.is_file():

        raise ValueError("REPAIR_TARGET_NOT_FILE")

    if path.stat().st_size > MAX_REQUEST_BYTES:

        raise ValueError("TARGET_SOURCE_BUDGET_EXCEEDED")

    raw = path.read_bytes()

    return {

        "target_path": target,

        "exists": True,

        "sha256": _sha(raw),

        "source": raw.decode("utf-8-sig"),
    }


# ==================================================
# 6. STRUCTURED BRODY -> OBSIDURE REQUEST
# ==================================================

def build_native_semantic_request(

    objective,

    semantic_operations,

    *,

    expected_source_hashes,

    acceptance_criteria=None,
):

    try:

        if not isinstance(objective, str) or not objective.strip():

            return _hold("ENGINEERING_OBJECTIVE_REQUIRED")

        if len(objective) > 16384:

            return _hold("OBJECTIVE_BUDGET_EXCEEDED")

        if not isinstance(semantic_operations, list):

            return _hold("SEMANTIC_OPERATION_LIST_REQUIRED")

        if not 1 <= len(semantic_operations) <= MAX_OPERATIONS:

            return _hold("SEMANTIC_OPERATION_BUDGET_INVALID")

        if not isinstance(expected_source_hashes, dict):

            return _hold("EXPECTED_SOURCE_HASHES_REQUIRED")

        criteria = (

            []

            if acceptance_criteria is None

            else acceptance_criteria
        )

        if (

            not isinstance(criteria, list)

            or len(criteria) > 32

            or any(

                not isinstance(item, str)

                or not item

                or len(item) > 4096

                for item in criteria
            )
        ):

            return _hold("ACCEPTANCE_CRITERIA_INVALID")

        supported = set(
            load_obsidure_bindings()["semantic_operations"]
        )

        normalized = []

        targets = set()

        allowed_fields = {

            "kind",

            "target_path",

            "payload",

            "rationale",

            "operation_id",
        }

        for index, row in enumerate(
            semantic_operations,
            1,
        ):

            if not isinstance(row, dict):

                return _hold("SEMANTIC_OPERATION_INVALID")

            if set(row) - allowed_fields:

                return _hold("UNKNOWN_SEMANTIC_OPERATION_FIELD")

            kind = row.get("kind")

            if kind not in supported:

                return _hold(

                    "SEMANTIC_OPERATION_UNSUPPORTED",

                    operation_kind=kind,
                )

            target = row.get("target_path")

            validate_target_path(target)

            payload = row.get("payload")

            if not isinstance(payload, dict):

                return _hold("SEMANTIC_PAYLOAD_REQUIRED")

            rationale = row.get("rationale", "")

            if not isinstance(rationale, str):

                return _hold("SEMANTIC_RATIONALE_INVALID")

            operation_id = row.get(

                "operation_id",

                "OP-" + str(index),
            )

            if not isinstance(operation_id, str) or not operation_id:

                return _hold("SEMANTIC_OPERATION_ID_INVALID")

            targets.add(target)

            normalized.append({

                "kind": kind,

                "target_path": target,

                "payload": deepcopy(payload),

                "rationale": rationale,

                "operation_id": operation_id,
            })

        ids = [

            row["operation_id"]

            for row in normalized
        ]

        if len(ids) != len(set(ids)):

            return _hold("DUPLICATE_OPERATION_ID")

        if len(targets) > MAX_TARGETS:

            return _hold("TARGET_BUDGET_EXCEEDED")

        if set(expected_source_hashes) != targets:

            return _hold("EXPECTED_TARGET_HASH_COVERAGE_INVALID")

        snapshots = {}

        for target in sorted(targets):

            snapshot = snapshot_target(target)

            expected = expected_source_hashes[target]

            if expected != snapshot["sha256"]:

                return _hold(

                    "TARGET_SOURCE_HASH_DIVERGENCE",

                    target_path=target,

                    expected=expected,

                    observed=snapshot["sha256"],
                )

            snapshots[target] = snapshot

        body = {

            "schema": "F10_GENERIC_SEMANTIC_REPAIR_REQUEST_V1",

            "objective": objective,

            "semantic_operations": normalized,

            "expected_source_hashes":
                deepcopy(expected_source_hashes),

            "acceptance_criteria": deepcopy(criteria),

            "target_snapshots": snapshots,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "automatic_application": False,
        }

        if len(_encode(body)) > MAX_REQUEST_BYTES:

            return _hold("SEMANTIC_REQUEST_BUDGET_EXCEEDED")

        return {

            "status": "NATIVE_SEMANTIC_REQUEST_AVAILABLE",

            "request_sha256": _digest(body),

            "body": body,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 7. INVOKE ORIGINAL SEMANTIC COMPILER
# ==================================================

def compile_native_semantic_request(request):

    try:

        if not isinstance(request, dict):

            return _hold("SEMANTIC_REQUEST_REQUIRED")

        if request.get("status") != (

            "NATIVE_SEMANTIC_REQUEST_AVAILABLE"
        ):

            return _hold("SEMANTIC_REQUEST_NOT_AVAILABLE")

        body = request["body"]

        if _digest(body) != request["request_sha256"]:

            return _hold("SEMANTIC_REQUEST_HASH_INVALID")

        rebuilt = build_native_semantic_request(

            body["objective"],

            body["semantic_operations"],

            expected_source_hashes=
                body["expected_source_hashes"],

            acceptance_criteria=
                body["acceptance_criteria"],
        )

        if rebuilt.get("status") != (

            "NATIVE_SEMANTIC_REQUEST_AVAILABLE"
        ):

            return rebuilt

        if rebuilt["request_sha256"] != request["request_sha256"]:

            return _hold("SEMANTIC_REQUEST_REBUILD_DIVERGENCE")

        compiler = resolve_obsidure_organ(
            "obsidure_native_semantic_compiler"
        )

        decomposer = resolve_obsidure_organ(
            "obsidure_native_decomposer"
        )

        typed_operations = [

            compiler.SemanticOperation(**row)

            for row in body["semantic_operations"]
        ]

        deltas = compiler.compile_semantic_operations(

            typed_operations
        )

        if not deltas:

            return _hold("NATIVE_COMPILER_RETURNED_NO_DELTAS")

        delta_rows = [_plain(delta) for delta in deltas]

        expected_targets = set(

            body["expected_source_hashes"]
        )

        for row in delta_rows:

            target = row["target_path"]

            validate_target_path(target)

            if target not in expected_targets:

                return _hold("COMPILER_TARGET_SCOPE_DIVERGENCE")

        plan = decomposer.compile_native_deltas_to_plan(

            request_id=

                "F10-" + request["request_sha256"][:24],

            spec_id=

                "SEMANTIC-" + request["request_sha256"][:24],

            objective=body["objective"],

            deltas=deltas,

            acceptance_criteria=

                body["acceptance_criteria"],
        )

        plan_row = _plain(plan)

        return {

            "status": "NATIVE_SEMANTIC_PLAN_AVAILABLE",

            "request_sha256":

                request["request_sha256"],

            "semantic_operations":

                deepcopy(body["semantic_operations"]),

            "native_deltas": delta_rows,

            "native_delta_count": len(delta_rows),

            "native_plan": plan_row,

            "native_plan_sha256": _digest(plan_row),

            "native_compiler_invoked": True,

            "native_decomposer_invoked": True,

            "candidate_source_applied": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 8. INVOKE ORIGINAL REPAIR PROPOSAL BUILDER
# ==================================================

def construct_native_repair_candidate(request):

    try:

        compiled = compile_native_semantic_request(

            request
        )

        if compiled.get("status") != (

            "NATIVE_SEMANTIC_PLAN_AVAILABLE"
        ):

            return compiled

        body = request["body"]

        contract = resolve_obsidure_organ(
            "obsidure_repair_contract"
        )

        builder = resolve_obsidure_organ(
            "obsidure_native_repair_proposal"
        )

        targets = sorted(

            body["expected_source_hashes"]
        )

        # Refuse changed source before entering Obsidure.

        before = {

            target: snapshot_target(target)

            for target in targets
        }

        for target in targets:

            if before[target]["sha256"] != (

                body["expected_source_hashes"][target]
            ):

                return _hold(
                    "SOURCE_CHANGED_BEFORE_NATIVE_CONSTRUCTION"
                )

        native_request = contract.RepairRequest(

            request_id=

                "F10-" + request["request_sha256"][:24],

            origin="BRODY",

            objective=body["objective"],

            summary="Explicit structured native semantic request",

            repo_targets=targets,

            target_excerpts={

                target: before[target]["source"]

                for target in targets

                if before[target]["exists"]
            },

            # Acceptance criteria are not shell commands.

            tests_hint=[],
        )

        native_result = builder.build_native_repair_proposal(

            compiled["native_plan"],

            request=native_request,

            repo_root=_root(),

            confidence="MEDIUM",
        )

        native_result_row = _plain(native_result)

        after = {

            target: snapshot_target(target)

            for target in targets
        }

        if before != after:

            return _hold(
                "CANONICAL_TARGET_MUTATION_DETECTED"
            )

        proposal = getattr(
            native_result,
            "proposal",
            None,
        )

        native_status = getattr(
            native_result,
            "status",
            None,
        )

        if native_status != "REPAIR_PROPOSAL_READY":

            return {

                "status": "HOLD",

                "reason": "NATIVE_REPAIR_PROPOSAL_NOT_READY",

                "native_status": native_status,

                "native_result": native_result_row,

                "compiled_plan": compiled,

                "candidate_source_applied": False,

                "decision_authority": "KX108_ONLY",

                "execution_authorized": False,

                "memory_write": False,

                "method_promotion": False,
            }

        if proposal is None:

            return _hold("NATIVE_PROPOSAL_MISSING")

        violations = contract.validate_repair_proposal(

            proposal
        )

        if violations:

            return _hold(

                "NATIVE_REPAIR_CONTRACT_VIOLATIONS",

                violations=violations,
            )

        candidates = []

        seen = set()

        byte_count = 0

        for candidate in proposal.candidate_files:

            row = _plain(candidate)

            target = row["path"]

            validate_target_path(target)

            if target not in before:

                return _hold("UNREQUESTED_CANDIDATE_TARGET")

            if target in seen:

                return _hold("DUPLICATE_CANDIDATE_TARGET")

            seen.add(target)

            source = row["full_content"]

            if not isinstance(source, str):

                return _hold("CANDIDATE_SOURCE_INVALID")

            byte_count += len(source.encode("utf-8"))

            if byte_count > MAX_CANDIDATE_BYTES:

                return _hold("CANDIDATE_SOURCE_BUDGET_EXCEEDED")

            expected_kind = (

                "MODIFY"

                if before[target]["exists"]

                else "CREATE"
            )

            if row["change_kind"] != expected_kind:

                return _hold("CANDIDATE_CHANGE_KIND_DIVERGENCE")

            if before[target]["exists"]:

                observed_native_base = _sha(

                    before[target]["source"].encode("utf-8")
                )

                if row["base_sha256"] != observed_native_base:

                    return _hold(

                        "CANDIDATE_BASE_SOURCE_HASH_DIVERGENCE",

                        target_path=target,
                    )

            # Compile to a code object for syntax validation.
            # Do not execute it.

            ast.parse(source, filename=target)

            compile(source, target, "exec")

            candidates.append({

                **row,

                "candidate_sha256":

                    _sha(source.encode("utf-8")),

                "canonical_base_bytes_sha256":

                    before[target]["sha256"],

                "syntax_compilation_passed": True,

                "candidate_code_executed": False,

                "independent_behavior_verified": False,
            })

        if not candidates:

            return _hold("NATIVE_PROPOSAL_EMPTY")

        evidence = {

            "request_sha256": request["request_sha256"],

            "native_plan_sha256":
                compiled["native_plan_sha256"],

            "candidate_files": candidates,

            "acceptance_criteria":
                body["acceptance_criteria"],

            "native_repair_contract_validated": True,

            "canonical_target_snapshots_preserved": True,

            "independent_behavior_verified": False,
        }

        return {

            "schema": "F10_GENERIC_NATIVE_REPAIR_CANDIDATE_V1",

            "status": "NATIVE_REPAIR_CANDIDATE_AVAILABLE",

            "native_status": native_status,

            "compiled_plan": compiled,

            "native_request": _plain(native_request),

            "native_proposal": _plain(proposal),

            "native_execution_result": native_result_row,

            "candidate_files": candidates,

            "candidate_count": len(candidates),

            "construction_evidence": evidence,

            "construction_evidence_sha256":
                _digest(evidence),

            "native_compiler_invoked": True,

            "native_decomposer_invoked": True,

            "native_proposal_builder_invoked": True,

            "candidate_code_executed": False,

            "independent_behavior_verified": False,

            "sandbox_behavioral_verification_required": True,

            "canonical_targets_preserved": True,

            "candidate_source_applied": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 9. DIRECT GENERIC CONSTRUCTION ENTRYPOINT
# ==================================================

def build_generic_obsidure_candidate(

    objective,

    semantic_operations,

    *,

    expected_source_hashes,

    acceptance_criteria=None,
):

    request = build_native_semantic_request(

        objective,

        semantic_operations,

        expected_source_hashes=
            expected_source_hashes,

        acceptance_criteria=
            acceptance_criteria,
    )

    if request.get("status") != (

        "NATIVE_SEMANTIC_REQUEST_AVAILABLE"
    ):

        return request

    return construct_native_repair_candidate(

        request
    )
