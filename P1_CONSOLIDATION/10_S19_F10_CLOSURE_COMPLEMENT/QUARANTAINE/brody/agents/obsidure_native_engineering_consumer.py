"""brody/agents/obsidure_native_engineering_consumer.py — Native Engineering Consumer V4.

Source: periphery/agents/obsidure_native_engineering_consumer.py

BRODY_ENGINEERING_SPEC -> BrodyDesiredState -> SemanticOperation[]
  -> NativeDelta[] -> NativePlan

No external engine. No repository mutation.
Governance: advisory_only=True, KX108_ONLY.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import PurePosixPath
from typing import Any, Optional

from brody.agents.obsidure_desired_state_bridge import (
    DesiredStateBridgeResult,
    compile_desired_state_to_native_plan,
)
from brody.agents.obsidure_plan import compile_engineering_spec_to_native_plan

CONSUMER_ID = "OBSIDURE_NATIVE_ENGINEERING_CONSUMER_V4"


@dataclass
class NativeEngineeringResult:
    status: str
    request_id: str = ""
    spec_id: str = ""
    inspected_targets: list = field(default_factory=list)
    missing_capabilities: list = field(default_factory=list)
    desired_state: Optional[dict[str, Any]] = None
    semantic_plan: Optional[dict[str, Any]] = None
    native_plan: Optional[dict[str, Any]] = None
    decision_authority: str = "KX108_ONLY"
    emits_act: bool = False
    kernel_mutation: bool = False
    memory_write: bool = False
    canonical_write: bool = False
    world_action: bool = False
    external_engine_called: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_engineering_spec(diagnosis: Any) -> Optional[dict[str, Any]]:
    """Extract BRODY_ENGINEERING_SPEC from a diagnosis/findings object."""
    for finding in list(getattr(diagnosis, "findings", []) or []):
        if not isinstance(finding, dict):
            continue
        if finding.get("type") != "BRODY_ENGINEERING_SPEC":
            continue
        spec = finding.get("spec")
        if isinstance(spec, dict):
            return spec
    return None


def _targets(spec: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for target in (spec.get("targets") or []):
        if not isinstance(target, dict):
            continue
        path = str(target.get("path", "") or "").replace("\\", "/")
        if path:
            result.append(path)
    return result


def consume_brody_engineering_spec(
    diagnosis: Any,
    repo_root: Any = None,
) -> NativeEngineeringResult:
    """Consume a BRODY_ENGINEERING_SPEC from a diagnosis and produce a NativePlan.

    Pipeline:
    1. Extract spec from diagnosis.findings (type=BRODY_ENGINEERING_SPEC)
    2. Try desired-state bridge (observe + compute delta)
    3. Fallback to coarse plan via obsidure_plan if desired-state unavailable

    Args:
        diagnosis: Object with .findings list and optional .request_id attribute.
        repo_root: Optional Path to repo root for current-source reads.

    Returns:
        NativeEngineeringResult. Never writes to repo, never emits ACT.
    """
    spec = _extract_engineering_spec(diagnosis)
    request_id = str(getattr(diagnosis, "request_id", "") or "")

    if not spec:
        return NativeEngineeringResult(
            status="INVALID_ENGINEERING_SPEC",
            request_id=request_id,
            missing_capabilities=["BRODY_ENGINEERING_SPEC_MISSING"],
        )

    inspected = _targets(spec)
    language_gaps = [
        f"TARGET_LANGUAGE_UNSUPPORTED:{path}"
        for path in inspected
        if PurePosixPath(path).suffix.lower() != ".py"
    ]

    # Try desired-state route
    desired = compile_desired_state_to_native_plan(spec, repo_root=repo_root)

    if desired.status == "NATIVE_PLAN_READY":
        desired_gaps = sorted(set(
            language_gaps + list(desired.missing_information or [])
            + list((desired.native_plan or {}).get("missing_capabilities") or [])
        ))
        return NativeEngineeringResult(
            status=(
                "NATIVE_PLAN_READY" if not desired_gaps
                else "NATIVE_PLAN_READY_CAPABILITIES_MISSING"
            ),
            request_id=request_id,
            spec_id=str(spec.get("spec_id", "") or ""),
            inspected_targets=inspected,
            missing_capabilities=desired_gaps,
            desired_state=desired.to_dict(),
            native_plan=desired.native_plan,
        )

    if desired.status == "NO_CHANGE_REQUIRED":
        return NativeEngineeringResult(
            status="NO_CHANGE_REQUIRED",
            request_id=request_id,
            spec_id=str(spec.get("spec_id", "") or ""),
            inspected_targets=inspected,
            desired_state=desired.to_dict(),
        )

    # Only the historical absence of a desired state can enter coarse planning.
    # Invalid scope, unavailable sources and failed compilation remain blocked.
    if desired.status != "NEEDS_DESIRED_STATE":
        return NativeEngineeringResult(
            status=desired.status,
            request_id=request_id,
            spec_id=str(spec.get("spec_id", "") or ""),
            inspected_targets=inspected,
            missing_capabilities=sorted(set(list(desired.missing_information or []) + language_gaps)),
            desired_state=desired.to_dict(),
        )

    native_plan = compile_engineering_spec_to_native_plan(spec)
    gaps = list(desired.missing_information or [])
    gaps.extend(language_gaps)
    gaps.extend(native_plan.missing_capabilities)

    return NativeEngineeringResult(
        status=("NATIVE_PLAN_READY_CAPABILITIES_MISSING" if native_plan.steps else desired.status),
        request_id=request_id,
        spec_id=str(spec.get("spec_id", "") or ""),
        inspected_targets=inspected,
        missing_capabilities=sorted(set(gaps)),
        desired_state=desired.to_dict(),
        native_plan=native_plan.to_dict(),
    )


def consumer_self_check() -> dict[str, Any]:
    return {
        "consumer_id": CONSUMER_ID,
        "decision_authority": "KX108_ONLY",
        "emits_act": False,
        "kernel_mutation": False,
        "memory_write": False,
        "canonical_write": False,
        "world_action": False,
        "external_engine_called": False,
        "advisory_only": True,
    }


# T07D - Native learning candidate consumption.

def consume_native_learning_candidate(
    learning_result,
    *,
    target_path,
    current_source,
    target_function=None,
):
    """Use the existing native executor to construct candidate source.

    Never execute generated Python.
    Never write the target repository.
    Syntax acceptance is not semantic certification.
    """

    import ast
    import hashlib
    import inspect

    from pathlib import PurePosixPath

    from brody.agents.obsidure_plan import NativePlanStep

    from brody.agents.obsidure_native_executor import (
        execute_native_step,
    )

    output = {
        "schema_version": "OBSIDURE_NATIVE_LEARNING_CONSUMER_V1",
        "status": "HOLD",
        "target_path": target_path,
        "native_execution": None,
        "generated_source": None,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "canonical_write": False,
        "repository_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "external_engine_called": False,
        "generated_python_executed": False,
        "semantic_equivalence_proven": False,
        "sigma_guard_pass": False,
        "auto_promotion": False,
    }

    def hold(reason):

        output["hold_reason"] = reason
        return output

    if not isinstance(learning_result, dict):

        return hold("LEARNING_RESULT_REQUIRED")

    if (
        learning_result.get("decision_authority") != "KX108_ONLY"
        or learning_result.get("advisory_only") is not True
        or learning_result.get("memory_write") is not False
        or learning_result.get("emits_act") is not False
    ):

        return hold("LEARNING_AUTHORITY_CONTRACT_INVALID")

    if str(
        learning_result.get("status", "HOLD")
    ).startswith("HOLD"):

        return hold("LEARNING_RESULT_HELD")

    native = learning_result.get("native_result")

    if native is None:
        native = learning_result

    if not isinstance(native, dict):
        return hold("NATIVE_LEARNING_RESULT_INVALID")

    if native.get("status") != "ADAPTATION_CANDIDATE":

        return hold("COMPILED_SOURCE_CANDIDATE_REQUIRED")

    if not isinstance(target_path, str):

        return hold("TARGET_PATH_REQUIRED")

    path = PurePosixPath(
        target_path.replace(chr(92), "/")
    )

    if (
        path.is_absolute()
        or ".." in path.parts
        or ":" in str(path)
        or path.suffix != ".py"
        or not path.parts
        or path.parts[0] != "brody"
    ):

        return hold("TARGET_OUTSIDE_LEARNING_SCOPE")

    protected = {
        "kernel", "kx108", "sigma",
        "governance", "authority",
        "os0", "os1", "os2", "os3", "os4",
    }

    if any(
        part.lower() in protected
        or any(
            marker in part.lower()
            for marker in ("kx108", "kernel", "sigma", "governance", "authority")
        )
        for part in path.parts
    ):

        return hold("PROTECTED_TARGET")

    if not isinstance(current_source, str):

        return hold("CURRENT_SOURCE_REQUIRED")

    def digest(value):

        return hashlib.sha256(
            value.encode("utf-8")
        ).hexdigest()

    current_hash = digest(current_source)

    if target_function is None and native.get("target_source_sha256") != current_hash:
        return hold("TARGET_SOURCE_IDENTITY_MISMATCH")
    if target_function is not None and (not isinstance(target_function, str) or not target_function.isidentifier()):
        return hold("TARGET_FUNCTION_IDENTITY_INVALID")

    candidate = native.get("candidate_source")

    if not isinstance(candidate, str) or not candidate.strip():

        return hold("CANDIDATE_SOURCE_REQUIRED")

    if (
        native.get("candidate_source_sha256")
        != digest(candidate)
    ):

        return hold("CANDIDATE_SOURCE_IDENTITY_MISMATCH")

    try:

        current_tree = ast.parse(current_source)
        candidate_tree = ast.parse(candidate)

    except SyntaxError as exc:

        output["syntax_error"] = str(exc)
        return hold("SOURCE_SYNTAX_INVALID")

    # Native MODIFY_FUNCTION expects exactly one
    # replacement definition, not an arbitrary module.

    if (
        len(candidate_tree.body) != 1
        or not isinstance(
            candidate_tree.body[0],
            (ast.FunctionDef, ast.AsyncFunctionDef),
        )
    ):

        return hold("NATIVE_FUNCTION_FRAGMENT_REQUIRED")

    definition = candidate_tree.body[0]

    matches = [
        node
        for node in current_tree.body
        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef),
        )
        and node.name == definition.name
    ]

    if len(matches) != 1:

        return hold("TARGET_DEFINITION_NOT_UNIQUE")

    # COG-10C: bind the exact function fragment before using the full module.
    if target_function is not None:
        if definition.name != target_function:
            return hold("TARGET_FUNCTION_NAME_DIVERGENCE")
        fragment = ast.get_source_segment(current_source, matches[0])
        if not fragment or digest(fragment) != native.get("target_source_sha256"):
            return hold("TARGET_FUNCTION_HASH_DIVERGENCE")
        output["target_function_sha256"] = digest(fragment)
        output["target_source_scope"] = "FUNCTION_FRAGMENT"
    else:
        output["target_source_scope"] = "FULL_MODULE"

    # Current executor replacement starts at def,
    # not at the first decorator. Preserve that boundary.

    if matches[0].decorator_list or definition.decorator_list:

        return hold("DECORATED_DEFINITION_CONTRACT_REQUIRED")

    if type(matches[0]) is not type(definition):

        return hold("FUNCTION_EXECUTION_KIND_MISMATCH")

    request_id = str(
        native.get("request_id") or ""
    )

    if not request_id:

        return hold("LEARNING_REQUEST_ID_REQUIRED")

    step_id = (
        "learning_"
        + digest(
            request_id
            + str(path)
            + current_hash
            + digest(candidate)
        )[:24]
    )

    parameters = {
        "name": definition.name,
        "source": candidate,
    }

    # Use the actual NativePlanStep constructor.
    # Do not invent missing mandatory plan fields.

    step_fields = {
        "step_id": step_id,
        "primitive": "MODIFY_FUNCTION",
        "target_path": str(path),
        "rationale": (
            "Apply source-bound native learning candidate "
            + request_id
            + " to "
            + definition.name
            + " in memory only"
        ),
        "parameters": parameters,
        "depends_on": (),
        "execution_ready": False,
    }

    signature = inspect.signature(NativePlanStep)

    try:

        signature.bind(**step_fields)

    except TypeError as exc:

        output["native_step_signature"] = str(signature)
        output["native_step_error"] = str(exc)

        return hold("NATIVE_PLAN_STEP_CONTRACT_REQUIRED")

    step = NativePlanStep(**step_fields)

    execution = execute_native_step(
        step,
        current_source,
    )

    output["native_execution"] = execution.to_dict()

    if execution.status != "PASS":

        return hold("OBSIDURE_NATIVE_EXECUTION_BLOCKED")

    generated = execution.generated_source

    try:

        generated_tree = ast.parse(generated)

    except SyntaxError as exc:

        output["syntax_error"] = str(exc)
        return hold("GENERATED_SOURCE_SYNTAX_INVALID")

    # Confirm that only the requested top-level
    # definition changed.

    expected_body = [
        definition if node is matches[0] else node
        for node in current_tree.body
    ]

    expected_tree = ast.Module(
        body=expected_body,
        type_ignores=current_tree.type_ignores,
    )

    if (
        ast.dump(expected_tree, include_attributes=False)
        != ast.dump(generated_tree, include_attributes=False)
    ):

        return hold("UNEXPECTED_NATIVE_SOURCE_DELTA")

    output.update({
        "status": "OBSIDURE_SOURCE_CANDIDATE_READY",
        "request_id": request_id,
        "step_id": step_id,
        "primitive": "MODIFY_FUNCTION",
        "target_function": definition.name,
        "original_source_sha256": current_hash,
        "generated_source": generated,
        "generated_source_sha256": digest(generated),
        "parent_lineage": learning_result.get(
            "parent_lineage", []
        ),
        "native_executor_used": True,
        "syntax_valid": True,
        "functional_validation": "NOT_EXECUTED",
    })

    return output


# T09B22_NATIVE_PLAN_EXECUTION

def execute_native_plan_candidate(
    native_plan,
    *,
    supplied_sources,
):
    """Compose existing native primitives in memory.

    No filesystem target reads or writes.
    No generated Python execution.
    No approval or sovereign decision.
    """

    import ast
    import hashlib
    import difflib
    import inspect
    import json

    from pathlib import PurePosixPath
    from copy import deepcopy

    from brody.agents.obsidure_plan import NativePlanStep

    from brody.agents.obsidure_native_executor import (
        execute_native_step,
    )

    from brody.agents.obsidure_repair_contract import (
        is_protected_repair_path,
    )

    result = {
        "schema_version": "OBSIDURE_NATIVE_PLAN_CANDIDATE_V1",
        "status": "HOLD",
        "step_results": [],
        "candidate_files": [],
        "candidate_diff": None,
        "candidate_diff_sha256": None,
        "native_plan_sha256": None,
        "functional_validation": "NOT_EXECUTED",
        "execution_authorized": False,
        "repository_write": False,
        "canonical_write": False,
        "memory_write": False,
        "kernel_mutation": False,
        "generated_python_executed": False,
        "emits_act": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "auto_promotion": False,
    }

    def hold(reason):

        result["status"] = "HOLD"
        result["hold_reason"] = reason
        result["candidate_files"] = []
        result["candidate_diff"] = None
        result["candidate_diff_sha256"] = None

        return result

    def digest(value):

        return hashlib.sha256(
            value.encode("utf-8")
        ).hexdigest()

    def normalize_target(value):

        if not isinstance(value, str) or not value:
            raise ValueError("TARGET_PATH_REQUIRED")

        normalized = value.replace(chr(92), "/")
        path = PurePosixPath(normalized)

        if (
            path.is_absolute()
            or ".." in path.parts
            or ":" in normalized
            or path.suffix.lower() != ".py"
            or not path.parts
        ):

            raise ValueError("TARGET_PATH_INVALID")

        if any(
            part.startswith(".")
            or part.endswith((" ", "."))
            for part in path.parts
        ):

            raise ValueError("TARGET_COMPONENT_INVALID")

        protected = (
            "kx108", "kernel", "sigma",
            "governance", "authority",
            "os0", "os1", "os2", "os3", "os4",
        )

        if any(
            marker in component.lower()
            for component in path.parts
            for marker in protected
        ):

            raise ValueError("PROTECTED_TARGET")

        if is_protected_repair_path(str(path)):

            raise ValueError(
                "CANONICAL_PROTECTED_TARGET"
            )

        return str(path)

    if not isinstance(native_plan, dict):

        return hold("NATIVE_PLAN_MAPPING_REQUIRED")

    if not isinstance(supplied_sources, dict):

        return hold("SUPPLIED_SOURCES_REQUIRED")

    if len(supplied_sources) > 32:

        return hold("SOURCE_COUNT_BOUND_EXCEEDED")

    steps = native_plan.get("steps")

    if (
        not isinstance(steps, (list, tuple))
        or not 1 <= len(steps) <= 64
    ):

        return hold("NATIVE_PLAN_STEPS_REQUIRED")

    try:

        encoded_plan = json.dumps(
            native_plan,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        )

        if len(encoded_plan.encode("utf-8")) > 2000000:

            return hold("PLAN_BOUND_EXCEEDED")

        result["native_plan_sha256"] = digest(
            encoded_plan
        )

        baseline = {}
        casefold_paths = set()
        total_bytes = 0

        for name, record in supplied_sources.items():

            target = normalize_target(name)

            if target.casefold() in casefold_paths:

                return hold("DUPLICATE_TARGET_IDENTITY")

            casefold_paths.add(target.casefold())

            if not isinstance(record, dict):

                return hold("SOURCE_RECORD_REQUIRED")

            if set(record) != {
                "exists", "source", "sha256"
            }:

                return hold("SOURCE_RECORD_CONTRACT_INVALID")

            exists = record["exists"]
            source = record["source"]

            if type(exists) is not bool:

                return hold("SOURCE_EXISTENCE_FLAG_REQUIRED")

            if not isinstance(source, str):

                return hold("SOURCE_TEXT_REQUIRED")

            if not exists and source:

                return hold("ABSENT_SOURCE_HAS_CONTENT")

            if digest(source) != record["sha256"]:

                return hold("SOURCE_HASH_MISMATCH")

            size = len(source.encode("utf-8"))

            total_bytes += size

            if size > 2000000 or total_bytes > 8000000:

                return hold("SOURCE_BOUND_EXCEEDED")

            if exists:

                compile(source, target, "exec")

            baseline[target] = {
                "exists": exists,
                "source": source,
                "sha256": record["sha256"],
            }

        working = deepcopy(baseline)
        pending = {}
        completed = set()
        touched = set()

        allowed = {
            "CREATE_FILE",
            "ADD_IMPORT",
            "ADD_FUNCTION",
            "ADD_CLASS",
            "MODIFY_FUNCTION",
            "MODIFY_CLASS",
            "ADD_TEST",
            "VERIFY_TESTS",
        }

        signature = inspect.signature(
            NativePlanStep
        )

        for record in steps:

            if not isinstance(record, dict):

                return hold("NATIVE_STEP_MAPPING_REQUIRED")

            step = dict(record)

            step_id = step.get("step_id")

            if (
                not isinstance(step_id, str)
                or not step_id
                or len(step_id) > 128
                or step_id in pending
            ):

                return hold("STEP_IDENTITY_INVALID")

            primitive = step.get("primitive")

            if primitive not in allowed:

                return hold(
                    "NATIVE_PRIMITIVE_UNSUPPORTED"
                )

            target = normalize_target(
                step.get("target_path")
            )

            if target not in working:

                return hold(
                    "DECLARED_TARGET_SOURCE_REQUIRED"
                )

            step["target_path"] = target

            dependencies = step.get("depends_on")

            if (
                not isinstance(
                    dependencies, (list, tuple)
                )
                or not all(
                    isinstance(v, str)
                    for v in dependencies
                )
                or step_id in dependencies
                or len(set(dependencies))
                    != len(dependencies)
            ):

                return hold("STEP_DEPENDENCIES_INVALID")

            if not isinstance(
                step.get("parameters"), dict
            ):

                return hold("STEP_PARAMETERS_REQUIRED")

            step["depends_on"] = tuple(
                dependencies
            )

            # The candidate constructor is never
            # marked authorized for canonical execution.

            step["execution_ready"] = False

            signature.bind(**step)

            pending[step_id] = step

        for step in pending.values():

            if not set(step["depends_on"]).issubset(
                pending
            ):

                return hold(
                    "UNKNOWN_STEP_DEPENDENCY"
                )

        while pending:

            ready = [
                step_id
                for step_id, step in pending.items()
                if set(
                    step["depends_on"]
                ).issubset(completed)
            ]

            if not ready:

                return hold(
                    "NATIVE_PLAN_DEPENDENCY_CYCLE"
                )

            # Preserve plan declaration order.
            step_id = ready[0]
            record = pending.pop(step_id)

            target = record["target_path"]
            primitive = record["primitive"]
            state = working[target]

            current = state["source"]

            if primitive == "VERIFY_TESTS":

                result["step_results"].append({
                    "step_id": step_id,
                    "primitive": primitive,
                    "target_path": target,
                    "status": "DEFERRED_NOT_EXECUTED",
                })

                completed.add(step_id)
                continue

            if primitive == "CREATE_FILE":

                if state["exists"]:

                    return hold(
                        "CREATE_TARGET_ALREADY_EXISTS"
                    )

            elif not state["exists"]:

                return hold(
                    "STEP_TARGET_NOT_CREATED"
                )

            if primitive in {
                "MODIFY_FUNCTION",
                "MODIFY_CLASS",
            }:

                name = record["parameters"].get("name")

                definitions = [
                    node
                    for node in ast.parse(current).body
                    if isinstance(
                        node,
                        (
                            ast.FunctionDef,
                            ast.AsyncFunctionDef,
                            ast.ClassDef,
                        ),
                    )
                    and node.name == name
                ]

                if (
                    len(definitions) != 1
                    or definitions[0].decorator_list
                ):

                    return hold(
                        "DEFINITION_REPLACEMENT_BOUNDARY"
                    )

                fragment = record[
                    "parameters"
                ].get("source")

                if not isinstance(fragment, str):

                    return hold(
                        "REPLACEMENT_FRAGMENT_REQUIRED"
                    )

                parsed = ast.parse(fragment)

                if (
                    len(parsed.body) != 1
                    or type(parsed.body[0])
                        is not type(definitions[0])
                    or parsed.body[0].decorator_list
                ):

                    return hold(
                        "DEFINITION_CONTRACT_MISMATCH"
                    )

            # Actual historical Obsidure executor.
            step = NativePlanStep(**record)

            execution = execute_native_step(
                step,
                current,
            )

            payload = execution.to_dict()

            if (
                payload.get("decision_authority")
                    != "KX108_ONLY"
                or payload.get("emits_act") is not False
                or payload.get("kernel_mutation")
                    is not False
                or payload.get("memory_write")
                    is not False
                or payload.get("canonical_write")
                    is not False
                or payload.get("world_action")
                    is not False
                or payload.get("external_engine_called")
                    is not False
            ):

                return hold(
                    "NATIVE_EXECUTOR_BOUNDARY_REJECTED"
                )

            result["step_results"].append({
                "step_id": step_id,
                "primitive": primitive,
                "target_path": target,
                "status": execution.status,
                "input_sha256": digest(current),
                "errors": list(execution.errors),
            })

            if execution.status != "PASS":

                return hold(
                    "NATIVE_STEP_BLOCKED:" + step_id
                )

            generated = execution.generated_source

            if not isinstance(generated, str):

                return hold(
                    "GENERATED_SOURCE_REQUIRED"
                )

            if len(
                generated.encode("utf-8")
            ) > 2000000:

                return hold(
                    "GENERATED_SOURCE_BOUND_EXCEEDED"
                )

            compile(
                generated,
                target,
                "exec",
            )

            working[target] = {
                "exists": True,
                "source": generated,
                "sha256": digest(generated),
            }

            result["step_results"][-1][
                "output_sha256"
            ] = digest(generated)

            completed.add(step_id)
            touched.add(target)

        candidates = []
        diffs = []

        for target in sorted(touched):

            before = baseline[target]
            after = working[target]

            if (
                before["exists"] == after["exists"]
                and before["source"] == after["source"]
            ):

                continue

            # CandidatePatchSpec V1 requires the existing Git section format.
            # Split only on LF: retain exact CRLF and non-LF Unicode characters.
            def patch_lines(source):
                parts = source.split("\n")
                return [part + "\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])

            if any(c.isspace() or c in '\"' for c in target):
                return hold("CANDIDATE_DIFF_HEADER_UNSUPPORTED")

            body = list(difflib.unified_diff(
                patch_lines(before["source"]),
                patch_lines(after["source"]),
                fromfile="a/" + target if before["exists"] else "/dev/null",
                tofile="b/" + target,
                lineterm="\n",
            ))
            if not body:
                return hold("CANDIDATE_DIFF_BODY_REQUIRED")

            # difflib leaves a final unterminated source line unterminated.
            # Git needs its explicit marker, not a joined/corrupted next line.
            body = "".join(
                line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                for line in body
            )
            patch = f"diff --git a/{target} b/{target}\n"
            if not before["exists"]:
                patch += "new file mode 100644\n"
            patch += body

            candidates.append({
                "target_path": target,
                "operation": (
                    "MODIFY"
                    if before["exists"]
                    else "CREATE"
                ),
                "original_source_sha256": (
                    before["sha256"]
                ),
                "generated_source_sha256": (
                    after["sha256"]
                ),
                "generated_source": after["source"],
                "source_identity_authenticated": False,
                "syntax_valid": True,
                "functional_validation": (
                    "NOT_EXECUTED"
                ),
            })

            diffs.append(patch)

        if not candidates:

            result["status"] = (
                "NO_SOURCE_CHANGE_REQUIRED"
            )

            return result

        candidate_diff = "".join(diffs)

        result["candidate_files"] = candidates
        result["candidate_diff"] = candidate_diff

        result["candidate_diff_sha256"] = digest(
            candidate_diff
        )

        result["completed_steps"] = len(completed)

        result["candidate_file_count"] = len(
            candidates
        )

        result["status"] = (
            "NATIVE_PLAN_SOURCE_CANDIDATE_READY"
        )

        result["required_next_stage"] = (
            "CANONICAL_CANDIDATE_PATCH_VALIDATION"
        )

        result["hold_reason"] = (
            "SOURCE_AUTHENTICATION_AND_GOVERNED_APPROVAL_REQUIRED"
        )

    except (
        ImportError,
        AttributeError,
        SyntaxError,
        ValueError,
        TypeError,
        KeyError,
        ArithmeticError,
        RecursionError,
    ) as exc:

        return hold(
            type(exc).__name__ + ":" + str(exc)
        )

    return result


# T09B221_ENGINEERING_CHAIN

def build_source_bound_engineering_candidate(
    engineering_spec,
    *,
    approved_scope,
):
    """Compile and construct a native source candidate.

    Scope declarations are not sovereign approvals.
    No generated Python execution or target write.
    """

    import hashlib
    import json
    import os
    import stat
    import tempfile

    from pathlib import Path, PurePosixPath
    from types import SimpleNamespace
    from copy import deepcopy

    from brody.agents.obsidure_repair_contract import (
        is_protected_repair_path,
    )

    output = {
        "schema_version": "OBSIDURE_SOURCE_BOUND_ENGINEERING_V1",
        "status": "HOLD",
        "engineering_result": None,
        "native_plan_candidate": None,
        "candidate_patch_spec": None,
        "governed_prepare_inputs": None,
        "source_bindings": [],
        "execution_envelope": None,
        "human_approval": None,
        "kx108_decision": None,
        "execution_authorized": False,
        "functional_validation": "NOT_EXECUTED",
        "generated_python_executed": False,
        "repository_write": False,
        "canonical_write": False,
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "auto_promotion": False,
    }

    def hold(reason):

        output["status"] = "HOLD"
        output["hold_reason"] = reason
        output["candidate_patch_spec"] = None
        output["governed_prepare_inputs"] = None

        return output

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def text_digest(text):
        return digest(text.encode("utf-8"))

    root = Path(__file__).resolve().parents[2]

    def normalize_target(value):

        if not isinstance(value, str) or not value:
            raise ValueError("TARGET_PATH_REQUIRED")

        normalized = value.replace(chr(92), "/")
        path = PurePosixPath(normalized)

        if (
            path.is_absolute()
            or ".." in path.parts
            or ":" in normalized
            or path.suffix.lower() != ".py"
            or not path.parts
        ):

            raise ValueError("TARGET_PATH_INVALID")

        if any(
            part.startswith(".")
            or part.endswith((" ", "."))
            or any(ord(c) < 32 for c in part)
            or any(c in part for c in '<>:"|?*')
            for part in path.parts
        ):

            raise ValueError("TARGET_COMPONENT_INVALID")

        protected = (
            "kx108", "kernel", "sigma",
            "governance", "authority",
            "os0", "os1", "os2", "os3", "os4",
        )

        if any(
            marker in component.lower()
            for component in path.parts
            for marker in protected
        ):

            raise ValueError("PROTECTED_TARGET")

        if is_protected_repair_path(str(path)):

            raise ValueError(
                "CANONICAL_PROTECTED_TARGET"
            )

        return str(path)

    def bind_target(relative):

        path = root / relative

        # Reject symbolic links and Windows junctions
        # along every existing component.

        current = root

        for component in PurePosixPath(relative).parts:

            current = current / component

            try:

                metadata = current.lstat()

            except FileNotFoundError:

                continue

            if (
                current.is_symlink()
                or getattr(
                    metadata,
                    "st_file_attributes",
                    0,
                ) & getattr(
                    stat,
                    "FILE_ATTRIBUTE_REPARSE_POINT",
                    1024,
                )
            ):

                raise ValueError(
                    "TARGET_LINK_NOT_ALLOWED"
                )

        resolved = path.resolve(strict=False)

        if root not in resolved.parents:

            raise ValueError("TARGET_PATH_ESCAPE")

        actual_relative = resolved.relative_to(
            root
        ).as_posix()

        if normalize_target(
            actual_relative
        ) != relative:

            raise ValueError(
                "RESOLVED_TARGET_IDENTITY_MISMATCH"
            )

        if not path.exists():

            return {
                "exists": False,
                "source": "",
                "sha256": text_digest(""),
                "raw_sha256": None,
            }

        if not path.is_file():

            raise ValueError(
                "TARGET_REGULAR_FILE_REQUIRED"
            )

        if path.stat().st_size > 2000000:

            raise ValueError(
                "TARGET_SOURCE_BOUND_EXCEEDED"
            )

        raw = path.read_bytes()

        source = raw.decode("utf-8")

        if source.startswith(chr(65279)):

            raise ValueError(
                "SOURCE_ENCODING_CONTRACT_REQUIRED"
            )

        compile(source, relative, "exec")

        return {
            "exists": True,
            "source": source,
            "sha256": text_digest(source),
            "raw_sha256": digest(raw),
        }

    try:

        if not isinstance(engineering_spec, dict):

            return hold("ENGINEERING_SPEC_REQUIRED")

        if (
            not isinstance(approved_scope, list)
            or not 1 <= len(approved_scope) <= 32
        ):

            return hold("EXPLICIT_SCOPE_REQUIRED")

        encoded_spec = json.dumps(
            engineering_spec,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if len(encoded_spec) > 2000000:

            return hold(
                "ENGINEERING_SPEC_BOUND_EXCEEDED"
            )

        output["engineering_spec_sha256"] = (
            digest(encoded_spec)
        )

        request_id = engineering_spec.get(
            "request_id"
        )

        spec_id = engineering_spec.get(
            "spec_id"
        )

        objective = engineering_spec.get(
            "objective"
        )

        if not all(
            isinstance(value, str)
            and value.strip()
            for value in (
                request_id,
                spec_id,
                objective,
            )
        ):

            return hold(
                "ENGINEERING_IDENTITY_REQUIRED"
            )

        scope = {
            normalize_target(item)
            for item in approved_scope
        }

        if (
            len(scope) != len(approved_scope)
            or len({
                item.casefold()
                for item in scope
            }) != len(scope)
        ):

            return hold(
                "DUPLICATE_SCOPE_IDENTITY"
            )

        descriptors = engineering_spec.get(
            "targets"
        )

        if (
            not isinstance(descriptors, list)
            or not 1 <= len(descriptors) <= 32
        ):

            return hold(
                "ENGINEERING_TARGETS_REQUIRED"
            )

        spec = deepcopy(engineering_spec)

        bindings = {}
        total_source_bytes = 0

        for descriptor in spec["targets"]:

            if not isinstance(descriptor, dict):

                return hold(
                    "TARGET_DESCRIPTOR_INVALID"
                )

            target = normalize_target(
                descriptor.get("path")
            )

            if target not in scope:

                return hold(
                    "TARGET_OUTSIDE_DECLARED_SCOPE"
                )

            if target in bindings:

                return hold(
                    "DUPLICATE_ENGINEERING_TARGET"
                )

            binding = bind_target(target)

            total_source_bytes += len(
                binding["source"].encode("utf-8")
            )

            if total_source_bytes > 8000000:

                return hold(
                    "TOTAL_SOURCE_BOUND_EXCEEDED"
                )

            # Existing source presence is observed
            # from the real worktree.

            descriptor["path"] = target
            descriptor["source_present"] = (
                binding["exists"]
            )

            bindings[target] = binding

            output["source_bindings"].append({
                "target_path": target,
                "exists": binding["exists"],
                "raw_sha256": binding["raw_sha256"],
                "source_sha256": binding["sha256"],
                "source_observed_locally": True,
                "read_only": True,
            })

        # Actual EngineeringSpec consumer.
        # The namespace adapts the already existing
        # diagnosis.findings contract.

        diagnosis = SimpleNamespace(
            request_id=request_id,
            findings=[
                {
                    "type": "BRODY_ENGINEERING_SPEC",
                    "spec": spec,
                }
            ],
        )

        engineering = consume_brody_engineering_spec(
            diagnosis,
            repo_root=root,
        )

        engineering_payload = engineering.to_dict()

        output["engineering_result"] = (
            engineering_payload
        )

        if (
            engineering_payload.get(
                "decision_authority"
            ) != "KX108_ONLY"
            or any(
                engineering_payload.get(key)
                    is not False
                for key in (
                    "emits_act",
                    "kernel_mutation",
                    "memory_write",
                    "canonical_write",
                    "world_action",
                    "external_engine_called",
                )
            )
        ):

            return hold(
                "ENGINEERING_BOUNDARY_REJECTED"
            )

        if engineering.status == "NO_CHANGE_REQUIRED":

            output["status"] = "NO_CHANGE_REQUIRED"

            return output

        if engineering.status != "NATIVE_PLAN_READY":

            return hold(
                "NATIVE_ENGINEERING_PLAN_HELD"
            )

        plan = engineering_payload.get("native_plan")

        if not isinstance(plan, dict):

            return hold("NATIVE_PLAN_REQUIRED")

        steps = plan.get("steps")

        if (
            not isinstance(steps, (list, tuple))
            or not steps
        ):

            return hold(
                "NATIVE_PLAN_STEPS_REQUIRED"
            )

        for step in steps:

            if not isinstance(step, dict):

                return hold(
                    "NATIVE_STEP_REQUIRED"
                )

            target = normalize_target(
                step.get("target_path")
            )

            if target not in bindings:

                return hold(
                    "PLAN_TARGET_OUTSIDE_BOUND_SCOPE"
                )

        # Recheck sources after planning.

        for target, binding in bindings.items():

            if bind_target(target) != binding:

                return hold(
                    "SOURCE_CHANGED_DURING_PLANNING"
                )

        supplied = {
            target: {
                "exists": value["exists"],
                "source": value["source"],
                "sha256": value["sha256"],
            }
            for target, value in bindings.items()
        }

        # Native multifile executor from T09B22.

        candidate = execute_native_plan_candidate(
            plan,
            supplied_sources=supplied,
        )

        output["native_plan_candidate"] = candidate

        if candidate.get("status") == (
            "NO_SOURCE_CHANGE_REQUIRED"
        ):

            output["status"] = (
                "NO_SOURCE_CHANGE_REQUIRED"
            )

            return output

        if candidate.get("status") != (
            "NATIVE_PLAN_SOURCE_CANDIDATE_READY"
        ):

            return hold(
                candidate.get("hold_reason")
                or "NATIVE_PLAN_CONSTRUCTION_HELD"
            )

        if (
            candidate.get("execution_authorized")
                is not False
            or candidate.get("repository_write")
                is not False
            or candidate.get("generated_python_executed")
                is not False
            or candidate.get("decision_authority")
                != "KX108_ONLY"
        ):

            return hold(
                "NATIVE_CANDIDATE_BOUNDARY_REJECTED"
            )

        candidate_files = candidate.get(
            "candidate_files"
        )

        if (
            not isinstance(candidate_files, list)
            or not candidate_files
        ):

            return hold("CANDIDATE_FILES_REQUIRED")

        actual_targets = set()

        for record in candidate_files:

            target = normalize_target(
                record["target_path"]
            )

            if target not in bindings:

                return hold(
                    "CANDIDATE_TARGET_OUTSIDE_SCOPE"
                )

            if target in actual_targets:

                return hold(
                    "DUPLICATE_CANDIDATE_TARGET"
                )

            actual_targets.add(target)

            before = bindings[target]

            if record["original_source_sha256"] != (
                before["sha256"]
            ):

                return hold(
                    "CANDIDATE_BASE_HASH_MISMATCH"
                )

            if text_digest(
                record["generated_source"]
            ) != record["generated_source_sha256"]:

                return hold(
                    "CANDIDATE_OUTPUT_HASH_MISMATCH"
                )

        patch = candidate.get("candidate_diff")

        if not isinstance(patch, str) or not patch:

            return hold("CANDIDATE_DIFF_REQUIRED")

        patch_raw = patch.encode("utf-8")
        patch_hash = digest(patch_raw)

        if patch_hash != candidate.get(
            "candidate_diff_sha256"
        ):

            return hold(
                "CANDIDATE_DIFF_HASH_MISMATCH"
            )

        # Existing canonical patch contract.

        from scripts.obsidia_candidate_patch_v1 import (
            load_candidate_patch_file,
            check_candidate_patch,
            bind_candidate_to_objective,
        )

        temp_root = Path(
            tempfile.gettempdir()
        ).resolve()

        if (
            temp_root == root
            or root in temp_root.parents
        ):

            return hold(
                "EXTERNAL_TEMP_ROOT_REQUIRED"
            )

        with tempfile.TemporaryDirectory(
            prefix="OBSIDURE_NATIVE_PATCH_",
            dir=temp_root,
        ) as directory:

            patch_file = (
                Path(directory) / "candidate.patch"
            )

            patch_file.write_bytes(patch_raw)

            canonical = load_candidate_patch_file(
                patch_file,
                root,
            )

            if (
                canonical.sha256 != patch_hash
                or canonical.text != patch
                or set(canonical.files)
                    != actual_targets
            ):

                return hold(
                    "CANONICAL_PATCH_BINDING_MISMATCH"
                )

            # Structural patch admissibility only.
            # No patch application or test campaign.

            applicable, message = (
                check_candidate_patch(
                    canonical,
                    root,
                )
            )

            if not applicable:

                output["patch_validation_message"] = (
                    message
                )

                return hold(
                    "CANONICAL_PATCH_NOT_APPLICABLE"
                )

            bound_objective = (
                bind_candidate_to_objective(
                    objective,
                    canonical,
                )
            )

            patch_spec = {
                "mode": canonical.mode,
                "sha256": canonical.sha256,
                "files": list(canonical.files),
                "text": canonical.text,
                "structural_admissibility": True,
                "functional_validation": (
                    "NOT_EXECUTED"
                ),
            }

        # Reject stale candidates.

        for target, binding in bindings.items():

            if bind_target(target) != binding:

                return hold(
                    "SOURCE_CHANGED_DURING_CONSTRUCTION"
                )

        output["candidate_patch_spec"] = patch_spec

        output["governed_prepare_inputs"] = {
            "requested_outcome": bound_objective,
            "operation_key": (
                "obsidure_native_"
                + patch_hash
            ),
            "candidate_patch_sha256": patch_hash,
            "candidate_patch_text": patch,
            "required_explicit_inputs": [
                "repo_root",
                "candidate_patch_path",
                "relay_store_dir",
                "runtime_root",
            ],
            "next_native_builder": (
                "scripts."
                "obsidia_jarvis_governed_prepare_builder_v0."
                "prepare_governed_candidate"
            ),
            "native_builder_invoked": False,
            "execution_authorized": False,
        }

        output["status"] = (
            "NATIVE_ENGINEERING_PATCH_READY"
        )

        output["hold_reason"] = (
            "EXPLICIT_GOVERNED_PREPARATION_REQUIRED"
        )

        output["candidate_file_count"] = len(
            actual_targets
        )

        output["source_identity_rechecked"] = True

    except (
        ImportError,
        AttributeError,
        OSError,
        UnicodeError,
        SyntaxError,
        ValueError,
        TypeError,
        KeyError,
        ArithmeticError,
        RecursionError,
    ) as exc:

        return hold(
            type(exc).__name__ + ":" + str(exc)
        )

    return output
