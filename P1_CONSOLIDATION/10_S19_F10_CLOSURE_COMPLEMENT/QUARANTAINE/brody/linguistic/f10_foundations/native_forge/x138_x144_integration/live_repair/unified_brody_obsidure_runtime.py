
"""Unified native Brody / Obsidure construction runtime.

Conversational observations remain consultative.

Explicit typed engineering contracts can be passed
to existing construction and verification organs.

No automatic repository mutation or method promotion.
"""

from copy import deepcopy
import hashlib
import json

from .generic_native_obsidure import (
    build_generic_obsidure_candidate,
    snapshot_target,
)

from .structural_semantic_diagnosis import (
    construct_reference_bound_repair,
)

from .native_repair_learning_feedback import (
    run_native_repair_feedback_cycle,
    reload_repair_feedback,
    prepare_negative_repair_experience,
)

from ..live_learning.active_procedural_experience import (
    build_executable_experience_context,
    select_procedural_experience,
    run_experience_conditioned_learning,
)

from ..live_learning.persistent_learning_lifecycle import (
    reload_learning_record,
    reconstruct_learning_lineage,
)


MAX_CONTRACT_BYTES = 2 * 1024 * 1024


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


def _boundary():

    return {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "canonical_write": False,
        "candidate_source_applied": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        **_boundary(),
    }


# ==================================================
# 3. CONVERSATIONAL LEARNING -> REPAIR HANDOFF
# ==================================================

def prepare_normal_turn_repair_context(
    learning_context,
    memory_context=None,
):

    try:

        if not isinstance(learning_context, dict):

            return _hold(
                "NORMAL_TURN_LEARNING_CONTEXT_REQUIRED"
            )

        status = learning_context.get("status")

        if status == "LEARNING_NOT_TRIGGERED":

            return {
                "status": "REPAIR_NOT_TRIGGERED",
                "reason": "NO_OBSERVED_STRUCTURAL_DIFFICULTY",
                "native_construction_invoked": False,
                **_boundary(),
            }

        if status != "TURN_LEARNING_CONTEXT_AVAILABLE":

            return _hold(
                "TURN_LEARNING_CONTEXT_NOT_AVAILABLE",
                learning_status=status,
            )

        candidate = learning_context.get(
            "learning_request_candidate"
        )

        if not isinstance(candidate, dict):

            return _hold("TURN_LEARNING_CANDIDATE_MISSING")

        candidate_body = deepcopy(candidate)

        expected = candidate_body.pop(
            "candidate_sha256",
            None,
        )

        if _digest(candidate_body) != expected:

            return _hold(
                "TURN_LEARNING_CANDIDATE_HASH_DIVERGENCE"
            )

        if candidate.get("decision_authority") != (
            "KX108_ONLY"
        ):

            return _hold("TURN_CANDIDATE_AUTHORITY_INVALID")

        if candidate.get("execution_authorized") is not False:

            return _hold("TURN_CANDIDATE_BOUNDARY_INVALID")

        methods = candidate.get(
            "historically_referenced_method_ids",
            [],
        )

        if not isinstance(methods, list):

            return _hold("REFERENCED_METHOD_LIST_INVALID")

        observations = candidate.get(
            "observations",
            [],
        )

        missing = [

            "EXPLICIT_ENGINEERING_DOMAIN",

            "CANONICAL_TARGET_PATH",

            "EXPECTED_TARGET_SOURCE_HASH",

            "REFERENCE_SOURCE_OR_SEMANTIC_OPERATIONS",

            "VALIDATED_REPAIR_CONTRACT",
        ]

        handoff = {

            "schema":
                "F10_NORMAL_TURN_REPAIR_HANDOFF_V1",

            "session_id":
                candidate.get("session_id"),

            "language":
                candidate.get("language"),

            "turn_learning_candidate_sha256":
                expected,

            "source_text_sha256":
                candidate.get("source_text_sha256"),

            "observations":
                deepcopy(observations),

            "historically_referenced_method_ids":
                deepcopy(methods[:32]),

            "historical_record_ids":
                deepcopy(
                    candidate.get(
                        "historical_record_ids",
                        [],
                    )[:64]
                ),

            "memory_context_ref":
                candidate.get("memory_context_ref"),

            "missing_typed_inputs":
                missing,

            "structural_difficulty_observed":
                True,

            "causal_diagnosis_proven":
                False,

            "engineering_repair_required":
                None,

            "native_construction_invoked":
                False,

            **_boundary(),
        }

        return {

            "status":
                "NORMAL_TURN_REPAIR_HANDOFF_AVAILABLE",

            "handoff":
                handoff,

            "handoff_sha256":
                _digest(handoff),

            "native_construction_invoked":
                False,

            "free_text_to_code_inference":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 4. VALIDATE TYPED ENGINEERING CONTRACT
# ==================================================

def build_unified_repair_contract(
    objective,
    session_id,
    construction_contract,
    *,
    method_id=None,
    turn_handoff=None,
    oracle_contract=None,
):

    try:

        if not isinstance(objective, str) or not objective:

            return _hold("REPAIR_OBJECTIVE_REQUIRED")

        if len(objective) > 16384:

            return _hold("REPAIR_OBJECTIVE_BUDGET")

        if not isinstance(session_id, str) or not session_id:

            return _hold("REPAIR_SESSION_REQUIRED")

        if method_id is not None and (
            not isinstance(method_id, str)
            or not method_id
        ):

            return _hold("METHOD_IDENTIFIER_INVALID")

        if not isinstance(construction_contract, dict):

            return _hold("CONSTRUCTION_CONTRACT_REQUIRED")

        mode = construction_contract.get("mode")

        schemas = {

            "REFERENCE_BOUND": {

                "mode",
                "target_path",
                "reference_source",
                "reference_sha256",
                "symbols",
                "expected_target_sha256",
                "reference_id",
            },

            "EXPLICIT_SEMANTIC_IR": {

                "mode",
                "semantic_operations",
                "expected_source_hashes",
                "acceptance_criteria",
            },
        }

        if mode not in schemas:

            return _hold("CONSTRUCTION_MODE_UNSUPPORTED")

        expected = schemas[mode]

        actual = set(construction_contract)

        if expected != actual:

            return _hold(

                "CONSTRUCTION_CONTRACT_FIELDS_INVALID",

                missing_fields=sorted(expected - actual),

                unexpected_fields=sorted(actual - expected),
            )

        handoff_reference = None

        if turn_handoff is not None:

            if not isinstance(turn_handoff, dict):

                return _hold("TURN_HANDOFF_INVALID")

            if turn_handoff.get("status") != (
                "NORMAL_TURN_REPAIR_HANDOFF_AVAILABLE"
            ):

                return _hold("TURN_HANDOFF_NOT_AVAILABLE")

            body = turn_handoff["handoff"]

            if _digest(body) != turn_handoff[
                "handoff_sha256"
            ]:

                return _hold("TURN_HANDOFF_HASH_INVALID")

            if body.get("session_id") != session_id:

                return _hold("TURN_SESSION_DIVERGENCE")

            handoff_reference = (
                turn_handoff["handoff_sha256"]
            )

        if oracle_contract is not None and not isinstance(
            oracle_contract,
            dict,
        ):

            return _hold("ORACLE_CONTRACT_INVALID")

        body = {

            "schema":
                "F10_UNIFIED_NATIVE_REPAIR_CONTRACT_V1",

            "objective":
                objective,

            "session_id":
                session_id,

            "method_id":
                method_id,

            "construction_contract":
                deepcopy(construction_contract),

            "turn_handoff_sha256":
                handoff_reference,

            "oracle_contract":
                deepcopy(oracle_contract),

            "independent_reference_certified":
                False,

            "automatic_application":
                False,

            **_boundary(),
        }

        if len(_encode(body)) > MAX_CONTRACT_BYTES:

            return _hold("UNIFIED_CONTRACT_BUDGET_EXCEEDED")

        return {

            "status":
                "UNIFIED_REPAIR_CONTRACT_AVAILABLE",

            "body":
                body,

            "contract_sha256":
                _digest(body),

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 5. CONSOLIDATE NATIVE STAGE RESULTS
# ==================================================

def _stage(name, result):

    if not isinstance(result, dict):

        return {

            "stage": name,

            "status": "HOLD",

            "reason": "NATIVE_MAPPING_REQUIRED",
        }

    return {

        "stage":
            name,

        "status":
            result.get("status"),

        "reason":
            result.get("reason"),

        "result_sha256":
            _digest(result),
    }


# ==================================================
# 6. UNIFIED NATIVE REPAIR CYCLE
# ==================================================

def run_unified_native_repair(
    contract,
    *,
    explicit_local_save=False,
    include_teacher=True,
):

    try:

        if type(explicit_local_save) is not bool:

            return _hold("LOCAL_SAVE_SWITCH_INVALID")

        if type(include_teacher) is not bool:

            return _hold("TEACHER_POLICY_INVALID")

        if not isinstance(contract, dict):

            return _hold("UNIFIED_CONTRACT_REQUIRED")

        if contract.get("status") != (
            "UNIFIED_REPAIR_CONTRACT_AVAILABLE"
        ):

            return _hold("UNIFIED_CONTRACT_NOT_AVAILABLE")

        body = contract["body"]

        if _digest(body) != contract["contract_sha256"]:

            return _hold("UNIFIED_CONTRACT_HASH_INVALID")

        if body.get("decision_authority") != "KX108_ONLY":

            return _hold("UNIFIED_AUTHORITY_INVALID")

        for key in (

            "execution_authorized",

            "canonical_write",

            "candidate_source_applied",

            "automatic_application",

            "method_promotion",
        ):

            if body.get(key) is not False:

                return _hold(
                    "UNIFIED_BOUNDARY_INVALID",
                    field=key,
                )

        # Revalidate the actual construction inputs.
        # Do not infer native semantic operations from chat.

        rebuilt = build_unified_repair_contract(

            body["objective"],

            body["session_id"],

            body["construction_contract"],

            method_id=body.get("method_id"),

            oracle_contract=body.get("oracle_contract"),
        )

        if rebuilt.get("status") != (
            "UNIFIED_REPAIR_CONTRACT_AVAILABLE"
        ):

            return rebuilt

        stages = []

        method_id = body.get("method_id")

        experience = build_executable_experience_context(

            method_id=method_id,

            include_teacher=include_teacher,
        )

        stages.append(
            _stage("PROCEDURAL_EXPERIENCE_CONTEXT", experience)
        )

        specification = deepcopy(
            body["construction_contract"]
        )

        mode = specification.pop("mode")

        if mode == "REFERENCE_BOUND":

            construction = (
                construct_reference_bound_repair(
                    **specification
                )
            )

        elif mode == "EXPLICIT_SEMANTIC_IR":

            construction = (
                build_generic_obsidure_candidate(

                    objective=body["objective"],

                    **specification,
                )
            )

        else:

            return _hold("UNIFIED_CONSTRUCTION_MODE_INVALID")

        stages.append(
            _stage("NATIVE_CONSTRUCTION", construction)
        )

        available = {

            "STRUCTURALLY_CONFORMING_REPAIR_CANDIDATE",

            "NATIVE_REPAIR_CANDIDATE_AVAILABLE",
        }

        if construction.get("status") not in available:

            return {

                "status":
                    "HOLD",

                "reason":
                    "NATIVE_CONSTRUCTION_NOT_AVAILABLE",

                "contract_sha256":
                    contract["contract_sha256"],

                "stages":
                    stages,

                "experience_context":
                    experience,

                "construction":
                    construction,

                "native_construction_invoked":
                    True,

                "verification_invoked":
                    False,

                **_boundary(),
            }

        # Reuse the existing feedback cycle.
        # Behavioral execution stays in the dedicated,
        # explicitly configured verification operation.

        feedback = run_native_repair_feedback_cycle(

            construction,

            session_id=body["session_id"],

            method_id=method_id,

            behavioral_execution=False,

            explicit_local_save=explicit_local_save,
        )

        stages.append(
            _stage("NATIVE_REPAIR_FEEDBACK", feedback)
        )

        verification = feedback.get(
            "verification",
            {},
        )

        if isinstance(verification, dict):

            stages.append(
                _stage("NATIVE_STATIC_VERIFICATION", verification)
            )

        static_available = (

            isinstance(verification, dict)

            and verification.get("status") == (
                "NATIVE_STATIC_VERIFICATION_AVAILABLE"
            )

            and verification.get(
                "native_static_checks_complete"
            ) is True
        )

        feedback_available = (

            feedback.get("status") == (
                "REPAIR_FEEDBACK_CYCLE_RECORDED"
            )
        )

        complete = (
            static_available
            and feedback_available
        )

        evidence = {

            "contract_sha256":
                contract["contract_sha256"],

            "stages":
                stages,

            "native_construction_sha256":
                _digest(construction),

            "native_feedback_sha256":
                _digest(feedback),

            "static_verification_reported":
                static_available,

            "feedback_record_available":
                feedback_available,

            "independent_behavior_verified":
                False,
        }

        return {

            "schema":
                "F10_UNIFIED_NATIVE_REPAIR_RESULT_V1",

            "status": (

                "UNIFIED_STATIC_REPAIR_CYCLE_RECORDED"

                if complete

                else "HOLD"
            ),

            "mode":
                mode,

            "experience_context":
                experience,

            "construction":
                construction,

            "feedback":
                feedback,

            "stages":
                stages,

            "evidence":
                evidence,

            "evidence_sha256":
                _digest(evidence),

            "native_construction_invoked":
                True,

            "native_feedback_invoked":
                True,

            "historical_method_automatically_selected":
                False,

            "historical_method_automatically_applied":
                False,

            "behavioral_execution_invoked":
                False,

            "behavioral_verification_required":
                True,

            "independent_behavior_verified":
                False,

            "native_x102_admission_performed":
                False,

            "native_x117_learning_cycle_invoked":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 7. RELOAD UNIFIED REPAIR EXPERIENCE
# ==================================================

def reload_unified_repair_context(
    method_id,
    *,
    limit=64,
    include_teacher=True,
):

    try:

        if not isinstance(method_id, str) or not method_id:

            return _hold("METHOD_IDENTIFIER_REQUIRED")

        if type(limit) is not int or not 1 <= limit <= 128:

            return _hold("RELOAD_BUDGET_INVALID")

        procedural = build_executable_experience_context(

            method_id=method_id,

            include_teacher=include_teacher,
        )

        repair_feedback = reload_repair_feedback(

            method_id,

            limit=limit,
        )

        if procedural.get("status") == "HOLD":

            return _hold(

                "PROCEDURAL_CONTEXT_RELOAD_HELD",

                procedural_context=procedural,

                repair_feedback=repair_feedback,
            )

        if repair_feedback.get("status") == "HOLD":

            return _hold(

                "REPAIR_CONTEXT_RELOAD_HELD",

                procedural_context=procedural,

                repair_feedback=repair_feedback,
            )

        context = {

            "method_id":
                method_id,

            "procedural_context":
                procedural,

            "repair_feedback":
                repair_feedback,
        }

        return {

            "status":
                "UNIFIED_REPAIR_EXPERIENCE_CONTEXT_AVAILABLE",

            "context":
                context,

            "context_sha256":
                _digest(context),

            "method_success_inferred":
                False,

            "negative_experience_automatically_admitted":
                False,

            "automatic_reuse_authorization":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )



# F10_T10_8D1_TRAJECTORY_CONSTRUCTION

def _trajectory_sha(raw):

    import hashlib

    return hashlib.sha256(raw).hexdigest()


def _trajectory_digest(value):

    import json

    return _trajectory_sha(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    )


def _trajectory_hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "canonical_write": False,
        "verified_fact": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _trajectory_repository_root():

    from pathlib import Path

    for directory in Path(__file__).resolve().parents:

        if (
            (directory / "brody").is_dir()
            and (directory / "periphery").is_dir()
        ):
            return directory

    raise RuntimeError("CANONICAL_REPOSITORY_NOT_FOUND")


def _trajectory_source_bytes(text):

    if not isinstance(text, str) or not text.strip():
        raise ValueError("TRAJECTORY_SOURCE_REQUIRED")

    raw = text.encode("utf-8")

    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("TRAJECTORY_SOURCE_BUDGET")

    return raw


def _trajectory_ast_signature(node):

    import ast

    return ast.dump(
        node,
        annotate_fields=True,
        include_attributes=False,
    )


# ==================================================
# 3. IDENTIFY ACTUAL STRUCTURAL CHANGES
# ==================================================

def resolve_trajectory_structural_delta(
    baseline_source,
    candidate_source,
):

    import ast

    try:

        _trajectory_source_bytes(baseline_source)
        _trajectory_source_bytes(candidate_source)

        before = ast.parse(baseline_source)
        after = ast.parse(candidate_source)

        compile(before, "<trajectory_baseline>", "exec")
        compile(after, "<trajectory_candidate>", "exec")

        definition_types = (
            ast.FunctionDef,
            ast.AsyncFunctionDef,
            ast.ClassDef,
        )

        def index(tree):

            definitions = {}
            remainder = []

            for node in tree.body:

                if isinstance(node, definition_types):

                    if node.name in definitions:

                        raise ValueError(
                            "DUPLICATE_TOP_LEVEL_SYMBOL"
                        )

                    definitions[node.name] = node

                else:

                    remainder.append(
                        _trajectory_ast_signature(node)
                    )

            return definitions, remainder

        base_index, base_remainder = index(before)
        next_index, next_remainder = index(after)

        removed = sorted(
            set(base_index) - set(next_index)
        )

        added = sorted(
            set(next_index) - set(base_index)
        )

        modified = []

        for name in sorted(
            set(base_index) & set(next_index)
        ):

            if _trajectory_ast_signature(
                base_index[name]
            ) != _trajectory_ast_signature(
                next_index[name]
            ):

                modified.append(name)

        symbols = sorted(set(added + modified))

        remainder_changed = (
            base_remainder != next_remainder
        )

        before_order = [
            name for name in base_index
            if name in next_index
        ]

        after_order = [
            name for name in next_index
            if name in base_index
        ]

        order_changed = before_order != after_order

        body = {
            "baseline_source_sha256":
                _trajectory_sha(
                    baseline_source.encode("utf-8")
                ),

            "candidate_source_sha256":
                _trajectory_sha(
                    candidate_source.encode("utf-8")
                ),

            "added_symbols": added,

            "modified_symbols": modified,

            "removed_symbols": removed,

            "target_symbols": symbols,

            "module_level_statements_changed":
                remainder_changed,

            "existing_symbol_order_changed":
                order_changed,

            "structural_changes_observed":
                bool(
                    symbols
                    or removed
                    or remainder_changed
                    or order_changed
                ),
        }

        # This bounded route supports reconstruction
        # of added and modified named definitions.
        # It never silently drops other changes.

        supported = (
            bool(symbols)
            and not removed
            and not remainder_changed
            and not order_changed
        )

        return {
            "status": (
                "TRAJECTORY_STRUCTURAL_DELTA_AVAILABLE"
                if supported
                else "HOLD"
            ),

            "reason": (
                None
                if supported
                else "UNSUPPORTED_OR_EMPTY_STRUCTURAL_DELTA"
            ),

            "body": body,

            "delta_sha256":
                _trajectory_digest(body),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _trajectory_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 4. BIND X117 CANDIDATE TO CANONICAL TARGET
# ==================================================

def prepare_x117_obsidure_construction(
    trajectory,
    *,
    expected_target_sha256,
):

    from pathlib import Path
    from copy import deepcopy

    try:

        if not isinstance(trajectory, dict):
            return _trajectory_hold(
                "X117_TRAJECTORY_MAPPING_REQUIRED"
            )

        if trajectory.get("status") != (
            "TRAJECTORY_CANDIDATE_AVAILABLE"
        ):
            return _trajectory_hold(
                "X117_TRAJECTORY_UNAVAILABLE"
            )

        for field in (
            "source_file_written",
            "candidate_executed",
            "functional_improvement_verified",
        ):

            if trajectory.get(field) is not False:

                return _trajectory_hold(
                    "X117_TRAJECTORY_BOUNDARY_INVALID",
                    field=field,
                )

        method_id = trajectory.get("method_id")

        if not isinstance(method_id, str) or not method_id:

            return _trajectory_hold(
                "X117_METHOD_ID_REQUIRED"
            )

        if trajectory.get("language") not in {"fr", "en"}:

            return _trajectory_hold(
                "X117_LANGUAGE_UNSUPPORTED"
            )

        target = trajectory.get("target")

        if not isinstance(target, str) or not target:

            return _trajectory_hold(
                "X117_TARGET_REQUIRED"
            )

        relative = Path(target)

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or relative.suffix != ".py"
        ):

            return _trajectory_hold(
                "X117_TARGET_PATH_INVALID"
            )

        repo = _trajectory_repository_root()

        destination = (repo / relative).resolve()

        if not destination.is_relative_to(repo):

            return _trajectory_hold(
                "X117_TARGET_OUTSIDE_REPOSITORY"
            )

        if not destination.is_file():

            return _trajectory_hold(
                "X117_CANONICAL_TARGET_MISSING"
            )

        # The existing Obsidure constructor performs
        # its own protected-target checks as well.

        baseline_raw = destination.read_bytes()

        canonical_sha = _trajectory_sha(baseline_raw)

        if canonical_sha != expected_target_sha256:

            return _trajectory_hold(
                "CANONICAL_TARGET_HASH_DIVERGENCE"
            )

        baseline = baseline_raw.decode("utf-8-sig")

        baseline_text_sha = _trajectory_sha(
            baseline.encode("utf-8")
        )

        if baseline_text_sha != trajectory.get(
            "before_sha256"
        ):

            return _trajectory_hold(
                "X117_BASELINE_SOURCE_DIVERGENCE",
                canonical_bytes_sha256=canonical_sha,
                decoded_source_sha256=baseline_text_sha,
                trajectory_before_sha256=trajectory.get(
                    "before_sha256"
                ),
            )

        candidate = trajectory.get("candidate_source")

        candidate_raw = _trajectory_source_bytes(candidate)

        candidate_sha = _trajectory_sha(candidate_raw)

        if candidate_sha != trajectory.get("after_sha256"):

            return _trajectory_hold(
                "X117_CANDIDATE_HASH_DIVERGENCE"
            )

        if candidate_sha == baseline_text_sha:

            return _trajectory_hold(
                "X117_CANDIDATE_SOURCE_UNCHANGED"
            )

        if trajectory.get("syntax_valid") is not True:

            return _trajectory_hold(
                "X117_SYNTAX_OBSERVATION_REQUIRED"
            )

        delta = resolve_trajectory_structural_delta(
            baseline,
            candidate,
        )

        if delta.get("status") != (
            "TRAJECTORY_STRUCTURAL_DELTA_AVAILABLE"
        ):

            return _trajectory_hold(
                "TRAJECTORY_DELTA_UNRESOLVED",
                structural_delta=delta,
            )

        body = {
            "method_id": method_id,

            "language": trajectory["language"],

            "target_path":
                destination.relative_to(repo).as_posix(),

            "canonical_base_bytes_sha256":
                canonical_sha,

            "baseline_source_sha256":
                baseline_text_sha,

            "candidate_source":
                candidate,

            "candidate_source_sha256":
                candidate_sha,

            "target_symbols":
                delta["body"]["target_symbols"],

            "structural_delta":
                delta,

            "trajectory_sha256":
                _trajectory_digest(trajectory),

            "historical_transformation_trace":
                deepcopy(trajectory.get("trace", [])),

            "reference_origin":
                "X117_NATIVE_TRAJECTORY_CANDIDATE",

            "reference_is_independent_oracle":
                False,

            "independent_behavior_verified":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

        return {
            "status":
                "X117_OBSIDURE_CONSTRUCTION_INPUT_AVAILABLE",

            "body": body,

            "construction_input_sha256":
                _trajectory_digest(body),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _trajectory_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 5. CONSUME ORIGINAL OBSIDURE CONSTRUCTION ENGINE
# ==================================================

def construct_obsidure_from_x117_trajectory(
    trajectory,
    *,
    expected_target_sha256,
):

    from copy import deepcopy

    from .structural_semantic_diagnosis import (
        construct_reference_bound_repair,
    )

    try:

        prepared = prepare_x117_obsidure_construction(
            trajectory,
            expected_target_sha256=expected_target_sha256,
        )

        if prepared.get("status") != (
            "X117_OBSIDURE_CONSTRUCTION_INPUT_AVAILABLE"
        ):
            return prepared

        body = prepared["body"]

        if _trajectory_digest(body) != prepared[
            "construction_input_sha256"
        ]:

            return _trajectory_hold(
                "TRAJECTORY_CONSTRUCTION_INPUT_HASH_INVALID"
            )

        repo = _trajectory_repository_root()

        target = repo / body["target_path"]

        before = _trajectory_sha(target.read_bytes())

        if before != body["canonical_base_bytes_sha256"]:

            return _trajectory_hold(
                "CANONICAL_SOURCE_CHANGED_BEFORE_CONSTRUCTION"
            )

        # Use the trajectory as a reconstruction
        # reference, never as independent proof.

        construction = construct_reference_bound_repair(

            target_path=body["target_path"],

            reference_source=body["candidate_source"],

            reference_sha256=body["candidate_source_sha256"],

            symbols=deepcopy(body["target_symbols"]),

            expected_target_sha256=before,

            reference_id=(
                "X117-TRAJECTORY-"
                + body["trajectory_sha256"][:24]
            ),
        )

        after = _trajectory_sha(target.read_bytes())

        if before != after:

            return _trajectory_hold(
                "CANONICAL_SOURCE_CHANGED_DURING_CONSTRUCTION",
                canonical_before_sha256=before,
                canonical_after_sha256=after,
            )

        available = (

            isinstance(construction, dict)

            and construction.get("status") == (
                "STRUCTURALLY_CONFORMING_REPAIR_CANDIDATE"
            )
        )

        result = {
            "method_id":
                body["method_id"],

            "target_path":
                body["target_path"],

            "trajectory_sha256":
                body["trajectory_sha256"],

            "construction_input":
                prepared,

            "obsidure_construction":
                construction,

            "obsidure_constructor_invoked":
                True,

            "structural_reconstruction_available":
                available,

            "canonical_before_sha256":
                before,

            "canonical_after_sha256":
                after,

            "canonical_target_unchanged":
                before == after,

            "trajectory_reference_independent":
                False,

            "candidate_behavior_verified":
                False,

            "learning_completed":
                False,
        }

        return {
            "status": (
                "X117_OBSIDURE_CANDIDATE_AVAILABLE"
                if available
                else "HOLD"
            ),

            "body": result,

            "candidate_sha256":
                _trajectory_digest(result),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _trajectory_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 6. CONNECT EXISTING NATIVE STATIC VERIFIER
# ==================================================

def verify_x117_obsidure_construction(
    candidate,
):

    from .native_verifier_runtime import (
        run_native_static_verification,
    )

    try:

        if candidate.get("status") != (
            "X117_OBSIDURE_CANDIDATE_AVAILABLE"
        ):

            return _trajectory_hold(
                "X117_OBSIDURE_CANDIDATE_REQUIRED"
            )

        body = candidate["body"]

        if _trajectory_digest(body) != candidate.get(
            "candidate_sha256"
        ):

            return _trajectory_hold(
                "X117_OBSIDURE_CANDIDATE_HASH_INVALID"
            )

        repo = _trajectory_repository_root()

        path = repo / body["target_path"]

        before = _trajectory_sha(path.read_bytes())

        if before != body["canonical_before_sha256"]:

            return _trajectory_hold(
                "CANONICAL_TARGET_CHANGED_BEFORE_VERIFICATION"
            )

        verification = run_native_static_verification(
            body["obsidure_construction"]
        )

        after = _trajectory_sha(path.read_bytes())

        if before != after:

            return _trajectory_hold(
                "CANONICAL_TARGET_CHANGED_DURING_VERIFICATION"
            )

        available = (

            isinstance(verification, dict)

            and verification.get("status") == (
                "NATIVE_STATIC_VERIFICATION_AVAILABLE"
            )
        )

        result = {
            "method_id":
                body["method_id"],

            "target_path":
                body["target_path"],

            "trajectory_sha256":
                body["trajectory_sha256"],

            "construction_sha256":
                candidate["candidate_sha256"],

            "native_static_verification":
                verification,

            "static_verifier_invoked":
                True,

            "static_verification_available":
                available,

            "canonical_source_unchanged":
                before == after,

            "independent_behavioral_oracle_required":
                True,

            "behavioral_execution_performed":
                False,

            "learning_completed":
                False,
        }

        return {
            "status": (
                "X117_OBSIDURE_STATIC_OBSERVATION_AVAILABLE"
                if available
                else "HOLD"
            ),

            "body": result,

            "observation_sha256":
                _trajectory_digest(result),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _trajectory_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 7. CONSUME ACTUAL GOVERNED X117 CYCLE CANDIDATES
# ==================================================

def consume_governed_cycle_trajectories(
    native_execution,
    *,
    expected_target_hashes,
    candidate_budget=4,
    static_verification=False,
):

    try:

        from ... import construction

        if type(candidate_budget) is not int:
            return _trajectory_hold("CANDIDATE_BUDGET_INVALID")

        if not 1 <= candidate_budget <= 8:
            return _trajectory_hold("CANDIDATE_BUDGET_INVALID")

        if type(static_verification) is not bool:
            return _trajectory_hold("STATIC_VERIFICATION_FLAG_INVALID")

        if not isinstance(expected_target_hashes, dict):

            return _trajectory_hold(
                "EXPLICIT_TARGET_HASH_MAPPING_REQUIRED"
            )

        if not isinstance(native_execution, dict):

            return _trajectory_hold(
                "NATIVE_LEARNING_EXECUTION_REQUIRED"
            )

        envelope = native_execution.get(
            "native_result",
            native_execution,
        )

        if not isinstance(envelope, dict):

            return _trajectory_hold(
                "X117_NATIVE_ENVELOPE_REQUIRED"
            )

        if (
            envelope.get("schema")
                != "F10_NATIVE_CONSTRUCTION_V1"

            or envelope.get("operation")
                != "X117_GOVERNED_LEARNING_CYCLE"

            or envelope.get("status")
                != "STRUCTURAL_RESULT_AVAILABLE"

            or envelope.get("decision_authority")
                != "KX108_ONLY"

            or envelope.get("execution_authorized")
                is not False

            or envelope.get("verified_fact")
                is not False

            or envelope.get("memory_write")
                is not False
        ):

            return _trajectory_hold(
                "X117_GOVERNED_CYCLE_BOUNDARY_INVALID"
            )

        payload = envelope.get("result")

        if not isinstance(payload, dict):

            return _trajectory_hold(
                "X117_CYCLE_PAYLOAD_REQUIRED"
            )

        if construction._digest(payload) != envelope.get(
            "result_sha256"
        ):

            return _trajectory_hold(
                "X117_CYCLE_PAYLOAD_HASH_INVALID"
            )

        if payload.get("status") != (
            "GOVERNED_CYCLE_PREPARED"
        ):

            return _trajectory_hold(
                "X117_GOVERNED_CYCLE_UNAVAILABLE"
            )

        candidates = payload.get("candidates")

        if not isinstance(candidates, list):

            return _trajectory_hold(
                "X117_CANDIDATE_LIST_INVALID"
            )

        if payload.get("candidate_count") != len(candidates):

            return _trajectory_hold(
                "X117_CANDIDATE_COUNT_DIVERGENCE"
            )

        results = []
        unresolved = []

        for row in candidates[:candidate_budget]:

            if not isinstance(row, dict):

                unresolved.append({
                    "reason": "X117_CANDIDATE_ROW_INVALID",
                })

                continue

            if (
                row.get("selected") is not False
                or row.get("admitted") is not False
                or row.get("sandbox_authorized") is not False
            ):

                unresolved.append({
                    "reason": "X117_CANDIDATE_BOUNDARY_INVALID",
                })

                continue

            trajectory = row.get("trajectory")

            if not isinstance(trajectory, dict):

                unresolved.append({
                    "reason": "X117_TRAJECTORY_MISSING",
                })

                continue

            review = row.get("governance_review")

            if not isinstance(review, dict):

                unresolved.append({
                    "method_id": trajectory.get("method_id"),
                    "reason": "X117_GOVERNANCE_REVIEW_MISSING",
                })

                continue

            if review.get("status") in {
                None, "HOLD", "FAIL", "ERROR", "MULTI"
            }:

                unresolved.append({
                    "method_id": trajectory.get("method_id"),
                    "reason": "X117_GOVERNANCE_REVIEW_UNRESOLVED",
                })

                continue

            target = trajectory.get("target")

            if not isinstance(target, str):
                continue

            expected = expected_target_hashes.get(target)

            if not isinstance(expected, str):

                unresolved.append({
                    "method_id": trajectory.get("method_id"),
                    "target": target,
                    "reason": "TARGET_HASH_NOT_SUPPLIED",
                })

                continue

            candidate = construct_obsidure_from_x117_trajectory(

                trajectory,

                expected_target_sha256=expected,
            )

            verification = None

            if (
                static_verification

                and candidate.get("status") == (
                    "X117_OBSIDURE_CANDIDATE_AVAILABLE"
                )
            ):

                verification = (
                    verify_x117_obsidure_construction(
                        candidate
                    )
                )

            results.append({
                "method_id":
                    trajectory.get("method_id"),

                "historical_origin":
                    row.get("historical_origin"),

                "governance_review":
                    review,

                "native_construction":
                    candidate,

                "static_verification":
                    verification,

                "candidate_applied":
                    False,

                "method_admitted":
                    False,
            })

        available_count = sum(

            row["native_construction"].get("status")
                == "X117_OBSIDURE_CANDIDATE_AVAILABLE"

            for row in results
        )

        body = {
            "governed_cycle_sha256":
                envelope["result_sha256"],

            "source_candidate_count":
                len(candidates),

            "consumed_candidate_count":
                len(results),

            "available_construction_count":
                available_count,

            "unresolved_candidates":
                unresolved,

            "candidate_results":
                results,

            "candidate_budget_truncated":
                len(candidates) > candidate_budget,

            "independent_behavioral_execution":
                False,

            "automatic_method_selection":
                False,

            "learning_completed":
                False,
        }

        return {
            "status": (
                "X117_OBSIDURE_CONSTRUCTION_BATCH_AVAILABLE"
                if available_count
                else "HOLD"
            ),

            "body":
                body,

            "batch_sha256":
                _trajectory_digest(body),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _trajectory_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )



def execute_x117_obsidure_feedback_batch(
    native_execution,
    *,
    session_id,
    expected_target_hashes,
    oracle_contracts=None,
    behavioral_execution=False,
    candidate_budget=4,
    timeout_per_case=60,
    explicit_local_save=False,
):
    """Consume native trajectories without applying candidates."""

    import ast
    from copy import deepcopy

    from .native_repair_learning_feedback import (
        run_native_repair_feedback_cycle,
    )

    try:

        if not isinstance(session_id, str) or not session_id:
            return _trajectory_hold("SESSION_ID_REQUIRED")

        if type(behavioral_execution) is not bool:
            return _trajectory_hold("BEHAVIORAL_FLAG_INVALID")

        if type(explicit_local_save) is not bool:
            return _trajectory_hold("LOCAL_SAVE_FLAG_INVALID")

        if (
            type(timeout_per_case) is not int
            or not 1 <= timeout_per_case <= 300
        ):
            return _trajectory_hold("VERIFICATION_TIMEOUT_INVALID")

        if not isinstance(native_execution, dict):
            return _trajectory_hold("NATIVE_EXECUTION_REQUIRED")

        if native_execution.get("status") != (
            "NATIVE_LEARNING_INVOCATION_RECORDED"
        ):
            return _trajectory_hold(
                "NATIVE_LEARNING_EXECUTION_UNAVAILABLE"
            )

        if not isinstance(expected_target_hashes, dict):
            return _trajectory_hold("TARGET_HASH_MAPPING_REQUIRED")

        if oracle_contracts is None:
            oracle_contracts = {}

        if not isinstance(oracle_contracts, dict):
            return _trajectory_hold("ORACLE_MAPPING_REQUIRED")

        parent_id = native_execution.get("record_id")

        persistence = native_execution.get("persistence", {})

        parent_persisted = persistence.get("status") in {

            "LEARNING_RECORD_PERSISTED",

            "LEARNING_RECORD_ALREADY_PRESENT",
        }

        if explicit_local_save and not parent_persisted:

            return _trajectory_hold(
                "PARENT_LEARNING_CYCLE_NOT_PERSISTED"
            )

        parent_ids = (
            [parent_id]
            if explicit_local_save and parent_persisted
            else []
        )

        batch = consume_governed_cycle_trajectories(

            native_execution,

            expected_target_hashes=expected_target_hashes,

            candidate_budget=candidate_budget,

            static_verification=False,
        )

        if batch.get("status") != (
            "X117_OBSIDURE_CONSTRUCTION_BATCH_AVAILABLE"
        ):
            return batch

        body = batch["body"]

        if _trajectory_digest(body) != batch["batch_sha256"]:
            return _trajectory_hold("CONSTRUCTION_BATCH_HASH_INVALID")

        results = []
        unresolved = []

        repo = _trajectory_repository_root()

        for row in body["candidate_results"]:

            wrapped = row["native_construction"]

            if wrapped.get("status") != (
                "X117_OBSIDURE_CANDIDATE_AVAILABLE"
            ):

                unresolved.append({

                    "method_id": row.get("method_id"),

                    "reason": "OBSIDURE_CONSTRUCTION_HELD",

                    "construction": wrapped,
                })

                continue

            candidate = wrapped["body"]

            if _trajectory_digest(candidate) != wrapped.get(
                "candidate_sha256"
            ):

                unresolved.append({
                    "method_id": row.get("method_id"),
                    "reason": "OBSIDURE_CANDIDATE_HASH_INVALID",
                })

                continue

            target = candidate["target_path"]

            method_id = candidate["method_id"]

            construction = candidate["obsidure_construction"]

            source = candidate[
                "construction_input"
            ]["body"]["candidate_source"]

            files = construction[
                "native_construction"
            ]["candidate_files"]

            if (
                len(files) != 1
                or files[0]["path"] != target
            ):

                unresolved.append({
                    "method_id": method_id,
                    "reason": "RECONSTRUCTION_TARGET_DIVERGENCE",
                })

                continue

            # Verify the complete module structure, not
            # just the symbols individually reconstructed.

            reference_ast = ast.dump(
                ast.parse(source),
                include_attributes=False,
            )

            reconstructed_ast = ast.dump(
                ast.parse(files[0]["full_content"]),
                include_attributes=False,
            )

            if reference_ast != reconstructed_ast:

                unresolved.append({

                    "method_id": method_id,

                    "target": target,

                    "reason":
                        "FULL_MODULE_AST_RECONSTRUCTION_DIVERGENCE",
                })

                continue

            target_path = (repo / target).resolve()

            if not target_path.is_relative_to(repo):

                return _trajectory_hold(
                    "CANONICAL_TARGET_PATH_ESCAPE"
                )

            before = _trajectory_sha(
                target_path.read_bytes()
            )

            if before != candidate["canonical_before_sha256"]:

                unresolved.append({

                    "method_id": method_id,

                    "target": target,

                    "reason": "CANONICAL_SOURCE_CHANGED",
                })

                continue

            oracle = oracle_contracts.get(target)

            if behavioral_execution:

                if not isinstance(oracle, dict):

                    unresolved.append({

                        "method_id": method_id,

                        "target": target,

                        "reason":
                            "INDEPENDENT_ORACLE_NOT_SUPPLIED",
                    })

                    continue

                if oracle.get("reference_sha256") == (
                    candidate["construction_input"]
                    ["body"]["candidate_source_sha256"]
                ):

                    unresolved.append({

                        "method_id": method_id,

                        "target": target,

                        "reason":
                            "TRAJECTORY_USED_AS_OWN_ORACLE",
                    })

                    continue

            # Consume the existing feedback cycle.
            # Its own verifier controls execution.
            # No direct execution of candidate source here.

            cycle = run_native_repair_feedback_cycle(

                construction,

                session_id=session_id,

                method_id=method_id,

                oracle_contract=oracle,

                behavioral_execution=behavioral_execution,

                timeout_per_case=timeout_per_case,

                parent_record_ids=parent_ids,

                explicit_local_save=explicit_local_save,
            )

            after = _trajectory_sha(
                target_path.read_bytes()
            )

            if before != after:

                return _trajectory_hold(

                    "CANONICAL_TARGET_MUTATED_DURING_CYCLE",

                    target=target,

                    before_sha256=before,

                    after_sha256=after,
                )

            final = cycle.get(
                "verification_feedback",
                {},
            )

            verification = cycle.get(
                "verification",
                {},
            )

            results.append({

                "method_id":
                    method_id,

                "target_path":
                    target,

                "trajectory_sha256":
                    candidate["trajectory_sha256"],

                "obsidure_candidate_sha256":
                    wrapped["candidate_sha256"],

                "construction":
                    construction,

                "full_module_ast_match":
                    True,

                "feedback_cycle":
                    cycle,

                "feedback_classification":
                    final.get("classification"),

                "feedback_record_id":
                    final.get("record_id"),

                "verification_status":
                    verification.get("status"),

                "canonical_before_sha256":
                    before,

                "canonical_after_sha256":
                    after,

                "canonical_target_unchanged":
                    before == after,

                "parent_learning_record_id":
                    parent_id,

                "parent_learning_record_persisted":
                    parent_persisted,

                "independent_reference_certified":
                    False,

                "candidate_applied":
                    False,

                "method_promotion":
                    False,
            })

        completed = [

            row

            for row in results

            if row["feedback_cycle"].get("status") == (
                "REPAIR_FEEDBACK_CYCLE_RECORDED"
            )
        ]

        result = {

            "parent_learning_record_id":
                parent_id,

            "source_cycle_sha256":
                body["governed_cycle_sha256"],

            "construction_batch_sha256":
                batch["batch_sha256"],

            "source_candidate_count":
                body["source_candidate_count"],

            "candidate_budget_truncated":
                body["candidate_budget_truncated"],

            "feedback_cycle_attempt_count":
                len(results),

            "feedback_cycle_recorded_count":
                len(completed),

            "candidate_results":
                results,

            "unresolved_candidates":

                deepcopy(
                    body["unresolved_candidates"]
                ) + unresolved,

            "behavioral_execution_requested":
                behavioral_execution,

            "behavioral_execution_observed_count":

                sum(
                    row["verification_status"] ==
                    "LOCAL_BEHAVIORAL_EXECUTION_RECORDED"
                    for row in results
                ),

            "technical_persistence_requested":
                explicit_local_save,

            "candidate_source_applied":
                False,

            "independent_learning_success_certified":
                False,

            "native_learning_completed":
                False,

            "automatic_router_revision":
                False,
        }

        return {

            "status": (

                "X117_OBSIDURE_FEEDBACK_BATCH_RECORDED"

                if completed

                else "HOLD"
            ),

            "body":
                result,

            "feedback_batch_sha256":
                _trajectory_digest(result),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "canonical_write":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _trajectory_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )



def project_x117_repair_experience_candidates(
    feedback_batch,
    case,
):

    from copy import deepcopy

    from ...x109_x117_learning import (
        x115_x117_routing_runtime as routing,
    )

    from .native_repair_learning_feedback import (
        classify_repair_verification,
    )

    try:

        if not isinstance(feedback_batch, dict):
            return _trajectory_hold("FEEDBACK_BATCH_REQUIRED")

        if feedback_batch.get("status") != (
            "X117_OBSIDURE_FEEDBACK_BATCH_RECORDED"
        ):
            return _trajectory_hold(
                "FEEDBACK_BATCH_UNAVAILABLE"
            )

        if feedback_batch.get(
            "decision_authority"
        ) != "KX108_ONLY":
            return _trajectory_hold(
                "FEEDBACK_AUTHORITY_INVALID"
            )

        for field in (
            "execution_authorized",
            "canonical_write",
            "memory_write",
            "method_promotion",
        ):

            if feedback_batch.get(field) is not False:

                return _trajectory_hold(
                    "FEEDBACK_BOUNDARY_INVALID",
                    field=field,
                )

        body = feedback_batch["body"]

        if _trajectory_digest(body) != feedback_batch.get(
            "feedback_batch_sha256"
        ):

            return _trajectory_hold(
                "FEEDBACK_BATCH_HASH_INVALID"
            )

        normalized_case = routing._case(
            deepcopy(case)
        )

        reference_hash = routing._digest(
            normalized_case
        )

        candidates = []
        environmental = []
        static_only = []
        unresolved = []

        rows = body.get("candidate_results")

        if not isinstance(rows, list):
            return _trajectory_hold(
                "FEEDBACK_RESULT_LIST_REQUIRED"
            )

        if len(rows) > 8:
            return _trajectory_hold(
                "FEEDBACK_CANDIDATE_BUDGET"
            )

        for row in rows:

            method_id = row.get("method_id")

            if not isinstance(method_id, str):

                unresolved.append({
                    "reason": "METHOD_IDENTIFIER_MISSING",
                })

                continue

            cycle = row.get("feedback_cycle")

            if not isinstance(cycle, dict):

                unresolved.append({
                    "method_id": method_id,
                    "reason": "FEEDBACK_CYCLE_MISSING",
                })

                continue

            if cycle.get("status") != (
                "REPAIR_FEEDBACK_CYCLE_RECORDED"
            ):

                environmental.append({
                    "method_id": method_id,
                    "reason": "FEEDBACK_CYCLE_UNRESOLVED",
                })

                continue

            verification = cycle.get("verification")

            construction = row.get("construction")

            if not isinstance(construction, dict):

                unresolved.append({
                    "method_id": method_id,
                    "reason": "CONSTRUCTION_MISSING",
                })

                continue

            observation = classify_repair_verification(

                construction,

                verification,
            )

            category = observation.get("classification")

            final = cycle.get(
                "verification_feedback",
                {},
            )

            if final.get("status") != (
                "REPAIR_FEEDBACK_RECORDED"
            ):

                unresolved.append({
                    "method_id": method_id,
                    "reason": "FINAL_FEEDBACK_UNAVAILABLE",
                })

                continue

            if category != final.get("classification"):

                unresolved.append({
                    "method_id": method_id,
                    "reason": "FEEDBACK_CLASSIFICATION_DIVERGENCE",
                })

                continue

            if category in {

                "CONSTRUCTION_ONLY",

                "STATIC_VERIFICATION_REPORTED",
            }:

                static_only.append({

                    "method_id": method_id,

                    "classification": category,

                    "feedback_record_id":
                        final.get("record_id"),

                    "behavioral_outcome_available":
                        False,
                })

                continue

            if category in {

                "VERIFICATION_NOT_COMPLETED",

                "REPORTED_EXECUTION_UNRESOLVED",
            }:

                environmental.append({

                    "method_id": method_id,

                    "classification": category,

                    "feedback_record_id":
                        final.get("record_id"),

                    "method_failure_inferred": False,
                })

                continue

            if observation.get("status") != (
                "REPAIR_BEHAVIORAL_OBSERVATION_AVAILABLE"
            ):

                unresolved.append({

                    "method_id": method_id,

                    "reason":
                        "BEHAVIORAL_OBSERVATION_UNAVAILABLE",
                })

                continue

            if category == "REPORTED_RED_GREEN_CORRECTION":

                proposed_outcome = True

            elif category in {

                "REPORTED_REGRESSION",

                "REPORTED_REPAIR_INCOMPLETE",
            }:

                proposed_outcome = False

            else:

                unresolved.append({

                    "method_id": method_id,

                    "classification": category,

                    "reason":
                        "NO_DECISIVE_BEHAVIORAL_OUTCOME",
                })

                continue

            if observation.get("reference_sha256") != (
                reference_hash
            ):

                unresolved.append({

                    "method_id": method_id,

                    "reason":
                        "X117_CASE_ORACLE_REFERENCE_DIVERGENCE",

                    "case_reference_sha256":
                        reference_hash,

                    "oracle_reference_sha256":
                        observation.get("reference_sha256"),
                })

                continue

            observation_hash = _trajectory_digest(
                observation
            )

            candidate = {

                "method_id":
                    method_id,

                "case":
                    deepcopy(normalized_case),

                "passed":
                    proposed_outcome,

                "cost_ms":
                    None,

                "note":
                    category,

                "reference_sha256":
                    reference_hash,

                "observation_sha256":
                    observation_hash,

                "feedback_record_id":
                    final.get("record_id"),

                "trajectory_sha256":
                    row.get("trajectory_sha256"),

                "reported_outcome_only":
                    True,

                "receipt_execution_authenticated":
                    False,

                "independent_outcome_certified":
                    False,

                "missing_revision_inputs": [

                    "EXPLICITLY_ACCEPTED_OBSERVATION",

                    "MEASURED_COST_MS",
                ],

                "automatic_revision_authorized":
                    False,
            }

            candidates.append(candidate)

        result = {

            "source_feedback_batch_sha256":
                feedback_batch["feedback_batch_sha256"],

            "case_reference_sha256":
                reference_hash,

            "revision_candidates":
                candidates,

            "revision_candidate_count":
                len(candidates),

            "reported_positive_count":

                sum(
                    row["passed"] is True
                    for row in candidates
                ),

            "reported_negative_count":

                sum(
                    row["passed"] is False
                    for row in candidates
                ),

            "static_only_observations":
                static_only,

            "environmental_observations":
                environmental,

            "unresolved_observations":
                unresolved,

            "static_success_as_behavioral_success":
                False,

            "environmental_failure_as_method_failure":
                False,

            "automatic_experience_admission":
                False,

            "automatic_router_revision":
                False,
        }

        return {

            "status": (

                "X117_REPAIR_EXPERIENCE_CANDIDATES_AVAILABLE"

                if candidates

                else "HOLD"
            ),

            "body":
                result,

            "experience_projection_sha256":
                _trajectory_digest(result),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _trajectory_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 3. MATERIALIZE EXPLICIT WORKING-STATE OBSERVATIONS
# ==================================================

def prepare_x117_revision_observations(
    projection,
    accepted_observations,
):

    import math

    from copy import deepcopy

    try:

        if projection.get("status") != (
            "X117_REPAIR_EXPERIENCE_CANDIDATES_AVAILABLE"
        ):

            return _trajectory_hold(
                "X117_EXPERIENCE_PROJECTION_REQUIRED"
            )

        body = projection["body"]

        if _trajectory_digest(body) != projection.get(
            "experience_projection_sha256"
        ):

            return _trajectory_hold(
                "EXPERIENCE_PROJECTION_HASH_INVALID"
            )

        if not isinstance(
            accepted_observations,
            list,
        ):

            return _trajectory_hold(
                "EXPLICIT_OBSERVATION_LIST_REQUIRED"
            )

        if not 1 <= len(accepted_observations) <= 8:

            return _trajectory_hold(
                "EXPLICIT_OBSERVATION_BUDGET"
            )

        candidate_index = {}

        for row in body["revision_candidates"]:

            key = (

                row["method_id"],

                row["observation_sha256"],
            )

            if key in candidate_index:

                return _trajectory_hold(
                    "AMBIGUOUS_EXPERIENCE_CANDIDATE"
                )

            candidate_index[key] = row

        observations = []
        seen = set()

        for accepted in accepted_observations:

            if not isinstance(accepted, dict):

                return _trajectory_hold(
                    "ACCEPTED_OBSERVATION_MAPPING_REQUIRED"
                )

            if accepted.get(
                "explicit_observation_acceptance"
            ) is not True:

                return _trajectory_hold(
                    "EXPLICIT_OBSERVATION_ACCEPTANCE_REQUIRED"
                )

            key = (

                accepted.get("method_id"),

                accepted.get("observation_sha256"),
            )

            candidate = candidate_index.get(key)

            if candidate is None:

                return _trajectory_hold(
                    "ACCEPTED_OBSERVATION_NOT_IN_PROJECTION"
                )

            if key in seen:

                return _trajectory_hold(
                    "DUPLICATE_ACCEPTED_OBSERVATION"
                )

            seen.add(key)

            if accepted.get("passed") is not candidate["passed"]:

                return _trajectory_hold(
                    "ACCEPTED_OUTCOME_DIVERGENCE"
                )

            cost = accepted.get("cost_ms")

            if (

                type(cost) not in {int, float}

                or not math.isfinite(cost)

                or not 0 <= cost <= 1000000000
            ):

                return _trajectory_hold(
                    "MEASURED_COST_REQUIRED"
                )

            observations.append({

                "method_id":
                    candidate["method_id"],

                "case":
                    deepcopy(candidate["case"]),

                "passed":
                    candidate["passed"],

                "cost_ms":
                    cost,

                "note":
                    candidate["note"],

                "reference_sha256":
                    candidate["reference_sha256"],

                "observation_sha256":
                    candidate["observation_sha256"],
            })

        result = {

            "observations":
                observations,

            "observation_count":
                len(observations),

            "source_projection_sha256":
                projection["experience_projection_sha256"],

            "evidence_origin":
                "CALLER_SUPPLIED",

            "cost_origin":
                "CALLER_SUPPLIED_MEASUREMENT",

            "cost_independently_verified":
                False,

            "receipt_execution_authenticated":
                False,

            "native_experience_admitted":
                False,

            "canonical_state_mutated":
                False,
        }

        return {

            "status":
                "X117_REVISION_OBSERVATIONS_AVAILABLE",

            "body":
                result,

            "observations_sha256":
                _trajectory_digest(result),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _trajectory_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
