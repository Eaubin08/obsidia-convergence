
"""Persistent native learning artifacts.

Original X106-X117 outputs remain unchanged.
Technical persistence does not confer trust,
authorization, stabilization or promotion.
"""

from pathlib import Path
from copy import deepcopy
from contextlib import closing
from importlib import import_module

import hashlib
import inspect
import json
import sqlite3


HERE = Path(__file__).resolve().parent

BINDING_HASH = "de9ad5d1c6a40110e80f3087ea4227dca2e1fc44af4f9c96c68f558c033c94a2"

MAX_RECORD_BYTES = 2 * 1024 * 1024
MAX_LINEAGE_DEPTH = 256
MAX_PARENTS = 16

ARTIFACT_KINDS = {

    "EXPERIENCE",

    "NEGATIVE_EXPERIENCE",

    "METHOD_CANDIDATE",

    "METHOD_REVISION",

    "STABILIZATION_EVIDENCE",

    "INTERNALIZATION_EVIDENCE",

    "TRANSFER_EVIDENCE",

    "TRAJECTORY",

    "GOVERNED_LEARNING_CYCLE",

    "LIFECYCLE_RECORD",

    "SUPERVISION_CHECKPOINT",

    "REPAIR_CONSTRUCTION_OBSERVATION",

    "REPAIR_VERIFICATION_OBSERVATION",

    "REPAIR_ENVIRONMENT_OBSERVATION",

    "REPAIR_NEGATIVE_EXPERIENCE_CANDIDATE",


    "HISTORICAL_HYPOTHESIS",

    "HISTORICAL_REJECTED_METHOD",

    "HISTORICAL_PROCEDURAL_METHOD",

    "HISTORICAL_RETRIEVAL_TRACE",

    "HISTORICAL_EVALUATION",

    "HISTORICAL_ATTEMPT",

}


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


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _database():

    root = _root().resolve()

    path = (

        root

        / "data/native_memory/native_learning"

        / "learning_lifecycle.sqlite3"

    ).resolve()

    if not path.is_relative_to(root):

        raise ValueError("LEARNING_STORE_OUTSIDE_ROOT")

    return path


# ==================================================
# 3. VERIFY NATIVE PRODUCER IDENTITY
# ==================================================

def load_native_learning_bindings():

    raw = (
        HERE / "NATIVE_LEARNING_BINDINGS.json"
    ).read_bytes()

    if hashlib.sha256(raw).hexdigest() != BINDING_HASH:

        raise ValueError("LEARNING_BINDING_HASH_FAILURE")

    return json.loads(raw)["engines"]


def resolve_learning_producer(relative_path, function_name):

    bindings = load_native_learning_bindings()

    if relative_path not in bindings:

        raise ValueError("LEARNING_ENGINE_NOT_REGISTERED")

    binding = bindings[relative_path]

    if function_name not in binding["functions"]:

        raise ValueError("LEARNING_FUNCTION_NOT_REGISTERED")

    path = _root() / relative_path

    if hashlib.sha256(path.read_bytes()).hexdigest() != (
        binding["sha256"]
    ):

        raise ValueError("LEARNING_ENGINE_SOURCE_CHANGED")

    module_name = relative_path.removesuffix(
        ".py"
    ).replace("/", ".")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != path.resolve():

        raise ValueError("LEARNING_ENGINE_ORIGIN_DIVERGENCE")

    function = getattr(module, function_name)

    if not callable(function):

        raise TypeError("LEARNING_PRODUCER_NOT_CALLABLE")

    return function


def _identifier(value):

    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 8192
    ):

        raise ValueError("LEARNING_IDENTIFIER_INVALID")

    return value


def _record_identifier(value):

    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(
            char not in "0123456789abcdef"
            for char in value
        )
    ):

        raise ValueError("LEARNING_RECORD_ID_INVALID")

    return value


def _guard_native_artifact(payload):

    if not isinstance(payload, dict):

        raise TypeError("NATIVE_LEARNING_ARTIFACT_REQUIRED")

    if payload.get("decision_authority") != "KX108_ONLY":

        raise ValueError("LEARNING_AUTHORITY_INVALID")

    if not isinstance(payload.get("status"), str):

        raise ValueError("NATIVE_LEARNING_STATUS_REQUIRED")

    for field in (

        "execution_authorized",

        "memory_write",

        "method_promotion",

        "canonical_write",

        "kernel_mutation",

        "auto_apply",

        "repository_write",

        "emits_act",
    ):

        if field in payload and payload[field] is not False:

            raise ValueError(
                "NATIVE_LEARNING_BOUNDARY_CONFLICT:" + field
            )

    return payload


# ==================================================
# 4. CONTENT-ADDRESSED LIFECYCLE RECORD
# ==================================================

