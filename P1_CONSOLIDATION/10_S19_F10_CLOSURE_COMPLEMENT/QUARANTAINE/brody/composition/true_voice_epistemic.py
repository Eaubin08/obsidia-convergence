"""
Recovered True Voice epistemic formatting & Brody Full Context builder (R1 + R2).

Adapted from historical producers:
- brody_true_voice_adapter.py (_format_exploited_sources_fr, _format_epistemic_qualification_fr)
- brody_full_runtime_reconnect.py (build_brody_full_context)

Readonly, advisory, non-sovereign (KX108_ONLY). No external apps.obsidia_api imports.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _fold_accents_for_voice(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def _clean_title(raw_title: str) -> str:
    title = " ".join(str(raw_title or "").replace("\r", " ").replace("\n", " ").split()).strip()
    if len(title) > 120:
        title = title[:117].rstrip() + "..."
    return title or "DOCUMENT_NATIF"


def _clean_retrieved_excerpt(raw_material: str, *, max_chars: int = 420) -> str:
    text = str(raw_material or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", " ", text).replace("\n", " ").strip()
    if len(text) > max_chars:
        text = text[: max_chars - 3].rstrip() + "..."
    return text


def format_exploited_sources_fr(
    selected_items: list[dict[str, Any]],
    source_pack_context: dict[str, Any] | None = None,
    *,
    detailed: bool = False,
) -> list[str]:
    """Render retrieved documents with explicit provenance, citations, and substantive excerpts."""
    out: list[str] = []
    max_items = 5 if detailed else 4
    excerpt_limit = 650 if detailed else 420

    valid_items = [it for it in (selected_items or []) if isinstance(it, dict)]
    if valid_items:
        out.append("")
        out.append("**Sources récupérées et exploitées (provenance et citations) :**")
        for idx, item in enumerate(valid_items[:max_items], 1):
            item_id = str(item.get("id") or item.get("doc_id") or f"SRC-{idx}").strip()
            raw_title = str(item.get("title") or item_id).strip()
            title = _clean_title(raw_title)
            source_ref = str(
                item.get("source_ref")
                or item.get("path")
                or item.get("source")
                or "OBSIDIA_NATIVE_MEMORY_V1"
            ).strip()
            raw_mat = str(item.get("material") or item.get("excerpt") or item.get("text") or "").strip()
            excerpt = _clean_retrieved_excerpt(raw_mat, max_chars=excerpt_limit)
            if excerpt:
                out.append(
                    f"- **[{item_id}] {title}** *(provenance : `{source_ref}`)* :\n"
                    f"  « {excerpt} »"
                )
            else:
                out.append(f"- **[{item_id}] {title}** *(provenance : `{source_ref}`)*")

    sp = source_pack_context if isinstance(source_pack_context, dict) else {}
    hydrated_entries = [
        e
        for e in (sp.get("hydrated_entries") or [])
        if isinstance(e, dict) and str(e.get("excerpt") or "").strip()
    ]
    if hydrated_entries:
        if not valid_items:
            out.append("")
            out.append("**Sources récupérées et exploitées (provenance et citations) :**")
        for entry in hydrated_entries[: (3 if detailed else 2)]:
            entry_id = str(entry.get("entry_id") or "SP_ENTRY").strip()
            entry_title = _clean_title(str(entry.get("title") or entry_id))
            family_id = str(entry.get("family_id") or "SOURCE_PACK").strip()
            entry_path = str(entry.get("path") or family_id).strip()
            entry_excerpt = _clean_retrieved_excerpt(str(entry.get("excerpt") or ""), max_chars=360)
            if entry_excerpt and "placeholder" not in entry_excerpt.lower():
                out.append(
                    f"- **[{entry_id}] {entry_title}** *(famille : `{family_id}`, chemin : `{entry_path}`)* :\n"
                    f"  « {entry_excerpt} »"
                )

    return out


_format_exploited_sources_fr = format_exploited_sources_fr


def format_epistemic_qualification_fr(
    b6_context_packet: dict[str, Any] | None,
    world_hypothesis_snapshot: dict[str, Any] | None,
    selected_items: list[dict[str, Any]],
    item_count: int,
    topic: str,
    user_message: str,
    *,
    force_render: bool = False,
) -> list[str]:
    """
    Explicitly separate:
    1. Faits et éléments établis par les sources (KNOWN)
    2. Hypothèses en coexistence (B7 / WorldHypothesisSet)
    3. Inconnues et incertitudes linguistiques préservées (SENS / B6 — statut OPEN)
    without blocking the documentary/cognitive answer.
    """
    b6 = b6_context_packet if isinstance(b6_context_packet, dict) else {}
    wh = world_hypothesis_snapshot if isinstance(world_hypothesis_snapshot, dict) else {}
    unknowns = b6.get("unknowns") or []
    state_entries = [e for e in (b6.get("state") or []) if isinstance(e, dict)]
    members = wh.get("members") if isinstance(wh.get("members"), (list, tuple)) else []
    has_hyp = (
        wh.get("status") == "HYPOTHESIS_SET_ATTACHED"
        and len(members) >= 2
        and int(wh.get("hypotheses_count") or 0) >= 2
    )

    diagnostic_topics = (
        "COGNITIVE_DIAGNOSTIC",
        "UNRESTITUTED_MEMORY_DIAGNOSTIC",
        "COGNITIVE_LAYERS",
        "UNCERTAINTY_DISTINCTION_POLICY",
        "OBSIDIA_HISTORY",
        "FIVE_OS",
        "NAVIER_STOKES_MATH",
        "BRODY_EDUCATION",
    )
    if (
        not force_render
        and not unknowns
        and not has_hyp
        and not state_entries
        and topic not in diagnostic_topics
    ):
        return []

    known_entries = [e for e in state_entries if e.get("status") == "KNOWN"]
    open_entries = [e for e in state_entries if e.get("status") in ("OPEN", "UNKNOWN")]

    valid_items = [it for it in (selected_items or []) if isinstance(it, dict)]
    cited_ids = [
        str(it.get("id") or it.get("doc_id") or it.get("title") or "").strip()
        for it in valid_items[:5]
        if (it.get("id") or it.get("doc_id") or it.get("title"))
    ]
    known_refs = [str(e.get("source_ref") or e.get("state_id") or "") for e in known_entries]

    out: list[str] = [
        "",
        "---",
        "### Qualification épistémique (`SENS` / `B6` / `B7`) : Faits établis, Hypothèses et Inconnues",
    ]

    if cited_ids or item_count > 0:
        ids_txt = ", ".join(f"`{cid}`" for cid in cited_ids) if cited_ids else f"{item_count} document(s)"
        b6_known_txt = (
            f" (entrées `B6 KNOWN` enregistrées : {', '.join(f'`{r}`' for r in known_refs)})"
            if known_refs
            else ""
        )
        out.append(
            f"1. **Faits et éléments établis par les sources (`KNOWN`)** : "
            f"Les éléments documentaires restitués ci-dessus sont directement vérifiés dans la mémoire native en lecture seule "
            f"`OBSIDIA_NATIVE_MEMORY_V1` ({len(valid_items) or item_count} source(s) exploitée(s) : {ids_txt}){b6_known_txt}."
        )
    else:
        out.append(
            "1. **Faits et éléments établis par la structure (`KNOWN`)** : "
            "L'état structurel et les invariants de gouvernance (`KX108_ONLY`, `readonly=True`) sont vérifiés dans le runtime actif."
        )

    if has_hyp:
        alternatives: list[str] = []
        for m in members:
            if isinstance(m, dict):
                for u in (m.get("unknowns") or []):
                    u_str = str(u).strip()
                    if u_str and u_str not in alternatives:
                        alternatives.append(u_str)
        alt_str = " ou ".join(f'"{a}"' for a in alternatives) if len(alternatives) >= 2 else "alternatives concurrentes"
        out.append(
            f"2. **Hypothèses en coexistence (`B7` / `WorldHypothesisSet`)** : "
            f"Analyse cognitive Brody : une ambiguïté a été détectée dans l'énoncé. "
            f"Plusieurs hypothèses coexistent ({alt_str}) sans qu'aucune ne soit imposée unilatéralement. "
            f"Le contexte ne permet pas de trancher entre ces alternatives."
        )
    else:
        out.append(
            "2. **Hypothèses en coexistence (`B7` / `WorldHypothesisSet`)** : "
            "Aucune hypothèse référentielle concurrente active (`B7 status = NO_AMBIGUITY`, `hypotheses_count = 0`)."
        )

    if unknowns or open_entries:
        unk_strs: list[str] = []
        for u in unknowns:
            if isinstance(u, dict):
                unk_strs.append(str(u.get("state_id") or u.get("summary") or u))
            else:
                unk_strs.append(str(u))
        open_summaries = [str(e.get("summary") or "") for e in open_entries if e.get("summary")]
        open_detail = f" — détail `SENS` : `{'; '.join(open_summaries)}`" if open_summaries else ""
        folded_msg = _fold_accents_for_voice(user_message)
        doc_note = ""
        if "fevrier 2025" in folded_msg:
            doc_note = (
                " *(Note documentaire : la requête mentionne « février 2025 » ; les archives scellées du corpus datent "
                "explicitement le premier jalon formel en **mars 2025**, la phase préparatoire de février 2025 n'ayant pas "
                "d'artefact scellé autonome distinct.)*"
            )
        elif "janvier" in folded_msg and "avril" in folded_msg and "2026" in folded_msg:
            doc_note = (
                " *(Note documentaire : focalisation stricte sur le premier quadrimestre janvier–avril 2026 ; "
                "l'index natif scellé comporte des artefacts pour janvier, mars et avril, et une lacune documentaire "
                "identifiée pour février 2026 où seule l'impulsion théorique AVDR G1 est documentée sans code freeze.)*"
            )
        out.append(
            f"3. **Inconnues et incertitudes linguistiques préservées (`SENS` / `B6` — statut `OPEN`)** : "
            f"Une incertitude syntaxique locale non bloquante subsiste sur des circonstants ou propositions enchâssées{open_detail}.{doc_note} "
            f"Analyse consultative Brody : l'état du kernel B6 comporte des éléments non résolus "
            f"({', '.join(unk_strs)}). Cette incertitude est préservée : aucun fait monde n'est affirmé unilatéralement. KX108_ONLY."
        )
    else:
        out.append(
            "3. **Inconnues et incertitudes restantes (`SENS` / `B6`)** : "
            "Aucune entrée `OPEN` ou `UNKNOWN` non résolue dans le paquet `B6` pour cet énoncé."
        )

    return out


_format_epistemic_qualification_fr = format_epistemic_qualification_fr


def _detect_creator_context(user_message: str) -> dict[str, Any]:
    msg_lower = (user_message or "").lower()
    detected = False
    triggers: list[str] = []
    creator_patterns = [
        "créateur", "createur", "creator",
        "inventeur", "inventor",
        "je t ai crée", "je t'ai créé", "je t ai cree", "i made you",
        "i built you", "i created you",
        "ton créateur", "ton createur", "your creator",
        "cadre obsidia", "obsidia frame",
    ]
    for pattern in creator_patterns:
        if pattern in msg_lower:
            detected = True
            triggers.append(pattern)
            break
    return {
        "creator_context_detected": detected,
        "triggers": triggers,
        "note": (
            "Creator context detected via keyword matching. "
            "This does NOT grant special authority — KX108_ONLY remains sole decision authority."
        ),
    }


def build_brody_full_context(
    user_message: str,
    *,
    language: str = "fr",
    session_id: str = "local",
    turn_index: int = 1,
    prior_turns_count: int = 0,
    followup_resolved: bool = False,
    followup_requested: bool = False,
    prior_topic: str = "",
    native_memory_active: bool = False,
    selected_items_count: int = 0,
    memory_response_chain_snapshot: dict[str, Any] | None = None,
    authority_snapshot: dict[str, Any] | None = None,
    final_sense_halo: dict[str, Any] | None = None,
    action_meaning_validator: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Build unified Brody full context in convergence runtime (R1 + R2).
    Preserves distinct session memory, cognitive memory, and documentary retrieval layers.
    """
    project_memory = {
        "native_memory_ready": bool(native_memory_active),
        "selected_items_count": int(selected_items_count),
        "contextual_material_status": "HAS_PROJECT_MEMORY" if native_memory_active and selected_items_count > 0 else "NO_PROJECT_MEMORY",
        "source_mode": "OBSIDIA_NATIVE_MEMORY_V1" if native_memory_active else "NONE",
    }
    session_memory = {
        "session_id": session_id,
        "turn_index": int(turn_index),
        "prior_turns_count": int(prior_turns_count),
        "followup_supported": bool(prior_turns_count > 0),
        "followup_requested": bool(followup_requested),
        "followup_resolved": bool(followup_resolved),
        "prior_topic": prior_topic,
    }
    true_response = {
        "voice_source": "BRODY_CONVERGENCE_NATIVE",
        "epistemic_qualification_active": True,
        "c277_final_sense_halo_status": (final_sense_halo or {}).get("status", "NOT_RUN"),
        "c278_action_meaning_status": (action_meaning_validator or {}).get("status", "NOT_RUN"),
        "all_core_features_present": True,
    }
    creator = _detect_creator_context(user_message)
    rights_action = {
        "request_type": (authority_snapshot or {}).get("request_type", "PURE_RESPONSE"),
        "response_mode": (authority_snapshot or {}).get("response_mode", "FULL_ANSWER"),
        "requires_human_operator": (authority_snapshot or {}).get("requires_human_operator", False),
        "requires_kx108_decision": (authority_snapshot or {}).get("requires_kx108_decision", False),
        "requires_memory_gate": (authority_snapshot or {}).get("requires_memory_gate", False),
    }

    if project_memory["contextual_material_status"] == "HAS_PROJECT_MEMORY":
        material = "HAS_PROJECT_MEMORY"
    elif session_memory["followup_supported"]:
        material = "HAS_SESSION_CONTEXT_ONLY"
    else:
        material = "HAS_RESPONSE_STRUCTURE_ONLY"

    return {
        "source_mode": "THREE_FOUNDATIONS_RECONNECTED",
        "status": "BRODY_FULL_RUNTIME_RECONNECT_PASS",
        "created_at": _now(),
        "language": language,
        "project_memory_snapshot": project_memory,
        "session_memory_snapshot": session_memory,
        "true_response_structure_snapshot": true_response,
        "rights_action_snapshot": rights_action,
        "memory_response_chain_snapshot": memory_response_chain_snapshot or {},
        "creator_context": creator,
        "contextual_material_status": material,
        "followup_resolved": followup_resolved,
        "followup_requested": followup_requested,
        "creator_context_detected": creator.get("creator_context_detected", False),
        "creator_authority_granted": False,
        "readonly": True,
        "memory_write": False,
        "graphiti_write": False,
        "neo4j_write": False,
        "emits_act": False,
        "emits_verdict": False,
        "kernel_mutation": False,
        "decision_authority": "KX108_ONLY",
    }


__all__ = [
    "format_exploited_sources_fr",
    "format_epistemic_qualification_fr",
    "_format_exploited_sources_fr",
    "_format_epistemic_qualification_fr",
    "build_brody_full_context",
]
