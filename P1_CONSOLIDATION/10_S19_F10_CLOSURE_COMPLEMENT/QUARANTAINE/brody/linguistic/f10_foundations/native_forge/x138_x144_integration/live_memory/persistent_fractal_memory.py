
"""Persistent fractal session checkpoints.

Technical persistence only.
No automatic promotion or knowledge admission.
"""

from pathlib import Path
from copy import deepcopy
from collections import defaultdict, deque

import hashlib
import json
import os
import re
import tempfile

from .live_session_memory import (
    project_live_session_graph,
    _resolve,
)


SCHEMA = "F10_FRACTAL_CHECKPOINT_V1"

MAX_BYTES = 16 * 1024 * 1024
MAX_LINKS = 4096
MAX_NODES = 8192

ATTRIBUTES = {
    "source",
    "target",
    "type",
    "strength",
    "direction",
    "evidence",
    "governance",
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


def _root():

    for parent in Path(__file__).resolve().parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _store():

    root = _root().resolve()

    path = (
        root
        / "data/native_memory/fractal_checkpoints"
    ).resolve()

    if not path.is_relative_to(root):

        raise ValueError("FRACTAL_STORE_OUTSIDE_ROOT")

    return path


def _identifier(value):

    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 256
    ):

        raise ValueError("MEMORY_IDENTIFIER_INVALID")

    return value


def _checkpoint_path(checkpoint_id):

    if not isinstance(checkpoint_id, str):

        raise TypeError("CHECKPOINT_ID_INVALID")

    if not re.fullmatch(
        r"[0-9a-f]{64}",
        checkpoint_id,
    ):

        raise ValueError("CHECKPOINT_ID_INVALID")

    base = _store()

    path = (
        base / (checkpoint_id + ".json")
    ).resolve()

    if path.parent != base:

        raise ValueError("CHECKPOINT_PATH_INVALID")

    return path


def _validate_links(links):

    if (
        not isinstance(links, list)
        or len(links) > MAX_LINKS
    ):

        raise ValueError("FRACTAL_LINK_BUDGET_INVALID")

    for link in links:

        if not isinstance(link, dict):

            raise TypeError("FRACTAL_LINK_INVALID")

        if not ATTRIBUTES <= set(link):

            raise ValueError("FRACTAL_ATTRIBUTES_MISSING")

        for key in ATTRIBUTES:

            if (
                not isinstance(link[key], str)
                or not link[key].strip()
                or len(link[key]) > 8192
            ):

                raise ValueError(
                    "FRACTAL_ATTRIBUTE_INVALID:" + key
                )

        if link["governance"] != "KX108_ONLY":

            raise ValueError("FRACTAL_AUTHORITY_INVALID")

    validate = _resolve(
        "brody.memory.fractal",
        "validate_and_filter_fractal_links",
    )

    accepted, rejected = validate(
        deepcopy(links),
        require_verified_evidence=True,
    )

    rows = [
        item.to_dict()
        for item in accepted
    ]

    if len(rows) != len(links) or rejected:

        raise ValueError("NATIVE_FRACTAL_VALIDATION_REJECTED")

    nodes = {
        node
        for row in rows
        for node in (
            row["source"],
            row["target"],
        )
    }

    if len(nodes) > MAX_NODES:

        raise ValueError("FRACTAL_NODE_BUDGET_EXCEEDED")

    return rows


# ==================================================
# CHECKPOINT CONSTRUCTION
# ==================================================

def build_fractal_checkpoint(active_session):
    from .live_session_memory import _f10_original_live_session_graph
    session_id = _identifier(getattr(active_session, 'session_id', None))
    graph = _f10_original_live_session_graph(active_session)
    if graph.get('status') not in {'LIVE_SESSION_GRAPH_AVAILABLE', 'EMPTY_SESSION_GRAPH'}:
        return {'status': 'HOLD', 'reason': 'LIVE_GRAPH_UNAVAILABLE', 'projection': graph}
    links = _validate_links(graph['global_links'])
    body = {'schema': SCHEMA, 'origin_session_id': session_id, 'links': links, 'links_sha256': _digest(links), 'session_ledger_sha256': graph['session_ledger_sha256'], 'proof_references': sorted({link['evidence'] for link in links}), 'proof_authenticity_verified': False, 'knowledge_admission': False, 'method_promotion': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False}
    return {'status': 'CHECKPOINT_CANDIDATE', 'checkpoint_id': _digest(body), 'body': body, 'disk_write_performed': False, 'automatic_admission': False, 'decision_authority': 'KX108_ONLY'}


# ==================================================
# CHECKPOINT INTEGRITY
# ==================================================

def validate_checkpoint(checkpoint):

    if not isinstance(checkpoint, dict):

        raise TypeError("CHECKPOINT_MAPPING_REQUIRED")

    body = checkpoint.get("body")

    if not isinstance(body, dict):

        raise TypeError("CHECKPOINT_BODY_REQUIRED")

    if body.get("schema") != SCHEMA:

        raise ValueError("CHECKPOINT_SCHEMA_INVALID")

    checkpoint_id = checkpoint.get(
        "checkpoint_id"
    )

    if _digest(body) != checkpoint_id:

        raise ValueError("CHECKPOINT_HASH_INVALID")

    _identifier(body["origin_session_id"])

    if body.get("decision_authority") != "KX108_ONLY":

        raise ValueError("CHECKPOINT_AUTHORITY_INVALID")

    for field in (
        "proof_authenticity_verified",
        "knowledge_admission",
        "method_promotion",
        "execution_authorized",
    ):

        if body.get(field) is not False:

            raise ValueError(
                "CHECKPOINT_BOUNDARY_INVALID:" + field
            )

    links = body["links"]

    if _digest(links) != body["links_sha256"]:

        raise ValueError("CHECKPOINT_LINK_HASH_INVALID")

    _validate_links(links)

    expected_refs = sorted({
        row["evidence"]
        for row in links
    })

    if body.get("proof_references") != expected_refs:

        raise ValueError("CHECKPOINT_PROVENANCE_INVALID")

    return deepcopy(body)


# ==================================================
# EXPLICIT TECHNICAL PERSISTENCE
# ==================================================

def persist_fractal_checkpoint(
    checkpoint,
    *,
    explicit_local_save=False,
):

    if explicit_local_save is not True:

        return {
            "status": "HOLD",
            "reason": "EXPLICIT_LOCAL_SAVE_REQUIRED",
            "disk_write_performed": False,
        }

    body = validate_checkpoint(
        checkpoint
    )

    checkpoint_id = checkpoint["checkpoint_id"]

    record = {
        "checkpoint_id": checkpoint_id,
        "body": body,
    }

    raw = _encode(record)

    if len(raw) > MAX_BYTES:

        raise ValueError("CHECKPOINT_SIZE_LIMIT")

    path = _checkpoint_path(
        checkpoint_id
    )

    if path.exists():

        if path.read_bytes() != raw:

            raise ValueError(
                "EXISTING_CHECKPOINT_DIVERGENCE"
            )

        return {
            "status": "CHECKPOINT_ALREADY_PRESENT",
            "checkpoint_id": checkpoint_id,
            "disk_write_performed": False,
            "knowledge_admission": False,
            "decision_authority": "KX108_ONLY",
        }

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fd, temporary_name = tempfile.mkstemp(
        prefix=".fractal-",
        suffix=".tmp",
        dir=path.parent,
    )

    temporary = Path(temporary_name)

    try:

        with os.fdopen(fd, "wb") as stream:

            stream.write(raw)

            stream.flush()

            os.fsync(stream.fileno())

        # Publish immutable content without replacing
        # an existing checkpoint.

        try:

            os.link(temporary, path)

            written = True

        except FileExistsError:

            if path.read_bytes() != raw:

                raise ValueError(
                    "CONCURRENT_CHECKPOINT_DIVERGENCE"
                )

            written = False

        return {
            "status": "CHECKPOINT_PERSISTED",
            "checkpoint_id": checkpoint_id,
            "disk_write_performed": written,
            "knowledge_admission": False,
            "method_promotion": False,
            "decision_authority": "KX108_ONLY",
        }

    finally:

        if temporary.exists():

            temporary.unlink()


# ==================================================
# RELOAD WITHOUT AUTOMATIC KNOWLEDGE ADMISSION
# ==================================================

def reload_fractal_checkpoint(checkpoint_id):

    path = _checkpoint_path(checkpoint_id)

    if not path.is_file():

        return {
            "status": "HOLD",
            "reason": "CHECKPOINT_NOT_FOUND",
        }

    with path.open("rb") as stream:

        raw = stream.read(MAX_BYTES + 1)

    if len(raw) > MAX_BYTES:

        raise ValueError("CHECKPOINT_SIZE_LIMIT")

    record = json.loads(raw)

    body = validate_checkpoint(record)

    if record["checkpoint_id"] != checkpoint_id:

        raise ValueError("CHECKPOINT_ID_DIVERGENCE")

    return {
        "status": "CHECKPOINT_RELOADED",

        "checkpoint_id": checkpoint_id,

        "body": body,

        "disk_read_performed": True,

        "session_ledger_mutated": False,

        "knowledge_admission": False,

        "proof_authenticity_verified": False,

        "decision_authority": "KX108_ONLY",
    }


# ==================================================
# CROSS-SESSION CANDIDATE PROJECTION
# ==================================================

def project_checkpoint_continuity(
    active_session,
    checkpoint_id,
):

    restored = reload_fractal_checkpoint(
        checkpoint_id
    )

    if restored["status"] != "CHECKPOINT_RELOADED":

        return restored

    ledger = getattr(
        active_session,
        "cognitive_ledger",
        None,
    )

    if not isinstance(ledger, dict):

        return {
            "status": "HOLD",
            "reason": "CURRENT_SESSION_LEDGER_UNAVAILABLE",
        }

    before = _digest(ledger)

    active_values = ledger.get("active_proofs", [])
    rejected_values = ledger.get("rejected_proofs", [])

    for values in (active_values, rejected_values):

        if not isinstance(values, (tuple, list)):

            raise TypeError("SESSION_PROOF_LIST_INVALID")

        if any(not isinstance(value, str) for value in values):

            raise ValueError("SESSION_PROOF_REFERENCE_INVALID")

    active = set(active_values)
    rejected = set(rejected_values)

    accepted = []
    held = []

    for row in restored["body"]["links"]:

        evidence = row["evidence"]

        if evidence in rejected:

            held.append({
                "link": row,
                "reason": "CURRENT_SESSION_PROOF_REJECTED",
            })

        elif evidence not in active:

            held.append({
                "link": row,
                "reason": "CURRENT_SESSION_PROOF_NOT_ACTIVE",
            })

        else:

            accepted.append(row)

    if before != _digest(
        active_session.cognitive_ledger
    ):

        raise RuntimeError("SESSION_LEDGER_CHANGED")

    return {
        "schema": "F10_FRACTAL_CONTINUITY_CONTEXT_V1",

        "status": "CONTINUITY_CANDIDATES_AVAILABLE",

        "checkpoint_id": checkpoint_id,

        "origin_session_id":
            restored["body"]["origin_session_id"],

        "current_session_id":
            getattr(active_session, "session_id", None),

        "eligible_links": accepted,

        "held_links": held,

        "eligible_link_count": len(accepted),

        "held_link_count": len(held),

        "current_proof_references_checked": True,

        "proof_authenticity_verified": False,

        "session_ledger_mutated": False,

        "automatic_relation_admission": False,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,
    }


# ==================================================
# EXPLICIT SESSION CHECKPOINT ASSOCIATION
# ==================================================

