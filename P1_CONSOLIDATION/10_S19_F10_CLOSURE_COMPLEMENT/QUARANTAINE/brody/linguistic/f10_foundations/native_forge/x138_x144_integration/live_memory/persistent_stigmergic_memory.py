
"""Persistent stigmergic observations.

Technical local persistence of executed observations.
No permanent knowledge admission.
No independent consensus inference.
"""

from pathlib import Path
from collections import defaultdict
from copy import deepcopy
from contextlib import closing

import hashlib
import json
import sqlite3

from .multidimensional_memory import (
    relation_identity,
    project_stigmergic_observations,
)


SCHEMA_VERSION = 1

MAX_EVENTS_PER_CYCLE = 128

MAX_RELOADED_EVENTS = 4096

MAX_PAYLOAD_BYTES = 2 * 1024 * 1024

ROLES = {

    "ANT_EXPLORER",

    "BEE_FORAGER",

    "BEE_OBSERVER_NOT_CONFIRMED",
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



def _trace_digest(value):

    # Match the actual exploration worker serialization.
    # Cycle and database payload hashing remain unchanged.

    return hashlib.sha256(

        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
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

        "knowledge_admission": False,
    }


def _root():

    for parent in Path(__file__).resolve().parents:

        if (

            parent

            / "brody/orchestration/session_orchestrator.py"

        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _database_path():

    root = _root().resolve()

    path = (

        root

        / "data/native_memory/stigmergic_memory"

        / "observations.sqlite3"

    ).resolve()

    if not path.is_relative_to(root):

        raise ValueError("STIGMERGIC_PATH_OUTSIDE_ROOT")

    return path


def _identifier(value):

    if (

        not isinstance(value, str)

        or not 1 <= len(value) <= 8192
    ):

        raise ValueError("OBSERVATION_IDENTIFIER_INVALID")

    return value


# ==================================================
# 3. TRANSACTIONAL TECHNICAL STORE
# ==================================================

def _connect_write():

    path = _database_path()

    path.parent.mkdir(

        parents=True,

        exist_ok=True,
    )

    connection = sqlite3.connect(

        path,

        timeout=5,
    )

    connection.execute("PRAGMA foreign_keys=ON")

    connection.execute("PRAGMA journal_mode=WAL")

    connection.execute("PRAGMA synchronous=FULL")

    version = connection.execute(

        "PRAGMA user_version"

    ).fetchone()[0]

    if version not in (0, SCHEMA_VERSION):

        connection.close()

        raise ValueError("STIGMERGIC_SCHEMA_DIVERGENCE")

    try:

        with connection:

            connection.execute("""

                CREATE TABLE IF NOT EXISTS cycles (

                    cycle_id TEXT PRIMARY KEY,

                    payload BLOB NOT NULL,

                    payload_sha256 TEXT NOT NULL,

                    session_id TEXT NOT NULL,

                    event_count INTEGER NOT NULL
                )
            """)

            connection.execute("""

                CREATE TABLE IF NOT EXISTS observations (

                    event_id TEXT PRIMARY KEY,

                    relation_id TEXT NOT NULL,

                    actor_id TEXT NOT NULL,

                    role TEXT NOT NULL,

                    evidence_ref TEXT NOT NULL,

                    payload BLOB NOT NULL,

                    payload_sha256 TEXT NOT NULL
                )
            """)

            connection.execute("""

                CREATE TABLE IF NOT EXISTS cycle_events (

                    cycle_id TEXT NOT NULL,

                    event_id TEXT NOT NULL,

                    PRIMARY KEY (cycle_id, event_id),

                    FOREIGN KEY (cycle_id)
                        REFERENCES cycles(cycle_id),

                    FOREIGN KEY (event_id)
                        REFERENCES observations(event_id)
                )
            """)

            connection.execute("""

                CREATE INDEX IF NOT EXISTS
                observations_relation_idx

                ON observations(relation_id)
            """)

            connection.execute(

                "PRAGMA user_version=1"
            )

    except Exception:

        connection.close()

        raise

    return connection


def _connect_readonly():

    path = _database_path()

    if not path.is_file():

        return None

    connection = sqlite3.connect(

        path.as_uri() + "?mode=ro",

        uri=True,

        timeout=5,
    )

    connection.execute("PRAGMA query_only=ON")

    version = connection.execute(

        "PRAGMA user_version"

    ).fetchone()[0]

    if version != SCHEMA_VERSION:

        connection.close()

        raise ValueError("STIGMERGIC_SCHEMA_DIVERGENCE")

    return connection


# ==================================================
# 4. VALIDATE EXECUTED OBSERVATION EVENTS
# ==================================================

def build_stigmergic_cycle_record(

    swarm_cycle,

    active_graph,

    session_id,
):

    if not isinstance(swarm_cycle, dict):

        return _hold("LOCAL_SWARM_CYCLE_REQUIRED")

    if swarm_cycle.get("status") != (

        "LOCAL_SWARM_EXPLORATION_EXECUTED"
    ):

        return _hold("LOCAL_SWARM_NOT_EXECUTED")

    if swarm_cycle.get("decision_authority") != (

        "KX108_ONLY"
    ):

        return _hold("SWARM_AUTHORITY_INVALID")

    if swarm_cycle.get("memory_write") is not False:

        return _hold("SWARM_BOUNDARY_INVALID")

    if swarm_cycle.get("execution_authorized") is not False:

        return _hold("SWARM_EXECUTION_BOUNDARY_INVALID")

    if swarm_cycle.get("actor_model") != (

        "DETERMINISTIC_LOCAL_WORKERS"
    ):

        return _hold("LOCAL_WORKER_ORIGIN_REQUIRED")

    _identifier(session_id)

    if not isinstance(active_graph, dict):

        return _hold("ACTIVE_GRAPH_REQUIRED")

    layer = active_graph.get("active_layer")

    if not isinstance(layer, dict):

        return _hold("ACTIVE_LAYER_REQUIRED")

    known = {

        relation_identity(link): link

        for link in layer.get("links", [])

        if (

            link.get("governance") == "KX108_ONLY"

            and link.get("type") not in {

                "CONFLICT",

                "HYPOTHETICAL",
            }
        )
    }

    events = swarm_cycle.get("observation_events")

    if not isinstance(events, list):

        return _hold("OBSERVATION_EVENT_LIST_REQUIRED")

    if not 1 <= len(events) <= MAX_EVENTS_PER_CYCLE:

        return _hold("OBSERVATION_EVENT_BUDGET_INVALID")

    traces = []

    for key in (

        "ant_exploration",

        "bee_inspection",
    ):

        part = swarm_cycle.get(key)

        if not isinstance(part, dict):

            return _hold("WORKER_TRACE_UNAVAILABLE")

        records = part.get("traces")

        if not isinstance(records, list):

            return _hold("WORKER_TRACE_LIST_REQUIRED")

        traces.extend(records)

    trace_index = {}

    for trace in traces:

        if not isinstance(trace, dict):

            return _hold("WORKER_TRACE_INVALID")

        identity = _trace_digest(trace)

        if identity in trace_index:

            return _hold("DUPLICATE_WORKER_TRACE")

        trace_index[identity] = trace

    accepted = []

    seen = set()

    for event in events:

        if not isinstance(event, dict):

            return _hold("OBSERVATION_EVENT_INVALID")

        event_id = _identifier(event.get("event_id"))

        relation_id = _identifier(event.get("relation_id"))

        actor_id = _identifier(event.get("actor_id"))

        evidence_ref = _identifier(event.get("evidence_ref"))

        role = event.get("role")

        if role not in ROLES:

            return _hold("OBSERVATION_ROLE_INVALID")

        if event.get("decision_authority") != (

            "KX108_ONLY"
        ):

            return _hold("OBSERVATION_AUTHORITY_INVALID")

        if event_id in seen:

            return _hold("DUPLICATE_EVENT_IN_CYCLE")

        seen.add(event_id)

        link = known.get(relation_id)

        if link is None:

            return _hold("OBSERVATION_RELATION_UNAVAILABLE")

        if evidence_ref != link["evidence"]:

            return _hold("OBSERVATION_PROVENANCE_DIVERGENCE")

        trace = trace_index.get(event_id)

        if trace is None:

            return _hold("EVENT_WITHOUT_MATCHING_TRACE")

        if trace.get("actor_id") != actor_id:

            return _hold("TRACE_ACTOR_DIVERGENCE")

        if trace.get("relation_id") != relation_id:

            return _hold("TRACE_RELATION_DIVERGENCE")

        if role == "ANT_EXPLORER":

            if trace.get("operation") != (

                "ACTUAL_ADJACENCY_TRAVERSAL"
            ):

                return _hold("ANT_TRACE_OPERATION_INVALID")

        else:

            if trace.get("operation") != (

                "ACTUAL_PROVENANCE_MEMBERSHIP_CHECK"
            ):

                return _hold("BEE_TRACE_OPERATION_INVALID")

            if trace.get("evidence_ref") != evidence_ref:

                return _hold("BEE_TRACE_PROVENANCE_INVALID")

            expected = (

                role == "BEE_FORAGER"
            )

            if trace.get("reference_active") is not expected:

                return _hold("BEE_ROLE_TRACE_DIVERGENCE")

            if trace.get("reference_rejected") is not False:

                return _hold("REJECTED_PROOF_OBSERVATION")

        accepted.append({

            "event": deepcopy(event),

            "trace": deepcopy(trace),

            "relation": deepcopy(link),
        })

    accepted.sort(

        key=lambda row: row["event"]["event_id"]
    )

    body = {

        "schema": "F10_STIGMERGIC_CYCLE_V1",

        "session_id": session_id,

        "global_map_sha256":

            active_graph.get("global_map_sha256"),

        "observations": accepted,

        "event_count": len(accepted),

        "proof_authenticity_verified": False,

        "knowledge_admission": False,

        "independent_consensus": False,

        "decision_authority": "KX108_ONLY",
    }

    if len(_encode(body)) > MAX_PAYLOAD_BYTES:

        return _hold("STIGMERGIC_PAYLOAD_TOO_LARGE")

    return {

        "status": "STIGMERGIC_CYCLE_RECORD_AVAILABLE",

        "cycle_id": _digest(body),

        "body": body,

        "disk_write_performed": False,

        "knowledge_admission": False,

        "decision_authority": "KX108_ONLY",
    }


# ==================================================
# 5. SAVE OBSERVATIONS WITHOUT DOUBLE COUNTING
# ==================================================

def persist_stigmergic_cycle(

    record,

    *,

    explicit_local_save=False,
):

    if explicit_local_save is not True:

        return _hold("EXPLICIT_LOCAL_SAVE_REQUIRED")

    if record.get("status") != (

        "STIGMERGIC_CYCLE_RECORD_AVAILABLE"
    ):

        return _hold("VALID_CYCLE_RECORD_REQUIRED")

    body = record["body"]

    cycle_id = record["cycle_id"]

    if _digest(body) != cycle_id:

        return _hold("CYCLE_HASH_DIVERGENCE")

    if body.get("schema") != "F10_STIGMERGIC_CYCLE_V1":

        return _hold("CYCLE_SCHEMA_DIVERGENCE")

    if body.get("decision_authority") != "KX108_ONLY":

        return _hold("CYCLE_AUTHORITY_DIVERGENCE")

    if body.get("knowledge_admission") is not False:

        return _hold("CYCLE_ADMISSION_BOUNDARY_INVALID")

    if body.get("independent_consensus") is not False:

        return _hold("CYCLE_CONSENSUS_BOUNDARY_INVALID")

    if body.get("proof_authenticity_verified") is not False:

        return _hold("CYCLE_PROOF_BOUNDARY_INVALID")

    rows = body["observations"]

    if not isinstance(rows, list):

        return _hold("CYCLE_OBSERVATIONS_INVALID")

    if not 1 <= len(rows) <= MAX_EVENTS_PER_CYCLE:

        return _hold("CYCLE_EVENT_BUDGET_INVALID")

    if body.get("event_count") != len(rows):

        return _hold("CYCLE_EVENT_COUNT_DIVERGENCE")

    raw = _encode(body)

    if len(raw) > MAX_PAYLOAD_BYTES:

        return _hold("CYCLE_PAYLOAD_TOO_LARGE")

    inserted_events = 0

    with closing(_connect_write()) as connection:

        with connection:

            connection.execute("BEGIN IMMEDIATE")

            previous = connection.execute(

                "SELECT payload FROM cycles WHERE cycle_id=?",

                (cycle_id,),
            ).fetchone()

            if previous is not None:

                if previous[0] != raw:

                    raise ValueError("EXISTING_CYCLE_DIVERGENCE")

            else:

                connection.execute(

                    """

                    INSERT INTO cycles

                    VALUES (?, ?, ?, ?, ?)

                    """,

                    (

                        cycle_id,

                        raw,

                        hashlib.sha256(raw).hexdigest(),

                        body["session_id"],

                        len(rows),
                    ),
                )

            for row in rows:

                event = row["event"]

                trace = row["trace"]

                link = row["relation"]

                if _trace_digest(trace) != event["event_id"]:

                    raise ValueError("EVENT_TRACE_HASH_INVALID")

                if relation_identity(link) != event["relation_id"]:

                    raise ValueError("EVENT_RELATION_HASH_INVALID")

                payload = _encode(row)

                existing = connection.execute(

                    """

                    SELECT payload FROM observations

                    WHERE event_id=?

                    """,

                    (event["event_id"],),
                ).fetchone()

                if existing is not None:

                    if existing[0] != payload:

                        raise ValueError("EVENT_ID_COLLISION")

                else:

                    connection.execute(

                        """

                        INSERT INTO observations

                        VALUES (?, ?, ?, ?, ?, ?, ?)

                        """,

                        (

                            event["event_id"],

                            event["relation_id"],

                            event["actor_id"],

                            event["role"],

                            event["evidence_ref"],

                            payload,

                            hashlib.sha256(payload).hexdigest(),
                        ),
                    )

                    inserted_events += 1

                connection.execute(

                    """

                    INSERT OR IGNORE INTO cycle_events

                    VALUES (?, ?)

                    """,

                    (

                        cycle_id,

                        event["event_id"],
                    ),
                )

    return {

        "status": "STIGMERGIC_CYCLE_PERSISTED",

        "cycle_id": cycle_id,

        "cycle_event_count": len(rows),

        "new_event_count": inserted_events,

        "already_present_event_count":

            len(rows) - inserted_events,

        "technical_disk_write_performed": True,

        "knowledge_admission": False,

        "proof_authenticity_verified": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# 6. RELOAD ONLY CURRENTLY ADMISSIBLE RELATIONS
# ==================================================

def reload_stigmergic_context(

    active_graph,

    active_session,
):

    ledger = getattr(

        active_session,

        "cognitive_ledger",

        None,
    )

    if not isinstance(ledger, dict):

        return _hold("SESSION_LEDGER_REQUIRED")

    before = _digest(ledger)

    active_values = ledger.get("active_proofs", [])

    rejected_values = ledger.get("rejected_proofs", [])

    for values in (active_values, rejected_values):

        if not isinstance(values, (list, tuple)):

            return _hold("SESSION_PROOF_LIST_INVALID")

        if any(

            not isinstance(value, str)

            for value in values
        ):

            return _hold("SESSION_PROOF_REFERENCE_INVALID")

    active_proofs = set(active_values)

    rejected_proofs = set(rejected_values)

    layer = active_graph.get("active_layer")

    if not isinstance(layer, dict):

        return _hold("ACTIVE_LAYER_UNAVAILABLE")

    known = {}

    for link in layer.get("links", []):

        if link.get("governance") != "KX108_ONLY":

            continue

        if link.get("type") in {

            "CONFLICT",

            "HYPOTHETICAL",
        }:

            continue

        reference = link["evidence"]

        if reference in rejected_proofs:

            continue

        if reference not in active_proofs:

            continue

        known[relation_identity(link)] = link

    if not known:

        return _hold("NO_CURRENTLY_ADMISSIBLE_RELATION")

    connection = _connect_readonly()

    if connection is None:

        return {

            "status": "NO_PERSISTED_STIGMERGIC_MEMORY",

            "observations": [],

            "distinct_actor_features": [],

            "knowledge_admission": False,
        }

    accepted = []

    truncated = False

    with closing(connection):

        for rid in sorted(known):

            remaining = MAX_RELOADED_EVENTS - len(accepted)

            if remaining <= 0:

                truncated = True

                break

            rows = connection.execute(

                """

                SELECT payload, payload_sha256

                FROM observations

                WHERE relation_id=?

                ORDER BY event_id

                LIMIT ?

                """,

                (

                    rid,

                    remaining + 1,
                ),
            )

            for index, (raw, digest) in enumerate(rows):

                if index >= remaining:

                    truncated = True

                    break

                if hashlib.sha256(raw).hexdigest() != digest:

                    return _hold("PERSISTED_EVENT_HASH_INVALID")

                row = json.loads(raw)

                event = row["event"]

                trace = row["trace"]

                if _trace_digest(trace) != event["event_id"]:

                    return _hold("PERSISTED_TRACE_HASH_INVALID")

                if relation_identity(row["relation"]) != rid:

                    return _hold("PERSISTED_RELATION_HASH_INVALID")

                if event["relation_id"] != rid:

                    return _hold("PERSISTED_EVENT_RELATION_INVALID")

                if event["evidence_ref"] != known[rid]["evidence"]:

                    continue

                if event["role"] not in ROLES:

                    return _hold("PERSISTED_EVENT_ROLE_INVALID")

                accepted.append(event)

    # Deduplicate actor identity across all cycles.

    groups = defaultdict(

        lambda: {

            role: set()

            for role in ROLES
        }
    )

    for event in accepted:

        groups[event["relation_id"]][

            event["role"]

        ].add(event["actor_id"])

    features = []

    for rid in sorted(groups):

        actors = groups[rid]

        confirmed = actors["BEE_FORAGER"]

        unconfirmed = (

            actors["BEE_OBSERVER_NOT_CONFIRMED"]

            - confirmed
        )

        features.append({

            "relation_id": rid,

            "ant_distinct_explorers":

                len(actors["ANT_EXPLORER"]),

            "bee_distinct_foragers":

                len(confirmed),

            "bee_distinct_observers_not_confirmed":

                len(unconfirmed),

            "actor_identity_basis":

                "DETERMINISTIC_LOCAL_WORKER_ID",

            "independent_confirmation_count":

                None,
        })

    if before != _digest(active_session.cognitive_ledger):

        return _hold("SESSION_LEDGER_CHANGED_DURING_RELOAD")

    return {

        "schema": "F10_PERSISTED_STIGMERGIC_CONTEXT_V1",

        "status": (

            "PERSISTED_STIGMERGIC_CONTEXT_AVAILABLE"

            if accepted

            else "NO_MATCHING_PERSISTED_OBSERVATION"
        ),

        "observations": accepted,

        "distinct_actor_features": features,

        "observation_count": len(accepted),

        "relation_count": len(features),

        "truncated": truncated,

        "current_proof_references_checked": True,

        "historical_actor_duplicates_removed": True,

        "rejected_relations_activated": False,

        "proof_authenticity_verified": False,

        "independent_consensus_claimed": False,

        "persistent_pheromone_algorithm": None,

        "knowledge_admission": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# 7. NORMAL TURN TECHNICAL PERSISTENCE CONTEXT
# ==================================================

def build_stigmergic_persistence_context(

    activation_context,

    swarm_cycle,

    active_session,

    *,

    explicit_local_save=False,
):

    try:

        if activation_context.get("status") != (

            "ACTIVE_FRACTAL_CONTEXT_AVAILABLE"
        ):

            return _hold("FRACTAL_ACTIVATION_REQUIRED")

        graph = activation_context["active_graph"]

        previous = reload_stigmergic_context(

            graph,

            active_session,
        )

        candidate = build_stigmergic_cycle_record(

            swarm_cycle,

            graph,

            getattr(active_session, "session_id", None),
        )

        save = {

            "status": "TECHNICAL_SAVE_NOT_ENABLED",

            "disk_write_performed": False,
        }

        if (

            explicit_local_save is True

            and candidate.get("status") == (

                "STIGMERGIC_CYCLE_RECORD_AVAILABLE"
            )
        ):

            save = persist_stigmergic_cycle(

                candidate,

                explicit_local_save=True,
            )

        return {

            "schema": "F10_STIGMERGIC_PERSISTENCE_CONTEXT_V1",

            "status": "STIGMERGIC_PERSISTENCE_CONTEXT_BUILT",

            "previous_observations": previous,

            "current_cycle_candidate": candidate,

            "technical_save": save,

            "historical_context_available":

                previous.get("status") == (

                    "PERSISTED_STIGMERGIC_CONTEXT_AVAILABLE"
                ),

            "automatic_knowledge_admission": False,

            "historical_observations_as_new_votes": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,
        }

    except Exception as exc:

        return _hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )
