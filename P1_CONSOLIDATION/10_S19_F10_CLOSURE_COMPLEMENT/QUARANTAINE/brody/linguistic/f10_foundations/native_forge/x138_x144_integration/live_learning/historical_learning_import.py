
"""Source-bound historical learning import.

Original historical payloads are preserved verbatim
at the decoded JSON level, together with exact
archive source hashes and row locations.

Historical import does not claim new execution,
new learning, independent proof or promotion.
"""

from pathlib import Path
from collections import Counter, defaultdict
from copy import deepcopy

import hashlib
import json

from . import persistent_learning_lifecycle as lifecycle


HERE = Path(__file__).resolve().parent

CONTRACT_HASH = "b57b9d495e26b58ad393eeabffb4c94812900c74ee9a8d0e7e2c46220bbe4f84"

MAX_RECORDS = 318


def _digest(value):

    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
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


# ==================================================
# 5. READ VERIFIED HISTORICAL SOURCES
# ==================================================

def load_historical_learning_contract():

    raw = (
        HERE / "HISTORICAL_LEARNING_SOURCE_CONTRACT.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != CONTRACT_HASH:
        raise ValueError(
            "HISTORICAL_LEARNING_CONTRACT_HASH_INVALID"
        )

    contract = json.loads(raw)

    if contract["source_count"] != 41:
        raise ValueError("HISTORICAL_SOURCE_COUNT_INVALID")

    if contract["row_count"] != MAX_RECORDS:
        raise ValueError("HISTORICAL_ROW_COUNT_INVALID")

    return contract


def read_historical_learning_sources():

    contract = load_historical_learning_contract()

    records = []

    for relative, source in sorted(
        contract["sources"].items()
    ):

        path = (HERE / relative).resolve()

        if not path.is_relative_to(HERE):
            raise ValueError(
                "HISTORICAL_SOURCE_OUTSIDE_ROOT"
            )

        raw = path.read_bytes()

        if hashlib.sha256(raw).hexdigest() != (
            source["source_sha256"]
        ):
            raise ValueError(
                "HISTORICAL_SOURCE_MUTATED:" + relative
            )

        if source["format"] == "JSONL":

            indexed = [
                (number, json.loads(line))
                for number, line in enumerate(
                    raw.splitlines(),
                    1,
                )
                if line.strip()
            ]

        elif source["format"] == "JSON":

            indexed = [(1, json.loads(raw))]

        else:

            raise ValueError(
                "HISTORICAL_SOURCE_FORMAT_INVALID"
            )

        if len(indexed) != source["row_count"]:
            raise ValueError(
                "HISTORICAL_SOURCE_ROW_COUNT_INVALID"
            )

        for line_number, row in indexed:

            if not isinstance(row, dict):
                raise TypeError("HISTORICAL_ROW_INVALID")

            records.append({
                "source": deepcopy(source),
                "source_relative_path": relative,
                "line_number": line_number,
                "historical_payload": row,
                "historical_payload_sha256": _digest(row),
            })

    if len(records) != MAX_RECORDS:
        raise ValueError("HISTORICAL_INVENTORY_DIVERGENCE")

    return records


# ==================================================
# 6. CLASSIFY WITHOUT REWRITING HISTORICAL STATUS
# ==================================================

def classify_artifact(source_name):

    name = source_name.upper()

    if "NEGATIVE_EXPERIENCE_TESTS" in name:
        return "HISTORICAL_EVALUATION"

    if "NEGATIVE_EXPERIENCE" in name:
        return "NEGATIVE_EXPERIENCE"

    if "REJECTED_METHOD" in name:
        return "HISTORICAL_REJECTED_METHOD"

    if "METHOD_REVISION" in name:
        return "METHOD_REVISION"

    if "METHOD_VERSION" in name:
        return "LIFECYCLE_RECORD"

    if "METHOD_EVOLUTION" in name:
        return "LIFECYCLE_RECORD"

    if "TRAJECTORY" in name:
        return "TRAJECTORY"

    if "CHECKPOINT" in name:
        return "SUPERVISION_CHECKPOINT"

    if "HYPOTHES" in name:
        return "HISTORICAL_HYPOTHESIS"

    if "DYN_ATTEMPT" in name:
        return "HISTORICAL_ATTEMPT"

    if "MEMORY_RETRIEVAL" in name:
        return "HISTORICAL_RETRIEVAL_TRACE"

    if "PROCEDURAL_MEMORY" in name:
        return "HISTORICAL_PROCEDURAL_METHOD"

    if "METHOD_MEMORY" in name:
        return "HISTORICAL_PROCEDURAL_METHOD"

    if "METHOD_CANDIDATE" in name:
        return "METHOD_CANDIDATE"

    if "METHOD_REGISTRY" in name:
        return "LIFECYCLE_RECORD"

    if "EXPERIENCE" in name:
        return "EXPERIENCE"

    return "HISTORICAL_EVALUATION"


def extract_status_fields(row):

    fields = (
        "status",
        "state",
        "verdict",
        "decision",
        "outcome",
        "red_verdict",
        "green_verdict",
        "red_pass",
        "green_pass",
        "admitted",
        "admissible",
        "passed",
        "abandoned",
        "method_lifecycle_state",
        "target_lifecycle",
        "independent_exam_passed",
        "red_green_passed",
        "sigma_consistency_status",
        "guard_admissibility_status",
    )

    return {
        field: deepcopy(row[field])
        for field in fields
        if field in row
    }


def extract_provenance_fields(row):

    fields = (
        "origin",
        "provenance",
        "exact_provenance",
        "origin_provenance",
        "method_origin",
        "teacher_provenance",
        "teacher_level",
        "provenance_sha256",
        "agy_present",
        "qwen_calls",
        "qwen_teacher_supplied_count",
        "model_name",
        "source_experience",
        "discovery_level",
    )

    return {
        field: deepcopy(row[field])
        for field in fields
        if field in row
    }


def classify_origin(provenance):

    text = json.dumps(
        provenance,
        ensure_ascii=False,
        sort_keys=True,
    ).upper()

    # Classify only explicit historical declarations.
    # Do not infer independence from missing fields.

    teacher = any(
        marker in text
        for marker in (
            "TEACHER_SUPPLIED",
            "TEACHER_ASSISTED",
            "CODEX_ASSISTED",
            "QWEN_SUPPLIED",
            "AGY_ASSISTED",
            "EXTERNAL_TEACHER",
        )
    )

    if teacher:
        return "DECLARED_TEACHER_ASSISTED"

    teacher_count = provenance.get(
        "qwen_teacher_supplied_count"
    )

    if type(teacher_count) is int and teacher_count > 0:
        return "DECLARED_TEACHER_ASSISTED"

    if "NATIVE_REUSED" in text:
        return "DECLARED_NATIVE_REUSED"

    if "NATIVE_DISCOVERED" in text:
        return "DECLARED_NATIVE_DISCOVERED"

    if "NATIVE_CONSTRUCTED" in text:
        return "DECLARED_NATIVE_CONSTRUCTED"

    return "ORIGIN_NOT_INDEPENDENTLY_ESTABLISHED"


def extract_method_references(row):

    fields = (
        "method_id",
        "chosen_method",
        "supersedes_method_id",
        "supersedes",
        "compatible_methods",
        "composable_with",
        "parent_method_ids",
    )

    return {
        field: deepcopy(row[field])
        for field in fields
        if field in row
    }


def extract_record_references(row):

    fields = (
        "experience_id",
        "source_experience",
        "hypothesis_id",
        "candidate_id",
        "case_id",
        "evidence_references",
        "independent_exam_references",
        "historical_regression_references",
        "rollback_reference",
        "source_ref",
        "top_experience_id",
        "plan_id",
    )

    return {
        field: deepcopy(row[field])
        for field in fields
        if field in row
    }


# ==================================================
# 7. BUILD CONTENT-ADDRESSED IMPORT RECORD
# ==================================================

def build_historical_import_record(entry):

    source = entry["source"]

    row = deepcopy(entry["historical_payload"])

    if _digest(row) != entry["historical_payload_sha256"]:
        raise ValueError("HISTORICAL_ROW_HASH_INVALID")

    kind = classify_artifact(source["name"])

    provenance = extract_provenance_fields(row)

    origin_class = classify_origin(provenance)

    method_id = row.get("method_id")

    if not isinstance(method_id, str):
        method_id = None

    payload = {

        "status": "HISTORICAL_ARTIFACT_IMPORTED",

        "historical_payload": row,

        "historical_payload_sha256":
            entry["historical_payload_sha256"],

        "historical_status_fields":
            extract_status_fields(row),

        "historical_provenance":
            provenance,

        "declared_origin_class":
            origin_class,

        "historical_method_references":
            extract_method_references(row),

        "historical_record_references":
            extract_record_references(row),

        "historical_source": {

            "milestone": source["milestone"],

            "filename": source["name"],

            "archive_path": source["archive_path"],

            "archive_member": source["archive_member"],

            "source_sha256": source["source_sha256"],

            "source_relative_path":
                entry["source_relative_path"],

            "line_number": entry["line_number"],
        },

        "historical_result_reexecuted": False,

        "historical_claim_independently_verified": False,

        "native_execution_performed": False,

        "source_payload_preserved": True,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,

        "method_promotion": False,
    }

    # Historical artifacts have no authenticated current
    # producer invocation. The importer is the producer
    # of this envelope, not of the historical result.

    body = {

        "schema":
            "F10_LEARNING_LIFECYCLE_RECORD_V1",

        "artifact_kind": kind,

        "method_id": method_id,

        "session_id":
            "HISTORICAL_IMPORT:" + source["milestone"],

        "parent_record_ids": [],

        "producer": {

            "path": str(
                Path(__file__).resolve().relative_to(
                    lifecycle._root()
                )
            ).replace("\\", "/"),

            "function":
                "build_historical_import_record",

            "source_sha256":
                hashlib.sha256(
                    Path(__file__).read_bytes()
                ).hexdigest(),
        },

        "native_status": payload["status"],

        "native_payload": payload,

        "native_payload_sha256": _digest(payload),

        "producer_execution_authenticated": False,

        "native_status_preserved": True,

        "knowledge_admission": False,

        "method_promotion": False,

        "automatic_reuse_authorization": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,
    }

    record = {

        "status": "LEARNING_LIFECYCLE_RECORD_AVAILABLE",

        "record_id": _digest(body),

        "body": body,

        "disk_write_performed": False,

        "method_promotion": False,

        "decision_authority": "KX108_ONLY",
    }

    lifecycle.validate_learning_record(record)

    return record


# ==================================================
# 8. RECONSTRUCT HISTORICAL REFERENCE GRAPH
# ==================================================

def build_historical_reference_index(records):

    methods = defaultdict(list)

    experiences = defaultdict(list)

    hypotheses = defaultdict(list)

    cases = defaultdict(list)

    identifiers = {
        "experience_id": experiences,
        "hypothesis_id": hypotheses,
        "case_id": cases,
    }

    for record in records:

        body = record["body"]

        payload = body["native_payload"]

        row = payload["historical_payload"]

        rid = record["record_id"]

        method_id = body.get("method_id")

        if method_id is not None:

            methods[method_id].append(rid)

        for field, index in identifiers.items():

            value = row.get(field)

            if isinstance(value, str):

                index[value].append(rid)

    def normalize(index):

        return {
            key: sorted(set(values))
            for key, values in sorted(index.items())
        }

    return {

        "methods": normalize(methods),

        "experiences": normalize(experiences),

        "hypotheses": normalize(hypotheses),

        "cases": normalize(cases),

        "historical_references_are_causal_edges":
            False,

        "automatic_parent_assignment":
            False,
    }


# ==================================================
# 9. IMPORT CANDIDATES OR PERSIST EXPLICITLY
# ==================================================

def import_historical_learning(
    *,
    explicit_local_save=False,
):

    try:

        entries = read_historical_learning_sources()

        records = [
            build_historical_import_record(entry)
            for entry in entries
        ]

        if len(records) != MAX_RECORDS:
            return _hold("IMPORT_COUNT_DIVERGENCE")

        ids = {
            record["record_id"]
            for record in records
        }

        if len(ids) != len(records):
            return _hold("HISTORICAL_RECORD_ID_COLLISION")

        reference_index = (
            build_historical_reference_index(records)
        )

        kinds = Counter(
            record["body"]["artifact_kind"]
            for record in records
        )

        origins = Counter(
            record["body"]["native_payload"][
                "declared_origin_class"
            ]
            for record in records
        )

        receipts = []

        if explicit_local_save is True:

            for record in records:

                receipt = lifecycle.persist_learning_record(

                    record,

                    explicit_local_save=True,
                )

                if receipt["status"] not in {

                    "LEARNING_RECORD_PERSISTED",

                    "LEARNING_RECORD_ALREADY_PRESENT",
                }:

                    return _hold(

                        "HISTORICAL_PERSISTENCE_INTERRUPTED",

                        completed_count=len(receipts),

                        failed_record_id=record["record_id"],

                        receipt=receipt,
                    )

                receipts.append(receipt)

        return {

            "schema":
                "F10_HISTORICAL_LEARNING_IMPORT_V1",

            "status": (

                "HISTORICAL_LEARNING_IMPORTED"

                if explicit_local_save is True

                else "HISTORICAL_IMPORT_CANDIDATES_AVAILABLE"
            ),

            "historical_source_count": 41,

            "historical_record_count": len(records),

            "record_kind_counts":
                dict(sorted(kinds.items())),

            "declared_origin_counts":
                dict(sorted(origins.items())),

            "historical_reference_index":
                reference_index,

            "record_ids": sorted(ids),

            "record_inventory_sha256":
                _digest(sorted(ids)),

            "records": records,

            "technical_persistence_receipts":
                receipts,

            "persisted_count":
                len(receipts),

            "new_record_count": sum(

                row["status"] == (
                    "LEARNING_RECORD_PERSISTED"
                )

                for row in receipts
            ),

            "historical_payloads_preserved": True,

            "historical_statuses_preserved": True,

            "historical_teacher_provenance_preserved":
                True,

            "historical_results_reexecuted": False,

            "historical_claims_certified": False,

            "new_experiences_discovered": 0,

            "automatic_reuse_authorization": False,

            "knowledge_admission": False,

            "method_promotion": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 10. RELOAD HISTORICAL METHODS FOR CONSULTATION
# ==================================================

def consult_historical_method(
    method_id,
    *,
    include_teacher=True,
):

    if not isinstance(method_id, str) or not method_id:
        return _hold("METHOD_ID_REQUIRED")

    inventory = import_historical_learning(
        explicit_local_save=False,
    )

    if inventory["status"] != (
        "HISTORICAL_IMPORT_CANDIDATES_AVAILABLE"
    ):
        return inventory

    records = []

    excluded = []

    for record in inventory["records"]:

        body = record["body"]

        payload = body["native_payload"]

        if body.get("method_id") != method_id:
            continue

        origin = payload["declared_origin_class"]

        if (
            include_teacher is not True
            and origin not in {
                "DECLARED_NATIVE_REUSED",
                "DECLARED_NATIVE_DISCOVERED",
                "DECLARED_NATIVE_CONSTRUCTED",
            }
        ):

            excluded.append(record["record_id"])

            continue

        records.append(record)

    return {

        "status": (

            "HISTORICAL_METHOD_CONTEXT_AVAILABLE"

            if records

            else "HISTORICAL_METHOD_NOT_FOUND"
        ),

        "method_id": method_id,

        "records": records,

        "record_count": len(records),

        "excluded_record_ids": excluded,

        "teacher_filter_applied":
            include_teacher is not True,

        "teacher_free_lineage_certified": False,

        "automatic_method_execution": False,

        "automatic_reuse_authorization": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,

        "method_promotion": False,
    }
