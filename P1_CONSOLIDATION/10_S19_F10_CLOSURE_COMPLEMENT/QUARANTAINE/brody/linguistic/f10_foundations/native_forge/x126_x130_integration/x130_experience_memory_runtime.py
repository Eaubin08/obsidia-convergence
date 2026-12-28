
from pathlib import Path
from copy import deepcopy
from dataclasses import asdict, is_dataclass
import ast
import hashlib
import json

from .. import construction

from .x129_historical_selector import (
    select_x95_native_experience,
)

from ..x90_x99_learning.x95_experience_schema import (
    GenericExperience,
    build_full_phase_a_experiences,
    check_ast_preconditions,
)

from ..x90_x99_learning.x92_x95_native_runtime import (
    transform,
)

from ..x118_x120_integration.x120_procedural_session_runtime import (
    x120_r25_r29_procedural_chain,
)


HISTORY = Path(__file__).parent / "historical_sources"

EN_TARGET = "brody/linguistic/english_grammar.py"
FR_TARGET = "brody/linguistic/french_grammar.py"

LEDGER_HASH = (
    "d0d0cab73020a2de679d5a215abb83933e24a4483749c81f5a4d3a396339b9da"
)

R25_HASH = (
    "d074f085475b3e0451416bd2bda30b0aafb7efc5cbc2a1afd05d1c2442de85f3"
)

TRACE_HASH = (
    "d761217b7c707fd0b57558854d19d0b061c5ade1a9eb3c5f91dc65bb47644741"
)

BINDINGS = {
    "EXP-X106-W2-X106-W02-026":
        "EXP-X106-OBJ-AMBIG-NUMBER",

    "EXP-X106-TEACH-W3-X106-W03-051":
        "EXP-INIT-TRAILING-DIGIT",

    "EXP-X106-W4-X106-W04-076":
        "EXP-A-EN-RELATIVE-MOOD-FILTER",

    "EXP-X106-W6-X106-W06-126":
        "EXP-A-IN-SUBJECT-PROPAGATION",
}


def _digest(value):
    return construction._digest(value)


def _sha(source):
    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,

            "decision_authority": "KX108_ONLY",

            "global_certification": "HOLD",

            "execution_authorized": False,

            "memory_write": False,

            "method_promoted": False,

            "verified_fact": False,
        }
    )


def _read(filename, expected_hash):

    raw = (
        HISTORY / filename
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != expected_hash:

        raise ValueError(
            "HISTORICAL_MEMORY_INTEGRITY_FAILURE"
        )

    return [
        json.loads(line)
        for line in raw.decode("utf-8-sig").splitlines()
        if line.strip()
    ]


def _ledger():

    rows = _read(
        "X106_EXPERIENCE_LEDGER.jsonl",
        LEDGER_HASH,
    )

    if len(rows) != 4:
        raise ValueError("X106_LEDGER_COUNT_DIVERGENCE")

    if {r["experience_id"] for r in rows} != set(BINDINGS):
        raise ValueError("X106_LEDGER_IDENTITY_DIVERGENCE")

    return rows


def _text(value, limit=65536):

    if (
        not isinstance(value, str)
        or not value
        or len(value) > limit
    ):
        raise ValueError("TEXT_FIELD_INVALID")

    return value


def _source(source):

    if (
        not isinstance(source, str)
        or not 1 <= len(source) <= 500000
    ):
        raise ValueError("SOURCE_SIZE_INVALID")

    ast.parse(source)

    return source


def _record(value):

    if isinstance(value, dict):
        return deepcopy(value)

    if is_dataclass(value):
        return asdict(value)

    if hasattr(value, "to_dict"):
        return deepcopy(value.to_dict())

    raise TypeError("EXPERIENCE_RECORD_INVALID")


# ==================================================
# 3. EXACT HISTORICAL MEMORY RELOAD
# ==================================================

def x106_historical_experience_reload(
    include_teacher=True,
):

    if type(include_teacher) is not bool:
        raise TypeError("TEACHER_FLAG_INVALID")

    rows = _ledger()

    if not include_teacher:

        rows = [
            row for row in rows
            if row["origin"] != "TEACHER_SUPPLIED"
        ]

    r25 = _read(
        "R25_GRAMMAR_METHOD_REGISTRY.jsonl",
        R25_HASH,
    )

    traces = _read(
        "R25_SELECTION_TRACES.jsonl",
        TRACE_HASH,
    )

    return _envelope(
        "X106_HISTORICAL_EXPERIENCE_RELOAD",
        {
            "status": "HISTORICAL_MEMORY_AVAILABLE",

            "experiences": rows,

            "experience_count": len(rows),

            "native_reused_count": sum(
                row["origin"] == "NATIVE_REUSED"
                for row in rows
            ),

            "teacher_supplied_count": sum(
                row["origin"] == "TEACHER_SUPPLIED"
                for row in rows
            ),

            "r25_method_registry": r25,

            "r25_selection_traces": traces,

            "ledger_sha256": LEDGER_HASH,

            "r25_registry_sha256": R25_HASH,

            "r25_trace_sha256": TRACE_HASH,

            "disk_read_executed": True,

            "historical_memory_integrity_verified": True,

            "historical_proof_reverified": False,

            "historical_selection_reexecuted": False,

            "new_experience_created": False,

            "live_fractal_memory_connected": False,
        }
    )


# ==================================================
# 4. RESTORE X106 OBJECT AMBIGUITY PRIMITIVE
# ==================================================

def _restored_obj_ambiguity(record):

    if record["experience_id"] != (
        "EXP-X106-W2-X106-W02-026"
    ):
        raise ValueError("WRONG_HISTORICAL_EXPERIENCE")

    operations = record["operations"]

    if len(operations) != 1:
        raise ValueError("X106_OPERATION_COUNT_INVALID")

    op = deepcopy(operations[0])

    expected = {
        "op_kind": "PROPAGATE_KWARG_TO_CALLEE",

        "enclosing_function": "_parse_english_single",

        "target_function": "noun_phrase_after",

        "callee": "nominal_extent",

        "kwarg": "allow_ambiguous_number",

        "value": True,
    }

    if op != expected:
        raise ValueError(
            "X106_HISTORICAL_OPERATION_DIVERGENCE"
        )

    return {

        "mechanism_id":
            "EXP-X106-OBJ-AMBIG-NUMBER",

        "observed_symptom":
            "PASSIVE_AGENT_NOMINAL_EXTENT_REJECTION",

        "first_demonstrated_cause":
            "Historical X106 operation propagates "
            "allow_ambiguous_number from "
            "noun_phrase_after to nominal_extent.",

        "preconditions": {
            "language": "en",

            "target_suffix": "english_grammar.py",

            "symptom_tokens": [
                "PASSIVE_AGENT_NOMINAL_EXTENT_REJECTION",
                "allow_ambiguous_number",
                "noun_phrase_after",
            ],
        },

        "ast_constraints": {

            "enclosing_function":
                "_parse_english_single",

            "target_function":
                "noun_phrase_after",

            "callee":
                "nominal_extent",

            "required_callee_param":
                "allow_ambiguous_number",

            "conflict_scope":
                "en:noun_phrase_after:call_kwargs",
        },

        "algorithmic_transformation": op,

        "invariants": [
            "readonly=True",
            "decision_authority=KX108_ONLY",
            "auto_apply=False",
        ],

        "refusal_conditions": [
            "callee parameter absent",
            "no call missing the parameter",
            "target domain incompatible",
        ],

        "historical_red_green_evidence":
            record["experience_id"]
            + ":"
            + record["red_verdict"]
            + "->"
            + record["green_verdict"],

        "provenance":
            "HISTORICAL_X106_NATIVE_REUSED",
    }


# ==================================================
# 5. BUILD DEDUPLICATED EXECUTABLE MEMORY
# ==================================================

def _inventory(include_teacher=True):

    if type(include_teacher) is not bool:
        raise TypeError("TEACHER_FLAG_INVALID")

    base = [
        _record(exp)
        for exp in build_full_phase_a_experiences()
    ]

    records = {
        row["mechanism_id"]: row
        for row in base
    }

    if len(records) != len(base):
        raise ValueError("X95_DUPLICATE_METHOD_ID")

    lineage = {}

    for experience in _ledger():

        identity = experience["experience_id"]

        method_id = BINDINGS[identity]

        if method_id == "EXP-X106-OBJ-AMBIG-NUMBER":

            restored = _restored_obj_ambiguity(
                experience
            )

            if (
                method_id in records
                and records[method_id] != restored
            ):
                raise ValueError(
                    "X106_RESTORED_METHOD_COLLISION"
                )

            records[method_id] = restored

        elif method_id not in records:

            raise ValueError(
                "X95_PARENT_METHOD_MISSING:"
                + method_id
            )

        operation = records[method_id][
            "algorithmic_transformation"
        ]

        if experience["operations"] != [operation]:

            raise ValueError(
                "X106_X95_OPERATION_DIVERGENCE:"
                + identity
            )

        lineage.setdefault(
            method_id, []
        ).append({
            "experience_id": identity,

            "origin": experience["origin"],

            "historical_red_verdict":
                experience["red_verdict"],

            "historical_green_verdict":
                experience["green_verdict"],

            "historical_provenance_sha256":
                experience["provenance_sha256"],

            "sigma_gate":
                experience["sigma_gate"],

            "proof_reverified": False,
        })

    if not include_teacher:

        # Conservative exclusion of methods explicitly
        # linked to a teacher-supplied X106 record.
        # This does not certify the remaining methods
        # as teacher-free in their entire history.

        records = {

            mid: record

            for mid, record in records.items()

            if not any(
                item["origin"] == "TEACHER_SUPPLIED"
                for item in lineage.get(mid, [])
            )
        }

    return [

        {
            "method": record,

            "historical_experiences":
                lineage.get(mid, []),

            "admitted": False,

            "current_applicability_verified": False,

            "autonomous_origin_certified": False,
        }

        for mid, record in records.items()
    ]


def x106_executable_experience_memory(
    include_teacher=True,
):

    records = _inventory(
        include_teacher=include_teacher
    )

    return _envelope(
        "X106_EXECUTABLE_EXPERIENCE_MEMORY",
        {
            "status": "EXECUTABLE_MEMORY_INVENTORY_AVAILABLE",

            "methods": records,

            "method_count": len(records),

            "inventory_sha256": _digest(records),

            "historical_x106_records": 4,

            "existing_x95_primitive_bindings": 3,

            "restored_x106_primitive_bindings": 1,

            "duplicate_primitive_reinstallation": False,

            "teacher_filter_enabled":
                not include_teacher,

            "full_teacher_free_lineage_certified":
                False,

            "method_execution_verified": False,

            "native_memory_written": False,
        }
    )


# ==================================================
# 6. TYPED EXPERIENCE-DRIVEN SELECTION
# ==================================================

def _select(
    request,
    source,
    include_teacher=True,
):

    if not isinstance(request, dict):
        raise TypeError("TYPED_REQUEST_REQUIRED")

    request = deepcopy(request)

    if any(
        field in request
        for field in (
            "method_id",
            "mechanism_id",
            "expected_method",
            "oracle_method_id",
        )
    ):
        raise ValueError("FORCED_METHOD_SELECTION_REJECTED")

    if request.get("domain") != "DOMAIN_PYTHON_AST_CODE":

        return {
            "status": "HOLD",

            "reason": "REFUSAL_DOMAIN_MISMATCH",

            "selected_method": None,
        }

    source = _source(source)

    targets = request.get("repo_targets")

    if targets not in (
        [EN_TARGET],
        [FR_TARGET],
    ):
        raise ValueError("TYPED_TARGET_REQUIRED")

    target = targets[0]

    language = request.get("language")

    if (
        (target == EN_TARGET and language != "en")
        or
        (target == FR_TARGET and language != "fr")
    ):
        raise ValueError("TARGET_LANGUAGE_DIVERGENCE")

    utterance = _text(
        request.get("utterance")
    )

    symptoms = request.get("symptom_tokens")

    if (
        not isinstance(symptoms, list)
        or not 1 <= len(symptoms) <= 128
        or any(
            not isinstance(item, str)
            or not item
            or len(item) > 1024
            for item in symptoms
        )
    ):
        raise ValueError("SYMPTOM_INVENTORY_INVALID")

    inventory = _inventory(
        include_teacher=include_teacher
    )

    candidates = []
    rejected = []
    bindings = {}

    for item in inventory:

        record = item["method"]

        mid = record["mechanism_id"]

        pre = record["preconditions"]

        if (
            pre.get("language") != language
            or not target.endswith(
                pre.get("target_suffix", "INVALID")
            )
        ):

            rejected.append({
                "method_id": mid,
                "reason": "DOMAIN_MISMATCH",
            })

            continue

        overlap = set(symptoms) & set(
            pre.get("symptom_tokens", [])
        )

        if not overlap:

            rejected.append({
                "method_id": mid,
                "reason": "NO_SYMPTOM_MATCH",
            })

            continue

        exp = GenericExperience(**record)

        ok, reason = check_ast_preconditions(
            exp,
            source,
        )

        if not ok:

            rejected.append({
                "method_id": mid,
                "reason": reason,
            })

            continue

        candidates.append(record)

        bindings[mid] = {

            "matched_symptoms":
                sorted(overlap),

            "historical_experiences":
                item["historical_experiences"],

            "ast_precondition_result":
                reason,
        }

    native_request = {
        "is_code_problem": True,

        "repo_targets": targets,

        "utterance": utterance,

        "symptom_tokens": symptoms,
    }

    selected, verdict, reason = (
        select_x95_native_experience(
            native_request,
            candidates,
            source,
        )
    )

    if selected is not None:

        if selected not in candidates:
            raise ValueError(
                "SELECTION_OUTSIDE_INVENTORY"
            )

    return {

        "status": (
            "EXPERIENCE_METHOD_CANDIDATE_AVAILABLE"
            if selected is not None
            else "HOLD"
        ),

        "reason": reason,

        "historical_selector_verdict": verdict,

        "target": target,

        "language": language,

        "source_sha256": _sha(source),

        "selected_method": selected,

        "selected_method_evidence": (
            bindings[selected["mechanism_id"]]
            if selected is not None
            else None
        ),

        "compatible_candidates": candidates,

        "rejected_methods": rejected,

        "candidate_count": len(candidates),

        "experience_inventory_sha256":
            _digest(inventory),

        "historical_selector_invoked": True,

        "historical_ast_preconditions_invoked": True,

        "method_id_injected": False,

        "oracle_injected": False,

        "external_teacher_called": False,

        "selection_policy":
            "HISTORICAL_FIRST_COMPATIBLE",

        "complete_contextual_optimality_verified":
            False,

        "selection_certified": False,
    }


def x130_experience_driven_selection(
    request,
    source=None,
    include_teacher=True,
):

    return _envelope(
        "X130_EXPERIENCE_DRIVEN_SELECTION",
        _select(
            request,
            source,
            include_teacher,
        ),
    )


# ==================================================
# 7. ACTUAL NATIVE CANDIDATE CONSTRUCTION
# ==================================================

def _construct(
    request,
    source,
    include_teacher=True,
):

    selection = _select(
        request,
        source,
        include_teacher,
    )

    if selection["status"] != (
        "EXPERIENCE_METHOD_CANDIDATE_AVAILABLE"
    ):

        return {
            "status": "HOLD",

            "selection": selection,

            "candidate_source": None,

            "native_transform_invoked": False,
        }

    experience = GenericExperience(
        **selection["selected_method"]
    )

    result = transform(
        source,
        selection["target"],
        experience,
    )

    if not isinstance(result, dict):
        raise TypeError("NATIVE_TRANSFORM_RESULT_INVALID")

    candidate = result.get(
        "candidate_source"
    )

    if candidate is not None:

        _source(candidate)

        compile(
            candidate,
            "<x130_experience_candidate>",
            "exec",
        )

        if _sha(candidate) != result.get("after_sha256"):
            raise ValueError(
                "CANDIDATE_SOURCE_HASH_DIVERGENCE"
            )

        if ast.dump(
            ast.parse(candidate),
            include_attributes=False,
        ) == ast.dump(
            ast.parse(source),
            include_attributes=False,
        ):

            candidate = None

    return {

        "status": (
            "EXPERIENCE_DRIVEN_CANDIDATE_AVAILABLE"
            if candidate is not None
            else "HOLD"
        ),

        "selection": selection,

        "transformation": result,

        "candidate_source": candidate,

        "source_sha256": _sha(source),

        "candidate_sha256": (
            _sha(candidate)
            if candidate is not None
            else None
        ),

        "native_transform_invoked": True,

        "historical_experience_consumed": True,

        "historical_operation_body_used": True,

        "candidate_executed": False,

        "canonical_source_written": False,

        "independent_red_green_verified": False,

        "causal_improvement_verified": False,

        "obsidure_generic_binding": "PENDING",

        "new_native_method_discovered": False,
    }


def x130_experience_driven_construction(
    request,
    source=None,
    include_teacher=True,
):

    return _envelope(
        "X130_EXPERIENCE_DRIVEN_CONSTRUCTION",
        _construct(
            request,
            source,
            include_teacher,
        ),
    )


# ==================================================
# 8. DOMAIN-SPECIFIC PROCEDURAL DISPATCH
# ==================================================

def x130_procedural_memory_dispatch(
    request,
    source=None,
    graph=None,
    passive_evidence=None,
    include_teacher=True,
):

    operation = "X130_PROCEDURAL_MEMORY_DISPATCH"

    if not isinstance(request, dict):
        raise TypeError("TYPED_REQUEST_REQUIRED")

    if any(
        field in request
        for field in (
            "method_id",
            "mechanism_id",
            "expected_method",
            "oracle_method_id",
        )
    ):
        raise ValueError("FORCED_METHOD_SELECTION_REJECTED")

    domain = request.get("domain")

    if domain == "DOMAIN_PYTHON_AST_CODE":

        if graph is not None or passive_evidence is not None:

            raise ValueError(
                "CROSS_DOMAIN_PAYLOAD_REJECTED"
            )

        result = _construct(
            request,
            source,
            include_teacher,
        )

        return _envelope(
            operation,
            {
                "status": result["status"],

                "selected_domain": domain,

                "native_lane": "X95_X106_X130",

                "native_result": result,

                "graph_transformation_invoked": False,

                "domain_conversion_invented": False,

                "normal_turn_dispatch_connected": False,
            }
        )

    if domain == "DOMAIN_LINGUISTIC_STRUCTURE":

        if source is not None:

            raise ValueError(
                "LINGUISTIC_GRAPH_TO_AST_MUTATION_REJECTED"
            )

        text = _text(
            request.get("utterance")
        )

        if request.get("language") != "fr":

            return _envelope(
                operation,
                {
                    "status": "HOLD",

                    "reason": "R25_LANGUAGE_DOMAIN_UNSUPPORTED",
                }
            )

        if graph is None or passive_evidence is None:

            return _envelope(
                operation,
                {
                    "status": "HOLD",

                    "reason": "STRUCTURAL_EVIDENCE_REQUIRED",
                }
            )

        r25_registry = _read(
            "R25_GRAMMAR_METHOD_REGISTRY.jsonl",
            R25_HASH,
        )

        result = x120_r25_r29_procedural_chain(
            text=text,
            graph=graph,
            passive_evidence=passive_evidence,
        )

        return _envelope(
            operation,
            {
                "status": "STRUCTURAL_LANE_RESULT_AVAILABLE",

                "selected_domain": domain,

                "native_lane": "R25_R26_R28_R29",

                "historical_method_registry":
                    r25_registry,

                "native_result": result,

                "native_procedural_chain_invoked": True,

                "python_ast_transformation_invoked": False,

                "method_id_injected": False,

                "independent_method_selection_certified": False,

                "normal_turn_dispatch_connected": False,
            }
        )

    return _envelope(
        operation,
        {
            "status": "HOLD",

            "reason": (
                "SURFACE_ANALYSIS_REQUIRES_NATIVE_PARSER"
                if domain == "DOMAIN_LINGUISTIC_SURFACE"
                else "DOMAIN_UNSUPPORTED"
            ),

            "python_ast_transformation_invoked": False,

            "graph_transformation_invoked": False,
        }
    )
