
"""Source-bound procedural experience retrieval.

Native selectors remain responsible for method
compatibility and construction.

Historical records are consulted, not promoted.
"""

from pathlib import Path
from copy import deepcopy
from collections import Counter

import hashlib
import inspect
import json

from . import persistent_learning_lifecycle as lifecycle

from .historical_learning_import import (
    import_historical_learning,
    consult_historical_method,
)

from .governed_learning_execution import (
    run_governed_learning_cycle,
    validate_native_result,
)


HERE = Path(__file__).resolve().parent

CONTRACT_HASH = "43f4473df245a16de8ca951f0e4f44c34b5feef4ee09219cac7325857a68c858"

MAX_INPUT_BYTES = 2 * 1024 * 1024
MAX_HISTORICAL_RESULTS = 64
MAX_NEGATIVE_EXPERIENCES = 128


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


def _source_digest(source):

    if not isinstance(source, str):
        raise TypeError("SOURCE_TEXT_REQUIRED")

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _resolve(name):

    raw = (
        HERE / "ACTIVE_PROCEDURAL_EXPERIENCE_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != CONTRACT_HASH:
        raise ValueError("EXPERIENCE_BINDING_HASH_INVALID")

    bindings = json.loads(raw)["producers"]

    if name not in bindings:
        raise ValueError("UNKNOWN_EXPERIENCE_PRODUCER")

    binding = bindings[name]

    function = lifecycle.resolve_learning_producer(
        binding["path"],
        name,
    )

    actual = Path(
        inspect.getsourcefile(function)
    ).resolve()

    if hashlib.sha256(actual.read_bytes()).hexdigest() != (
        binding["sha256"]
    ):
        raise ValueError("EXPERIENCE_PRODUCER_CHANGED")

    return function


def _invoke(name, arguments):

    if not isinstance(arguments, dict):
        raise TypeError("NATIVE_ARGUMENT_MAPPING_REQUIRED")

    if len(_encode(arguments)) > MAX_INPUT_BYTES:
        raise ValueError("NATIVE_INPUT_BUDGET_EXCEEDED")

    function = _resolve(name)

    inspect.signature(function).bind(**arguments)

    result = function(**deepcopy(arguments))

    return validate_native_result(result)


def _x130_payload(envelope, operation):
    """Validate the X130 envelope and return the actual native verdict."""
    from ... import construction
    validate_native_result(envelope)
    if (envelope.get("schema") != "F10_NATIVE_CONSTRUCTION_V1"
            or envelope.get("status") != "STRUCTURAL_RESULT_AVAILABLE"
            or envelope.get("operation") != operation):
        raise ValueError("NATIVE_PROCEDURAL_ENVELOPE_INVALID")
    body = envelope.get("result")
    if not isinstance(body, dict) or construction._digest(body) != envelope.get("result_sha256"):
        raise ValueError("NATIVE_PROCEDURAL_RESULT_HASH_INVALID")
    if (body.get("decision_authority") != "KX108_ONLY" or body.get("global_certification") != "HOLD"
            or any(body.get(k) is not False for k in ("execution_authorized", "memory_write", "method_promoted", "verified_fact"))):
        raise ValueError("X130_NATIVE_RESULT_BOUNDARY_INVALID")
    return body


# ==================================================
# 3. CONSULT HISTORICAL AND EXECUTABLE MEMORY
# ==================================================

def build_executable_experience_context(
    method_id=None,
    *,
    include_teacher=True,
):

    try:

        if type(include_teacher) is not bool:
            return _hold("TEACHER_POLICY_INVALID")

        native_inventory = _invoke(
            "x106_executable_experience_memory",
            {
                "include_teacher": include_teacher,
            },
        )

        inventory_body = _x130_payload(native_inventory, "X106_EXECUTABLE_EXPERIENCE_MEMORY")
        if inventory_body.get("status") != "EXECUTABLE_MEMORY_INVENTORY_AVAILABLE":
            return _hold("NATIVE_EXECUTABLE_INVENTORY_HELD", native_executable_inventory=native_inventory)

        historical = None
        persisted = None

        if method_id is not None:

            if not isinstance(method_id, str) or not method_id:
                return _hold("METHOD_ID_INVALID")

            historical = consult_historical_method(
                method_id,
                include_teacher=include_teacher,
            )

            persisted = lifecycle.reload_method_experiences(
                method_id,
                limit=MAX_HISTORICAL_RESULTS,
            )

        return {

            "schema":
                "F10_EXECUTABLE_EXPERIENCE_CONTEXT_V1",

            "status":
                "EXECUTABLE_EXPERIENCE_CONTEXT_BUILT",

            "native_executable_inventory":
                native_inventory,

            "historical_method_context":
                historical,

            "persisted_method_inventory":
                persisted,

            "include_teacher":
                include_teacher,

            "teacher_free_lineage_certified":
                False,

            "historical_records_as_executable_methods":
                False,

            "automatic_reuse_authorization":
                False,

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

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 4. HISTORICAL NEGATIVE EXPERIENCE ALIGNMENT
# ==================================================


def _negative_record_core(record):

    if not isinstance(record, dict):
        return None

    core = record.get("core")

    if not isinstance(core, dict):
        return None

    identifier = record.get("experience_id")

    if not isinstance(identifier, str) or not identifier:
        return None

    required = {
        "mechanism_id",
        "language",
        "target",
        "source_sha256",
        "reference_sha256",
        "symptom",
    }

    if not required <= set(core):
        return None

    return core


def collect_negative_experiences(*, mechanism_id, language, target, source_sha256, reference_sha256, symptom):
    try:
        values = {'mechanism_id': mechanism_id, 'language': language, 'target': target, 'source_sha256': source_sha256, 'reference_sha256': reference_sha256, 'symptom': symptom}
        if any((not isinstance(value, str) or not value for value in values.values())):
            return _hold('NEGATIVE_CONTEXT_FIELDS_REQUIRED')
        for digest in (source_sha256, reference_sha256):
            if len(digest) != 64 or any((char not in '0123456789abcdef' for char in digest)):
                return _hold('NEGATIVE_CONTEXT_HASH_INVALID')
        inventory = import_historical_learning(explicit_local_save=False)
        if inventory.get('status') != 'HISTORICAL_IMPORT_CANDIDATES_AVAILABLE':
            return inventory
        candidate_records = []
        unresolved = []
        examined = 0
        for record in inventory['records']:
            body = record['body']
            if body['artifact_kind'] != 'NEGATIVE_EXPERIENCE':
                continue
            examined += 1
            row = body['native_payload']['historical_payload']
            required = {'mechanism_id', 'language', 'target', 'source_sha256', 'reference_sha256', 'symptom'}
            missing = sorted(required - set(_negative_record_core(row) or {}))
            if missing:
                unresolved.append({'record_id': record['record_id'], 'reason': 'HISTORICAL_NEGATIVE_SCHEMA_UNALIGNED', 'missing_fields': missing})
                continue
            differences = [name for name, value in values.items() if (_negative_record_core(row) or {}).get(name) != value]
            if differences:
                unresolved.append({'record_id': record['record_id'], 'reason': 'NEGATIVE_CONTEXT_DIFFERS', 'different_fields': differences})
                continue
            candidate_records.append(deepcopy(row))
        stored = lifecycle.reload_method_experiences(mechanism_id, limit=128)
        for record in stored.get('records', []):
            body = record['body']
            if body['artifact_kind'] != 'NEGATIVE_EXPERIENCE':
                continue
            payload = body['native_payload']
            native = payload.get('native_result')
            if not isinstance(native, dict):
                continue
            row = native.get('result')
            if not isinstance(row, dict):
                continue
            if all(((_negative_record_core(row) or {}).get(key) == value for key, value in values.items())):
                candidate_records.append(deepcopy(row))
        unique = {}
        for row in candidate_records:
            unique[_digest(row)] = row
        compatible = [unique[key] for key in sorted(unique)]
        if len(compatible) > MAX_NEGATIVE_EXPERIENCES:
            return _hold('NEGATIVE_EXPERIENCE_BUDGET_EXCEEDED')
        native_filter = _invoke('x102_negative_memory_filter', {'records': compatible, **values})
        return {'schema': 'F10_CONTEXTUAL_NEGATIVE_MEMORY_V1', 'status': 'CONTEXTUAL_NEGATIVE_MEMORY_BUILT', 'context': values, 'historical_negative_records_examined': examined, 'exact_context_candidates': compatible, 'exact_context_candidate_count': len(compatible), 'unresolved_historical_records': unresolved, 'native_negative_filter_result': native_filter, 'native_filter_invoked': True, 'negative_experience_scope_preserved': True, 'historical_failure_equivalence_invented': False, 'global_method_blacklist_created': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])


# ==================================================
# 5. SELECT THROUGH THE ACTUAL X130 ENGINE
# ==================================================

def select_procedural_experience(
    request,
    source=None,
    *,
    include_teacher=True,
):

    try:

        if not isinstance(request, dict):
            return _hold("PROCEDURAL_REQUEST_REQUIRED")

        if type(include_teacher) is not bool:
            return _hold("TEACHER_POLICY_INVALID")

        if source is not None and not isinstance(source, str):
            return _hold("SOURCE_TEXT_INVALID")

        original_request = deepcopy(request)

        result = _invoke(

            "x130_experience_driven_selection",

            {

                "request": request,

                "source": source,

                "include_teacher": include_teacher,
            },
        )

        body = _x130_payload(result, "X130_EXPERIENCE_DRIVEN_SELECTION")
        selected_id = _selected_native_method(result, "X130_EXPERIENCE_DRIVEN_SELECTION")
        if selected_id is None:
            return _hold("NATIVE_SELECTION_HELD", native_selection=result,
                         native_status=body.get("status"))

        return {

            "schema":
                "F10_PROCEDURAL_EXPERIENCE_SELECTION_V1",

            "status":
                "NATIVE_SELECTION_RESULT_AVAILABLE",

            "native_selection":
                result,

            "native_status":
                body["status"],

            "native_envelope_status":
                result["status"],

            "selected_method_id":
                selected_id,

            "request_sha256":
                _digest(original_request),

            "source_sha256":

                _source_digest(source)

                if source is not None

                else None,

            "include_teacher":
                include_teacher,

            "native_selector_invoked":
                True,

            "method_selection_invented":
                False,

            "selection_success_inferred":
                False,

            "automatic_reuse_authorization":
                False,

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

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 6. CONSTRUCT THROUGH THE ACTUAL X130 ENGINE
# ==================================================

def _selected_native_method(envelope, operation, *, construction=False):
    # Keep the existing method identity check; use the verified native body.
    result = _x130_payload(envelope, operation)
    if construction:
        if result.get("status") != "EXPERIENCE_DRIVEN_CANDIDATE_AVAILABLE":
            return None
        result = result.get("selection")
    if not isinstance(result, dict) or result.get("status") != "EXPERIENCE_METHOD_CANDIDATE_AVAILABLE":
        return None
    method = result.get("selected_method")
    if not isinstance(method, dict):
        raise ValueError("NATIVE_SELECTED_METHOD_INVALID")
    identifier = method.get("mechanism_id")
    if not isinstance(identifier, str) or not identifier:
        raise ValueError("NATIVE_SELECTED_METHOD_ID_INVALID")
    return identifier


def construct_from_procedural_experience(request, source, *, session_id, include_teacher=True, explicit_local_save=False):
    return _construct_with_procedural_lineage(
        request, source, session_id=session_id,
        include_teacher=include_teacher, explicit_local_save=explicit_local_save,
    )


def _construct_with_procedural_lineage(request, source, *, session_id, include_teacher=True, explicit_local_save=False, lineage_method_id=None):
    try:
        if not isinstance(source, str) or not source:
            return _hold('PROCEDURAL_SOURCE_REQUIRED')
        selection = select_procedural_experience(request, source, include_teacher=include_teacher)
        if selection.get('status') != 'NATIVE_SELECTION_RESULT_AVAILABLE':
            return selection
        selected_result = selection['native_selection']
        selected_id = _selected_native_method(selected_result, 'X130_EXPERIENCE_DRIVEN_SELECTION')
        if selected_id is None:
            return _hold('NATIVE_SELECTION_HELD', selection=selection)
        if lineage_method_id is not None and lineage_method_id != selected_id:
            return _hold('METHOD_CONTEXT_DIVERGENCE', selection=selection, expected_method_id=lineage_method_id, selected_method_id=selected_id)
        construction = _invoke('x130_experience_driven_construction', {'request': request, 'source': source, 'include_teacher': include_teacher})
        constructed_id = _selected_native_method(construction, 'X130_EXPERIENCE_DRIVEN_CONSTRUCTION', construction=True)
        if constructed_id is None:
            return _hold('NATIVE_CONSTRUCTION_HELD', selection=selection, native_construction=construction)
        if constructed_id != selected_id:
            return _hold('METHOD_CONTEXT_DIVERGENCE', selection=selection, native_construction=construction, expected_method_id=selected_id, selected_method_id=constructed_id)
        selected_body = _x130_payload(selected_result, "X130_EXPERIENCE_DRIVEN_SELECTION")
        construction_body = _x130_payload(construction, "X130_EXPERIENCE_DRIVEN_CONSTRUCTION")
        # X130 adds these six boundary fields to its outer result only.
        selector_core = {k: v for k, v in selected_body.items() if k not in {
            'execution_authorized', 'verified_fact', 'decision_authority',
            'global_certification', 'memory_write', 'method_promoted'}}
        if construction_body.get('selection') != selector_core:
            return _hold('NATIVE_CONSTRUCTION_SELECTION_DIVERGENCE', selection=selection, native_construction=construction)
        candidate = construction_body.get('candidate_source')
        if (not isinstance(candidate, str) or not candidate
                or construction_body.get('source_sha256') != _source_digest(source)
                or construction_body.get('candidate_sha256') != _source_digest(candidate)):
            return _hold('NATIVE_CONSTRUCTION_SOURCE_HASH_DIVERGENCE', selection=selection, native_construction=construction)
        raw = (HERE / 'ACTIVE_PROCEDURAL_EXPERIENCE_BINDINGS.json').read_bytes()
        binding = json.loads(raw)['producers']['x130_experience_driven_construction']
        payload = {'status': construction_body['status'], 'native_envelope_status': construction['status'], 'selected_method_id': constructed_id, 'native_selection': selected_result, 'native_result': construction, 'native_result_sha256': _digest(construction), 'request': deepcopy(request), 'lineage_method_id': lineage_method_id, 'source_sha256': _source_digest(source), 'include_teacher': include_teacher, 'native_producer_invoked_in_process': True, 'independent_execution_authentication': False, 'candidate_source_applied': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
        record = lifecycle.build_learning_lifecycle_record(artifact_kind='METHOD_CANDIDATE', native_payload=payload, producer_path=binding['path'], producer_function='x130_experience_driven_construction', session_id=session_id, method_id=constructed_id)
        if record.get('status') != 'LEARNING_LIFECYCLE_RECORD_AVAILABLE':
            return _hold('PROCEDURAL_RECORD_CONSTRUCTION_FAILED', selection=selection, native_construction=construction, record=record)
        persistence = {'status': 'TECHNICAL_SAVE_NOT_REQUESTED', 'technical_disk_write_performed': False}
        if explicit_local_save is True:
            persistence = lifecycle.persist_learning_record(record, explicit_local_save=True)
            if persistence.get('status') not in {'LEARNING_RECORD_PERSISTED', 'LEARNING_RECORD_ALREADY_PRESENT'}:
                return _hold('PROCEDURAL_RECORD_PERSISTENCE_FAILED', record=record, persistence=persistence)
        return {'schema': 'F10_PROCEDURAL_EXPERIENCE_CONSTRUCTION_V1', 'status': 'NATIVE_PROCEDURAL_CONSTRUCTION_RECORDED', 'native_status': construction_body['status'], 'native_envelope_status': construction['status'], 'selected_method_id': constructed_id, 'selection': selection, 'native_construction': construction, 'lifecycle_record': record, 'record_id': record['record_id'], 'persistence': persistence, 'native_constructor_invoked': True, 'native_success_inferred': False, 'candidate_source_applied': False, 'automatic_reuse_authorization': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])


# ==================================================
# 7. CONNECT NEGATIVE MEMORY TO X117 CYCLE
# ==================================================

def run_experience_conditioned_learning(state, case, source, *, session_id, negative_context, method_id=None, use_thermo=False, candidate_budget=4, parent_record_ids=None, explicit_local_save=False, experience_observations=None, expected_target_hashes=None, oracle_contracts=None, behavioral_execution=False, timeout_per_case=60, previous_feedback_projection=None, accepted_feedback_observations=None):
    _f10_procedural_lineage = resolve_method_experience_lineage(method_id, include_teacher=True) if isinstance(method_id, str) and method_id else {'status': 'HOLD', 'reason': 'METHOD_IDENTIFIER_UNAVAILABLE', 'decision_authority': 'KX108_ONLY'}
    try:
        if not isinstance(negative_context, dict):
            return _hold('NEGATIVE_CONTEXT_REQUIRED')
        expected = {'mechanism_id', 'language', 'target', 'source_sha256', 'reference_sha256', 'symptom'}
        if set(negative_context) != expected:
            return _hold('NEGATIVE_CONTEXT_SCHEMA_INVALID')
        if negative_context['source_sha256'] != _source_digest(source):
            return _hold('NEGATIVE_SOURCE_HASH_DIVERGENCE')
        if method_id is not None and negative_context['mechanism_id'] != method_id:
            return _hold('METHOD_CONTEXT_DIVERGENCE')
        if not isinstance(case, dict):
            return _hold('LEARNING_CASE_REQUIRED')
        for field in ('language', 'target'):
            if field in case and case[field] != negative_context[field]:
                return _hold('CASE_NEGATIVE_CONTEXT_DIVERGENCE', field=field)
        memory = collect_negative_experiences(**negative_context)
        if memory.get('status') != 'CONTEXTUAL_NEGATIVE_MEMORY_BUILT':
            return memory
        filtered = memory['native_negative_filter_result']
        if filtered.get('status') == 'HOLD':
            return _hold('NATIVE_NEGATIVE_FILTER_HELD', negative_memory=memory)
        filtered_memory = consume_x102_filtered_experiences(memory)
        if filtered_memory.get('status') != 'X102_FILTERED_EXPERIENCES_AVAILABLE':
            return _hold('X102_TO_X117_FILTERED_HANDOFF_UNRESOLVED', negative_memory=memory, filtered_memory=filtered_memory)
        negatives = filtered_memory['records']
        cycle = run_governed_learning_cycle(state, case, source, session_id=session_id, method_id=method_id, negative_experiences=negatives, use_thermo=use_thermo, candidate_budget=candidate_budget, parent_record_ids=parent_record_ids, explicit_local_save=explicit_local_save, experience_observations=experience_observations, expected_target_hashes=expected_target_hashes, oracle_contracts=oracle_contracts, behavioral_execution=behavioral_execution, timeout_per_case=timeout_per_case, previous_feedback_projection=previous_feedback_projection, accepted_feedback_observations=accepted_feedback_observations)
        return {'schema': 'F10_EXPERIENCE_CONDITIONED_LEARNING_V1', 'status': 'EXPERIENCE_CONDITIONED_CYCLE_RECORDED' if cycle.get('status') == 'GOVERNED_LEARNING_CYCLE_RECORDED' else 'HOLD', 'negative_memory': memory, 'governed_cycle': cycle, 'exact_negative_records_supplied': len(negatives), 'native_negative_filter_invoked': True, 'historical_failures_globally_applied': False, 'candidate_source_applied': False, 'automatic_reuse_authorization': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False, 'procedural_lineage_context': _f10_procedural_lineage, 'filtered_negative_memory': filtered_memory, 'native_negative_filter_consumed': True, 'unfiltered_negative_records_forwarded': False, 'native_learning_success_certified': False}
    except Exception as exc:
        return _hold(type(exc).__name__, detail=str(exc)[:2048])



def classify_procedural_experience_origin(record):

    """Classify declared provenance, not authenticated authorship."""

    from .persistent_learning_lifecycle import (
        validate_learning_record,
    )

    try:

        body = validate_learning_record(record)

    except Exception as exc:

        return {
            "status": "HOLD",
            "reason": type(exc).__name__,
            "origin_class": "UNKNOWN",
            "producer_authorship_authenticated": False,
            "decision_authority": "KX108_ONLY",
        }

    payload = body.get("native_payload")

    if not isinstance(payload, dict):

        return {
            "status": "HOLD",
            "reason": "NATIVE_EXPERIENCE_PAYLOAD_REQUIRED",
            "origin_class": "UNKNOWN",
            "producer_authorship_authenticated": False,
            "decision_authority": "KX108_ONLY",
        }

    provenance = {}

    for key in (
        "origin_class",
        "historical_origin_class",
        "declared_origin_class",
        "provenance",
        "historical_provenance",
        "teacher",
        "teacher_used",
        "source",
    ):

        if key in payload:

            provenance[key] = payload[key]

    native_labels = {
        "NATIVE",
        "NATIVE_DECLARED",
        "HISTORICAL_NATIVE_DECLARED",
        "DECLARED_NATIVE_REUSED",
        "DECLARED_NATIVE_DISCOVERED",
        "DECLARED_NATIVE_CONSTRUCTED",
    }

    teacher_labels = {
        "TEACHER",
        "TEACHER_ASSISTED",
        "CODEX_ASSISTED",
        "CLAUDE_ASSISTED",
        "HISTORICAL_TEACHER_DECLARED",
    }

    labels = {

        value.upper()

        for value in provenance.values()

        if isinstance(value, str)
    }

    native = bool(labels & native_labels)

    teacher = (
        bool(labels & teacher_labels)
        or any(
            label.startswith("DECLARED_TEACHER")
            for label in labels
        )
        or provenance.get("teacher_used") is True
    )

    if native and teacher:

        origin = "CONFLICTING_DECLARED_PROVENANCE"

    elif teacher:

        origin = "TEACHER_ASSISTED_DECLARED"

    elif native:

        origin = "NATIVE_DECLARED"

    else:

        origin = "UNKNOWN"

    return {

        "status":
            "PROCEDURAL_ORIGIN_OBSERVATION_AVAILABLE",

        "record_id":
            record.get("record_id"),

        "method_id":
            body.get("method_id"),

        "artifact_kind":
            body.get("artifact_kind"),

        "origin_class":
            origin,

        "observed_provenance":
            provenance,

        "producer_authorship_authenticated":
            False,

        "autonomous_discovery_certified":
            False,

        "method_promotion":
            False,

        "decision_authority":
            "KX108_ONLY",
    }



def resolve_method_experience_lineage(method_id, *, include_teacher=True):
    from .persistent_learning_lifecycle import reload_method_experiences, reload_learning_record, validate_learning_record
    if not isinstance(method_id, str) or not method_id.strip():
        return {'status': 'HOLD', 'reason': 'METHOD_IDENTIFIER_REQUIRED', 'decision_authority': 'KX108_ONLY'}
    if type(include_teacher) is not bool:
        return {'status': 'HOLD', 'reason': 'TEACHER_POLICY_INVALID', 'decision_authority': 'KX108_ONLY'}
    try:
        loaded = reload_method_experiences(method_id)
        if isinstance(loaded, list):
            records = loaded
        elif isinstance(loaded, dict):
            records = loaded.get('records')
        else:
            records = None
        if not isinstance(records, list):
            return {'status': 'HOLD', 'reason': 'METHOD_EXPERIENCE_SCHEMA_UNALIGNED', 'native_result': loaded, 'decision_authority': 'KX108_ONLY'}
        if len(records) > 1024:
            return {'status': 'HOLD', 'reason': 'METHOD_EXPERIENCE_BUDGET', 'decision_authority': 'KX108_ONLY'}
        accepted = []
        held = []
        seen = set()
        for candidate in records:
            if isinstance(candidate, str):
                candidate = reload_learning_record(candidate)
                candidate = candidate.get('record') if isinstance(candidate, dict) and candidate.get('status') == 'LEARNING_RECORD_RELOADED' else None
            if not isinstance(candidate, dict):
                held.append({'reason': 'EXPERIENCE_RECORD_INVALID'})
                continue
            identifier = candidate.get('record_id')
            try:
                body = validate_learning_record(candidate)
            except Exception as exc:
                held.append({'record_id': identifier, 'reason': type(exc).__name__})
                continue
            if body.get('method_id') != method_id:
                held.append({'record_id': identifier, 'reason': 'METHOD_IDENTITY_DIVERGENCE'})
                continue
            if identifier in seen:
                continue
            seen.add(identifier)
            origin = classify_procedural_experience_origin(candidate)
            if not include_teacher and origin.get('origin_class') != 'NATIVE_DECLARED':
                held.append({'record_id': identifier, 'reason': 'NON_NATIVE_OR_UNRESOLVED_ORIGIN', 'origin': origin})
                continue
            parent_ids = body.get('parent_record_ids', [])
            if not isinstance(parent_ids, list):
                held.append({'record_id': identifier, 'reason': 'PARENT_REFERENCE_SCHEMA'})
                continue
            unresolved_parents = []
            for parent_id in parent_ids:
                try:
                    parent = reload_learning_record(parent_id)
                    parent = parent.get('record') if isinstance(parent, dict) and parent.get('status') == 'LEARNING_RECORD_RELOADED' else None
                    validate_learning_record(parent)
                    if parent.get('record_id') != parent_id:
                        unresolved_parents.append(parent_id)
                except Exception:
                    unresolved_parents.append(parent_id)
            if unresolved_parents:
                held.append({'record_id': identifier, 'reason': 'UNRESOLVED_PERSISTED_LINEAGE', 'parent_record_ids': unresolved_parents})
                continue
            accepted.append({'record_id': identifier, 'artifact_kind': body.get('artifact_kind'), 'method_id': method_id, 'origin': origin, 'parent_record_ids': parent_ids, 'native_payload': body.get('native_payload'), 'eligible_for_consultation': True, 'automatic_execution_authorized': False, 'automatic_method_promotion': False})
        result = {'method_id': method_id, 'accepted_experiences': accepted, 'held_experiences': held, 'accepted_count': len(accepted), 'held_count': len(held), 'declared_native_only': not include_teacher, 'persisted_parent_references_checked': True, 'transitive_lineage_certified': False, 'method_correctness_certified': False, 'inventory_truncated': isinstance(loaded, dict) and loaded.get('truncated') is True, 'inventory_exhaustiveness_certified': False}
        return {'status': 'PROCEDURAL_LINEAGE_AVAILABLE' if accepted else 'HOLD', 'body': result, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
    except Exception as exc:
        return {'status': 'HOLD', 'reason': type(exc).__name__, 'detail': str(exc)[:2048], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}


_X102_SELECTED_FIELD = "exact_context_matches"


def consume_x102_filtered_experiences(memory):
    """Consume explicit X102 selections without inventing equivalence."""

    if not isinstance(memory, dict):
        return _hold("NEGATIVE_MEMORY_REQUIRED")

    if memory.get("status") != (
        "CONTEXTUAL_NEGATIVE_MEMORY_BUILT"
    ):
        return _hold("NEGATIVE_MEMORY_UNAVAILABLE")

    native = memory.get("native_negative_filter_result")

    if not isinstance(native, dict):
        return _hold("X102_NATIVE_RESULT_REQUIRED")

    if native.get("status") == "HOLD":
        return _hold("X102_NATIVE_FILTER_HELD")

    if native.get("schema") != "F10_NATIVE_CONSTRUCTION_V1":
        return _hold("X102_NATIVE_ENVELOPE_SCHEMA_INVALID")

    if native.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        return _hold("X102_NATIVE_ENVELOPE_STATUS_INVALID")

    if native.get("operation") != "X102_NEGATIVE_MEMORY_FILTER":
        return _hold("X102_NATIVE_OPERATION_INVALID")

    if native.get("decision_authority") != "KX108_ONLY":
        return _hold("X102_NATIVE_AUTHORITY_INVALID")

    for field in (
        "execution_authorized",
        "verified_fact",
        "memory_write",
    ):

        if native.get(field) is not False:
            return _hold(
                "X102_NATIVE_BOUNDARY_INVALID",
                field=field,
            )

    payload = native.get("result")

    from ... import construction

    if not isinstance(payload, dict):
        return _hold("X102_NATIVE_PAYLOAD_INVALID")

    if construction._digest(payload) != native.get(
        "result_sha256"
    ):
        return _hold("X102_NATIVE_RESULT_HASH_INVALID")

    if payload.get("status") in {
        "HOLD",
        "ERROR",
        "FAIL",
        "MULTI",
    }:
        return _hold(
            "X102_INTERNAL_FILTER_UNRESOLVED",
            native_result=native,
        )

    candidates = memory.get("exact_context_candidates")

    if not isinstance(candidates, list):
        return _hold("X102_SOURCE_CANDIDATES_INVALID")

    if any(not isinstance(row, dict) for row in candidates):
        return _hold("X102_SOURCE_RECORD_INVALID")

    # The field must be bound to the exact historical
    # producer contract at installation time.

    selected = payload.get(_X102_SELECTED_FIELD)

    if not isinstance(selected, list):
        return _hold(
            "X102_FILTERED_OUTPUT_NOT_EXPOSED",
            native_payload=payload,
        )

    source_index = {
        _digest(row): row
        for row in candidates
    }

    accepted = {}

    for row in selected:

        if not isinstance(row, dict):
            return _hold("X102_SELECTED_RECORD_INVALID")

        identity = _digest(row)

        if identity not in source_index:

            return _hold(
                "X102_FILTER_CREATED_UNBOUND_RECORD"
            )

        accepted[identity] = source_index[identity]

    records = [
        deepcopy(accepted[key])
        for key in sorted(accepted)
    ]

    return {

        "status": "X102_FILTERED_EXPERIENCES_AVAILABLE",

        "records": records,

        "record_count": len(records),

        "source_candidate_count": len(candidates),

        "filter_result_sha256":
            native["result_sha256"],

        "filtered_records_sha256":
            _digest(records),

        "unfiltered_candidates_forwarded":
            False,

        "global_blacklist_created":
            False,

        "decision_authority":
            "KX108_ONLY",

        "execution_authorized":
            False,

        "memory_write":
            False,

        "method_promotion":
            False,
    }


def build_intersession_procedural_context(
    active_session,
    *,
    method_id=None,
    include_teacher=True,
):

    import hashlib
    import json
    from copy import deepcopy

    def hold(reason, **details):

        return {
            "status": "HOLD",
            "reason": reason,
            **details,
            "decision_authority": "KX108_ONLY",
            "execution_authorized": False,
            "memory_write": False,
            "method_promotion": False,
            "knowledge_admission": False,
        }

    try:

        session_id = getattr(
            active_session, "session_id", None
        )

        if not isinstance(session_id, str) or not session_id:
            return hold("SESSION_ID_REQUIRED")

        if method_id is not None:

            if (
                not isinstance(method_id, str)
                or not method_id.strip()
                or len(method_id) > 1024
            ):
                return hold("METHOD_ID_INVALID")

        if type(include_teacher) is not bool:
            return hold("TEACHER_POLICY_INVALID")

        native = build_executable_experience_context(
            method_id=method_id,
            include_teacher=include_teacher,
        )

        if not isinstance(native, dict):
            return hold("NATIVE_CONTEXT_MAPPING_REQUIRED")

        if native.get("status") == "HOLD":
            return hold(
                "NATIVE_EXPERIENCE_CONTEXT_HELD",
                native_reason=native.get("reason"),
            )

        if not isinstance(native.get("status"), str):
            return hold("NATIVE_CONTEXT_STATUS_REQUIRED")

        if native.get("decision_authority") != "KX108_ONLY":
            return hold("PROCEDURAL_AUTHORITY_DIVERGENCE")

        forbidden = {
            "execution_authorized",
            "memory_write",
            "method_promotion",
            "knowledge_admission",
            "automatic_reuse_authorization",
        }

        stack = [native]
        visited = 0

        while stack:

            value = stack.pop()
            visited += 1

            if visited > 100000:
                return hold("PROCEDURAL_CONTEXT_BUDGET")

            if isinstance(value, dict):

                for key, child in value.items():

                    if key in forbidden and child is True:

                        return hold(
                            "PROCEDURAL_BOUNDARY_VIOLATION",
                            field=key,
                        )

                    if isinstance(child, (dict, list, tuple)):
                        stack.append(child)

            elif isinstance(value, (list, tuple)):
                stack.extend(value)

        payload = {
            "session_id": session_id,
            "method_id": method_id,
            "include_teacher": include_teacher,
            "native_experience_context": deepcopy(native),
            "native_procedural_reader_consumed": True,
            "previous_session_required": False,
            "historical_experiences_as_new_trials": False,
            "method_selected": False,
            "method_executed": False,
            "method_promoted": False,
            "decision_authority": "KX108_ONLY",
            "knowledge_admission": False,
        }

        raw = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")

        if len(raw) > 16 * 1024 * 1024:
            return hold("PROCEDURAL_CONTEXT_SIZE_LIMIT")

        return {
            "status": "INTERSESSION_PROCEDURAL_CONTEXT_AVAILABLE",
            "body": payload,
            "context_sha256": hashlib.sha256(raw).hexdigest(),
            "decision_authority": "KX108_ONLY",
            "execution_authorized": False,
            "memory_write": False,
            "method_promotion": False,
            "knowledge_admission": False,
        }

    except Exception as exc:

        return hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def consult_session_procedural_memory(
    active_session,
    *,
    method_id=None,
    include_teacher=True,
):

    from copy import deepcopy

    result = build_intersession_procedural_context(
        active_session,
        method_id=method_id,
        include_teacher=include_teacher,
    )

    active_session.f10_procedural_context = (
        deepcopy(result)
        if result.get("status") == (
            "INTERSESSION_PROCEDURAL_CONTEXT_AVAILABLE"
        )
        else None
    )

    active_session.f10_procedural_context_receipt = {
        "status": result.get("status"),
        "reason": result.get("reason"),
        "context_sha256": result.get("context_sha256"),
        "method_id": method_id,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "method_promotion": False,
    }

    return result



def _session_procedural_hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "method_promotion": False,
        "knowledge_admission": False,
    }


def _bind_session_procedural_method(
    active_session,
    method_id,
    *,
    include_teacher=True,
):

    import hashlib
    import json
    from copy import deepcopy

    if not isinstance(method_id, str) or not method_id.strip():
        return _session_procedural_hold(
            "EXPLICIT_METHOD_ID_REQUIRED"
        )

    if type(include_teacher) is not bool:
        return _session_procedural_hold(
            "TEACHER_POLICY_INVALID"
        )

    result = consult_session_procedural_memory(
        active_session,
        method_id=method_id,
        include_teacher=include_teacher,
    )

    if result.get("status") != (
        "INTERSESSION_PROCEDURAL_CONTEXT_AVAILABLE"
    ):
        return result

    body = result["body"]

    raw = json.dumps(
        body,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")

    if hashlib.sha256(raw).hexdigest() != (
        result["context_sha256"]
    ):
        return _session_procedural_hold(
            "PROCEDURAL_CONTEXT_HASH_INVALID"
        )

    if body.get("session_id") != active_session.session_id:
        return _session_procedural_hold(
            "PROCEDURAL_SESSION_ID_DIVERGENCE"
        )

    if body.get("method_id") != method_id:
        return _session_procedural_hold(
            "PROCEDURAL_METHOD_ID_DIVERGENCE"
        )

    if body.get("include_teacher") is not include_teacher:
        return _session_procedural_hold(
            "PROCEDURAL_TEACHER_POLICY_DIVERGENCE"
        )

    native = body.get("native_experience_context")

    if not isinstance(native, dict):
        return _session_procedural_hold(
            "NATIVE_EXPERIENCE_CONTEXT_REQUIRED"
        )

    if native.get("status") != (
        "EXECUTABLE_EXPERIENCE_CONTEXT_BUILT"
    ):
        return _session_procedural_hold(
            "NATIVE_EXPERIENCE_CONTEXT_NOT_BUILT"
        )

    inventory = native.get("native_executable_inventory")

    if not isinstance(inventory, dict):
        return _session_procedural_hold(
            "EXECUTABLE_INVENTORY_REQUIRED"
        )

    if inventory.get("status") == "HOLD":
        return _session_procedural_hold(
            "NATIVE_EXECUTABLE_INVENTORY_HELD"
        )

    persisted = native.get("persisted_method_inventory")
    historical = native.get("historical_method_context")

    if not isinstance(persisted, dict):
        return _session_procedural_hold(
            "PERSISTED_METHOD_CONTEXT_REQUIRED"
        )

    if not isinstance(historical, dict):
        return _session_procedural_hold(
            "HISTORICAL_METHOD_CONTEXT_REQUIRED"
        )

    if persisted.get("status") not in {
        "METHOD_EXPERIENCES_AVAILABLE",
        "METHOD_EXPERIENCES_NOT_FOUND",
    }:
        return _session_procedural_hold(
            "PERSISTED_METHOD_INVENTORY_HELD"
        )

    if historical.get("status") not in {
        "HISTORICAL_METHOD_CONTEXT_AVAILABLE",
        "HISTORICAL_METHOD_NOT_FOUND",
    }:
        return _session_procedural_hold(
            "HISTORICAL_METHOD_INVENTORY_HELD"
        )

    return deepcopy(result)


# ==================================================
# 4. VALIDATE PERSISTED PARENT EXPERIENCE REFERENCES
# ==================================================

def validate_session_learning_parents(
    method_id,
    parent_record_ids=None,
):

    try:

        if parent_record_ids is None:
            parent_record_ids = []

        if not isinstance(parent_record_ids, (list, tuple)):
            return _session_procedural_hold(
                "PARENT_RECORD_LIST_REQUIRED"
            )

        if len(parent_record_ids) > 64:
            return _session_procedural_hold(
                "PARENT_RECORD_BUDGET"
            )

        identifiers = []

        for record_id in parent_record_ids:

            if (
                not isinstance(record_id, str)
                or len(record_id) != 64
                or any(c not in "0123456789abcdef" for c in record_id)
            ):
                return _session_procedural_hold(
                    "PARENT_RECORD_ID_INVALID"
                )

            if record_id not in identifiers:
                identifiers.append(record_id)

        lineage_receipts = []

        for record_id in identifiers:

            loaded = lifecycle.reload_learning_record(
                record_id
            )

            if loaded.get("status") != (
                "LEARNING_RECORD_RELOADED"
            ):
                return _session_procedural_hold(
                    "PARENT_RECORD_NOT_RELOADED",
                    record_id=record_id,
                )

            record = loaded["record"]
            body = record["body"]

            if record.get("record_id") != record_id:
                return _session_procedural_hold(
                    "PARENT_RECORD_ID_DIVERGENCE"
                )

            if body.get("method_id") != method_id:
                return _session_procedural_hold(
                    "PARENT_METHOD_DIVERGENCE",
                    record_id=record_id,
                )

            lineage = lifecycle.reconstruct_learning_lineage(
                record_id
            )

            if lineage.get("status") != (
                "LEARNING_LINEAGE_RECONSTRUCTED"
            ):
                return _session_procedural_hold(
                    "PARENT_LINEAGE_UNRESOLVED",
                    record_id=record_id,
                )

            lineage_receipts.append({
                "record_id": record_id,
                "lineage_sha256": lineage["lineage_sha256"],
                "record_count": lineage["record_count"],
            })

        return {
            "status": "SESSION_LEARNING_PARENTS_VALIDATED",
            "method_id": method_id,
            "parent_record_ids": identifiers,
            "lineage_receipts": lineage_receipts,
            "historical_records_as_new_trials": False,
            "historical_outcome_certified": False,
            "decision_authority": "KX108_ONLY",
            "execution_authorized": False,
            "memory_write": False,
            "method_promotion": False,
        }

    except Exception as exc:

        return _session_procedural_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 5. SELECTION AND CONSTRUCTION IN SESSION
# ==================================================

def consume_session_procedural_request(
    active_session,
    request,
    source,
    *,
    operation="SELECT",
    include_teacher=True,
    explicit_local_save=False,
):

    from copy import deepcopy

    try:

        if not isinstance(request, dict):
            return _session_procedural_hold(
                "PROCEDURAL_REQUEST_REQUIRED"
            )

        if operation not in {"SELECT", "CONSTRUCT"}:
            return _session_procedural_hold(
                "PROCEDURAL_OPERATION_INVALID"
            )

        if type(explicit_local_save) is not bool:
            return _session_procedural_hold(
                "LOCAL_SAVE_POLICY_INVALID"
            )

        if operation == "SELECT" and explicit_local_save:
            return _session_procedural_hold(
                "SELECTION_PERSISTENCE_UNSUPPORTED"
            )

        method_id = request.get("method_id")

        context = _bind_session_procedural_method(
            active_session,
            method_id,
            include_teacher=include_teacher,
        )

        if context.get("status") != (
            "INTERSESSION_PROCEDURAL_CONTEXT_AVAILABLE"
        ):
            return context

        # Session method metadata is not a selector argument. Preserve the
        # X130 prohibition of forced selection for direct native requests.
        native_request = deepcopy(request)
        native_request.pop("method_id", None)

        if operation == "SELECT":

            result = select_procedural_experience(
                native_request,
                source,
                include_teacher=include_teacher,
            )
            if result.get("status") == "NATIVE_SELECTION_RESULT_AVAILABLE":
                selected_id = _selected_native_method(
                    result["native_selection"], "X130_EXPERIENCE_DRIVEN_SELECTION"
                )
                if selected_id is None:
                    return _session_procedural_hold("NATIVE_SELECTION_HELD", native_result=result)
                if selected_id != method_id:
                    return _session_procedural_hold(
                        "METHOD_CONTEXT_DIVERGENCE", native_result=result,
                        expected_method_id=method_id, selected_method_id=selected_id,
                    )

        else:

            result = _construct_with_procedural_lineage(
                native_request,
                source,
                session_id=active_session.session_id,
                include_teacher=include_teacher,
                explicit_local_save=explicit_local_save,
                lineage_method_id=method_id,
            )

        receipt = {
            "status": result.get("status"),
            "operation": operation,
            "session_id": active_session.session_id,
            "method_id": method_id,
            "context_sha256": context["context_sha256"],
            "native_result_sha256": _digest(result),
            "native_status": result.get("native_status"),
            "native_envelope_status": result.get("native_envelope_status"),
            "selected_method_id": result.get("selected_method_id"),
            "record_id": result.get("record_id"),
            "include_teacher": include_teacher,
            "session_method_binding_consumed": True,
            "native_reader_refresh_performed": True,
            "historical_inventory_directly_injected": False,
            "native_success_inferred": False,
            "candidate_source_applied": False,
            "decision_authority": "KX108_ONLY",
            "execution_authorized": False,
            "memory_write": False,
            "method_promotion": False,
        }

        active_session.f10_last_procedural_receipt = (
            deepcopy(receipt)
        )

        return {
            **receipt,
            "native_result": result,
        }

    except Exception as exc:

        return _session_procedural_hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 6. X102 -> X117 -> GOVERNED LEARNING IN SESSION
# ==================================================

def _session_behavioral_preflight(behavioral_execution, timeout_per_case,
                                  expected_target_hashes, oracle_contracts):
    """Explicit local verification only; the native isolation policy remains sovereign."""
    if type(behavioral_execution) is not bool:
        return _session_procedural_hold("BEHAVIORAL_FLAG_INVALID")
    if type(timeout_per_case) is not int or not 1 <= timeout_per_case <= 180:
        return _session_procedural_hold("VERIFICATION_TIMEOUT_INVALID")
    if not behavioral_execution:
        return None
    if not isinstance(expected_target_hashes, dict) or not expected_target_hashes:
        return _session_procedural_hold("BEHAVIORAL_TARGET_HASHES_REQUIRED")
    if any(not isinstance(k, str) or not k or not isinstance(v, str)
           or len(v) != 64 or any(c not in "0123456789abcdef" for c in v)
           for k, v in expected_target_hashes.items()):
        return _session_procedural_hold("BEHAVIORAL_TARGET_HASH_MAPPING_INVALID")
    if (not isinstance(oracle_contracts, dict)
            or any(not isinstance(oracle_contracts.get(k), dict) or not oracle_contracts[k]
                   for k in expected_target_hashes)):
        return _session_procedural_hold("INDEPENDENT_ORACLE_NOT_SUPPLIED")
    from ..live_repair.isolated_behavioral_verification import (
        load_execution_policy, resolve_local_backend,
    )
    load_execution_policy()
    backend = resolve_local_backend()
    if backend.get("status") != "LOCAL_BACKEND_CONFIGURED":
        return _session_procedural_hold(backend.get("reason", "LOCAL_BACKEND_UNAVAILABLE"))
    return None


def run_session_experience_conditioned_learning(
    active_session,
    state,
    case,
    source,
    *,
    negative_context,
    method_id,
    parent_record_ids=None,
    use_thermo=False,
    candidate_budget=4,
    explicit_local_save=False,
    experience_observations=None,
    expected_target_hashes=None,
    oracle_contracts=None,
    previous_feedback_projection=None,
    accepted_feedback_observations=None,
    behavioral_execution=False,
    timeout_per_case=60,
):

    from copy import deepcopy

    try:

        verification_hold = _session_behavioral_preflight(
            behavioral_execution, timeout_per_case, expected_target_hashes, oracle_contracts,
        )
        if verification_hold is not None:
            return verification_hold

        if type(explicit_local_save) is not bool:
            return _session_procedural_hold(
                "LOCAL_SAVE_POLICY_INVALID"
            )

        if not isinstance(source, str) or not source:
            return _session_procedural_hold(
                "LEARNING_SOURCE_REQUIRED"
            )

        if not isinstance(state, dict):
            return _session_procedural_hold(
                "LEARNING_STATE_REQUIRED"
            )

        if not isinstance(case, dict):
            return _session_procedural_hold(
                "LEARNING_CASE_REQUIRED"
            )

        if not isinstance(negative_context, dict):
            return _session_procedural_hold(
                "NEGATIVE_CONTEXT_REQUIRED"
            )

        expected_fields = {
            "mechanism_id",
            "language",
            "target",
            "source_sha256",
            "reference_sha256",
            "symptom",
        }

        if set(negative_context) != expected_fields:
            return _session_procedural_hold(
                "NEGATIVE_CONTEXT_SCHEMA_INVALID"
            )

        if negative_context["mechanism_id"] != method_id:
            return _session_procedural_hold(
                "NEGATIVE_METHOD_DIVERGENCE"
            )

        if negative_context["source_sha256"] != (
            _source_digest(source)
        ):
            return _session_procedural_hold(
                "NEGATIVE_SOURCE_HASH_DIVERGENCE"
            )

        # The existing learning producer currently
        # uses include_teacher=True for lineage resolution.
        # Do not claim a teacher-free learning cycle.

        context = _bind_session_procedural_method(
            active_session,
            method_id,
            include_teacher=True,
        )

        if context.get("status") != (
            "INTERSESSION_PROCEDURAL_CONTEXT_AVAILABLE"
        ):
            return context

        parents = validate_session_learning_parents(
            method_id,
            parent_record_ids,
        )

        if parents.get("status") != (
            "SESSION_LEARNING_PARENTS_VALIDATED"
        ):
            return parents

        result = run_experience_conditioned_learning(

            deepcopy(state),

            deepcopy(case),

            source,

            session_id=active_session.session_id,

            negative_context=deepcopy(negative_context),

            method_id=method_id,

            use_thermo=use_thermo,

            candidate_budget=candidate_budget,

            parent_record_ids=parents["parent_record_ids"],

            explicit_local_save=explicit_local_save,

            experience_observations=deepcopy(
                experience_observations
            ),

            expected_target_hashes=deepcopy(
                expected_target_hashes
            ),

            oracle_contracts=deepcopy(
                oracle_contracts
            ),

            behavioral_execution=behavioral_execution,

            timeout_per_case=timeout_per_case,

            previous_feedback_projection=deepcopy(
                previous_feedback_projection
            ),

            accepted_feedback_observations=deepcopy(
                accepted_feedback_observations
            ),
        )

        cycle = result.get("governed_cycle")

        if not isinstance(cycle, dict):
            cycle = {}

        receipt = {

            "status": result.get("status"),

            "operation": "EXPERIENCE_CONDITIONED_LEARNING",

            "session_id": active_session.session_id,

            "method_id": method_id,

            "context_sha256": context["context_sha256"],

            "native_result_sha256": _digest(result),

            "record_id": cycle.get("record_id"),

            "parent_record_ids": parents["parent_record_ids"],

            "parent_lineage_receipts": parents["lineage_receipts"],

            "exact_negative_records_supplied":
                result.get("exact_negative_records_supplied", 0),

            "native_negative_filter_consumed":
                result.get("native_negative_filter_consumed") is True,

            "native_inner_cycle_status":
                cycle.get("native_inner_cycle_status"),

            "native_trajectory_candidate_count":
                cycle.get("native_trajectory_candidate_count", 0),

            "revised_procedural_state_consumed":
                cycle.get("revised_procedural_state_consumed") is True,

            "obsidure_feedback_batch_recorded":
                cycle.get("obsidure_feedback_batch_recorded") is True,

            "teacher_free_lineage_certified": False,

            "behavioral_execution_requested": behavioral_execution,

            "behavioral_execution_handoff_observed":
                cycle.get("behavioral_execution_requested") is True,

            "historical_records_as_new_trials": False,

            "learning_completed": False,

            "candidate_source_applied": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,

            "method_promotion": False,
        }

        active_session.f10_last_procedural_receipt = (
            deepcopy(receipt)
        )

        return {

            **receipt,

            "native_result": result,
        }

    except Exception as exc:

        return _session_procedural_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )



def load_session_procedural_predecessor(
    active_session,
    record_id,
    *,
    method_id,
):

    from copy import deepcopy

    from .governed_learning_execution import (
        reload_governed_cycle,
    )

    try:

        if not isinstance(method_id, str) or not method_id:

            return _session_procedural_hold(
                "METHOD_ID_REQUIRED"
            )

        if (
            not isinstance(record_id, str)
            or len(record_id) != 64
            or any(c not in "0123456789abcdef" for c in record_id)
        ):

            return _session_procedural_hold(
                "PREDECESSOR_RECORD_ID_INVALID"
            )

        loaded = lifecycle.reload_learning_record(
            record_id
        )

        if loaded.get("status") != (
            "LEARNING_RECORD_RELOADED"
        ):

            return loaded

        record = loaded["record"]
        body = record["body"]

        if record.get("record_id") != record_id:

            return _session_procedural_hold(
                "PREDECESSOR_RECORD_ID_DIVERGENCE"
            )

        if body.get("method_id") != method_id:

            return _session_procedural_hold(
                "PREDECESSOR_METHOD_DIVERGENCE"
            )

        if body.get("artifact_kind") != (
            "GOVERNED_LEARNING_CYCLE"
        ):

            return _session_procedural_hold(
                "PREDECESSOR_NOT_GOVERNED_CYCLE"
            )

        lineage = lifecycle.reconstruct_learning_lineage(
            record_id
        )

        if lineage.get("status") != (
            "LEARNING_LINEAGE_RECONSTRUCTED"
        ):

            return lineage

        native = reload_governed_cycle(record_id)

        if native.get("status") != (
            "GOVERNED_LEARNING_CYCLE_RELOADED"
        ):

            return native

        if native.get("current_producer_source_matches") is not True:

            return _session_procedural_hold(
                "PREDECESSOR_PRODUCER_SOURCE_DIVERGENCE"
            )

        arguments = native["native_arguments"]

        if not isinstance(arguments.get("state"), dict):

            return _session_procedural_hold(
                "PREDECESSOR_WORKING_STATE_UNAVAILABLE"
            )

        if not isinstance(arguments.get("case"), dict):

            return _session_procedural_hold(
                "PREDECESSOR_CASE_UNAVAILABLE"
            )

        payload = {

            "record_id": record_id,

            "method_id": method_id,

            "origin_session_id": body["session_id"],

            "current_session_id": active_session.session_id,

            "intersession_continuity":
                body["session_id"] != active_session.session_id,

            "lineage_sha256": lineage["lineage_sha256"],

            "lineage_record_count": lineage["record_count"],

            "native_arguments": deepcopy(arguments),

            "native_result": deepcopy(native["native_result"]),

            "native_status": native["native_status"],

            "previous_input_state_sha256":
                _digest(arguments["state"]),

            "previous_case_sha256":
                _digest(arguments["case"]),

            "previous_result_sha256":
                _digest(native["native_result"]),

            "producer_source_matches": True,

            "previous_cycle_reexecuted": False,

            "historical_outcome_certified": False,

            "producer_execution_authenticated": False,

            "automatic_reuse_authorization": False,

            "decision_authority": "KX108_ONLY",
        }

        return {

            "status":
                "SESSION_PROCEDURAL_PREDECESSOR_AVAILABLE",

            "body": payload,

            "predecessor_sha256": _digest(payload),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,

            "method_promotion": False,

            "knowledge_admission": False,
        }

    except Exception as exc:

        return _session_procedural_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 3. BIND REPAIR FEEDBACK TO PERSISTED LINEAGE
# ==================================================

def bind_session_feedback_lineage(
    predecessor,
    feedback_projection,
):

    try:

        if not isinstance(predecessor, dict):

            return _session_procedural_hold(
                "PREDECESSOR_REQUIRED"
            )

        if predecessor.get("status") != (
            "SESSION_PROCEDURAL_PREDECESSOR_AVAILABLE"
        ):

            return _session_procedural_hold(
                "PREDECESSOR_UNAVAILABLE"
            )

        previous = predecessor["body"]

        if _digest(previous) != predecessor["predecessor_sha256"]:

            return _session_procedural_hold(
                "PREDECESSOR_HASH_INVALID"
            )

        if not isinstance(feedback_projection, dict):

            return _session_procedural_hold(
                "FEEDBACK_PROJECTION_REQUIRED"
            )

        if feedback_projection.get("status") != (
            "X117_REPAIR_EXPERIENCE_CANDIDATES_AVAILABLE"
        ):

            return _session_procedural_hold(
                "FEEDBACK_REVISION_CANDIDATES_UNAVAILABLE"
            )

        if feedback_projection.get("decision_authority") != (
            "KX108_ONLY"
        ):

            return _session_procedural_hold(
                "FEEDBACK_AUTHORITY_DIVERGENCE"
            )

        for field in (
            "execution_authorized",
            "canonical_write",
            "memory_write",
            "method_promotion",
        ):

            if feedback_projection.get(field) is not False:

                return _session_procedural_hold(
                    "FEEDBACK_BOUNDARY_DIVERGENCE",
                    field=field,
                )

        projection_body = feedback_projection["body"]
        if _digest(projection_body) != feedback_projection.get(
            "experience_projection_sha256"
        ):
            return _session_procedural_hold(
                "EXPERIENCE_PROJECTION_HASH_INVALID"
            )

        candidates = projection_body.get("revision_candidates")

        if (
            not isinstance(candidates, list)
            or not candidates
            or len(candidates) > 8
        ):

            return _session_procedural_hold(
                "FEEDBACK_CANDIDATE_BUDGET_INVALID"
            )

        record_ids = []
        receipts = []

        for candidate in candidates:

            if not isinstance(candidate, dict):

                return _session_procedural_hold(
                    "FEEDBACK_CANDIDATE_MAPPING_REQUIRED"
                )

            if candidate.get("method_id") != previous["method_id"]:

                return _session_procedural_hold(
                    "FEEDBACK_METHOD_DIVERGENCE"
                )

            record_id = candidate.get("feedback_record_id")

            if (
                not isinstance(record_id, str)
                or len(record_id) != 64
                or any(c not in "0123456789abcdef" for c in record_id)
            ):

                return _session_procedural_hold(
                    "FEEDBACK_RECORD_ID_INVALID"
                )

            loaded = lifecycle.reload_learning_record(
                record_id
            )

            if loaded.get("status") != (
                "LEARNING_RECORD_RELOADED"
            ):

                return _session_procedural_hold(
                    "FEEDBACK_RECORD_NOT_PERSISTED",
                    record_id=record_id,
                )

            record = loaded["record"]

            if record["body"].get("method_id") != previous["method_id"]:

                return _session_procedural_hold(
                    "PERSISTED_FEEDBACK_METHOD_DIVERGENCE"
                )

            # Bind the projected observation to the existing native lifecycle
            # record. A matching record identifier alone does not bind content.
            stored = lifecycle.validate_learning_record(record)
            if record.get("record_id") != record_id:
                return _session_procedural_hold("FEEDBACK_RECORD_ID_DIVERGENCE")
            if stored.get("artifact_kind") != "REPAIR_VERIFICATION_OBSERVATION":
                return _session_procedural_hold("FEEDBACK_ARTIFACT_KIND_DIVERGENCE")
            payload = stored["native_payload"]
            observation = payload["observation"]
            observation_sha256 = _digest(observation)
            if (
                observation_sha256 != payload.get("observation_sha256")
                or observation_sha256 != candidate.get("observation_sha256")
            ):
                return _session_procedural_hold("FEEDBACK_OBSERVATION_HASH_DIVERGENCE")
            if observation.get("status") != "REPAIR_BEHAVIORAL_OBSERVATION_AVAILABLE":
                return _session_procedural_hold("BEHAVIORAL_OBSERVATION_UNAVAILABLE")

            # Same outcome mapping as project_x117_repair_experience_candidates;
            # this is a consistency check, not a new admission or ranking rule.
            category = observation.get("classification")
            if category == "REPORTED_RED_GREEN_CORRECTION":
                reported_outcome = True
            elif category in {"REPORTED_REGRESSION", "REPORTED_REPAIR_INCOMPLETE"}:
                reported_outcome = False
            else:
                return _session_procedural_hold("NO_DECISIVE_BEHAVIORAL_OUTCOME")
            if candidate.get("note") != category or candidate.get("passed") is not reported_outcome:
                return _session_procedural_hold("FEEDBACK_REPORTED_OUTCOME_DIVERGENCE")

            from ...x109_x117_learning import x115_x117_routing_runtime as routing
            case_reference = routing._digest(routing._case(candidate["case"]))
            if (
                case_reference != observation.get("reference_sha256")
                or case_reference != candidate.get("reference_sha256")
                or case_reference != projection_body.get("case_reference_sha256")
            ):
                return _session_procedural_hold("X117_CASE_ORACLE_REFERENCE_DIVERGENCE")

            lineage = lifecycle.reconstruct_learning_lineage(
                record_id
            )

            if lineage.get("status") != (
                "LEARNING_LINEAGE_RECONSTRUCTED"
            ):

                return _session_procedural_hold(
                    "FEEDBACK_LINEAGE_UNRESOLVED"
                )

            ancestors = {

                row["record_id"]

                for row in lineage["records"]
            }

            if previous["record_id"] not in ancestors:

                return _session_procedural_hold(
                    "FEEDBACK_PREDECESSOR_NOT_IN_LINEAGE",
                    record_id=record_id,
                )

            if record_id == previous["record_id"]:

                return _session_procedural_hold(
                    "FEEDBACK_RECORD_EQUALS_PREDECESSOR"
                )

            record_ids.append(record_id)

            receipts.append({

                "feedback_record_id": record_id,

                "lineage_sha256": lineage["lineage_sha256"],

                "observation_sha256": observation_sha256,

                "observation_content_matches_store": True,

                "predecessor_record_id":
                    previous["record_id"],
            })

        return {

            "status":
                "SESSION_FEEDBACK_LINEAGE_BOUND",

            "parent_record_ids":
                sorted(set(record_ids + [previous["record_id"]])),

            "feedback_lineage_receipts":
                receipts,

            "feedback_projection_sha256":
                _digest(feedback_projection),

            "feedback_record_lineage_verified": True,

            "projection_content_authenticated_by_store": False,

            "caller_supplied_projection": True,

            "historical_outcome_independently_verified": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _session_procedural_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 4. CONTINUE USING THE EXISTING X117 REVISION ENGINE
# ==================================================

def continue_session_procedural_feedback(
    active_session,
    predecessor_record_id,
    feedback_projection,
    accepted_observations,
    source,
    *,
    method_id,
    negative_context,
    case,
    use_thermo=False,
    candidate_budget=4,
    explicit_local_save=False,
    expected_target_hashes=None,
    oracle_contracts=None,
    behavioral_execution=False,
    timeout_per_case=60,
):

    from copy import deepcopy

    from ..live_repair.unified_brody_obsidure_runtime import (
        prepare_x117_revision_observations,
    )

    try:

        verification_hold = _session_behavioral_preflight(
            behavioral_execution, timeout_per_case, expected_target_hashes, oracle_contracts,
        )
        if verification_hold is not None:
            return verification_hold

        if type(explicit_local_save) is not bool:

            return _session_procedural_hold(
                "LOCAL_SAVE_POLICY_INVALID"
            )

        if not isinstance(accepted_observations, list):

            return _session_procedural_hold(
                "EXPLICIT_ACCEPTED_OBSERVATIONS_REQUIRED"
            )

        if not accepted_observations:

            return _session_procedural_hold(
                "NO_ACCEPTED_OBSERVATION"
            )

        predecessor = load_session_procedural_predecessor(

            active_session,

            predecessor_record_id,

            method_id=method_id,
        )

        if predecessor.get("status") != (
            "SESSION_PROCEDURAL_PREDECESSOR_AVAILABLE"
        ):

            return predecessor

        previous = predecessor["body"]

        lineage = bind_session_feedback_lineage(

            predecessor,

            feedback_projection,
        )

        if lineage.get("status") != (
            "SESSION_FEEDBACK_LINEAGE_BOUND"
        ):

            return lineage

        prepared = prepare_x117_revision_observations(

            deepcopy(feedback_projection),

            deepcopy(accepted_observations),
        )

        if prepared.get("status") != (
            "X117_REVISION_OBSERVATIONS_AVAILABLE"
        ):

            return prepared

        observations = prepared["body"]["observations"]

        if not observations:

            return _session_procedural_hold(
                "NO_PREPARED_REVISION_OBSERVATION"
            )

        if any(
            row.get("method_id") != method_id
            for row in observations
        ):

            return _session_procedural_hold(
                "REVISION_METHOD_DIVERGENCE"
            )

        # A previous input state is not automatically
        # equivalent to a certified terminal state.
        # It is reused explicitly as the revision base.

        state = deepcopy(
            previous["native_arguments"]["state"]
        )

        original_state_sha256 = _digest(state)

        result = run_session_experience_conditioned_learning(

            active_session,

            state,

            deepcopy(case),

            source,

            negative_context=deepcopy(negative_context),

            method_id=method_id,

            parent_record_ids=lineage["parent_record_ids"],

            use_thermo=use_thermo,

            candidate_budget=candidate_budget,

            explicit_local_save=explicit_local_save,

            expected_target_hashes=deepcopy(
                expected_target_hashes
            ),

            oracle_contracts=deepcopy(
                oracle_contracts
            ),

            behavioral_execution=behavioral_execution,

            timeout_per_case=timeout_per_case,

            previous_feedback_projection=deepcopy(
                feedback_projection
            ),

            accepted_feedback_observations=deepcopy(
                accepted_observations
            ),
        )

        native = result.get("native_result", {})

        cycle = native.get("governed_cycle", {})

        revision = cycle.get(
            "previous_obsidure_feedback_revision"
        )

        revised = (

            isinstance(revision, dict)

            and revision.get("status") == (
                "OBSIDURE_FEEDBACK_WORKING_STATE_REVISED"
            )

            and cycle.get("previous_feedback_state_consumed")
                is True
        )

        next_record_id = result.get("record_id")

        next_lineage_sha256 = None
        persistence_verified = False

        if (
            explicit_local_save
            and isinstance(next_record_id, str)
            and next_record_id
        ):

            saved = lifecycle.reload_learning_record(
                next_record_id
            )

            if saved.get("status") == (
                "LEARNING_RECORD_RELOADED"
            ):

                actual_parents = set(
                    saved["record"]["body"]["parent_record_ids"]
                )

                expected_parents = set(
                    lineage["parent_record_ids"]
                )

                persistence_verified = (
                    actual_parents == expected_parents
                )

                if persistence_verified:

                    next_lineage = (
                        lifecycle.reconstruct_learning_lineage(
                            next_record_id
                        )
                    )

                    if next_lineage.get("status") == (
                        "LEARNING_LINEAGE_RECONSTRUCTED"
                    ):

                        next_lineage_sha256 = (
                            next_lineage["lineage_sha256"]
                        )

        completed = (

            result.get("status") == (
                "EXPERIENCE_CONDITIONED_CYCLE_RECORDED"
            )

            and revised

            and (

                not explicit_local_save

                or (

                    persistence_verified

                    and next_lineage_sha256 is not None
                )
            )
        )

        receipt = {

            "status": (

                "PROCEDURAL_FEEDBACK_CONTINUATION_RECORDED"

                if completed

                else "HOLD"
            ),

            "session_id": active_session.session_id,

            "method_id": method_id,

            "predecessor_record_id":
                predecessor_record_id,

            "next_record_id":
                next_record_id,

            "previous_origin_session_id":
                previous["origin_session_id"],

            "intersession_continuity":
                previous["intersession_continuity"],

            "parent_record_ids":
                lineage["parent_record_ids"],

            "feedback_lineage_receipts":
                lineage["feedback_lineage_receipts"],

            "predecessor_sha256":
                predecessor["predecessor_sha256"],

            "feedback_projection_sha256":
                lineage["feedback_projection_sha256"],

            "revision_base_state_sha256":
                original_state_sha256,

            "next_behavioral_execution_requested": behavioral_execution,

            "next_behavioral_execution_handoff_observed":
                cycle.get("behavioral_execution_requested") is True,

            "prepared_observation_count":
                len(observations),

            "native_feedback_revision_consumed":
                revised,

            "native_revision_count":
                revision.get("revision_count", 0)
                if revised else 0,

            "revised_working_state_sha256":
                revision.get("working_state_sha256")
                if revised else None,

            "next_record_persistence_verified":
                persistence_verified,

            "next_lineage_sha256":
                next_lineage_sha256,

            "projection_content_authenticated_by_store":
                False,

            "previous_input_state_used_as_revision_base":
                True,

            "historical_outcomes_as_new_trials":
                False,

            "independent_learning_success_certified":
                False,

            "learning_completed":
                False,

            "candidate_source_applied":
                False,

            "knowledge_admission":
                False,

            "method_promotion":
                False,

            "execution_authorized":
                False,

            "memory_write":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

        active_session.f10_procedural_feedback_receipt = (
            deepcopy(receipt)
        )

        return {

            **receipt,

            "receipt_sha256": _digest(receipt),

            "native_continuation": result,
        }

    except Exception as exc:

        return _session_procedural_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )
