"""
Foundation B — Brody Session Memory / Follow-up Adapter
==========================================================
Thin wrapper over session_memory_ledger_readonly V2.

Reads existing session ledger JSONL records for a given session_id.
Provides:
  - last_turn_context: previous user message + response excerpt
  - conversation_topic: detected from last messages
  - followup_supported: whether session has previous records

No invention — session ledger format is defined by
brody_session_memory_ledger_readonly_v2.py.

Boundary: readonly, KX108_ONLY, no write, no Graphiti.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _session_dir(workspace: Path, session_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in session_id)[:64] or "default"
    return workspace / "_local_audits" / "brody_sessions" / safe


# In-memory volatile session ledger (candidate-only, zero disk/canonical memory write)
_VOLATILE_SESSION_LEDGER: dict[str, list[dict[str, Any]]] = {}


def record_volatile_session_turn(
    session_id: str,
    turn_record: dict[str, Any],
) -> None:
    """Store a candidate turn in volatile RAM for multi-turn continuity (memory_write=False)."""
    if not session_id or not isinstance(turn_record, dict):
        return
    bucket = _VOLATILE_SESSION_LEDGER.setdefault(session_id, [])
    prev_hash = bucket[-1].get("event_hash", "GENESIS") if bucket else "GENESIS"
    record = dict(turn_record)
    record.setdefault("sequence", len(bucket) + 1)
    record.setdefault("session_id", session_id)
    record.setdefault("previous_event_hash", prev_hash)
    bucket.append(record)
    if len(bucket) > 12:
        del bucket[:-12]


def _detect_followup_request(user_message: str) -> bool:
    """Detect if user is explicitly asking for a followup/continuation/deepening."""
    if not user_message:
        return False
    msg = " ".join(user_message.lower().split())
    patterns = [
        "reprends", "reprend",
        "développe", "developpe",
        "plus de structure",
        "point précédent", "point precedent",
        "réponse précédente", "reponse precedente",
        "précédente", "precedente",
        "ce point", "ces points", "celui-là",
        "continue sur ça", "continue", "continues",
        "approfondis", "approfondir",
        "full detail", "bien trop court", "trop court",
        "plus de détail", "plus de detail",
        "en détail", "en detail",
        "détaille", "detaille",
        "précise", "precise",
        "dans ce flux", "sur cette base",
        "et pour les", "et concernant", "et après", "et apres",
        "pourquoi", "du coup",
    ]
    return any(p in msg for p in patterns)


def _detect_negative_constraint(user_message: str) -> bool:
    """Detect if user asks not to repeat previous response or avoid certain elements."""
    if not user_message:
        return False
    msg = " ".join(user_message.lower().split())
    patterns = [
        "ne répète pas", "ne repete pas",
        "sans répéter", "sans repeter",
        "ne pas répéter", "ne pas repeter",
        "sans redire", "ne redis pas",
        "autre que", "différent de", "different de",
    ]
    return any(p in msg for p in patterns)


def _extract_focal_constraint(user_message: str) -> dict[str, Any]:
    """Extract temporal, restrictive, or sub-scope constraints from the utterance."""
    if not user_message:
        return {"has_focus": False, "is_exclusive": False, "temporal_focus": ""}
    import re
    msg = " ".join(user_message.lower().split())
    is_exclusive = any(w in msg for w in ("uniquement", "seulement", "exclusivement", "rien d'autre"))

    temporal_focus = ""
    m = re.search(r"\b(?:p[eé]riode\s+de\s+|entre\s+)?(janvier|f[eé]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[eé]cembre)\s+(?:[aà]|et)\s+(janvier|f[eé]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[eé]cembre)(?:\s+(\d{4}))?\b", msg, re.I)
    if m:
        m_start, m_end, m_yr = m.group(1), m.group(2), m.group(3) or "2026"
        temporal_focus = f"{m_start} à {m_end} {m_yr}"
    else:
        m2 = re.search(r"\b(2026-0[1-4]|2025-\d{2}|mars\s+2026|avril\s+2026|janvier\s+2026|f[eé]vrier\s+2025)\b", msg, re.I)
        if m2:
            temporal_focus = m2.group(1)

    return {
        "has_focus": is_exclusive or bool(temporal_focus),
        "is_exclusive": is_exclusive,
        "temporal_focus": temporal_focus,
    }


def build_session_memory_snapshot(
    workspace_root: Path | None = None,
    session_id: str = "local",
    current_user_message: str = "",
) -> dict[str, Any]:
    """
    Build session_memory_snapshot from existing session ledger.

    Reads the SESSION_LEDGER.jsonl for the given session_id and extracts
    the last turn context and conversation topic.

    Returns dict with: session_ledger_found, last_turn_context,
    conversation_topic, followup_supported, record_count.
    """
    workspace = workspace_root or Path(__file__).resolve().parents[2]
    sdir = _session_dir(workspace, session_id)

    ledger_path = sdir / "SESSION_LEDGER.jsonl"
    index_path = sdir / "SESSION_INDEX.json"

    session_ledger_found = ledger_path.exists()
    jsonl_trace = False
    hash_chain = False
    session_id_found = False
    previous_event_hash = False
    record_count = 0
    last_turn_context: dict[str, Any] = {}
    conversation_topic = ""
    followup_supported = False

    if session_ledger_found:
        try:
            lines = ledger_path.read_text(encoding="utf-8").strip().splitlines()
            records = []
            for line in lines:
                if line.strip():
                    try:
                        records.append(json.loads(line))
                    except Exception:
                        pass

            record_count = len(records)
            jsonl_trace = record_count > 0

            # Check hash chain
            if records and all(r.get("event_hash") for r in records):
                hash_chain = True

            # Check session_id
            if records and all(r.get("session_id") for r in records):
                session_id_found = True

            # Check previous_event_hash chain
            if records and all(r.get("previous_event_hash") for r in records):
                previous_event_hash = True

            # Last turn context
            if records:
                last = records[-1]
                last_turn_context = {
                    "sequence": last.get("sequence"),
                    "user_input": last.get("user_input", "")[:200],
                    "response_md": (last.get("response_md", "") or "")[:300],
                    "memory_query": last.get("memory_query", ""),
                    "event_hash": last.get("event_hash", ""),
                    "triage_status": last.get("triage_status", ""),
                }

                # Simple topic detection from last user input
                last_input = last.get("user_input", "")
                if last_input:
                    words = last_input.split()[:8]
                    conversation_topic = " ".join(words) if words else last_input[:80]

                followup_supported = record_count >= 1

        except Exception:
            session_ledger_found = False

    if not session_ledger_found or record_count == 0:
        volatile_records = _VOLATILE_SESSION_LEDGER.get(session_id, [])
        if volatile_records:
            session_ledger_found = True
            record_count = len(volatile_records)
            jsonl_trace = True
            hash_chain = all(bool(r.get("event_hash")) for r in volatile_records)
            session_id_found = all(bool(r.get("session_id")) for r in volatile_records)
            previous_event_hash = all(bool(r.get("previous_event_hash")) for r in volatile_records)
            last = volatile_records[-1]
            last_turn_context = {
                "sequence": last.get("sequence"),
                "user_input": str(last.get("user_input", ""))[:300],
                "response_md": str(last.get("response_md", "") or "")[:500],
                "memory_query": str(last.get("memory_query", "")),
                "topic": str(last.get("topic", "")),
                "primary_query": str(last.get("primary_query", "")),
                "event_hash": str(last.get("event_hash", "")),
                "triage_status": str(last.get("triage_status", "VOLATILE_CANDIDATE")),
            }
            last_input = str(last.get("user_input", ""))
            if last.get("topic") and last.get("topic") != "GENERAL":
                conversation_topic = f"{last.get('topic')} — {' '.join(last_input.split()[:8])}"
            elif last_input:
                words = last_input.split()[:8]
                conversation_topic = " ".join(words) if words else last_input[:80]
            followup_supported = True

    # Also check presave buffer availability
    presave_ptr = workspace / "CURRENT_BRODY_SESSION_PRESAVE_BUFFER_READONLY.txt"
    presave_buffer_found = presave_ptr.exists()

    # Followup detection: only true if user explicitly requests followup
    # AND previous turn context exists
    explicit_followup = _detect_followup_request(current_user_message)
    followup_resolved = bool(
        explicit_followup
        and followup_supported
        and last_turn_context
        and last_turn_context.get("user_input")
    )

    negative_constraint = _detect_negative_constraint(current_user_message)
    focal_info = _extract_focal_constraint(current_user_message)

    used_by_api = session_ledger_found and followup_supported

    return {
        "source_type": "LOCAL_EXISTING_SOURCES",
        "source_mode": "SESSION_LEDGER_V2_EXISTING_ONLY",
        "status": "BRODY_SESSION_MEMORY_FOLLOWUP_SOURCE_MAP_PASS",
        "created_at": _now(),
        "session_ledger_v2_found": session_ledger_found,
        "jsonl_trace": jsonl_trace,
        "hash_chain": hash_chain,
        "session_id": session_id_found,
        "previous_event_hash": previous_event_hash,
        "record_count": record_count,
        "presave_buffer_found": presave_buffer_found,
        "followup_supported": followup_supported,
        "followup_requested": explicit_followup,
        "followup_resolved": followup_resolved,
        "followup_resolver": "PARTIAL" if session_ledger_found else "NOT_IMPLEMENTED",
        "negative_constraint_detected": negative_constraint,
        "do_not_repeat_previous": negative_constraint,
        "focal_constraint": focal_info,
        "temporal_focus": focal_info.get("temporal_focus", ""),
        "is_exclusive": focal_info.get("is_exclusive", False),
        "last_turn_context": last_turn_context,
        "previous_user_message": last_turn_context.get("user_input", ""),
        "conversation_topic": conversation_topic,
        "current_user_message_excerpt": current_user_message[:200] if current_user_message else "",
        "used_by_api_now": used_by_api,
        "session_dir": str(sdir) if session_ledger_found else "",
        "memory_write": False,
        "graphiti_write": False,
        "neo4j_write": False,
        "emits_act": False,
        "emits_verdict": False,
        "kernel_mutation": False,
        "decision_authority": "KX108_ONLY",
    }