def associate_checkpoint(
    active_session,
    checkpoint_id,
):

    restored = reload_fractal_checkpoint(
        checkpoint_id
    )

    if restored["status"] != "CHECKPOINT_RELOADED":

        return restored

    # Process-local association only.
    # No mutation of the native cognitive ledger.

    active_session.f10_fractal_checkpoint_id = checkpoint_id

    return {
        "status": "SESSION_CHECKPOINT_ASSOCIATED",
        "checkpoint_id": checkpoint_id,
        "knowledge_admission": False,
        "session_ledger_mutated": False,
        "decision_authority": "KX108_ONLY",
    }



def _session_checkpoint_digest(value):

    import hashlib
    import json

    return hashlib.sha256(

        json.dumps(

            value,

            sort_keys=True,

            ensure_ascii=False,

            allow_nan=False,

            separators=(",", ":"),

        ).encode("utf-8")

    ).hexdigest()


def _session_checkpoint_hold(reason, **details):

    return {

        "status": "HOLD",

        "reason": reason,

        **details,

        "decision_authority": "KX108_ONLY",

        "execution_authorized": False,

        "memory_write": False,

        "knowledge_admission": False,

        "method_promotion": False,
    }


def _session_checkpoint_root():

    from pathlib import Path

    for directory in Path(__file__).resolve().parents:

        if (
            (directory / "brody").is_dir()

            and (directory / "periphery").is_dir()
        ):

            return (

                directory

                / "data"

                / "native_memory"

                / "fractal_checkpoints"

                / "session_associations"
            )

    raise RuntimeError(
        "CANONICAL_REPOSITORY_NOT_FOUND"
    )


def _session_checkpoint_directory(session_id):

    import hashlib

    if (
        not isinstance(session_id, str)
        or not session_id
        or len(session_id) > 1024
    ):

        raise ValueError("SESSION_ID_INVALID")

    identity = hashlib.sha256(

        session_id.encode("utf-8")

    ).hexdigest()

    return _session_checkpoint_root() / identity


def _session_checkpoint_identifier(value):

    import re

    return (

        isinstance(value, str)

        and re.fullmatch(
            r"[0-9a-f]{64}",
            value,
        ) is not None
    )


def validate_session_checkpoint_association(record):

    if not isinstance(record, dict):

        raise ValueError(
            "SESSION_ASSOCIATION_MAPPING_REQUIRED"
        )

    body = record.get("body")

    if not isinstance(body, dict):

        raise ValueError(
            "SESSION_ASSOCIATION_BODY_REQUIRED"
        )

    if record.get("association_id") != (
        _session_checkpoint_digest(body)
    ):

        raise ValueError(
            "SESSION_ASSOCIATION_HASH_INVALID"
        )

    if body.get("schema") != (
        "F10_SESSION_CHECKPOINT_ASSOCIATION_V1"
    ):

        raise ValueError(
            "SESSION_ASSOCIATION_SCHEMA_INVALID"
        )

    _session_checkpoint_directory(
        body.get("session_id")
    )

    if not _session_checkpoint_identifier(
        body.get("checkpoint_id")
    ):

        raise ValueError(
            "CHECKPOINT_IDENTIFIER_INVALID"
        )

    parent = body.get("previous_association_id")

    if parent is not None:

        if not _session_checkpoint_identifier(parent):

            raise ValueError(
                "PREVIOUS_ASSOCIATION_ID_INVALID"
            )

    sequence = body.get("sequence")

    if type(sequence) is not int or sequence < 1:

        raise ValueError(
            "SESSION_ASSOCIATION_SEQUENCE_INVALID"
        )

    if (sequence == 1) != (parent is None):

        raise ValueError(
            "SESSION_ASSOCIATION_PARENT_REQUIRED"
        )

    if body.get("decision_authority") != "KX108_ONLY":

        raise ValueError(
            "SESSION_ASSOCIATION_AUTHORITY_INVALID"
        )

    for field in (

        "memory_write",

        "knowledge_admission",

        "method_promotion",

        "execution_authorized",
    ):

        if body.get(field) is not False:

            raise ValueError(
                "SESSION_ASSOCIATION_BOUNDARY_INVALID:"
                + field
            )

    return body


# ==================================================
# 3. RELOAD EXISTING SESSION ASSOCIATION CHAIN
# ==================================================

def reload_session_checkpoint_association(session_id):

    import json

    try:

        directory = _session_checkpoint_directory(
            session_id
        )

        if not directory.is_dir():

            return _session_checkpoint_hold(
                "NO_PERSISTED_SESSION_ASSOCIATION"
            )

        paths = sorted(directory.glob("*.json"))

        if not paths:

            return _session_checkpoint_hold(
                "NO_PERSISTED_SESSION_ASSOCIATION"
            )

        if len(paths) > 10000:

            return _session_checkpoint_hold(
                "SESSION_ASSOCIATION_HISTORY_BUDGET"
            )

        records = {}

        for path in paths:

            with path.open("rb") as stream:

                raw = stream.read(65537)

            if len(raw) > 65536:

                return _session_checkpoint_hold(
                    "SESSION_ASSOCIATION_SIZE_LIMIT"
                )

            record = json.loads(raw.decode("utf-8"))

            body = validate_session_checkpoint_association(
                record
            )

            identifier = record["association_id"]

            if path.stem != identifier:

                return _session_checkpoint_hold(
                    "SESSION_ASSOCIATION_FILENAME_DIVERGENCE"
                )

            if body["session_id"] != session_id:

                return _session_checkpoint_hold(
                    "SESSION_ASSOCIATION_IDENTITY_DIVERGENCE"
                )

            records[identifier] = record

        roots = []

        children = {}

        for identifier, record in records.items():

            body = record["body"]

            parent = body["previous_association_id"]

            if parent is None:

                roots.append(identifier)

                continue

            if parent not in records:

                return _session_checkpoint_hold(
                    "SESSION_ASSOCIATION_PARENT_MISSING"
                )

            if body["sequence"] != (

                records[parent]["body"]["sequence"] + 1
            ):

                return _session_checkpoint_hold(
                    "SESSION_ASSOCIATION_SEQUENCE_DIVERGENCE"
                )

            children.setdefault(
                parent, []
            ).append(identifier)

        if len(roots) != 1:

            return _session_checkpoint_hold(
                "SESSION_ASSOCIATION_ROOT_DIVERGENCE"
            )

        current = roots[0]

        visited = set()

        while True:

            if current in visited:

                return _session_checkpoint_hold(
                    "SESSION_ASSOCIATION_CYCLE"
                )

            visited.add(current)

            successors = children.get(current, [])

            if not successors:
                break

            if len(successors) != 1:

                return _session_checkpoint_hold(
                    "SESSION_ASSOCIATION_CONCURRENT_BRANCHES"
                )

            current = successors[0]

        if len(visited) != len(records):

            return _session_checkpoint_hold(
                "SESSION_ASSOCIATION_DISCONNECTED_HISTORY"
            )

        record = records[current]

        checkpoint_id = record["body"]["checkpoint_id"]

        checkpoint = reload_fractal_checkpoint(
            checkpoint_id
        )

        if checkpoint.get("status") != (
            "CHECKPOINT_RELOADED"
        ):

            return _session_checkpoint_hold(

                "PERSISTED_CHECKPOINT_UNAVAILABLE",

                checkpoint=checkpoint,
            )

        checkpoint_body = checkpoint.get("body")

        if not isinstance(checkpoint_body, dict):

            return _session_checkpoint_hold(
                "CHECKPOINT_BODY_REQUIRED"
            )

        if checkpoint_body.get(
            "origin_session_id"
        ) != session_id:

            return _session_checkpoint_hold(
                "CHECKPOINT_SESSION_DIVERGENCE"
            )

        return {

            "status":
                "SESSION_CHECKPOINT_ASSOCIATION_RELOADED",

            "association":
                record,

            "checkpoint_id":
                checkpoint_id,

            "checkpoint":
                checkpoint,

            "association_history_count":
                len(records),

            "session_identity_bound":
                True,

            "knowledge_admission":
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

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 4. SAVE SESSION CHECKPOINT WITH EXPLICIT CONSENT
# ==================================================

def persist_session_checkpoint_association(
    active_session,
    *,
    explicit_local_save=False,
):

    import json
    import os
    import tempfile

    try:

        if explicit_local_save is not True:

            return _session_checkpoint_hold(
                "EXPLICIT_LOCAL_SAVE_REQUIRED"
            )

        session_id = getattr(
            active_session,
            "session_id",
            None,
        )

        directory = _session_checkpoint_directory(
            session_id
        )

        previous = reload_session_checkpoint_association(
            session_id
        )

        if previous.get("status") == (
            "SESSION_CHECKPOINT_ASSOCIATION_RELOADED"
        ):

            parent_id = previous[
                "association"
            ]["association_id"]

            sequence = (

                previous["association"]
                ["body"]["sequence"] + 1
            )

        elif previous.get("reason") == (
            "NO_PERSISTED_SESSION_ASSOCIATION"
        ):

            parent_id = None

            sequence = 1

        else:

            return _session_checkpoint_hold(

                "PREVIOUS_SESSION_ASSOCIATION_UNRESOLVED",

                previous=previous,
            )

        checkpoint = build_fractal_checkpoint(
            active_session
        )

        checkpoint_body = validate_checkpoint(
            checkpoint
        )

        if checkpoint_body.get(
            "origin_session_id"
        ) != session_id:

            return _session_checkpoint_hold(
                "CHECKPOINT_SESSION_IDENTITY_INVALID"
            )

        checkpoint_id = checkpoint.get(
            "checkpoint_id"
        )

        if not _session_checkpoint_identifier(
            checkpoint_id
        ):

            return _session_checkpoint_hold(
                "CHECKPOINT_IDENTIFIER_INVALID"
            )

        if previous.get("checkpoint_id") == checkpoint_id:

            associated = associate_checkpoint(

                active_session,

                checkpoint_id,
            )

            return {

                "status":
                    "SESSION_CHECKPOINT_ALREADY_ASSOCIATED",

                "checkpoint_id":
                    checkpoint_id,

                "association":
                    previous["association"],

                "live_association":
                    associated,

                "knowledge_admission":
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

        saved = persist_fractal_checkpoint(

            checkpoint,

            explicit_local_save=True,
        )

        if saved.get("status") not in {

            "CHECKPOINT_PERSISTED",

            "CHECKPOINT_ALREADY_PRESENT",
        }:

            return _session_checkpoint_hold(

                "NATIVE_CHECKPOINT_SAVE_HELD",

                persistence=saved,
            )

        reloaded = reload_fractal_checkpoint(
            checkpoint_id
        )

        if reloaded.get("status") != (
            "CHECKPOINT_RELOADED"
        ):

            return _session_checkpoint_hold(
                "NATIVE_CHECKPOINT_RELOAD_HELD"
            )

        body = {

            "schema":
                "F10_SESSION_CHECKPOINT_ASSOCIATION_V1",

            "session_id":
                session_id,

            "checkpoint_id":
                checkpoint_id,

            "previous_association_id":
                parent_id,

            "sequence":
                sequence,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "knowledge_admission":
                False,

            "method_promotion":
                False,
        }

        identifier = _session_checkpoint_digest(body)

        record = {

            "association_id":
                identifier,

            "body":
                body,
        }

        validate_session_checkpoint_association(record)

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        path = directory / (identifier + ".json")

        raw = json.dumps(

            record,

            ensure_ascii=False,

            sort_keys=True,

            allow_nan=False,

            separators=(",", ":"),

        ).encode("utf-8")

        # Immutable publication.
        # Never overwrite an existing association.

        temporary = None

        try:

            with tempfile.NamedTemporaryFile(

                mode="wb",

                dir=directory,

                suffix=".tmp",

                delete=False,

            ) as stream:

                temporary = stream.name

                stream.write(raw)

                stream.flush()

                os.fsync(stream.fileno())

            try:

                os.link(temporary, path)

            except FileExistsError:

                if path.read_bytes() != raw:

                    return _session_checkpoint_hold(
                        "SESSION_ASSOCIATION_CONTENT_COLLISION"
                    )

        finally:

            if temporary is not None:

                try:
                    os.unlink(temporary)

                except FileNotFoundError:
                    pass

        # Detect conflicting branches instead of
        # silently selecting the last writer.

        verified = reload_session_checkpoint_association(
            session_id
        )

        if verified.get("status") != (
            "SESSION_CHECKPOINT_ASSOCIATION_RELOADED"
        ):

            return _session_checkpoint_hold(

                "SESSION_ASSOCIATION_PUBLICATION_UNRESOLVED",

                reload_result=verified,
            )

        if verified["association"]["association_id"] != (
            identifier
        ):

            return _session_checkpoint_hold(
                "SESSION_ASSOCIATION_HEAD_CHANGED"
            )

        associated = associate_checkpoint(

            active_session,

            checkpoint_id,
        )

        return {

            "status":
                "SESSION_CHECKPOINT_ASSOCIATION_PERSISTED",

            "checkpoint_id":
                checkpoint_id,

            "association":
                record,

            "checkpoint_persistence":
                saved,

            "live_association":
                associated,

            "technical_persistence_performed":
                True,

            "knowledge_admission":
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

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 5. REHYDRATE CHECKPOINT REFERENCE IN LIVE SESSION
# ==================================================

def rehydrate_session_checkpoint_reference(
    active_session,
):

    try:

        session_id = getattr(
            active_session,
            "session_id",
            None,
        )

        loaded = reload_session_checkpoint_association(
            session_id
        )

        if loaded.get("status") != (
            "SESSION_CHECKPOINT_ASSOCIATION_RELOADED"
        ):

            return loaded

        checkpoint_id = loaded["checkpoint_id"]

        current = getattr(

            active_session,

            "f10_fractal_checkpoint_id",

            None,
        )

        if current not in {None, checkpoint_id}:

            return _session_checkpoint_hold(
                "LIVE_CHECKPOINT_REFERENCE_DIVERGENCE"
            )

        association = associate_checkpoint(

            active_session,

            checkpoint_id,
        )

        if getattr(

            active_session,

            "f10_fractal_checkpoint_id",

            None,

        ) != checkpoint_id:

            return _session_checkpoint_hold(
                "LIVE_CHECKPOINT_ASSOCIATION_FAILED"
            )

        projection = project_checkpoint_continuity(

            active_session,

            checkpoint_id,
        )

        return {

            "status":
                "SESSION_CHECKPOINT_REFERENCE_REHYDRATED",

            "session_id":
                session_id,

            "checkpoint_id":
                checkpoint_id,

            "association":
                loaded["association"],

            "live_association":
                association,

            "continuity_projection":
                projection,

            "persistent_reference_reloaded":
                True,

            "cognitive_ledger_restored":
                False,

            "proof_authority_restored":
                False,

            "automatic_knowledge_admission":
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

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# F10_T10_8F2B_NATIVE_STATE_CAPTURE

def capture_native_session_state(active_session):
    """Capture native state without transferring proof authority."""
    import json

    ledger = getattr(active_session, 'cognitive_ledger', None)
    registry = getattr(active_session, 'registry', None)
    pws = getattr(active_session, 'pws_state', None)
    continuity = getattr(active_session, 'continuity', None)
    if not isinstance(ledger, dict):
        raise ValueError('COGNITIVE_LEDGER_UNAVAILABLE')
    if registry is None:
        raise ValueError('B6_REGISTRY_UNAVAILABLE')
    ledger_snapshot = deepcopy(ledger)
    registry_snapshot = [entry.to_dict() for entry in registry.list_entries()]
    pws_snapshot = deepcopy(pws.to_dict()) if pws is not None else None
    continuity_snapshot = {'session_id': continuity.session_id, 'turns': [turn.to_dict() for turn in continuity.list_turns()]} if continuity is not None else None
    body = {'schema': 'F10_NATIVE_SESSION_STATE_V1', 'session_id': _identifier(active_session.session_id), 'cognitive_ledger_candidate': ledger_snapshot, 'b6_entries_candidate': registry_snapshot, 'pws_candidate': pws_snapshot, 'continuity_candidate': continuity_snapshot, 'historical_only': True, 'proof_authenticity_verified': False, 'automatic_proof_authority_restoration': False, 'knowledge_admission': False, 'method_promotion': False, 'execution_authorized': False, 'decision_authority': 'KX108_ONLY', 'native_turn_records_candidate': [deepcopy(turn.to_dict()) for turn in active_session.turns]}
    # Keep the digest stable across the JSON persistence boundary.  Native
    # dataclass/tuple values are serialized as JSON arrays; hash that exact
    # canonical representation so reload validation remains replayable.
    canonical_body = json.loads(
        json.dumps(
            body,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
            separators=(',', ':'),
        )
    )
    return {'body': canonical_body, 'state_sha256': _digest(canonical_body)}


# COG-07B: compatibility limited to the exact two immutable G6 records.
# Neither an invalid canonical digest nor an arbitrary historical file is trusted.
_LEGACY_G6_STATE_FILE_HASHES = {'ec5b31aa3aba21b8fe91c95e2c5ca3f024ab564bafef585fa7b161b4b65a24c1': 'e4d848ee959754391972e0b962d6a1a253410f65fde7c659f7b44dc1937b6da5', 'd640434112973aa080eda542d69b1c70cf836aeb76dff94a7c453cd95452d830': 'fd08556cced4c22101308ac420a989e57028d9d0ed88865b8b97729d5f84499f'}


def _legacy_native_order_bytes(value):
    return json.dumps(value, sort_keys=False, ensure_ascii=False,
                      allow_nan=False, separators=(",", ":")).encode("utf-8")


def _legacy_native_order_digest(value):
    return hashlib.sha256(_legacy_native_order_bytes(value)).hexdigest()


def _resolve_legacy_native_state_digest(raw, record, record_id):
    """Recover existing seals only, from the exact archived JSON ordering."""
    expected = _LEGACY_G6_STATE_FILE_HASHES.get(record_id)
    if expected is None or hashlib.sha256(raw).hexdigest() != expected:
        return None
    if not isinstance(record, dict) or record.get("record_id") != record_id:
        return None
    if _legacy_native_order_bytes(record) != raw:
        return None
    body = record.get("body")
    if not isinstance(body, dict) or _legacy_native_order_digest(body) != record_id:
        return None
    snapshot = body.get("snapshot")
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("body"), dict):
        return None
    if _digest(snapshot["body"]) == snapshot.get("state_sha256"):
        return _digest
    if _legacy_native_order_digest(snapshot["body"]) == snapshot.get("state_sha256"):
        return _legacy_native_order_digest
    return None


# COG-07C: a single G6 envelope was canonically serialized after its
# inner snapshot was sealed with integer-keyed native vectors. Recover that
# serialization only for these exact immutable bytes; never rewrite a seal.
_G6_MIXED_STATE_RECORD_ID = '63d6b5af6a555601059a828bff83dd87d2fc6468e0a8da5ca5eaef841090f54a'
_G6_MIXED_STATE_FILE_SHA256 = '5be6fad183d5ad17c7c26897de393fe9b305493e8668ee0792c83176509256fb'
_G6_MIXED_STATE_INNER_SHA256 = '21f0ffe859b35c1183b8c20a88625558e379dff9029c8bac71ec552e32b49b9c'
_G6_MIXED_NUMERIC_PATHS = (('native_turn_records_candidate', 0, 'structured_payload', 'cognitive_packet', 'point_cloud_21d', 'vector_21d'), ('native_turn_records_candidate', 0, 'structured_payload', 'cognitive_packet', 'shazam_output', 'dominant_trees'), ('native_turn_records_candidate', 0, 'structured_payload', 'cognitive_packet', 'shazam_output', 'tree_activation'), ('native_turn_records_candidate', 0, 'structured_payload', 'method_selection', 'execution_results', 0, 'result', 'dominant_trees'), ('native_turn_records_candidate', 0, 'structured_payload', 'method_selection', 'execution_results', 0, 'result', 'tree_activation'), ('native_turn_records_candidate', 0, 'structured_payload', 'native_scientific_context', 'metric_evidence', 'available', 'point_cloud_21d', 'native_output', 'vector_21d'), ('native_turn_records_candidate', 0, 'structured_payload', 'native_scientific_context', 'native_method_results', 'executed_methods', 0, 'result', 'dominant_trees'), ('native_turn_records_candidate', 0, 'structured_payload', 'native_scientific_context', 'native_method_results', 'executed_methods', 0, 'result', 'tree_activation'), ('native_turn_records_candidate', 0, 'structured_payload', 'obsidure_scientific_inputs', 'scientific_context', 'metric_evidence', 'available', 'point_cloud_21d', 'native_output', 'vector_21d'), ('native_turn_records_candidate', 0, 'structured_payload', 'obsidure_scientific_inputs', 'scientific_context', 'native_method_results', 'executed_methods', 0, 'result', 'dominant_trees'), ('native_turn_records_candidate', 0, 'structured_payload', 'obsidure_scientific_inputs', 'scientific_context', 'native_method_results', 'executed_methods', 0, 'result', 'tree_activation'))


def _g6_mixed_inner_digest(body):
    candidate = deepcopy(body)
    for path in _G6_MIXED_NUMERIC_PATHS:
        container = candidate
        for key in path[:-1]:
            container = container[key]
        vector = container[path[-1]]
        if not isinstance(vector, dict) or not vector or any(
            not isinstance(key, str) or not key.isascii() or not key.isdecimal()
            or str(int(key)) != key for key in vector
        ):
            raise ValueError("G6_MIXED_VECTOR_KEYS_INVALID")
        container[path[-1]] = {int(key): value for key, value in vector.items()}
    return _digest(candidate)


def _resolve_g6_mixed_inner_digest(raw, record, record_id):
    if (record_id != _G6_MIXED_STATE_RECORD_ID
            or hashlib.sha256(raw).hexdigest() != _G6_MIXED_STATE_FILE_SHA256
            or record.get("record_id") != record_id
            or _encode(record) != raw):
        return None
    body = record.get("body")
    if not isinstance(body, dict) or _session_checkpoint_digest(body) != record_id:
        return None
    snapshot = body.get("snapshot")
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("body"), dict):
        return None
    if (snapshot.get("state_sha256") != _G6_MIXED_STATE_INNER_SHA256
            or _g6_mixed_inner_digest(snapshot["body"]) != snapshot["state_sha256"]):
        return None
    return _g6_mixed_inner_digest


def validate_native_session_state(snapshot):
    return _validate_native_session_state_with_digest(snapshot, _digest)


def _validate_native_session_state_with_digest(snapshot, digest_function):

    if not isinstance(snapshot, dict):
        raise TypeError("NATIVE_STATE_MAPPING_REQUIRED")

    body = snapshot.get("body")

    if not isinstance(body, dict):
        raise ValueError("NATIVE_STATE_BODY_REQUIRED")

    if body.get("schema") != "F10_NATIVE_SESSION_STATE_V1":
        raise ValueError("NATIVE_STATE_SCHEMA_INVALID")

    if digest_function(body) != snapshot.get("state_sha256"):
        raise ValueError("NATIVE_STATE_HASH_INVALID")

    _identifier(body["session_id"])

    if body.get("historical_only") is not True:
        raise ValueError("NATIVE_STATE_NOT_HISTORICAL")

    if body.get("decision_authority") != "KX108_ONLY":
        raise ValueError("NATIVE_STATE_AUTHORITY_INVALID")

    for field in (
        "proof_authenticity_verified",
        "automatic_proof_authority_restoration",
        "knowledge_admission",
        "method_promotion",
        "execution_authorized",
    ):
        if body.get(field) is not False:
            raise ValueError(
                "NATIVE_STATE_BOUNDARY_INVALID:" + field
            )

    if not isinstance(
        body.get("cognitive_ledger_candidate"), dict
    ):
        raise ValueError("NATIVE_LEDGER_INVALID")

    entries = body.get("b6_entries_candidate")

    if not isinstance(entries, list):
        raise ValueError("NATIVE_B6_ENTRIES_INVALID")

    seen = set()

    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("NATIVE_B6_ENTRY_INVALID")

        state_id = entry.get("state_id")

        if not isinstance(state_id, str) or not state_id:
            raise ValueError("NATIVE_B6_ID_INVALID")

        if state_id in seen:
            raise ValueError("NATIVE_B6_DUPLICATE_ID")

        seen.add(state_id)

    return deepcopy(body)



def _native_session_state_directory(session_id):

    return (
        _session_checkpoint_directory(session_id)
        / "native_states"
    )


def persist_native_session_state(
    active_session,
    *,
    explicit_local_save=False,
):
    """Persist a historical snapshot in the existing checkpoint store."""

    import json
    import os
    import tempfile

    try:

        if explicit_local_save is not True:

            return _session_checkpoint_hold(
                "EXPLICIT_LOCAL_SAVE_REQUIRED"
            )

        session_id = active_session.session_id

        snapshot = capture_native_session_state(
            active_session
        )

        state = validate_native_session_state(
            snapshot
        )

        if state["session_id"] != session_id:

            return _session_checkpoint_hold(
                "NATIVE_STATE_SESSION_DIVERGENCE"
            )

        association = persist_session_checkpoint_association(

            active_session,

            explicit_local_save=True,
        )

        if association.get("status") not in {

            "SESSION_CHECKPOINT_ASSOCIATION_PERSISTED",

            "SESSION_CHECKPOINT_ALREADY_ASSOCIATED",
        }:

            return _session_checkpoint_hold(

                "FRACTAL_CHECKPOINT_ASSOCIATION_HELD",

                association_result=association,
            )

        association_id = association[
            "association"
        ]["association_id"]

        checkpoint_id = association["checkpoint_id"]

        # Reject changes occurring during the capture.
        # This is not a substitute for application-level locking.

        current = capture_native_session_state(
            active_session
        )

        validate_native_session_state(current)

        if current["state_sha256"] != snapshot["state_sha256"]:

            return _session_checkpoint_hold(
                "SESSION_STATE_CHANGED_DURING_CAPTURE",
                checkpoint_association_persisted=True,
            )

        body = {

            "schema":
                "F10_NATIVE_SESSION_STATE_RECORD_V1",

            "session_id":
                session_id,

            "checkpoint_id":
                checkpoint_id,

            "association_id":
                association_id,

            "snapshot":
                snapshot,

            "historical_only":
                True,

            "proof_authority_restored":
                False,

            "knowledge_admission":
                False,

            "method_promotion":
                False,

            "execution_authorized":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

        # Hash the exact JSON representation that is persisted.  The native
        # snapshot can contain tuples/dataclass-derived values that json.dumps
        # normalizes to lists; hashing the pre-serialization object makes a
        # freshly persisted record fail its own reload-time integrity check.
        canonical_body = json.loads(
            json.dumps(
                body,
                ensure_ascii=False,
                sort_keys=True,
                allow_nan=False,
                separators=(",", ":"),
            )
        )
        record_id = _session_checkpoint_digest(canonical_body)

        record = {

            "record_id":
                record_id,

            "body":
                canonical_body,
        }

        raw = json.dumps(

            record,

            ensure_ascii=False,

            sort_keys=True,

            allow_nan=False,

            separators=(",", ":"),

        ).encode("utf-8")

        if len(raw) > 16 * 1024 * 1024:

            return _session_checkpoint_hold(
                "NATIVE_SESSION_STATE_SIZE_LIMIT",
                checkpoint_association_persisted=True,
            )

        directory = _native_session_state_directory(
            session_id
        )

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        target = directory / (record_id + ".json")

        temporary = None

        try:

            with tempfile.NamedTemporaryFile(

                mode="wb",

                dir=directory,

                suffix=".tmp",

                delete=False,

            ) as stream:

                temporary = stream.name

                stream.write(raw)

                stream.flush()

                os.fsync(stream.fileno())

            try:

                os.link(temporary, target)

            except FileExistsError:

                if target.read_bytes() != raw:

                    return _session_checkpoint_hold(
                        "NATIVE_STATE_CONTENT_COLLISION"
                    )

        finally:

            if temporary is not None:

                try:
                    os.unlink(temporary)

                except FileNotFoundError:
                    pass

        active_session.f10_native_state_record_id = record_id

        return {

            "status":
                "NATIVE_SESSION_STATE_PERSISTED",

            "record_id":
                record_id,

            "state_sha256":
                snapshot["state_sha256"],

            "checkpoint_id":
                checkpoint_id,

            "association_id":
                association_id,

            "technical_persistence_performed":
                True,

            "cognitive_ledger_captured":
                True,

            "b6_entries_captured":
                len(state["b6_entries_candidate"]),

            "pws_captured":
                state["pws_candidate"] is not None,

            "continuity_captured":
                state["continuity_candidate"] is not None,

            "knowledge_admission":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,

            "execution_authorized":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 3. RELOAD AN EXACT PERSISTED STATE
# ==================================================

def reload_native_session_state(
    session_id,
    record_id,
):

    import json

    from copy import deepcopy

    try:

        if not _session_checkpoint_identifier(record_id):

            return _session_checkpoint_hold(
                "NATIVE_STATE_RECORD_ID_INVALID"
            )

        directory = _native_session_state_directory(
            session_id
        )

        path = directory / (record_id + ".json")

        with path.open("rb") as stream:

            raw = stream.read(
                16 * 1024 * 1024 + 1
            )

        if len(raw) > 16 * 1024 * 1024:

            return _session_checkpoint_hold(
                "NATIVE_SESSION_STATE_SIZE_LIMIT"
            )

        record = json.loads(raw.decode("utf-8"))

        body = record["body"]

        if record["record_id"] != record_id:

            return _session_checkpoint_hold(
                "NATIVE_STATE_RECORD_ID_DIVERGENCE"
            )

        snapshot_digest = _digest
        if _session_checkpoint_digest(body) != record_id:
            snapshot_digest = _resolve_legacy_native_state_digest(raw, record, record_id)
            if snapshot_digest is None:
                return _session_checkpoint_hold(
                    "NATIVE_STATE_RECORD_HASH_INVALID"
                )

        if body.get("schema") != (
            "F10_NATIVE_SESSION_STATE_RECORD_V1"
        ):

            return _session_checkpoint_hold(
                "NATIVE_STATE_RECORD_SCHEMA_INVALID"
            )

        if body.get("session_id") != session_id:

            return _session_checkpoint_hold(
                "NATIVE_STATE_SESSION_DIVERGENCE"
            )

        if body.get("historical_only") is not True:

            return _session_checkpoint_hold(
                "NATIVE_STATE_HISTORY_BOUNDARY_INVALID"
            )

        if body.get("decision_authority") != "KX108_ONLY":

            return _session_checkpoint_hold(
                "NATIVE_STATE_AUTHORITY_INVALID"
            )

        for field in (

            "proof_authority_restored",

            "knowledge_admission",

            "method_promotion",

            "execution_authorized",
        ):

            if body.get(field) is not False:

                return _session_checkpoint_hold(

                    "NATIVE_STATE_BOUNDARY_INVALID",

                    field=field,
                )

        if record_id == _G6_MIXED_STATE_RECORD_ID:
            snapshot_digest = _resolve_g6_mixed_inner_digest(raw, record, record_id)
            if snapshot_digest is None:
                return _session_checkpoint_hold("G6_MIXED_STATE_SEAL_INVALID")

        snapshot = _validate_native_session_state_with_digest(
            body["snapshot"], snapshot_digest
        )

        if snapshot["session_id"] != session_id:

            return _session_checkpoint_hold(
                "NATIVE_SNAPSHOT_SESSION_DIVERGENCE"
            )

        association_id = body["association_id"]

        if not _session_checkpoint_identifier(
            association_id
        ):

            return _session_checkpoint_hold(
                "ASSOCIATION_IDENTIFIER_INVALID"
            )

        association_path = (

            _session_checkpoint_directory(session_id)

            / (association_id + ".json")
        )

        with association_path.open("rb") as stream:

            association_raw = stream.read(65537)

        if len(association_raw) > 65536:

            return _session_checkpoint_hold(
                "SESSION_ASSOCIATION_SIZE_LIMIT"
            )

        association = json.loads(
            association_raw.decode("utf-8")
        )

        association_body = (
            validate_session_checkpoint_association(
                association
            )
        )

        if (

            association["association_id"] != association_id

            or association_body["session_id"] != session_id

            or association_body["checkpoint_id"]
                != body["checkpoint_id"]
        ):

            return _session_checkpoint_hold(
                "STATE_CHECKPOINT_ASSOCIATION_DIVERGENCE"
            )

        checkpoint = reload_fractal_checkpoint(
            body["checkpoint_id"]
        )

        if checkpoint.get("status") != (
            "CHECKPOINT_RELOADED"
        ):

            return _session_checkpoint_hold(
                "NATIVE_STATE_CHECKPOINT_UNAVAILABLE"
            )

        if checkpoint["body"].get(
            "origin_session_id"
        ) != session_id:

            return _session_checkpoint_hold(
                "NATIVE_STATE_CHECKPOINT_SESSION_DIVERGENCE"
            )

        return {

            "status":
                "NATIVE_SESSION_STATE_RELOADED",

            "session_id":
                session_id,

            "record_id":
                record_id,

            "checkpoint_id":
                body["checkpoint_id"],

            "association_id":
                association_id,

            "state":
                deepcopy(snapshot),

            "state_sha256":
                body["snapshot"]["state_sha256"],

            "historical_only":
                True,

            "proof_authenticity_verified":
                False,

            "knowledge_admission":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,

            "execution_authorized":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 4. REHYDRATE HISTORICAL COGNITIVE CONTEXT
# ==================================================

def rehydrate_native_session_state(
    active_session,
    record_id,
    *,
    explicit_local_reload=False,
):

    from copy import deepcopy

    if explicit_local_reload is not True:

        return _session_checkpoint_hold(
            "EXPLICIT_LOCAL_RELOAD_REQUIRED"
        )

    try:

        loaded = reload_native_session_state(

            active_session.session_id,

            record_id,
        )

        if loaded.get("status") != (
            "NATIVE_SESSION_STATE_RELOADED"
        ):

            return loaded

        head = reload_session_checkpoint_association(
            active_session.session_id
        )

        if head.get("status") != (
            "SESSION_CHECKPOINT_ASSOCIATION_RELOADED"
        ):

            return _session_checkpoint_hold(
                "SESSION_ASSOCIATION_HEAD_UNRESOLVED"
            )

        if head["association"]["association_id"] != (
            loaded["association_id"]
        ):

            return _session_checkpoint_hold(
                "HISTORICAL_STATE_NOT_CURRENT_CHECKPOINT_HEAD"
            )

        if getattr(active_session, "turns", None):

            return _session_checkpoint_hold(
                "NONEMPTY_LIVE_SESSION_RELOAD_REFUSED"
            )

        ledger = active_session.cognitive_ledger

        if not isinstance(ledger, dict):

            return _session_checkpoint_hold(
                "LIVE_COGNITIVE_LEDGER_INVALID"
            )

        if any(ledger.values()):

            return _session_checkpoint_hold(
                "NONEMPTY_LIVE_LEDGER_RELOAD_REFUSED"
            )

        checkpoint_id = loaded["checkpoint_id"]

        current = getattr(

            active_session,

            "f10_fractal_checkpoint_id",

            None,
        )

        if current not in {None, checkpoint_id}:

            return _session_checkpoint_hold(
                "LIVE_CHECKPOINT_REFERENCE_DIVERGENCE"
            )

        association = associate_checkpoint(

            active_session,

            checkpoint_id,
        )

        if getattr(

            active_session,

            "f10_fractal_checkpoint_id",

            None,

        ) != checkpoint_id:

            return _session_checkpoint_hold(
                "NATIVE_CHECKPOINT_ASSOCIATION_FAILED"
            )

        state = loaded["state"]

        # Keep the complete historical state available.
        # Do not place unauthenticated historical proofs
        # inside the active sovereign proof ledger.

        historical = {

            "record_id":
                record_id,

            "checkpoint_id":
                checkpoint_id,

            "state_sha256":
                loaded["state_sha256"],

            "cognitive_ledger_candidate":
                deepcopy(
                    state["cognitive_ledger_candidate"]
                ),

            "b6_entries_candidate":
                deepcopy(
                    state["b6_entries_candidate"]
                ),

            "pws_candidate":
                deepcopy(
                    state["pws_candidate"]
                ),

            "continuity_candidate":
                deepcopy(
                    state["continuity_candidate"]
                ),

            "historical_only":
                True,

            "proof_authority_restored":
                False,

            "knowledge_admission":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

        active_session.f10_native_state_record_id = record_id

        active_session.f10_historical_native_state = historical

        projection = project_checkpoint_continuity(

            active_session,

            checkpoint_id,
        )

        return {

            "status":
                "NATIVE_SESSION_HISTORICAL_STATE_REHYDRATED",

            "record_id":
                record_id,

            "state_sha256":
                loaded["state_sha256"],

            "checkpoint_id":
                checkpoint_id,

            "historical_state":
                historical,

            "live_association":
                association,

            "fractal_continuity_projection":
                projection,

            "cognitive_ledger_candidate_available":
                True,

            "b6_candidate_count":
                len(historical["b6_entries_candidate"]),

            "pws_candidate_available":
                historical["pws_candidate"] is not None,

            "continuity_candidate_available":
                historical["continuity_candidate"] is not None,

            "active_proofs_restored":
                False,

            "active_b6_registry_restored":
                False,

            "active_pws_restored":
                False,

            "active_continuity_restored":
                False,

            "knowledge_admission":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,

            "execution_authorized":
                False,

            "decision_authority":
                "KX108_ONLY",
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )



def reconstruct_historical_continuity(
    snapshot,
    expected_session_id,
):

    from brody.memory.continuity import SessionContinuityLedger
    from copy import deepcopy
    import hashlib

    try:

        if not isinstance(snapshot, dict):

            return _session_checkpoint_hold(
                "CONTINUITY_SNAPSHOT_REQUIRED"
            ), None

        origin_id = snapshot.get("session_id")

        # Historical legacy sessions could use the
        # default continuity identifier.

        if origin_id not in {
            expected_session_id,
            "default_session",
        }:

            return _session_checkpoint_hold(
                "HISTORICAL_CONTINUITY_IDENTITY_DIVERGENCE"
            ), None

        rows = snapshot.get("turns")

        if not isinstance(rows, list):

            return _session_checkpoint_hold(
                "HISTORICAL_CONTINUITY_TURNS_REQUIRED"
            ), None

        if len(rows) > 10000:

            return _session_checkpoint_hold(
                "HISTORICAL_CONTINUITY_BUDGET"
            ), None

        restored = SessionContinuityLedger(
            session_id=origin_id
        )

        for ordinal, row in enumerate(rows, start=1):

            if not isinstance(row, dict):

                return _session_checkpoint_hold(
                    "HISTORICAL_TURN_MAPPING_REQUIRED"
                ), None

            required = {

                "turn_id",

                "ordinal",

                "user_query",

                "query_sha256",

                "restitution_text",

                "packet_id",

                "status",

                "timestamp",
            }

            if not required <= set(row):

                return _session_checkpoint_hold(
                    "HISTORICAL_TURN_FIELDS_MISSING"
                ), None

            if (
                type(row["ordinal"]) is not int
                or row["ordinal"] != ordinal
            ):

                return _session_checkpoint_hold(
                    "HISTORICAL_TURN_ORDINAL_DIVERGENCE"
                ), None

            for field in required - {"ordinal"}:

                if not isinstance(row[field], str):

                    return _session_checkpoint_hold(
                        "HISTORICAL_TURN_FIELD_INVALID",
                        field=field,
                    ), None

            query_hash = hashlib.sha256(

                row["user_query"].encode("utf-8")

            ).hexdigest()

            if query_hash != row["query_sha256"]:

                return _session_checkpoint_hold(
                    "HISTORICAL_QUERY_HASH_INVALID"
                ), None

            rebuilt = restored.record_turn(

                user_query=row["user_query"],

                restitution_text=row["restitution_text"],

                packet_id=row["packet_id"],

                status=row["status"],

                timestamp=row["timestamp"],
            )

            rebuilt_row = rebuilt.to_dict()

            for field in required:

                if rebuilt_row.get(field) != row[field]:

                    return _session_checkpoint_hold(
                        "NATIVE_CONTINUITY_REPLAY_DIVERGENCE",
                        ordinal=ordinal,
                        field=field,
                    ), None

        entries = restored.to_state_entries(
            max_turns=32
        )

        projected_entries = [

            deepcopy(entry.to_dict())

            for entry in entries
        ]

        return {

            "status":
                "HISTORICAL_NATIVE_CONTINUITY_RECONSTRUCTED",

            "origin_continuity_session_id":
                origin_id,

            "current_brody_session_id":
                expected_session_id,

            "legacy_default_identity":
                origin_id == "default_session",

            "turn_count":
                len(rows),

            "b6_history_entries":
                projected_entries,

            "b6_history_entry_count":
                len(projected_entries),

            "native_record_turn_consumed":
                True,

            "native_to_state_entries_consumed":
                True,

            "historical_only":
                True,

            "factual_truth_certified":
                False,

            "new_turn_records_invented":
                False,

            "knowledge_admission":
                False,

            "execution_authorized":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,

            "decision_authority":
                "KX108_ONLY",

        }, restored

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],

        ), None


# ==================================================
# 4. PROJECT HISTORICAL COGNITIVE RELATIONS
# ==================================================

def project_rehydrated_cognitive_state(
    active_session,
):

    from copy import deepcopy

    try:

        historical = getattr(

            active_session,

            "f10_historical_native_state",

            None,
        )

        if not isinstance(historical, dict):

            return _session_checkpoint_hold(
                "NO_REHYDRATED_NATIVE_SESSION_STATE"
            )

        if historical.get("historical_only") is not True:

            return _session_checkpoint_hold(
                "HISTORICAL_STATE_BOUNDARY_INVALID"
            )

        record_id = historical.get("record_id")

        loaded = reload_native_session_state(

            active_session.session_id,

            record_id,
        )

        if loaded.get("status") != (
            "NATIVE_SESSION_STATE_RELOADED"
        ):

            return loaded

        head = reload_session_checkpoint_association(
            active_session.session_id
        )

        if head.get("status") != (
            "SESSION_CHECKPOINT_ASSOCIATION_RELOADED"
        ):

            return _session_checkpoint_hold(
                "CURRENT_CHECKPOINT_ASSOCIATION_UNRESOLVED"
            )

        if head["association"]["association_id"] != (
            loaded["association_id"]
        ):

            return _session_checkpoint_hold(
                "REHYDRATED_STATE_NOT_CURRENT_HEAD"
            )

        if historical.get("state_sha256") != (
            loaded["state_sha256"]
        ):

            return _session_checkpoint_hold(
                "REHYDRATED_STATE_HASH_DIVERGENCE"
            )

        state = loaded["state"]

        ledger = active_session.cognitive_ledger

        if not isinstance(ledger, dict):

            return _session_checkpoint_hold(
                "LIVE_COGNITIVE_LEDGER_INVALID"
            )

        before = _session_checkpoint_digest(ledger)

        historical_ledger = state[
            "cognitive_ledger_candidate"
        ]

        current_active = ledger.get(
            "active_proofs", []
        )

        current_rejected = ledger.get(
            "rejected_proofs", []
        )

        historical_active = historical_ledger.get(
            "active_proofs", []
        )

        historical_rejected = historical_ledger.get(
            "rejected_proofs", []
        )

        for values in (

            current_active,

            current_rejected,

            historical_active,

            historical_rejected,
        ):

            if not isinstance(values, (list, tuple)):

                return _session_checkpoint_hold(
                    "PROOF_REFERENCE_LIST_INVALID"
                )

            if any(

                not isinstance(value, str)

                for value in values
            ):

                return _session_checkpoint_hold(
                    "PROOF_REFERENCE_INVALID"
                )

        current_active = set(current_active)
        current_rejected = set(current_rejected)

        historical_active = set(historical_active)
        historical_rejected = set(historical_rejected)

        common = (

            historical_active

            & current_active

        ) - current_rejected - historical_rejected

        historical_only = (

            historical_active - current_active

        ) - current_rejected - historical_rejected

        rejected = historical_active & (

            current_rejected | historical_rejected
        )

        fractal = project_checkpoint_continuity(

            active_session,

            loaded["checkpoint_id"],
        )

        if fractal.get("status") != (
            "CONTINUITY_CANDIDATES_AVAILABLE"
        ):

            return _session_checkpoint_hold(

                "FRACTAL_CONTINUITY_PROJECTION_HELD",

                fractal_projection=fractal,
            )

        eligible = [

            deepcopy(link)

            for link in fractal.get("eligible_links", [])

            if link.get("evidence") in common
        ]

        b6 = state["b6_entries_candidate"]

        if len(b6) > 10000:

            return _session_checkpoint_hold(
                "HISTORICAL_B6_ENTRY_BUDGET"
            )

        body = {

            "session_id":
                active_session.session_id,

            "record_id":
                record_id,

            "state_sha256":
                loaded["state_sha256"],

            "checkpoint_id":
                loaded["checkpoint_id"],

            "current_ledger_sha256":
                before,

            "currently_active_historical_proofs":
                sorted(common),

            "inactive_historical_proofs":
                sorted(historical_only),

            "rejected_historical_proofs":
                sorted(rejected),

            "eligible_historical_links":
                eligible,

            "held_historical_links":
                deepcopy(fractal.get("held_links", [])),

            "historical_b6_entries":
                deepcopy(b6),

            "historical_pws":
                deepcopy(state["pws_candidate"]),

            "historical_continuity":
                deepcopy(state["continuity_candidate"]),

            "historical_only":
                True,

            "proof_authenticity_verified":
                False,

            "proof_authority_restored":
                False,

            "pws_fresh_observations_invented":
                False,

            "canonical_ledger_mutated":
                False,

            "automatic_knowledge_admission":
                False,
        }

        if before != _session_checkpoint_digest(
            active_session.cognitive_ledger
        ):

            return _session_checkpoint_hold(
                "LIVE_LEDGER_CHANGED_DURING_PROJECTION"
            )

        return {

            "status":
                "REHYDRATED_COGNITIVE_CONTEXT_AVAILABLE",

            "body":
                body,

            "context_sha256":
                _session_checkpoint_digest(body),

            "eligible_relation_count":
                len(eligible),

            "historical_b6_count":
                len(b6),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "knowledge_admission":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 5. BUILD NATIVE CONTINUITY CONSUMPTION CONTEXT
# ==================================================

def build_rehydrated_session_consumption(
    active_session,
    *,
    include_history=False,
):

    from copy import deepcopy

    try:

        projected = project_rehydrated_cognitive_state(
            active_session
        )

        if projected.get("status") != (
            "REHYDRATED_COGNITIVE_CONTEXT_AVAILABLE"
        ):

            return projected

        body = projected["body"]

        if _session_checkpoint_digest(body) != (
            projected["context_sha256"]
        ):

            return _session_checkpoint_hold(
                "REHYDRATED_CONTEXT_HASH_INVALID"
            )

        continuity = body.get(
            "historical_continuity"
        )

        replay = {

            "status":
                "NO_HISTORICAL_CONTINUITY",

            "turn_count":
                0,

            "b6_history_entries":
                [],
        }

        if continuity is not None:

            replay, restored = (

                reconstruct_historical_continuity(

                    continuity,

                    active_session.session_id,
                )
            )

            if restored is None:

                return _session_checkpoint_hold(

                    "HISTORICAL_CONTINUITY_RECONSTRUCTION_HELD",

                    continuity_result=replay,
                )

            # Separate native historical ledger.
            # Do not replace active turn list or
            # reset the canonical session ordinal.

            active_session.f10_historical_continuity = (
                restored
            )

        result = {

            "record_id":
                body["record_id"],

            "state_sha256":
                body["state_sha256"],

            "checkpoint_id":
                body["checkpoint_id"],

            "historical_context_sha256":
                projected["context_sha256"],

            "historical_turn_count":
                replay.get("turn_count", 0),

            "native_b6_history_entries":
                deepcopy(
                    replay.get(
                        "b6_history_entries",
                        [],
                    )
                ) if include_history is True else [],

            "currently_eligible_historical_links":
                deepcopy(
                    body["eligible_historical_links"]
                ),

            "historical_b6_count":
                len(body["historical_b6_entries"]),

            "historical_pws_available":
                body["historical_pws"] is not None,

            "current_proof_references_checked":
                True,

            "native_continuity_reconstructed":
                replay.get("status") == (
                    "HISTORICAL_NATIVE_CONTINUITY_RECONSTRUCTED"
                ),

            "historical_content_exposed":
                include_history is True,

            "historical_proofs_as_new_proofs":
                False,

            "historical_pws_as_new_observations":
                False,

            "active_b6_registry_mutated":
                False,

            "active_pws_mutated":
                False,

            "active_continuity_replaced":
                False,

            "canonical_turn_history_replaced":
                False,

            "semantic_truth_certified":
                False,
        }

        return {

            "status":
                "REHYDRATED_SESSION_CONSUMPTION_AVAILABLE",

            "body":
                result,

            "consumption_sha256":
                _session_checkpoint_digest(result),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "knowledge_admission":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )



def reconstruct_historical_pws(snapshot):

    import math
    from copy import deepcopy

    from brody.world.pws_native import (
        PWSState,
        PWSEntity,
        PWSMode,
    )

    try:

        if snapshot is None:
            return {
                "status": "NO_HISTORICAL_PWS",
            }, None

        if not isinstance(snapshot, dict):
            return _session_checkpoint_hold(
                "PWS_SNAPSHOT_MAPPING_REQUIRED"
            ), None

        if snapshot.get("decision_authority") != "KX108_ONLY":
            return _session_checkpoint_hold(
                "PWS_AUTHORITY_INVALID"
            ), None

        if snapshot.get("advisory_only") is not True:
            return _session_checkpoint_hold(
                "PWS_ADVISORY_BOUNDARY_INVALID"
            ), None

        rows = snapshot.get("entities")

        if not isinstance(rows, dict):
            return _session_checkpoint_hold(
                "PWS_ENTITIES_MAPPING_REQUIRED"
            ), None

        if len(rows) > 10000:
            return _session_checkpoint_hold(
                "PWS_ENTITY_BUDGET"
            ), None

        if snapshot.get("entities_count") != len(rows):
            return _session_checkpoint_hold(
                "PWS_ENTITY_COUNT_DIVERGENCE"
            ), None

        count = snapshot.get("update_count")

        if type(count) is not int or count < 0:
            return _session_checkpoint_hold(
                "PWS_UPDATE_COUNT_INVALID"
            ), None

        def contradictions(value):

            if (
                not isinstance(value, list)
                or any(not isinstance(item, str) for item in value)
            ):
                raise ValueError("PWS_CONTRADICTIONS_INVALID")

            return deepcopy(value)

        entities = {}

        for identifier, row in rows.items():

            if not isinstance(row, dict):
                raise ValueError("PWS_ENTITY_MAPPING_REQUIRED")

            if (
                not isinstance(identifier, str)
                or not identifier
                or identifier != row.get("entity_id")
            ):
                raise ValueError("PWS_ENTITY_ID_DIVERGENCE")

            if row.get("decision_authority") != "KX108_ONLY":
                raise ValueError("PWS_ENTITY_AUTHORITY_INVALID")

            if row.get("advisory_only") is not True:
                raise ValueError("PWS_ENTITY_BOUNDARY_INVALID")

            for key in ("coordinate", "quality", "time_stamp"):

                value = row.get(key)

                if (
                    type(value) not in (int, float)
                    or not math.isfinite(value)
                ):
                    raise ValueError(
                        "PWS_NUMERIC_FIELD_INVALID:" + key
                    )

            if not 0 <= row["quality"] <= 1:
                raise ValueError("PWS_QUALITY_INVALID")

            if row.get("source") != "OBSERVED":
                raise ValueError("PWS_HISTORICAL_SOURCE_INVALID")

            if (
                not isinstance(row.get("frame"), str)
                or not row["frame"]
            ):
                raise ValueError("PWS_FRAME_INVALID")

            entity = PWSEntity(

                entity_id=identifier,

                coordinate=row["coordinate"],

                quality=row["quality"],

                source=row["source"],

                frame=row["frame"],

                time_stamp=row["time_stamp"],

                mode=PWSMode(row["mode"]),

                contradictions=contradictions(
                    row["contradictions"]
                ),
            )

            if entity.to_dict() != row:
                raise ValueError(
                    "PWS_ENTITY_ROUNDTRIP_DIVERGENCE"
                )

            entities[identifier] = entity

        restored = PWSState(

            entities=entities,

            mode=PWSMode(snapshot["mode"]),

            contradictions=contradictions(
                snapshot["contradictions"]
            ),

            update_count=count,
        )

        if restored.to_dict() != snapshot:
            raise ValueError("PWS_STATE_ROUNDTRIP_DIVERGENCE")

        return {

            "status": "TYPED_HISTORICAL_PWS_RECONSTRUCTED",

            "entity_count": len(entities),

            "snapshot_sha256":
                _session_checkpoint_digest(snapshot),

            "native_pws_state_constructed": True,

            "historical_only": True,

            "fresh_sensor_observation": False,

            "active_world_state_replaced": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,

            "knowledge_admission": False,

            "method_promotion": False,

        }, restored

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],

        ), None


# ==================================================
# 3. RESTORE ACTIVE B6 AND NATIVE CONTINUITY
# ==================================================

def consume_restored_native_session(
    active_session,
    *,
    explicit_local_reload=False,
):

    from copy import deepcopy

    try:

        if explicit_local_reload is not True:

            return _session_checkpoint_hold(
                "EXPLICIT_LOCAL_RELOAD_REQUIRED"
            )

        historical = getattr(
            active_session,
            "f10_historical_native_state",
            None,
        )

        if not isinstance(historical, dict):

            return _session_checkpoint_hold(
                "HISTORICAL_NATIVE_STATE_REQUIRED"
            )

        record_id = historical.get("record_id")

        previous = getattr(
            active_session,
            "f10_active_restoration_record_id",
            None,
        )

        if previous == record_id:

            return {

                "status": "NATIVE_STATE_ALREADY_CONSUMED",

                "record_id": record_id,

                "duplicate_b6_registration": False,

                "decision_authority": "KX108_ONLY",

                "execution_authorized": False,

                "memory_write": False,
            }

        if previous is not None:

            return _session_checkpoint_hold(
                "DIFFERENT_ACTIVE_RESTORATION_ALREADY_PRESENT"
            )

        if active_session.turns:

            return _session_checkpoint_hold(
                "NONEMPTY_CANONICAL_TURN_HISTORY"
            )

        projected = project_rehydrated_cognitive_state(
            active_session
        )

        if projected.get("status") != (
            "REHYDRATED_COGNITIVE_CONTEXT_AVAILABLE"
        ):
            return projected

        body = projected["body"]

        if _session_checkpoint_digest(body) != (
            projected["context_sha256"]
        ):
            return _session_checkpoint_hold(
                "RESTORED_CONTEXT_HASH_INVALID"
            )

        ledger_before = _session_checkpoint_digest(
            active_session.cognitive_ledger
        )

        # Reconstruct the genuine native continuity ledger.

        snapshot = body.get("historical_continuity")

        continuity_result = {
            "status": "NO_HISTORICAL_CONTINUITY",
            "turn_count": 0,
        }

        restored_continuity = None

        if snapshot is not None:

            continuity_result, restored_continuity = (
                reconstruct_historical_continuity(
                    snapshot,
                    active_session.session_id,
                )
            )

            if restored_continuity is None:

                return _session_checkpoint_hold(

                    "NATIVE_CONTINUITY_RECONSTRUCTION_HELD",

                    continuity=continuity_result,
                )

        # Construct PWS without replaying archived sensor
        # observations as fresh observations.

        pws_result, historical_pws = (
            reconstruct_historical_pws(
                body.get("historical_pws")
            )
        )

        if pws_result.get("status") == "HOLD":

            return _session_checkpoint_hold(

                "HISTORICAL_PWS_RECONSTRUCTION_HELD",

                pws=pws_result,
            )

        registry = getattr(
            active_session,
            "registry",
            None,
        )

        if registry is None:

            return _session_checkpoint_hold(
                "CANONICAL_B6_REGISTRY_UNAVAILABLE"
            )

        # Stage a native B6 registry copy.
        # Never deserialize arbitrary historical entries
        # into authoritative working-state objects.

        registry_candidate = deepcopy(registry)

        existing_entries = {
            entry.state_id: entry.to_dict()
            for entry in registry_candidate.list_entries()
        }

        inserted = 0
        preserved = 0

        if restored_continuity is not None:

            entries = restored_continuity.to_state_entries(
                max_turns=32
            )

            for entry in entries:

                row = entry.to_dict()

                if entry.state_id in existing_entries:

                    if existing_entries[entry.state_id] != row:

                        return _session_checkpoint_hold(
                            "B6_HISTORICAL_ENTRY_COLLISION",
                            state_id=entry.state_id,
                        )

                    preserved += 1
                    continue

                registry_candidate.register(entry)

                existing_entries[entry.state_id] = row

                inserted += 1

        # Verify the actual registry contains the native
        # historical entries, not merely a projection.

        actual_entries = {
            entry.state_id: entry.to_dict()
            for entry in registry_candidate.list_entries()
        }

        for key, row in existing_entries.items():

            if actual_entries.get(key) != row:

                return _session_checkpoint_hold(
                    "B6_REGISTRATION_DIVERGENCE",
                    state_id=key,
                )

        if ledger_before != _session_checkpoint_digest(
            active_session.cognitive_ledger
        ):

            return _session_checkpoint_hold(
                "CANONICAL_LEDGER_CHANGED_DURING_RESTORE"
            )

        current_continuity = getattr(
            active_session,
            "continuity",
            None,
        )

        if (
            current_continuity is not None
            and current_continuity.list_turns()
        ):

            return _session_checkpoint_hold(
                "ACTIVE_CONTINUITY_NOT_EMPTY"
            )

        # Legacy default_session history remains separate
        # to avoid continuing under a shared legacy identity.

        activate_continuity = (

            restored_continuity is not None

            and restored_continuity.session_id
                == active_session.session_id
        )

        # Commit prepared native objects to the same session.

        active_session.registry = registry_candidate

        if activate_continuity:
            active_session.continuity = restored_continuity

        active_session.f10_historical_continuity = (
            restored_continuity
        )

        active_session.f10_historical_pws_state = (
            historical_pws
        )

        active_session.f10_active_restoration_record_id = (
            record_id
        )

        result = {

            "record_id": record_id,

            "state_sha256": body["state_sha256"],

            "checkpoint_id": body["checkpoint_id"],

            "native_b6_history_entries_registered":
                inserted,

            "existing_identical_b6_entries_preserved":
                preserved,

            "active_b6_registry_consumed": True,

            "active_continuity_restored":
                activate_continuity,

            "historical_continuity":
                continuity_result,

            "historical_pws":
                pws_result,

            "typed_historical_pws_available":
                historical_pws is not None,

            "currently_eligible_historical_links":
                deepcopy(body["eligible_historical_links"]),

            "canonical_turn_records_restored": False,

            "arbitrary_historical_b6_entries_activated": False,

            "active_world_observations_replaced": False,

            "historical_proofs_automatically_restored": False,

            "canonical_cognitive_ledger_mutated": False,

            "native_join_effect_verified": False,

            "knowledge_admission": False,

            "memory_write": False,

            "method_promotion": False,

            "execution_authorized": False,

            "decision_authority": "KX108_ONLY",
        }

        return {

            "status": "NATIVE_HISTORICAL_STATE_CONSUMED",

            "body": result,

            "restoration_sha256":
                _session_checkpoint_digest(result),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,

            "knowledge_admission": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )



def project_restored_fractal_graph_input(active_session):

    from copy import copy, deepcopy

    try:

        historical = getattr(
            active_session,
            "f10_historical_native_state",
            None,
        )

        if not isinstance(historical, dict):

            return _session_checkpoint_hold(
                "NO_REHYDRATED_NATIVE_SESSION_STATE"
            ), None

        record_id = historical.get("record_id")

        if getattr(
            active_session,
            "f10_active_restoration_record_id",
            None,
        ) != record_id:

            return _session_checkpoint_hold(
                "EXPLICIT_NATIVE_RESTORATION_REQUIRED"
            ), None

        projected = project_rehydrated_cognitive_state(
            active_session
        )

        if projected.get("status") != (
            "REHYDRATED_COGNITIVE_CONTEXT_AVAILABLE"
        ):
            return projected, None

        body = projected["body"]

        if _session_checkpoint_digest(body) != (
            projected["context_sha256"]
        ):

            return _session_checkpoint_hold(
                "RESTORED_CONTEXT_HASH_INVALID"
            ), None

        eligible = body.get(
            "eligible_historical_links",
            [],
        )

        if not isinstance(eligible, list):

            return _session_checkpoint_hold(
                "ELIGIBLE_RELATION_LIST_INVALID"
            ), None

        if not eligible:

            return _session_checkpoint_hold(
                "NO_CURRENTLY_ADMISSIBLE_RESTORED_RELATION"
            ), None

        loaded = reload_native_session_state(
            active_session.session_id,
            record_id,
        )

        if loaded.get("status") != (
            "NATIVE_SESSION_STATE_RELOADED"
        ):
            return loaded, None

        if loaded["state_sha256"] != body["state_sha256"]:

            return _session_checkpoint_hold(
                "RESTORED_STATE_HASH_DIVERGENCE"
            ), None

        historical_ledger = loaded["state"][
            "cognitive_ledger_candidate"
        ]

        current_ledger = active_session.cognitive_ledger

        if not isinstance(current_ledger, dict):

            return _session_checkpoint_hold(
                "LIVE_LEDGER_MAPPING_REQUIRED"
            ), None

        current_digest = _session_checkpoint_digest(
            current_ledger
        )

        if current_digest != body["current_ledger_sha256"]:

            return _session_checkpoint_hold(
                "CURRENT_LEDGER_CHANGED_DURING_RESTORE"
            ), None

        current_relations = current_ledger.get(
            "active_relations",
            [],
        )

        historical_relations = historical_ledger.get(
            "active_relations",
            [],
        )

        if not isinstance(current_relations, list):

            return _session_checkpoint_hold(
                "CURRENT_RELATION_LIST_INVALID"
            ), None

        if not isinstance(historical_relations, list):

            return _session_checkpoint_hold(
                "HISTORICAL_RELATION_LIST_INVALID"
            ), None

        admissible_refs = set(
            body["currently_active_historical_proofs"]
        )

        admissible_refs -= set(
            body["rejected_historical_proofs"]
        )

        eligible_refs = {
            row["evidence"]
            for row in eligible
            if (
                isinstance(row, dict)
                and isinstance(row.get("evidence"), str)
            )
        }

        admissible_refs &= eligible_refs

        combined = deepcopy(current_relations)

        seen = {
            _session_checkpoint_digest(row)
            for row in combined
        }

        added = []
        unresolved = 0

        for row in historical_relations:

            if not isinstance(row, dict):
                unresolved += 1
                continue

            # Never guess a proof reference.
            # Only explicit and unambiguous fields.

            references = {
                row[key]
                for key in (
                    "evidence",
                    "proof_ref",
                    "evidence_ref",
                    "proof_reference",
                )
                if isinstance(row.get(key), str)
                and row[key]
            }

            if len(references) != 1:
                unresolved += 1
                continue

            reference = next(iter(references))

            if reference not in admissible_refs:
                continue

            identifier = _session_checkpoint_digest(row)

            if identifier in seen:
                continue

            seen.add(identifier)

            combined.append(deepcopy(row))
            added.append(identifier)

        if not added:

            return _session_checkpoint_hold(
                "NO_ADDITIONAL_ADMISSIBLE_RELATION",
                unresolved_source_rows=unresolved,
            ), None

        if len(added) > 256:

            return _session_checkpoint_hold(
                "RESTORED_RELATION_BUDGET"
            ), None

        candidate_ledger = deepcopy(current_ledger)

        candidate_ledger["active_relations"] = combined

        # Temporary session view. No new persistent session.
        # No writes to the original cognitive ledger.

        candidate_session = copy(active_session)

        candidate_session.cognitive_ledger = (
            candidate_ledger
        )

        for field in (
            "active_proofs",
            "rejected_proofs",
            "initial_proofs",
            "added_proofs",
        ):

            if candidate_ledger.get(field) != (
                current_ledger.get(field)
            ):

                return _session_checkpoint_hold(
                    "PROOF_LEDGER_BOUNDARY_DIVERGENCE"
                ), None

        if current_digest != _session_checkpoint_digest(
            active_session.cognitive_ledger
        ):

            return _session_checkpoint_hold(
                "CANONICAL_LEDGER_MUTATED"
            ), None

        result = {

            "record_id": record_id,

            "checkpoint_id": body["checkpoint_id"],

            "state_sha256": body["state_sha256"],

            "canonical_ledger_sha256": current_digest,

            "candidate_ledger_sha256":
                _session_checkpoint_digest(candidate_ledger),

            "eligible_historical_links":
                deepcopy(eligible),

            "added_relation_source_hashes": added,

            "added_relation_count": len(added),

            "unresolved_source_rows": unresolved,

            "active_proofs_preserved": True,

            "rejected_proofs_preserved": True,

            "canonical_ledger_mutated": False,

            "automatic_knowledge_admission": False,
        }

        return {

            "status":
                "RESTORED_FRACTAL_GRAPH_INPUT_AVAILABLE",

            "body": result,

            "projection_sha256":
                _session_checkpoint_digest(result),

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,

            "knowledge_admission": False,

            "method_promotion": False,

        }, candidate_session

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],

        ), None


def project_native_historical_working_state(
    active_session,
):
    """
    Expose restored B6 and PWS as historical working
    context, without restoring sovereign proof authority.
    """

    from copy import deepcopy

    try:

        record_id = getattr(
            active_session,
            "f10_active_restoration_record_id",
            None,
        )

        historical = getattr(
            active_session,
            "f10_historical_native_state",
            None,
        )

        if not isinstance(historical, dict):

            return _session_checkpoint_hold(
                "NO_RESTORED_WORKING_STATE"
            )

        if (
            record_id is None
            or historical.get("record_id") != record_id
        ):

            return _session_checkpoint_hold(
                "EXPLICIT_ACTIVE_RESTORATION_REQUIRED"
            )

        projected = project_rehydrated_cognitive_state(
            active_session
        )

        if projected.get("status") != (
            "REHYDRATED_COGNITIVE_CONTEXT_AVAILABLE"
        ):
            return projected

        body = projected["body"]

        if _session_checkpoint_digest(body) != (
            projected["context_sha256"]
        ):

            return _session_checkpoint_hold(
                "HISTORICAL_WORKING_CONTEXT_HASH_INVALID"
            )

        if body["record_id"] != record_id:

            return _session_checkpoint_hold(
                "HISTORICAL_WORKING_RECORD_DIVERGENCE"
            )

        registry = getattr(
            active_session,
            "registry",
            None,
        )

        if registry is None:

            return _session_checkpoint_hold(
                "ACTIVE_B6_REGISTRY_UNAVAILABLE"
            )

        current_entries = {

            entry.state_id: entry.to_dict()

            for entry in registry.list_entries()
        }

        historical_entries = body[
            "historical_b6_entries"
        ]

        if not isinstance(historical_entries, list):

            return _session_checkpoint_hold(
                "HISTORICAL_B6_LIST_INVALID"
            )

        if len(historical_entries) > 10000:

            return _session_checkpoint_hold(
                "HISTORICAL_B6_ENTRY_BUDGET"
            )

        identical = []
        divergent = []
        historical_only = []

        for entry in historical_entries:

            if not isinstance(entry, dict):

                return _session_checkpoint_hold(
                    "HISTORICAL_B6_MAPPING_REQUIRED"
                )

            identifier = entry.get("state_id")

            if not isinstance(identifier, str) or not identifier:

                return _session_checkpoint_hold(
                    "HISTORICAL_B6_IDENTIFIER_INVALID"
                )

            current = current_entries.get(identifier)

            observation = {

                "state_id": identifier,

                "historical_entry_sha256":
                    _session_checkpoint_digest(entry),

                "historical_entry":
                    deepcopy(entry),

                "historical_only":
                    True,

                "proof_authority":
                    False,

                "automatic_activation":
                    False,
            }

            if current is None:

                historical_only.append(observation)

            elif current == entry:

                identical.append(identifier)

            else:

                observation["current_entry_sha256"] = (
                    _session_checkpoint_digest(current)
                )

                divergent.append(observation)

        historical_pws = getattr(
            active_session,
            "f10_historical_pws_state",
            None,
        )

        pws_projection = None

        if historical_pws is not None:

            serialized = historical_pws.to_dict()

            if serialized != body["historical_pws"]:

                return _session_checkpoint_hold(
                    "HISTORICAL_PWS_STATE_DIVERGENCE"
                )

            current_pws = getattr(
                active_session,
                "pws_state",
                None,
            )

            current_serialized = (

                current_pws.to_dict()

                if current_pws is not None

                else None
            )

            historical_entities = serialized["entities"]

            current_entities = (

                current_serialized.get("entities", {})

                if isinstance(current_serialized, dict)

                else {}
            )

            comparisons = []

            for identifier, previous in sorted(
                historical_entities.items()
            ):

                current = current_entities.get(identifier)

                comparisons.append({

                    "entity_id": identifier,

                    "historical_entity":
                        deepcopy(previous),

                    "current_entity":
                        deepcopy(current),

                    "comparison_status": (

                        "HISTORICAL_ONLY"

                        if current is None

                        else "IDENTICAL_STATE"

                        if current == previous

                        else "DIFFERENT_OBSERVATIONS"
                    ),

                    "fresh_observation":
                        False,

                    "current_truth_inferred":
                        False,
                })

            pws_projection = {

                "historical_state_sha256":
                    _session_checkpoint_digest(serialized),

                "historical_mode":
                    serialized["mode"],

                "historical_update_count":
                    serialized["update_count"],

                "entity_comparisons":
                    comparisons,

                "active_pws_replaced":
                    False,

                "fresh_observations_created":
                    False,

                "historical_world_state":
                    True,
            }

        result = {

            "session_id":
                active_session.session_id,

            "record_id":
                record_id,

            "state_sha256":
                body["state_sha256"],

            "checkpoint_id":
                body["checkpoint_id"],

            "restored_context_sha256":
                projected["context_sha256"],

            "identical_active_b6_entries":
                identical,

            "divergent_b6_entries":
                divergent,

            "historical_b6_entries":
                historical_only,

            "historical_pws_projection":
                pws_projection,

            "eligible_fractal_relations":
                deepcopy(body["eligible_historical_links"]),

            "active_registry_modified":
                False,

            "active_proofs_modified":
                False,

            "active_pws_modified":
                False,

            "historical_only":
                True,

            "knowledge_admission":
                False,
        }

        return {

            "status":
                "NATIVE_HISTORICAL_WORKING_STATE_AVAILABLE",

            "body":
                result,

            "context_sha256":
                _session_checkpoint_digest(result),

            "identical_b6_count":
                len(identical),

            "historical_b6_count":
                len(historical_only),

            "divergent_b6_count":
                len(divergent),

            "historical_pws_available":
                pws_projection is not None,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "method_promotion":
                False,

            "knowledge_admission":
                False,
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


# ==================================================
# 3. PROVIDE RESTORED CONVERSATIONAL HISTORY
# ==================================================

def project_restored_dialogue_history(
    active_session,
    *,
    max_turns=32,
):

    from copy import deepcopy

    try:

        if type(max_turns) is not int or not 1 <= max_turns <= 256:

            return _session_checkpoint_hold(
                "HISTORICAL_TURN_BUDGET_INVALID"
            )

        historical = getattr(
            active_session,
            "f10_historical_native_state",
            None,
        )

        if not isinstance(historical, dict):

            return _session_checkpoint_hold(
                "HISTORICAL_NATIVE_STATE_UNAVAILABLE"
            )

        if getattr(
            active_session,
            "f10_active_restoration_record_id",
            None,
        ) != historical.get("record_id"):

            return _session_checkpoint_hold(
                "EXPLICIT_ACTIVE_RESTORATION_REQUIRED"
            )

        loaded = project_rehydrated_cognitive_state(
            active_session
        )

        if loaded.get("status") != (
            "REHYDRATED_COGNITIVE_CONTEXT_AVAILABLE"
        ):
            return loaded

        body = loaded["body"]

        if _session_checkpoint_digest(body) != (
            loaded["context_sha256"]
        ):

            return _session_checkpoint_hold(
                "RESTORED_CONTEXT_HASH_INVALID"
            )

        continuity = body.get("historical_continuity")

        if continuity is None:

            return _session_checkpoint_hold(
                "HISTORICAL_CONTINUITY_UNAVAILABLE"
            )

        result, restored = reconstruct_historical_continuity(

            continuity,

            active_session.session_id,
        )

        if restored is None:
            return result

        rows = [

            deepcopy(turn.to_dict())

            for turn in restored.list_turns()[-max_turns:]
        ]

        payload = {

            "session_id":
                active_session.session_id,

            "record_id":
                historical["record_id"],

            "historical_turns":
                rows,

            "historical_total_turns":
                len(restored.list_turns()),

            "current_canonical_turn_count":
                len(active_session.turns),

            "history_truncated":
                len(restored.list_turns()) > max_turns,

            "historical_only":
                True,

            "canonical_turn_records_fabricated":
                False,

            "historical_answers_as_verified_facts":
                False,

            "historical_gate_verdicts_reactivated":
                False,
        }

        return {

            "status":
                "RESTORED_DIALOGUE_HISTORY_AVAILABLE",

            "body":
                payload,

            "history_sha256":
                _session_checkpoint_digest(payload),

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "knowledge_admission":
                False,

            "method_promotion":
                False,
        }

    except Exception as exc:

        return _session_checkpoint_hold(

            type(exc).__name__,

            detail=str(exc)[:2048],
        )


def reconstruct_native_historical_b6_entry(row):

    from copy import deepcopy
    from brody.context.contracts import (
        StateEntry, StateStatus, Visibility,
    )

    if not isinstance(row, dict):
        raise ValueError("HISTORICAL_B6_MAPPING_REQUIRED")

    required = {
        "state_id", "state_type", "source_ref",
        "payload", "provenance", "uncertainty",
        "status", "visibility", "tags",
        "summary", "readonly",
    }

    if not required <= set(row):
        raise ValueError("HISTORICAL_B6_FIELDS_MISSING")

    if row["readonly"] is not True:
        raise ValueError("HISTORICAL_B6_READONLY_REQUIRED")

    for field in ("provenance", "uncertainty", "tags"):
        if not isinstance(row[field], (tuple, list)):
            raise ValueError("HISTORICAL_B6_SEQUENCE_INVALID")
        if any(not isinstance(item, str) for item in row[field]):
            raise ValueError("HISTORICAL_B6_SEQUENCE_VALUE_INVALID")

    entry = StateEntry(
        state_id=row["state_id"],
        state_type=row["state_type"],
        source_ref=row["source_ref"],
        payload=deepcopy(row["payload"]),
        provenance=tuple(row["provenance"]),
        uncertainty=tuple(row["uncertainty"]),
        status=StateStatus(row["status"]),
        visibility=Visibility(row["visibility"]),
        tags=tuple(row["tags"]),
        summary=row["summary"],
        observed_at=row.get("observed_at"),
    )

    if entry.to_dict() != row:
        raise ValueError("HISTORICAL_B6_ROUNDTRIP_DIVERGENCE")

    return entry


def build_native_historical_b6_registry(active_session):

    from brody.context.registry import WorkingStateRegistry

    try:

        projected = project_rehydrated_cognitive_state(
            active_session
        )

        if projected.get("status") != (
            "REHYDRATED_COGNITIVE_CONTEXT_AVAILABLE"
        ):
            return projected, None

        body = projected["body"]

        if _session_checkpoint_digest(body) != (
            projected["context_sha256"]
        ):
            raise ValueError("RESTORED_CONTEXT_HASH_INVALID")

        if getattr(
            active_session,
            "f10_active_restoration_record_id",
            None,
        ) != body["record_id"]:
            raise ValueError("EXPLICIT_RESTORATION_REQUIRED")

        registry = WorkingStateRegistry()
        rejected = []

        for row in body["historical_b6_entries"]:

            try:
                entry = reconstruct_native_historical_b6_entry(row)
                registry.register(entry)

            except Exception as exc:
                rejected.append({
                    "state_id": row.get("state_id")
                    if isinstance(row, dict) else None,
                    "reason": type(exc).__name__,
                    "detail": str(exc)[:512],
                })

        entries = [
            entry.to_dict()
            for entry in registry.list_entries()
        ]

        payload = {
            "record_id": body["record_id"],
            "historical_entry_count": len(entries),
            "entry_hashes": [
                _session_checkpoint_digest(row)
                for row in entries
            ],
            "rejected_entries": rejected,
            "historical_registry_constructed": True,
            "active_registry_replaced": False,
            "historical_status_as_current_truth": False,
            "proof_authority_restored": False,
            "decision_authority": "KX108_ONLY",
        }

        return {
            "status": "NATIVE_HISTORICAL_B6_REGISTRY_AVAILABLE",
            "body": payload,
            "registry_sha256": _session_checkpoint_digest(payload),
            "knowledge_admission": False,
            "execution_authorized": False,
            "memory_write": False,
            "method_promotion": False,
            "decision_authority": "KX108_ONLY",
        }, registry

    except Exception as exc:
        return _session_checkpoint_hold(
            type(exc).__name__,
            detail=str(exc)[:1024],
        ), None


def resolve_restored_session_followup(
    current_message,
    active_session,
):

    from types import SimpleNamespace
    from brody.context.session_followup import (
        resolve_session_followup,
    )

    if active_session.turns:
        return resolve_session_followup(
            current_message,
            active_session.turns,
        )

    try:

        history = project_restored_dialogue_history(
            active_session,
            max_turns=32,
        )

        if history.get("status") != (
            "RESTORED_DIALOGUE_HISTORY_AVAILABLE"
        ):
            return resolve_session_followup(current_message, [])

        body = history["body"]

        if _session_checkpoint_digest(body) != (
            history["history_sha256"]
        ):
            raise ValueError("RESTORED_DIALOGUE_HASH_INVALID")

        views = []

        for row in body["historical_turns"]:

            views.append(
                SimpleNamespace(
                    turn_index=row["ordinal"],
                    query=row["user_query"],
                    answer_text=row["restitution_text"],
                    native_modules_invoked=[],
                    structured_payload={
                        "historical_only": True,
                        "record_id": body["record_id"],
                        "historical_turn_id": row["turn_id"],
                        "native_execution_metadata_available": False,
                        "proof_authority_restored": False,
                    },
                    route_decision=None,
                )
            )

        result = resolve_session_followup(
            current_message,
            views,
        )

        unsupported = {
            "CROSS_ENGINE_CONTRADICTION",
            "PRIOR_TURN_INTROSPECTION",
            "AUDIT_INTROSPECTION_FOLLOWUP",
            "EPISTEMIC_JUSTIFICATION",
        }

        if result.get("followup_type") in unsupported:

            empty = resolve_session_followup(
                current_message, []
            )

            return {
                **empty,
                "followup_type": "HISTORICAL_EVIDENCE_INSUFFICIENT",
                "historical_followup_held": True,
                "reason": "NATIVE_EXECUTION_METADATA_NOT_RESTORED",
                "decision_authority": "KX108_ONLY",
            }

        return {
            **result,
            "historical_continuity_used": bool(views),
            "historical_context_only": True,
            "historical_record_id": body["record_id"],
            "canonical_turn_record_fabricated": False,
            "historical_answer_verified": False,
            "proof_authority_restored": False,
            "decision_authority": "KX108_ONLY",
        }

    except Exception as exc:

        return {
            **resolve_session_followup(current_message, []),
            "historical_followup_held": True,
            "historical_followup_error": type(exc).__name__,
        }
