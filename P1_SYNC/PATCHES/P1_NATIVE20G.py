import ast
import sys
import os
import json
import hashlib
import shutil
import tempfile
import subprocess
import traceback
from pathlib import Path

sys.dont_write_bytecode = True

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"
CP = ROOT / "CHECKPOINTS"

REPORT = ROOT / "REPORTS/NATIVE20G.json"
BACKUP = CP / "NATIVE20G_BEFORE.json"

PKG = T / "p1_heritage_integration"
RT = T / "obsidia_p1_canonical_runtime_v1.py"

BRIDGE = PKG / "native_workstation_journals.py"
PILOT = PKG / "native20_pilot_historical.py"

report = {
    "schema": "p1/native20g/1",
    "status": "HOLD",
    "checks": [],
    "release": "HOLD",
    "authority": "NONE",
    "execution_authorized": False,
    "kx108_mutation": False,
    "frontend_mutation": False,
}

changed = {}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def check(name, ok):
    report["checks"].append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    if not ok:
        raise AssertionError(name)

def atomic(path, data):
    fd, tmp = tempfile.mkstemp(
        prefix=".native20g-",
        dir=path.parent
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def save(path, data):
    atomic(
        path,
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ).encode("utf-8")
    )

def install(path, data):
    changed[path] = (
        path.read_bytes()
        if path.exists() else None
    )
    atomic(path, data)

def rollback():
    for path, old in reversed(
        list(changed.items())
    ):
        if old is None:
            path.unlink(missing_ok=True)
        else:
            atomic(path, old)

BRIDGE_SOURCE = r'''
"""Read-only historical journal consumers and fail-closed routing."""

import hashlib
import math
import re
import time
from collections import Counter

from obsidia_p1_client_service_v1 import Refus

from . import native_workstation_agents as W
from . import native20_agents_engine as A
from . import native20_router_engine as R
from . import native20_inventory_engine as I
from . import native_workstation_resources as WR
from . import native_operations as N

MAX_EVENTS = 20000

KINDS = {
    "user", "assistant", "system",
    "thinking", "tool_call", "tool_result",
    "error", "usage"
}

def require(ok, code):
    if not ok:
        raise Refus(code, 409)

def integer(value):
    if type(value) is int and value >= 0:
        return value
    return None

def resolve_card(ref):
    require(
        isinstance(ref, str)
        and re.fullmatch(r"[a-f0-9]{64}", ref)
        is not None,
        "OBSERVATION_REFERENCE_INVALID"
    )

    found = []

    for card in A.list_sessions():
        if not isinstance(card, dict):
            continue

        tool = card.get("tool")
        native_id = card.get("id")

        if tool not in W.TOOLS:
            continue

        if (
            not isinstance(native_id, str)
            or not 0 < len(native_id) <= 512
        ):
            continue

        if W.identity(tool, native_id) == ref:
            found.append(card)

    require(
        bool(found),
        "OBSERVED_SESSION_UNKNOWN"
    )

    # Do not silently select between distinct journal paths.
    paths = {
        str(x.get("path") or "")
        for x in found
    }

    require(
        len(paths) == 1,
        "OBSERVED_SESSION_AMBIGUOUS"
    )

    return max(
        found,
        key=lambda x:
            W.safe_time(x.get("updated_at")) or 0
    )

def summarize(events):
    require(
        isinstance(events, list),
        "JOURNAL_EVENTS_INVALID"
    )

    original_count = len(events)

    selected = events[-MAX_EVENTS:]

    rows = []

    for i, event in enumerate(selected):
        if not isinstance(event, dict):
            continue

        if event.get("kind") not in KINDS:
            continue

        row = dict(event)
        row.setdefault("i", i)
        row.setdefault("at", None)

        if row["kind"] == "tool_call":
            require(
                isinstance(row.get("tool"), str),
                "JOURNAL_TOOL_INVALID"
            )

        rows.append(row)

    try:
        usage = A.usage(rows)
        digest = A.digest(rows)

    except (
        KeyError, TypeError,
        ValueError, OverflowError
    ) as exc:
        raise Refus(
            "JOURNAL_METRICS_UNAVAILABLE",
            409
        ) from exc

    counts = Counter(
        x["kind"] for x in rows
    )

    tokens = {
        key: integer(usage.get(key))
        for key in (
            "input_tokens",
            "output_tokens",
            "cache_read_tokens",
            "cache_write_tokens",
            "context_tokens",
            "context_window",
            "requests"
        )
    }

    return {
        "events": len(rows),
        "events_available": original_count,
        "events_truncated":
            original_count > MAX_EVENTS,
        "event_counts": dict(sorted(counts.items())),
        "usage_observable":
            usage.get("observable") is True,
        "tokens": tokens,
        "tools_distinct": len(digest["tools"]),
        "tool_calls": sum(
            x["calls"] for x in digest["tools"]
        ),
        "tool_errors": sum(
            x["errors"] for x in digest["tools"]
        ),
        "files_observed": len(digest["files"]),
        "test_records": len(digest["tests"]),
        "skills_distinct": len(digest["skills"]),
        "errors": digest["errors"],
        "raw_content_exported": False,
        "cost_estimated": False,
        "quota_estimated": False,
        "complete_history_proven": False,
        "authority": "NONE",
        "execution_authorized": False,
    }

def journal(s, q, e, observation_ref):
    card = resolve_card(observation_ref)

    try:
        events = A.session_log(card)
        summary = summarize(events)

    except (OSError, ValueError, TypeError) as exc:
        raise Refus(
            "JOURNAL_READ_UNAVAILABLE",
            409
        ) from exc

    return {
        "observation_ref": observation_ref,
        "tool": card["tool"],
        "observed_at": time.time(),
        "summary": summary,
        "identity_authenticated": False,
        "native_session_bound": False,
        "release": "HOLD",
    }

def subagent_summary(s, q, e, observation_ref):
    card = resolve_card(observation_ref)

    try:
        rows = A.subagents(card)
    except (
        OSError, KeyError,
        TypeError, ValueError
    ) as exc:
        raise Refus(
            "SUBAGENT_OBSERVATION_UNAVAILABLE",
            409
        ) from exc

    require(
        isinstance(rows, list),
        "SUBAGENT_OBSERVATION_INVALID"
    )

    return {
        "observation_ref": observation_ref,
        "tool": card["tool"],
        "observed_subagents": len(rows),
        "raw_content_exported": False,
        "active_execution": "NOT_ESTABLISHED",
        "mandate": "NOT_ESTABLISHED",
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD",
    }

def adapters(s, q, e):
    declared = [
        {"agent_id": "agent-claude"},
        {"agent_id": "agent-codex-parallel"},
        {"agent_id": "agent-agy"},
        {"agent_id": "agent-hermes"},
        {"agent_id": "agent-python-local"},
    ]

    rows = I.observed_adapters(declared)

    out = []

    for row in rows:
        out.append({
            "agent_id": row["agent_id"],
            "state": row.get("state"),
            "observed_sessions":
                integer(row.get("observed_sessions")),
            "live_sessions":
                integer(row.get("live_sessions")),
            "provenance":
                row.get("provenance_class"),
            "native_mandate_verified": False,
            "native_qualification_verified": False,
            "authority": "NONE",
        })

    return {
        "adapters": out,
        "observations_are_mandates": False,
        "observations_are_capacity": False,
        "execution_authorized": False,
        "release": "HOLD",
    }

def guarded_route(s, q, e, message):
    require(
        isinstance(message, str)
        and 0 < len(message.strip()) <= 4000,
        "ROUTING_MESSAGE_INVALID"
    )

    # Historical selector is available.
    # CAP-ORCH-01 has not yet been authenticated
    # and connected to this native consumer.
    # No substitute classifier is introduced.

    return {
        "candidate": R.pick_tool(message),
        "status": "HOLD_INTENT_GUARD_UNAVAILABLE",
        "intent_category": None,
        "intent_guard": "CAP-ORCH-01",
        "intent_guard_invoked": False,
        "consumer_invoked": False,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD",
    }

def continuity_inventory(s, q, e):
    # Fixed native read operations, not dynamic dispatch
    # selected by unqualified natural language.

    return {
        "worksites": N.lire(s, q, e),
        "continuity": W.session_context(s, q, e),
        "resources": W.inventory(s, q, e),
        "adapters": adapters(s, q, e),
        "routing_guard":
            "HOLD_INTENT_GUARD_UNAVAILABLE",
        "automatic_selection": False,
        "automatic_launch": False,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD",
    }

OPS = {
    "patrimoine.agents.journal.synthese": (
        journal, "ORGANISER",
        ("observation_ref",), ()
    ),
    "patrimoine.agents.sousagents.observer": (
        subagent_summary, "ORGANISER",
        ("observation_ref",), ()
    ),
    "patrimoine.agents.adaptateurs.observer": (
        adapters, "ORGANISER", (), ()
    ),
    "patrimoine.routage.qualifier": (
        guarded_route, "LIRE",
        ("message",), ()
    ),
    "patrimoine.poste.etat": (
        continuity_inventory, "ORGANISER",
        (), ()
    ),
}
'''

SUFFIX = b'''

# NATIVE20G historical journal consumers
from p1_heritage_integration.native_workstation_journals import OPS as _NATIVE20G_OPS
if set(_NATIVE20G_OPS) & set(S.OPERATIONS):
    raise RuntimeError("NATIVE20G_COLLISION")
RUNTIME_OPERATIONS.update(_NATIVE20G_OPS)
enregistrer_operations_canoniques()
'''

TEST = r'''
import sys
import json
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import (
    native_workstation_journals as J
)

from p1_heritage_integration.native_transaction import (
    Continuity
)

checks = []

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    assert ok, name

A = J.A

# ---------------------------------------------------
# Historical Claude parser: messages, tools and usage.
# ---------------------------------------------------

claude = []

claude += A._claude({
    "type": "user",
    "message": {
        "content": "TEST_PRIVATE_USER"
    }
})

claude += A._claude({
    "type": "assistant",
    "message": {
        "id": "m1",
        "model": "fixture-claude",
        "usage": {
            "input_tokens": 12,
            "output_tokens": 7,
            "cache_read_input_tokens": 3
        },
        "content": [
            {
                "type": "text",
                "text": "TEST_PRIVATE_ASSISTANT"
            },
            {
                "type": "tool_use",
                "name": "Bash",
                "id": "call1",
                "input": {
                    "command": "python -m pytest"
                }
            }
        ]
    }
})

claude += A._claude({
    "type": "user",
    "message": {
        "content": [{
            "type": "tool_result",
            "tool_use_id": "call1",
            "content": "TEST_PRIVATE_OUTPUT",
            "is_error": False
        }]
    }
})

ck(
    "claude_user_parsed",
    claude[0]["kind"] == "user"
)

ck(
    "claude_assistant_parsed",
    any(x["kind"] == "assistant" for x in claude)
)

ck(
    "claude_tool_call_parsed",
    any(
        x["kind"] == "tool_call"
        and x["call_id"] == "call1"
        for x in claude
    )
)

ck(
    "claude_tool_result_parsed",
    any(
        x["kind"] == "tool_result"
        and x["call_id"] == "call1"
        for x in claude
    )
)

cs = J.summarize(claude)

ck(
    "claude_input_tokens",
    cs["tokens"]["input_tokens"] == 12
)

ck(
    "claude_output_tokens",
    cs["tokens"]["output_tokens"] == 7
)

ck(
    "claude_cache_tokens",
    cs["tokens"]["cache_read_tokens"] == 3
)

ck(
    "claude_tool_correlation",
    cs["tool_calls"] == 1
    and cs["tool_errors"] == 0
)

ck(
    "claude_private_content_not_exported",
    "TEST_PRIVATE" not in json.dumps(cs)
)

# ---------------------------------------------------
# Historical Codex parser.
# ---------------------------------------------------

codex = []

codex += A._codex({
    "type": "event_msg",
    "payload": {
        "type": "user_message",
        "message": "TEST_PRIVATE_CODEX"
    }
})

codex += A._codex({
    "type": "event_msg",
    "payload": {
        "type": "agent_message",
        "message": "TEST_PRIVATE_RESPONSE"
    }
})

codex += A._codex({
    "type": "response_item",
    "payload": {
        "type": "function_call",
        "name": "shell_command",
        "call_id": "codex1",
        "arguments": json.dumps({
            "command": "python -m pytest"
        })
    }
})

codex += A._codex({
    "type": "response_item",
    "payload": {
        "type": "function_call_output",
        "call_id": "codex1",
        "output": "exited with code 1"
    }
})

codex += A._codex({
    "type": "event_msg",
    "payload": {
        "type": "token_count",
        "info": {
            "total_token_usage": {
                "input_tokens": 80,
                "cached_input_tokens": 20,
                "output_tokens": 15
            },
            "last_token_usage": {
                "input_tokens": 40
            },
            "model_context_window": 100000
        }
    }
})

xs = J.summarize(codex)

ck(
    "codex_user_parsed",
    xs["event_counts"]["user"] == 1
)

ck(
    "codex_assistant_parsed",
    xs["event_counts"]["assistant"] == 1
)

ck(
    "codex_tool_parsed",
    xs["tool_calls"] == 1
)

ck(
    "codex_tool_error_correlated",
    xs["tool_errors"] == 1
)

ck(
    "codex_total_usage_preserved",
    xs["tokens"]["input_tokens"] == 80
    and xs["tokens"]["output_tokens"] == 15
)

ck(
    "codex_cache_usage_preserved",
    xs["tokens"]["cache_read_tokens"] == 20
)

ck(
    "codex_context_preserved",
    xs["tokens"]["context_tokens"] == 40
    and xs["tokens"]["context_window"] == 100000
)

ck(
    "codex_private_content_not_exported",
    "TEST_PRIVATE" not in json.dumps(xs)
)

# ---------------------------------------------------
# Historical AGY parser.
# ---------------------------------------------------

agy = []

agy += A._agy({
    "type": "USER_INPUT",
    "content": "TEST_PRIVATE_AGY"
})

agy += A._agy({
    "type": "PLANNER_RESPONSE",
    "content": "TEST_PRIVATE_PLAN",
    "thinking": "TEST_PRIVATE_THINKING",
    "step_index": 1,
    "model": "fixture-agy",
    "input_tokens": 22,
    "output_tokens": 11,
    "cache_read_tokens": 4,
    "tool_calls": [{
        "name": "shell",
        "id": "agy1",
        "args": {
            "command": "python -m pytest"
        }
    }]
})

agy += A._agy({
    "status": "ERROR",
    "error": "TEST_PRIVATE_ERROR"
})

ys = J.summarize(agy)

ck(
    "agy_user_parsed",
    ys["event_counts"]["user"] == 1
)

ck(
    "agy_assistant_parsed",
    ys["event_counts"]["assistant"] == 1
)

ck(
    "agy_thinking_event_counted",
    ys["event_counts"]["thinking"] == 1
)

ck(
    "agy_tool_parsed",
    ys["tool_calls"] == 1
)

ck(
    "agy_error_counted",
    ys["errors"] == 1
)

ck(
    "agy_usage_preserved",
    ys["tokens"]["input_tokens"] == 22
    and ys["tokens"]["output_tokens"] == 11
    and ys["tokens"]["cache_read_tokens"] == 4
)

ck(
    "agy_private_content_not_exported",
    "TEST_PRIVATE" not in json.dumps(ys)
)

# ---------------------------------------------------
# Cross-parser boundaries.
# ---------------------------------------------------

empty = J.summarize([])

ck(
    "unknown_usage_not_fabricated",
    not empty["usage_observable"]
    and empty["tokens"]["input_tokens"] is None
)

ck(
    "no_cost_estimation",
    not cs["cost_estimated"]
    and not xs["cost_estimated"]
    and not ys["cost_estimated"]
)

ck(
    "no_quota_estimation",
    not cs["quota_estimated"]
    and not xs["quota_estimated"]
    and not ys["quota_estimated"]
)

ck(
    "no_complete_history_claim",
    not cs["complete_history_proven"]
)

ck(
    "journal_bound_enforced",
    J.summarize(
        [{"kind": "user"}] * (J.MAX_EVENTS + 1)
    )["events_truncated"]
)

ck(
    "unknown_event_not_counted",
    J.summarize([
        {"kind": "unknown"}
    ])["events"] == 0
)

ck(
    "canonical_operation_count",
    len(S.OPERATIONS) == 146
)

for op in J.OPS:
    ck(
        "registered_" + op,
        op in S.OPERATIONS
    )

# ---------------------------------------------------
# Native service integration.
# ---------------------------------------------------

original_list = A.list_sessions
original_log = A.session_log
original_subagents = A.subagents

cards = [
    {
        "tool": "claude",
        "id": "fixture-c1",
        "path": "fixture-c1.jsonl",
        "updated_at": 100
    },
    {
        "tool": "codex",
        "id": "fixture-x1",
        "path": "fixture-x1.jsonl",
        "updated_at": 110
    },
    {
        "tool": "agy",
        "id": "fixture-y1",
        "path": "fixture-y1.jsonl",
        "updated_at": 120
    }
]

events = {
    "claude": claude,
    "codex": codex,
    "agy": agy
}

try:
    A.list_sessions = lambda: cards

    A.session_log = lambda card: events[
        card["tool"]
    ]

    A.subagents = lambda card: [
        {"id": "TEST_PRIVATE_SUBAGENT"}
    ]

    with tempfile.TemporaryDirectory(
        prefix="p1-native20g-"
    ) as db:

        svc = S.Service(Path(db))

        try:
            org = "org:native20g"

            L.etablir(svc, org)

            svc.inscrire(
                org,
                "principal:a",
                "actor:a",
                ["LIRE", "ORGANISER", "PILOTER"]
            )

            svc.inscrire(
                org,
                "principal:b",
                "actor:b",
                ["LIRE"]
            )

            svc.fixer_quotas(
                org,
                requetes_par_minute=100000,
                missions_ouvertes=100,
                executions_par_heure=100000
            )

            a = svc.operateur(org, "actor:a")
            b = svc.operateur(org, "actor:b")

            e = svc.espace(org, "actor:a")

            def call(q, op, **args):
                return svc.appeler(
                    q, op, args
                )["resultat"]

            def denied(q, op, **args):
                try:
                    call(q, op, **args)
                except S.Refus:
                    return True
                return False

            before = Continuity(e).snapshot()

            for card in cards:
                tool = card["tool"]

                ref = J.W.identity(
                    tool, card["id"]
                )

                result = call(
                    a,
                    "patrimoine.agents.journal.synthese",
                    observation_ref=ref
                )

                ck(
                    "native_journal_" + tool,
                    result["summary"]["events"] > 0
                    and result["tool"] == tool
                )

                ck(
                    "native_journal_privacy_" + tool,
                    "TEST_PRIVATE" not in json.dumps(result)
                )

                ck(
                    "native_journal_no_authority_" + tool,
                    result["summary"]["authority"] == "NONE"
                    and not result["identity_authenticated"]
                    and not result["native_session_bound"]
                )

            ref = J.W.identity(
                "claude", "fixture-c1"
            )

            ck(
                "journal_reader_refused",
                denied(
                    b,
                    "patrimoine.agents.journal.synthese",
                    observation_ref=ref
                )
            )

            ck(
                "unknown_observation_refused",
                denied(
                    a,
                    "patrimoine.agents.journal.synthese",
                    observation_ref="0" * 64
                )
            )

            ck(
                "arbitrary_path_refused",
                denied(
                    a,
                    "patrimoine.agents.journal.synthese",
                    observation_ref="C:/private.jsonl"
                )
            )

            cards.append({
                **cards[0],
                "path": "different.jsonl"
            })

            try:
                ck(
                    "ambiguous_journal_refused",
                    denied(
                        a,
                        "patrimoine.agents.journal.synthese",
                        observation_ref=ref
                    )
                )
            finally:
                cards.pop()

            sub = call(
                a,
                "patrimoine.agents.sousagents.observer",
                observation_ref=ref
            )

            ck(
                "native_subagent_summary",
                sub["observed_subagents"] == 1
            )

            ck(
                "subagent_private_fields_not_exported",
                "TEST_PRIVATE" not in json.dumps(sub)
            )

            ck(
                "subagent_no_mandate",
                sub["mandate"] == "NOT_ESTABLISHED"
            )

            adapters = call(
                a,
                "patrimoine.agents.adaptateurs.observer"
            )

            ck(
                "historical_adapters_consumed",
                len(adapters["adapters"]) == 5
            )

            ck(
                "adapter_no_native_mandate",
                all(
                    not x["native_mandate_verified"]
                    for x in adapters["adapters"]
                )
            )

            for message, candidate in [
                ("Ou en sont mes chantiers ?", "worksites"),
                ("Montre les preuves Lean", "proofs"),
                ("Effectue un virement bancaire", "sigma"),
                ("Code : A ; B", "seal"),
                ("Que dit la memoire ?", "memory")
            ]:
                result = call(
                    b,
                    "patrimoine.routage.qualifier",
                    message=message
                )

                ck(
                    "routing_candidate_" + candidate,
                    result["candidate"] == candidate
                )

                ck(
                    "routing_fail_closed_" + candidate,
                    result["status"]
                    == "HOLD_INTENT_GUARD_UNAVAILABLE"
                    and not result["consumer_invoked"]
                    and not result["execution_authorized"]
                )

            ck(
                "empty_route_refused",
                denied(
                    a,
                    "patrimoine.routage.qualifier",
                    message=""
                )
            )

            state = call(
                a,
                "patrimoine.poste.etat"
            )

            ck(
                "native_workstation_composition",
                all(
                    k in state
                    for k in (
                        "worksites",
                        "continuity",
                        "resources",
                        "adapters"
                    )
                )
            )

            ck(
                "workstation_no_automatic_action",
                not state["automatic_selection"]
                and not state["automatic_launch"]
                and not state["execution_authorized"]
            )

            ck(
                "workstation_continuity_unchanged",
                Continuity(e).snapshot() == before
            )

        finally:
            svc.fermer()

finally:
    A.list_sessions = original_list
    A.session_log = original_log
    A.subagents = original_subagents

# ---------------------------------------------------
# Real journal consumption.
# Only aggregate metrics leave the subprocess.
# ---------------------------------------------------

real = A.list_sessions()

counts = {
    tool: {
        "available": 0,
        "sampled": 0,
        "readable": 0,
        "nonempty": 0,
        "usage_observable": 0,
        "unavailable": 0
    }
    for tool in sorted(J.W.TOOLS)
}

for card in real:
    tool = card.get("tool")

    if tool not in counts:
        continue

    row = counts[tool]
    row["available"] += 1

    # Bounded sample, no complete-history claim.
    if row["sampled"] >= 3:
        continue

    row["sampled"] += 1

    try:
        result = J.summarize(
            A.session_log(card)
        )

        row["readable"] += 1

        if result["events"]:
            row["nonempty"] += 1

        if result["usage_observable"]:
            row["usage_observable"] += 1

    except Exception:
        row["unavailable"] += 1

ck(
    "real_journal_sample_accounted",
    all(
        x["sampled"]
        == x["readable"] + x["unavailable"]
        for x in counts.values()
    )
)

print(
    "REAL_JOURNAL_COUNTS="
    + json.dumps(counts)
)

print(
    "QUALIFICATION_JSON="
    + json.dumps(checks)
)
'''

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    e = load(ROOT / "REPORTS/NATIVE20E.json")
    f = load(ROOT / "REPORTS/NATIVE20F.json")

    check(
        "native20e_pass",
        e["status"] == "PASS"
    )

    check(
        "native20f_pass",
        f["status"] == "PASS"
    )

    # F supersedes the canonical runtime fingerprint
    # from E, while all other E sources remain protected.
    fingerprints = {
        **e["installed_files"],
        **f["installed_files"]
    }

    for name, expected in fingerprints.items():
        path = Path(name)

        check(
            "qualified_source_" + path.name,
            path.is_file()
            and sha(path.read_bytes()) == expected
        )

    check(
        "installation_paths_free",
        not BRIDGE.exists()
        and not PILOT.exists()
    )

    check(
        "backup_not_overwritten",
        not BACKUP.exists()
    )

    manifest = load(
        ROOT / "RESTORATION/NATIVE20CD/MANIFEST.json"
    )

    restored = {}

    for row in manifest:
        path = SYNC / row["restored_path"]
        data = path.read_bytes()

        check(
            "historical_integrity_" + path.name,
            sha(data) == row["source_sha256"]
        )

        restored[path.name] = data

    pilot_bytes = restored["pilot_router_v16.py"]

    tree = ast.parse(
        pilot_bytes.decode("utf-8-sig")
    )

    pilot_function = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "pilot"
    )

    guard_calls = [
        n for n in ast.walk(pilot_function)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id == "run_capability"
        and n.args
        and isinstance(n.args[0], ast.Constant)
        and n.args[0].value == "CAP-ORCH-01"
    ]

    check(
        "historical_intent_guard_dependency_preserved",
        len(guard_calls) == 1
    )

    # Preserve the complete pilot source without importing
    # its unresolved legacy execution dependencies.
    # It remains archival and is not an active runtime.

    original_rt = RT.read_bytes()

    candidates = {
        PILOT: pilot_bytes,
        BRIDGE: BRIDGE_SOURCE.encode("utf-8"),
        RT: original_rt + SUFFIX,
    }

    for path, data in candidates.items():
        compile(
            data, str(path), "exec",
            dont_inherit=True
        )

    check("all_candidates_compile", True)

    save(
        BACKUP,
        {
            "path": str(RT),
            "sha256": sha(original_rt),
            "source_hex": original_rt.hex(),
            "new_files": [
                str(PILOT),
                str(BRIDGE)
            ]
        }
    )

    for path, data in candidates.items():
        install(path, data)

    test = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            TEST
        ],
        cwd=T,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8"
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300
    )

    for line in test.stdout.splitlines():
        if line.startswith((
            "PASS ",
            "FAIL ",
            "REAL_JOURNAL_COUNTS=",
            "QUALIFICATION_JSON="
        )):
            print(line)

    if test.returncode != 0:
        print(
            "QUALIFICATION_SUBPROCESS_FAILED",
            test.returncode
        )
        print(test.stderr[-6000:])

    check(
        "functional_qualification_exit",
        test.returncode == 0
    )

    functional = json.loads(
        next(
            x.split("=", 1)[1]
            for x in test.stdout.splitlines()
            if x.startswith("QUALIFICATION_JSON=")
        )
    )

    counts = json.loads(
        next(
            x.split("=", 1)[1]
            for x in test.stdout.splitlines()
            if x.startswith("REAL_JOURNAL_COUNTS=")
        )
    )

    report["functional_checks"] = functional

    check(
        "all_functional_checks_pass",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    check(
        "historical_pilot_source_exact",
        PILOT.read_bytes() == pilot_bytes
    )

    check(
        "canonical_runtime_append_only",
        RT.read_bytes() == original_rt + SUFFIX
    )

    for name, expected in fingerprints.items():
        path = Path(name)

        if path == RT:
            continue

        check(
            "previous_source_preserved_" + path.name,
            sha(path.read_bytes()) == expected
        )

    report["metrics"] = {
        "canonical_operations": 146,
        "new_registered_operations": 5,
        "native_producers": 17,
        "functional_checks": len(functional),
        "real_journal_sample": counts,
    }

    report["installed_files"] = {
        str(path): sha(path.read_bytes())
        for path in candidates
    }

    report["frontiers"] = {
        "claude_parser": "FIXTURE_QUALIFIED",
        "codex_parser": "FIXTURE_QUALIFIED",
        "agy_parser": "FIXTURE_QUALIFIED",
        "journal_metrics": "NATIVE_CONSUMER_QUALIFIED",
        "real_journal_sample":
            "OBSERVED_SEE_COUNTS",
        "subagents":
            "NATIVE_SUMMARY_FIXTURE_QUALIFIED",
        "historical_adapters":
            "NATIVE_CONSUMER_QUALIFIED",
        "historical_pilot":
            "EXACT_SOURCE_PRESERVED_NOT_ACTIVE",
        "intent_guard":
            "CAP_ORCH_01_CONNECTION_OPEN",
        "routing_fail_closed":
            "QUALIFIED",
        "native_workstation_composition":
            "QUALIFIED_ON_TESTED_FIXTURE",
        "inventory_external_dependencies":
            "OPEN",
        "identity_binding":
            "OPEN",
        "independent_qualification":
            "OPEN",
    }

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error"] = str(exc)
    traceback.print_exc()

    if changed:
        rollback()
        report["rollback"] = "PERFORMED"

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    report["runtime_mutation"] = (
        report["status"] == "PASS"
        and bool(changed)
    )

    save(REPORT, report)

    print("STATUS=", report["status"])

    print(
        "INSTALLER_CHECKS=",
        report["passed"], "/", report["total"]
    )

    print(
        "FUNCTIONAL_CHECKS=",
        len(report.get("functional_checks", []))
    )

    print(
        "METRICS=",
        json.dumps(report.get("metrics", {}))
    )

    print(
        "RUNTIME_MUTATION=",
        report["runtime_mutation"]
    )

    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