def build_learning_lifecycle_record(

    artifact_kind,

    native_payload,

    producer_path,

    producer_function,

    *,

    session_id,

    method_id=None,

    parent_record_ids=None,
):

    try:

        if artifact_kind not in ARTIFACT_KINDS:

            return _hold("LEARNING_ARTIFACT_KIND_INVALID")

        _identifier(session_id)

        if method_id is not None:

            _identifier(method_id)

        payload = deepcopy(
            _guard_native_artifact(native_payload)
        )

        bindings = load_native_learning_bindings()

        producer = bindings.get(producer_path)

        if producer is None:

            return _hold("UNKNOWN_LEARNING_PRODUCER")

        if producer_function not in producer["functions"]:

            return _hold("UNKNOWN_LEARNING_FUNCTION")

        producer_file = _root() / producer_path

        if hashlib.sha256(
            producer_file.read_bytes()
        ).hexdigest() != producer["sha256"]:

            return _hold("LEARNING_PRODUCER_SOURCE_CHANGED")

        parents = (
            []
            if parent_record_ids is None
            else list(parent_record_ids)
        )

        if len(parents) > MAX_PARENTS:

            return _hold("LEARNING_PARENT_BUDGET_EXCEEDED")

        parents = sorted({

            _record_identifier(value)

            for value in parents
        })

        body = {

            "schema": "F10_LEARNING_LIFECYCLE_RECORD_V1",

            "artifact_kind": artifact_kind,

            "method_id": method_id,

            "session_id": session_id,

            "parent_record_ids": parents,

            "producer": {

                "path": producer_path,

                "function": producer_function,

                "source_sha256": producer["sha256"],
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

        if len(_encode(body)) > MAX_RECORD_BYTES:

            return _hold("LEARNING_RECORD_TOO_LARGE")

        return {

            "status": "LEARNING_LIFECYCLE_RECORD_AVAILABLE",

            "record_id": _digest(body),

            "body": body,

            "disk_write_performed": False,

            "method_promotion": False,

            "decision_authority": "KX108_ONLY",
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 5. NATIVE PRODUCER INVOCATION
# ==================================================

def execute_registered_learning_producer(

    producer_path,

    producer_function,

    arguments,

    *,

    artifact_kind,

    session_id,

    method_id=None,

    parent_record_ids=None,
):

    # The generic producer invocation is intentionally
    # limited to the following advisory constructors.
    # No arbitrary historical function dispatch.

    allowed = {

        "x108_method_internalization",

        "x108_transfer_metrics",

        "x117_method_lifecycle_record",

        "x117_governance_review",
    }

    if producer_function not in allowed:

        return _hold("LEARNING_PRODUCER_NOT_ALLOWLISTED")

    if not isinstance(arguments, dict):

        return _hold("LEARNING_ARGUMENT_MAPPING_REQUIRED")

    try:

        function = resolve_learning_producer(

            producer_path,

            producer_function,
        )

        inputs = deepcopy(arguments)

        if len(_encode(inputs)) > MAX_RECORD_BYTES:

            return _hold("LEARNING_INPUT_BUDGET_EXCEEDED")

        inspect.signature(function).bind(**inputs)

        result = function(**inputs)

        record = build_learning_lifecycle_record(

            artifact_kind=artifact_kind,

            native_payload=result,

            producer_path=producer_path,

            producer_function=producer_function,

            session_id=session_id,

            method_id=method_id,

            parent_record_ids=parent_record_ids,
        )

        return {

            "status": record["status"],

            "native_result": result,

            "lifecycle_record": record,

            "native_producer_invoked": True,

            "method_promotion": False,

            "automatic_reuse_authorization": False,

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
# 6. TRANSACTIONAL LIFECYCLE STORE
# ==================================================

def _connect_write():

    path = _database()

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        path,
        timeout=5,
    )

    try:

        connection.execute("PRAGMA foreign_keys=ON")

        connection.execute("PRAGMA journal_mode=WAL")

        connection.execute("PRAGMA synchronous=FULL")

        version = connection.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if version not in (0, 1):

            raise ValueError("LEARNING_STORE_SCHEMA_INVALID")

        with connection:

            connection.execute("""

                CREATE TABLE IF NOT EXISTS learning_records (

                    record_id TEXT PRIMARY KEY,

                    method_id TEXT,

                    artifact_kind TEXT NOT NULL,

                    native_status TEXT NOT NULL,

                    session_id TEXT NOT NULL,

                    payload BLOB NOT NULL,

                    payload_sha256 TEXT NOT NULL
                )
            """)

            connection.execute("""

                CREATE TABLE IF NOT EXISTS learning_lineage (

                    child_record_id TEXT NOT NULL,

                    parent_record_id TEXT NOT NULL,

                    PRIMARY KEY (
                        child_record_id,
                        parent_record_id
                    ),

                    FOREIGN KEY (child_record_id)
                        REFERENCES learning_records(record_id),

                    FOREIGN KEY (parent_record_id)
                        REFERENCES learning_records(record_id)
                )
            """)

            connection.execute("""

                CREATE INDEX IF NOT EXISTS
                learning_method_idx

                ON learning_records(method_id)
            """)

            connection.execute("PRAGMA user_version=1")

    except Exception:

        connection.close()

        raise

    return connection


def _connect_readonly():

    path = _database()

    if not path.is_file():

        return None

    connection = sqlite3.connect(

        path.as_uri() + "?mode=ro",

        uri=True,

        timeout=5,
    )

    connection.execute("PRAGMA query_only=ON")

    if connection.execute(
        "PRAGMA user_version"
    ).fetchone()[0] != 1:

        connection.close()

        raise ValueError("LEARNING_STORE_SCHEMA_INVALID")

    return connection


def validate_learning_record(record):

    if not isinstance(record, dict):

        raise TypeError("LEARNING_RECORD_REQUIRED")

    record_id = _record_identifier(
        record.get("record_id")
    )

    body = record.get("body")

    if not isinstance(body, dict):

        raise TypeError("LEARNING_RECORD_BODY_REQUIRED")

    if body.get("schema") != (
        "F10_LEARNING_LIFECYCLE_RECORD_V1"
    ):

        raise ValueError("LEARNING_RECORD_SCHEMA_INVALID")

    if _digest(body) != record_id:

        raise ValueError("LEARNING_RECORD_HASH_INVALID")

    if len(_encode(body)) > MAX_RECORD_BYTES:

        raise ValueError("LEARNING_RECORD_TOO_LARGE")

    if body.get("artifact_kind") not in ARTIFACT_KINDS:

        raise ValueError("LEARNING_ARTIFACT_KIND_INVALID")

    _identifier(body["session_id"])

    if body["method_id"] is not None:

        _identifier(body["method_id"])

    if body.get("decision_authority") != "KX108_ONLY":

        raise ValueError("LEARNING_AUTHORITY_INVALID")

    for field in (

        "knowledge_admission",

        "method_promotion",

        "automatic_reuse_authorization",

        "execution_authorized",

        "producer_execution_authenticated",
    ):

        if body.get(field) is not False:

            raise ValueError(
                "LEARNING_RECORD_BOUNDARY_INVALID:" + field
            )

    payload = _guard_native_artifact(

        body["native_payload"]
    )

    if _digest(payload) != body["native_payload_sha256"]:

        raise ValueError("NATIVE_LEARNING_PAYLOAD_CHANGED")

    if payload["status"] != body["native_status"]:

        raise ValueError("NATIVE_LEARNING_STATUS_CHANGED")

    parents = body["parent_record_ids"]

    if not isinstance(parents, list):

        raise TypeError("LEARNING_PARENT_LIST_INVALID")

    if len(parents) > MAX_PARENTS:

        raise ValueError("LEARNING_PARENT_BUDGET_EXCEEDED")

    for parent in parents:

        _record_identifier(parent)

        if parent == record_id:

            raise ValueError("SELF_REFERENCING_LEARNING_RECORD")

    if parents != sorted(set(parents)):

        raise ValueError("LEARNING_PARENT_LIST_NOT_CANONICAL")

    return deepcopy(body)


def persist_learning_record(

    record,

    *,

    explicit_local_save=False,
):

    if explicit_local_save is not True:

        return _hold("EXPLICIT_LOCAL_SAVE_REQUIRED")

    body = validate_learning_record(record)

    record_id = record["record_id"]

    raw = _encode(body)

    inserted = False

    with closing(_connect_write()) as connection:

        with connection:

            connection.execute("BEGIN IMMEDIATE")

            previous = connection.execute(

                "SELECT payload FROM learning_records "
                "WHERE record_id=?",

                (record_id,),
            ).fetchone()

            if previous is not None:

                if previous[0] != raw:

                    raise ValueError(
                        "LEARNING_RECORD_COLLISION"
                    )

            else:

                for parent in body["parent_record_ids"]:

                    exists = connection.execute(

                        "SELECT 1 FROM learning_records "
                        "WHERE record_id=?",

                        (parent,),
                    ).fetchone()

                    if exists is None:

                        raise ValueError(
                            "LEARNING_PARENT_RECORD_MISSING:"
                            + parent
                        )

                connection.execute(

                    """

                    INSERT INTO learning_records

                    VALUES (?, ?, ?, ?, ?, ?, ?)

                    """,

                    (

                        record_id,

                        body["method_id"],

                        body["artifact_kind"],

                        body["native_status"],

                        body["session_id"],

                        raw,

                        hashlib.sha256(raw).hexdigest(),
                    ),
                )

                for parent in body["parent_record_ids"]:

                    connection.execute(

                        """

                        INSERT INTO learning_lineage

                        VALUES (?, ?)

                        """,

                        (record_id, parent),
                    )

                inserted = True

    return {

        "status": (

            "LEARNING_RECORD_PERSISTED"

            if inserted

            else "LEARNING_RECORD_ALREADY_PRESENT"
        ),

        "record_id": record_id,

        "technical_disk_write_performed": inserted,

        "native_status_preserved": True,

        "knowledge_admission": False,

        "method_promotion": False,

        "automatic_reuse_authorization": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# 7. RELOAD AND RECONSTRUCT METHOD HISTORY
# ==================================================

def _read_record(connection, record_id):

    row = connection.execute(

        """

        SELECT payload, payload_sha256

        FROM learning_records

        WHERE record_id=?

        """,

        (record_id,),
    ).fetchone()

    if row is None:

        return None

    raw, digest = row

    if len(raw) > MAX_RECORD_BYTES:

        raise ValueError("PERSISTED_LEARNING_RECORD_TOO_LARGE")

    if hashlib.sha256(raw).hexdigest() != digest:

        raise ValueError("PERSISTED_LEARNING_HASH_INVALID")

    record = {

        "record_id": record_id,

        "body": json.loads(raw),
    }

    body = validate_learning_record(record)

    actual_parents = [

        item[0]

        for item in connection.execute(

            """

            SELECT parent_record_id

            FROM learning_lineage

            WHERE child_record_id=?

            ORDER BY parent_record_id

            """,

            (record_id,),
        )
    ]

    if actual_parents != body["parent_record_ids"]:

        raise ValueError("PERSISTED_LEARNING_LINEAGE_DIVERGENCE")

    return record


def reload_learning_record(record_id):

    _record_identifier(record_id)

    connection = _connect_readonly()

    if connection is None:

        return _hold("LEARNING_STORE_NOT_INITIALIZED")

    with closing(connection):

        record = _read_record(
            connection,
            record_id,
        )

    if record is None:

        return _hold("LEARNING_RECORD_NOT_FOUND")

    return {

        "status": "LEARNING_RECORD_RELOADED",

        "record": record,

        "method_promotion": False,

        "automatic_reuse_authorization": False,

        "decision_authority": "KX108_ONLY",

        "memory_write": False,
    }


def reconstruct_learning_lineage(record_id):

    _record_identifier(record_id)

    connection = _connect_readonly()

    if connection is None:

        return _hold("LEARNING_STORE_NOT_INITIALIZED")

    visited = set()

    active = set()

    ordered = []

    with closing(connection):

        def visit(current):

            if current in active:

                raise ValueError("LEARNING_LINEAGE_CYCLE")

            if current in visited:

                return

            if len(visited) + len(active) >= MAX_LINEAGE_DEPTH:

                raise ValueError("LEARNING_LINEAGE_BUDGET")

            record = _read_record(
                connection,
                current,
            )

            if record is None:

                raise ValueError(
                    "LEARNING_LINEAGE_RECORD_MISSING:"
                    + current
                )

            active.add(current)

            for parent in record["body"]["parent_record_ids"]:

                visit(parent)

            active.remove(current)

            visited.add(current)

            ordered.append(record)

        visit(record_id)

    return {

        "status": "LEARNING_LINEAGE_RECONSTRUCTED",

        "terminal_record_id": record_id,

        "records": ordered,

        "record_count": len(ordered),

        "lineage_sha256": _digest(ordered),

        "native_statuses": [

            row["body"]["native_status"]

            for row in ordered
        ],

        "method_promotion": False,

        "automatic_reuse_authorization": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# 8. METHOD EXPERIENCE INVENTORY
# ==================================================

def reload_method_experiences(method_id, limit=64):

    _identifier(method_id)

    if type(limit) is not int or not 1 <= limit <= 256:

        return _hold("LEARNING_INVENTORY_LIMIT_INVALID")

    connection = _connect_readonly()

    if connection is None:

        return _hold("LEARNING_STORE_NOT_INITIALIZED")

    records = []

    with closing(connection):

        rows = list(connection.execute(

            """

            SELECT record_id

            FROM learning_records

            WHERE method_id=?

            ORDER BY record_id

            LIMIT ?

            """,

            (method_id, limit + 1),
        ))

        for (record_id,) in rows[:limit]:

            records.append(

                _read_record(
                    connection,
                    record_id,
                )
            )

    return {

        "status": (

            "METHOD_EXPERIENCES_AVAILABLE"

            if records

            else "METHOD_EXPERIENCES_NOT_FOUND"
        ),

        "method_id": method_id,

        "records": records,

        "record_count": len(records),

        "truncated": len(rows) > limit,

        "native_statuses_preserved": True,

        "latest_revision_selected": False,

        "automatic_method_selection": False,

        "method_promotion": False,

        "automatic_reuse_authorization": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }
