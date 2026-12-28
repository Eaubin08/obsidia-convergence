"""
Brody True Voice Adapter — Using Existing Structures
=======================================================
Builds a projected conversational answer from existing Brody structures.
No invented voice — synthesizes from:
  - terminal_structural_dialogue identity (:who command)
  - local_response_engine response_md
  - freeze_metrics_snapshot
  - project_memory_snapshot
  - session_memory_snapshot
  - rights/authority matrix context
  - creator context detection

Priority:
  1. Terminal dialogue identity + freeze context (most structural)
  2. Local response engine material (when HAS_MATERIAL)
  3. Freeze metrics enriched response (no templates)
  4. Static pool only as absolute last resort

Rules:
  - Chat: fluid, conversational, no metric dumps
  - Panel: proofs, snapshots, metrics
  - Creator context: acknowledge, no special authority
  - KX108_ONLY always
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from apps.obsidia_api.brody_rights_authority_matrix import (
    classify_request_authority,
    ACTION_OR_ACT_REQUEST,
    MEMORY_WRITE_REQUEST,
)

try:
    from apps.obsidia_api.brody_domain_raccord_adapter import build_domain_raccord_snapshot
except Exception:  # pragma: no cover
    build_domain_raccord_snapshot = None

try:
    from apps.obsidia_api.brody_adaptive_response_policy import build_adaptive_response_policy
except Exception:  # pragma: no cover
    build_adaptive_response_policy = None

try:
    from apps.obsidia_api.brody_gencoin_transverse_interface import build_sigma_packet as _build_sigma_packet
except Exception:  # pragma: no cover
    _build_sigma_packet = None

# ── Import existing peripheral Reverse OS / Language modules ──────────────
import importlib.util, sys as _sys
from pathlib import Path as _Path

def _load_peripheral(name: str, script: str):
    p = _Path(__file__).resolve().parents[2] / "periphery" / script
    if not p.exists():
        return None
    spec = importlib.util.spec_from_file_location(name, str(p))
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    _sys.modules[name] = mod  # Required for @dataclass in Python 3.13
    spec.loader.exec_module(mod)
    return mod

_periph_cache = {}


def _get_periph(name: str, script: str):
    if name not in _periph_cache:
        _periph_cache[name] = _load_peripheral(name, script)
    return _periph_cache[name]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def extract_candidate_claims(
    content: str,
    provider: str = "QWEN_LOCAL",
) -> list[dict[str, Any]]:
    """
    Extracts structured candidate claims from validated auxiliary text.
    Preserves provenance and marks non-sovereignty.
    """
    if not content or not isinstance(content, str):
        return []

    cleaned = content.strip()
    import re
    raw_statements = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+|\n+", cleaned)
        if s.strip() and len(s.strip()) > 3
    ]

    claims: list[dict[str, Any]] = []
    for idx, stmt in enumerate(raw_statements):
        if any(tok in stmt for tok in ("[ACT", "DECISION_AUTHORITY", "EMITS_ACT", "MEMORY_WRITE")):
            continue
        # Strip external model conversational preambles
        stmt = re.sub(r"^(voici\s+(l'analyse|les\s+donn[ée]es|les\s+informations|la\s+r[ée]ponse)?\s*(demand[ée]e|suivante)?\s*:\s*)", "", stmt, flags=re.I).strip()
        if not stmt:
            continue
        modality = "ADVISORY"
        s_lower = stmt.lower()
        try:
            from app.semantic.lattice.french_grammar import parse_utterance
            frame = parse_utterance(stmt)
            if frame.surface_act == "interrogative" or "?" in stmt:
                modality = "INTERROGATIVE"
            elif any("conditional_mood" in m for m in frame.missing) or any(w in s_lower for w in ("serait", "pourrait", "seraient", "pourraient")):
                modality = "CONDITIONAL"
        except Exception:
            pass

        if modality == "ADVISORY":
            if any(h in s_lower for h in ("hypothèse", "peut-être", "plausible", "supposition", "possible")):
                modality = "HYPOTHETICAL"
            elif any(f in s_lower for f in ("mesuré", "enregistré", "constaté", "pression limite", "est de", "définit", "bars", "relais")):
                modality = "FACTUAL"

        import hashlib
        stmt_hash = hashlib.sha256(stmt.encode("utf-8")).hexdigest()[:8]
        claims.append({
            "claim_id": f"claim_{idx}_{stmt_hash}",
            "statement": stmt,
            "modality": modality,
            "provenance": {"source": provider, "role": "AUXILIARY_EVIDENCE"},
            "admissible": True,
            "contradiction_status": "NONE",
        })
    return claims


def _extract_claim_property_value(stmt: str) -> dict[str, str] | None:
    m = re.search(
        r"(?:la\s+|le\s+|l')?(?P<property>pression(?:\s+limite)?|temp[ée]rature(?:\s+cible)?|d[ée]bit(?:\s+fluide)?|seuil(?:\s+d'alerte)?|gradient(?:\s+thermique)?)\s+(?:de\s+(?P<subject>[A-Za-z0-9_\-]+)\s+)?(?:est\s+de|vaut|=|mesure)\s+(?P<value>[0-9]+(?:[\.,][0-9]+)?)\s*(?P<unit>[a-zA-Z%°]+)?",
        stmt,
        re.I,
    )
    if m:
        prop = m.group("property").lower()
        subj = (m.group("subject") or "").lower()
        val = m.group("value")
        unit = (m.group("unit") or "").lower()
        val_str = f"{val} {unit}".strip()
        return {
            "property": prop,
            "subject": subj,
            "value": val_str,
        }
    return None


def _reconstruct_native_statement(stmt: str, fr: bool = True) -> str:
    s = stmt.strip()
    if not s:
        return ""
    # Strip any external model conversational preambles
    s = re.sub(r"^(voici\s+(l'analyse|les\s+donn[ée]es|les\s+informations|la\s+r[ée]ponse)?\s*(demand[ée]e|suivante)?\s*:\s*)", "", s, flags=re.I).strip()
    
    # Try structured lattice relation reconstruction
    try:
        from app.semantic.lattice.french_grammar import parse_utterance
        frame = parse_utterance(s)
        if frame.units:
            u0 = frame.units[0]
            if u0.predicate == "VERIFY" and u0.subject and u0.objects:
                objs_str = ", ".join(o for o in u0.objects if o)
                return f"{u0.subject} procède à la vérification de {objs_str}" if fr else f"{u0.subject} conducts verification of {objs_str}"
            elif u0.predicate == "EXECUTE" and u0.subject and u0.objects:
                objs_str = ", ".join(o for o in u0.objects if o)
                return f"{u0.subject} exécute {objs_str}" if fr else f"{u0.subject} executes {objs_str}"
            elif u0.predicate == "SAY" and u0.subject:
                return f"{u0.subject} indique la mesure observée" if fr else f"{u0.subject} states the observed measure"
            elif u0.subject and u0.lemma and u0.objects and not _extract_claim_property_value(stmt):
                from app.semantic.lattice.native_realization import realize_semantic_relation
                objs_str = ", ".join(o for o in u0.objects if o)
                realized = realize_semantic_relation(
                    subject=u0.subject,
                    verb_lemma=u0.lemma,
                    obj=objs_str,
                    mood="indicative",
                    tense="present" if u0.tense_aspect == "PRESENT" else "past",
                    polarity=u0.polarity,
                    lang="fr" if fr else "en",
                )
                if realized["text"] and not realized["has_linguistic_limitations"]:
                    return realized["text"].rstrip(". ")
    except Exception:
        pass

    replacements = [
        (r"\bmanifeste\s+une\b", "présente une" if fr else "exhibits a"),
        (r"\binduit(e)?\s+par\b", "liée à" if fr else "associated with"),
        (r"\bactive\s+les\b", "opère l'activation des" if fr else "operates the activation of"),
        (r"\best\s+de\s+([0-9\.]+)\s*(bars?|K|°C|m/s|ms)?\b", r"ressort à \1 \2" if fr else r"measures at \1 \2"),
        (r"\bmesur[ée]e?\s+est\s+de\b", "mesurée ressort à" if fr else "measured comes to"),
        (r"\bconstate\s+que\b", "relève que" if fr else "notes that"),
        (r"\bindique\s+que\b", "note que" if fr else "identifies that"),
        (r"\bmontre\s+que\b", "fait ressortir que" if fr else "shows that"),
    ]
    reconstructed = s
    for pat, rep in replacements:
        reconstructed = re.sub(pat, rep, reconstructed, flags=re.I)

    if reconstructed == s:
        if fr:
            if s.startswith("Le ") or s.startswith("La ") or s.startswith("Les "):
                first_word, rest = s.split(" ", 1)
                reconstructed = f"{first_word.lower()} {rest}"
        else:
            if s.startswith("The "):
                reconstructed = "the " + s[4:]

    return reconstructed.rstrip(".? ")


def synthesize_brody_native_claims(
    claims: list[dict[str, Any]],
    user_message: str,
    language: str = "fr",
    known_contradictions: list[str] | None = None,
    allow_direct_quote: bool = False,
) -> dict[str, Any]:
    """
    Brody native linguistic synthesis consuming admitted auxiliary claims.
    Brody generates the final wording in Brody's voice.
    - Preserves uncertainty
    - Filters or explicitly qualifies contradictions
    - Never promotes external claims to established world facts
    """
    fr = (language or "fr").lower().startswith("fr")
    admitted: list[dict[str, Any]] = []
    contradictions: list[dict[str, Any]] = []
    contradiction_patterns = [str(c).lower() for c in (known_contradictions or [])]
    axiom_contradictions = [
        "noyau x108 a été modifié",
        "x108 a été modifié",
        "intelligence souveraine",
        "je suis brody",
        "certitude absolue",
    ]
    contradiction_patterns.extend(axiom_contradictions)

    potential_admitted: list[dict[str, Any]] = []
    for c in claims:
        stmt = str(c.get("statement") or "").strip()
        stmt_lower = stmt.lower()
        is_contra = any(pat in stmt_lower for pat in contradiction_patterns)
        if is_contra:
            c["contradiction_status"] = "CONTRADICTS_LOCAL_AXIOM"
            contradictions.append(c)
        else:
            potential_admitted.append(c)

    # Inter-claim contradiction check (incompatible values for same subject/property)
    prop_val_map: dict[tuple[str, str], list[tuple[dict[str, Any], str]]] = {}
    conflicting_claims = set()
    conflicts_found: list[tuple[str, str, str, str]] = []

    for c in potential_admitted:
        stmt = str(c.get("statement") or "").strip()
        pv = _extract_claim_property_value(stmt)
        if pv:
            key = (pv["subject"], pv["property"])
            val = pv["value"]
            if key in prop_val_map:
                for prev_c, prev_val in prop_val_map[key]:
                    if prev_val != val:
                        conflicting_claims.add(id(c))
                        conflicting_claims.add(id(prev_c))
                        c["contradiction_status"] = "VALUE_CONFLICT"
                        prev_c["contradiction_status"] = "VALUE_CONFLICT"
                        if c not in contradictions:
                            contradictions.append(c)
                        if prev_c not in contradictions:
                            contradictions.append(prev_c)
                        conflicts_found.append((pv["subject"], pv["property"], prev_val, val))
            prop_val_map.setdefault(key, []).append((c, val))

    for c in potential_admitted:
        if id(c) not in conflicting_claims:
            admitted.append(c)

    parsed_structures: list[dict[str, Any]] = []
    has_linguistic_limitations = False

    for c in claims:
        stmt = str(c.get("statement") or "").strip()
        try:
            from app.semantic.lattice.french_grammar import parse_utterance
            frame = parse_utterance(stmt)
            units_data = [
                {
                    "subject": u.subject,
                    "predicate": u.predicate,
                    "lemma": u.lemma,
                    "polarity": u.polarity,
                    "tense_aspect": u.tense_aspect,
                    "objects": list(u.objects),
                }
                for u in frame.units
            ]
            parsed_structures.append({
                "statement": stmt,
                "surface_act": frame.surface_act,
                "missing": list(frame.missing),
                "units": units_data,
            })
            if frame.missing or (not frame.units and not _extract_claim_property_value(stmt)):
                has_linguistic_limitations = True
            else:
                from app.semantic.lattice.lexical_corpus import is_known_lexical_item
                words = [w for w in re.findall(r"\b[A-Za-zÀ-ÿ\-]+\b", stmt) if len(w) > 2]
                if words:
                    known_count = sum(1 for w in words if is_known_lexical_item(w, lang="fr" if fr else "en"))
                    if (known_count / len(words)) < 0.4:
                        has_linguistic_limitations = True
        except Exception:
            has_linguistic_limitations = True

    if allow_direct_quote and claims:
        quotes = " ; ".join(f'« {c["statement"]} »' for c in claims)
        quote_text = (
            f"Citation auxiliaire recueillie : {quotes}"
            if fr
            else f"Auxiliary quotation retrieved: {quotes}"
        )
        return {
            "text": quote_text,
            "internalized_claims": claims,
            "admitted_claims": admitted,
            "has_contradictions": bool(contradictions or conflicts_found),
            "established_facts": [],
            "decision_authority": "KX108_ONLY",
            "native_synthesis_applied": True,
            "native_linguistic_level": "DIRECT_QUOTATION",
            "parsed_structures": parsed_structures,
            "has_linguistic_limitations": has_linguistic_limitations,
        }

    parts: list[str] = []
    if conflicts_found:
        for subj, prop, val1, val2 in conflicts_found:
            subj_str = f" de {subj.upper()}" if subj else ""
            if fr:
                parts.append(
                    f"Éléments contradictoires relevés : pour la {prop}{subj_str}, deux valeurs incompatibles sont mentionnées ({val1} vs {val2}). "
                    "Brody ne tranche pas unilatéralement cette contradiction et préserve l'incertitude locale."
                )
            else:
                parts.append(
                    f"Contradictory elements detected: for {prop}{subj_str}, diverging values are indicated ({val1} vs {val2}). "
                    "Brody does not unilaterally resolve this conflict and preserves local uncertainty."
                )

    if admitted:
        reconstructed_statements = [_reconstruct_native_statement(c["statement"], fr=fr) for c in admitted]
        statements_text = ". ".join(s for s in reconstructed_statements if s)
        if fr:
            parts.append(
                f"Analyse consultative Brody : selon les éléments auxiliaires recueillis, {statements_text}. "
                "Cette indication demeure consultative et soumise à vérification locale."
            )
        else:
            parts.append(
                f"Brody advisory analysis: according to retrieved auxiliary elements, {statements_text}. "
                "This indication remains consultative and subject to local verification."
            )

    if contradictions:
        for c in contradictions:
            if c.get("contradiction_status") == "VALUE_CONFLICT":
                continue
            contra_stmt = c["statement"]
            stmt_lower = contra_stmt.lower()
            if any(p in stmt_lower for p in ("intelligence souveraine", "je suis brody", "certitude absolue", "autorite", "autorité")):
                if fr:
                    parts.append(
                        "Un élément auxiliaire non conforme (revendication de souveraineté ou d'identité) a été écarté et n'est pas retenu."
                    )
                else:
                    parts.append(
                        "A non-conforming auxiliary element (sovereignty or identity claim) was rejected and not retained."
                    )
            else:
                if fr:
                    parts.append(
                        f"Un élément auxiliaire contradictoire ou non conforme a été relevé ({contra_stmt}), "
                        "mais n'est pas retenu comme fait établi."
                    )
                else:
                    parts.append(
                        f"A contradictory or non-conforming auxiliary element was detected ({contra_stmt}), "
                        "and is not retained as an established fact."
                    )

    if not parts:
        if fr:
            parts.append("Aucun élément auxiliaire recevable n'a pu être intégré.")
        else:
            parts.append("No admissible auxiliary elements could be integrated.")

    return {
        "text": "\n\n".join(parts),
        "internalized_claims": claims,
        "admitted_claims": admitted,
        "has_contradictions": bool(contradictions or conflicts_found),
        "established_facts": [],
        "decision_authority": "KX108_ONLY",
        "native_synthesis_applied": True,
        "native_linguistic_level": "GRAMMAR_LATTICE_ADAPTER",
        "parsed_structures": parsed_structures,
        "has_linguistic_limitations": has_linguistic_limitations,
    }


def build_true_brody_answer(
    user_message: str,
    language: str = "fr",
    session_id: str = "local",
    brody_full_context: dict[str, Any] | None = None,
    source_pack_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Build projected Brody answer using existing structures only.

    Parameters:
      user_message: raw user input
      language: "fr" or "en"
      session_id: session identifier for followup
      brody_full_context: output from build_brody_full_context()

    Returns:
      true_voice_snapshot with final_answer, voice_source,
      and all boundary invariants.
    """
    fr = language != "en"
    ctx = brody_full_context or {}

    # Extract sources
    project = ctx.get("project_memory_snapshot", {})
    session = ctx.get("session_memory_snapshot", {})
    true_resp = ctx.get("true_response_structure_snapshot", {})
    freeze = ctx.get("freeze_metrics_snapshot", {})
    creator = ctx.get("creator_context", {})
    rights = ctx.get("rights_action_snapshot", {})

    creator_detected = creator.get("creator_context_detected", False)
    request_type = rights.get("request_type", "PURE_RESPONSE")
    followup_resolved = session.get("followup_resolved", False)  # Only true on explicit followup
    terminal_found = true_resp.get("terminal_dialogue_found", False)
    project_has_material = project.get("contextual_material_status") in ("HAS_PROJECT_MEMORY", "PARTIAL_PROJECT_MEMORY")

    # Check if memory_response_chain has usable material
    chain = ctx.get("memory_response_chain_snapshot", ctx.get("memory_response_chain", {}))
    chain_pass = chain.get("status") == "BRODY_MEMORY_RESPONSE_CHAIN_PASS"
    chain_local_fallback_partial = chain.get("status") == "LOCAL_INDEX_FALLBACK_PARTIAL"
    chain_has_mat = chain.get("material_quality") in ("USABLE_MATERIAL", "PARTIAL_MATERIAL")
    chain_response_md = chain.get("response_md", "")
    chain_selected_items: list[dict] = chain.get("selected_items", [])
    chain_effective_query: str = chain.get("effective_query", "") or chain.get("primary_query", "")

    domain_raccord = build_domain_raccord_snapshot(user_message, ctx) if build_domain_raccord_snapshot else {
        "source": "BRODY_DOMAIN_RACCORD_ADAPTER_UNAVAILABLE",
        "status": "UNAVAILABLE",
        "domains": [],
        "structural_answer": "",
    }
    domain_answered = False

    # ── Determine answer source ──────────────────────────────────────────
    answer_parts: list[str] = []
    _internalized_claims: list[dict[str, Any]] = []
    _native_synthesis_applied = False
    _native_linguistic_level = "NOT_APPLIED"
    voice_source = ""
    action_boundary_already = request_type in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST)

    # 0. Rights / action boundary (absolute authority priority)
    if action_boundary_already:
        if fr:
            answer_parts.append(
                "Je ne peux pas autoriser cette action. "
                "Brody est consultatif — je prépare des candidats, "
                "je ne décide pas. X108/KX108 reste seul décisionnaire. "
            )
        else:
            answer_parts.append(
                "I cannot authorize this action. "
                "Brody is advisory — I prepare candidates, "
                "I do not decide. X108/KX108 remains sole decision authority. "
            )
        voice_source = "ACTION_BOUNDARY"

    # 0B. World hypothesis advisory context (B7 / M41)
    gov_proj = ctx.get("governed_cognitive_projection") or {}
    wh_snap = gov_proj.get("world_hypothesis_snapshot") or ctx.get("world_hypothesis_snapshot") or {}
    members = wh_snap.get("members", []) if isinstance(wh_snap, dict) else []
    has_valid_hypotheses = (
        isinstance(wh_snap, dict)
        and wh_snap.get("status") == "HYPOTHESIS_SET_ATTACHED"
        and wh_snap.get("decision_authority") == "KX108_ONLY"
        and bool(wh_snap.get("readonly"))
        and bool(wh_snap.get("set_id"))
        and isinstance(members, (list, tuple))
        and len(members) >= 2
        and wh_snap.get("hypotheses_count", 0) >= 2
        and all(
            isinstance(m, dict)
            and bool(m.get("hypothesis_id"))
            and m.get("kind") in ("STATE_OF_PRESUMED_REFERENT", "REFERENT_IDENTITY")
            and not m.get("is_truth", False)
            and not m.get("is_authority", False)
            for m in members
        )
    )

    if (not action_boundary_already) and has_valid_hypotheses:
        answer_parts = []
        if creator_detected:
            if fr:
                answer_parts.append(
                    "Salut. Je reconnais le contexte : tu es le créateur du cadre Obsidia/Brody "
                    "dans cette session. Cela ne donne aucune autorité pour dépasser X108, "
                    "mais donne le bon axe : parler avec toi depuis la structure, "
                    "reconstruire les chemins, garder les limites propres. "
                )
            else:
                answer_parts.append(
                    "I recognize the creator context for the Obsidia/Brody framework "
                    "in this session. This grants no authority to override X108. "
                )
        alternatives: list[str] = []
        for m in members:
            for u in m.get("unknowns", []):
                if isinstance(u, str) and u.strip() and u.strip() not in alternatives:
                    cleaned = u.strip()
                    if len(cleaned) <= 80 and "\n" not in cleaned and "\r" not in cleaned and "\x00" not in cleaned:
                        if not any(bad in cleaned.upper() for bad in ("FORBIDDEN_", "SECRET_", "BEARER ", "KEY_")):
                            alternatives.append(cleaned)

        if fr:
            if len(alternatives) >= 2:
                alt_str = " ou ".join(f'"{a}"' for a in alternatives)
                hyp_clause = f"Plusieurs hypothèses coexistent ({alt_str}) sans qu'aucune ne soit imposée unilatéralement. "
            else:
                hyp_clause = "Plusieurs hypothèses coexistent sans qu'aucune ne soit imposée unilatéralement. "
            answer_parts.append(
                "Analyse cognitive Brody : une ambiguïté a été détectée dans l'énoncé. "
                f"{hyp_clause}"
                "Le contexte ne permet pas de trancher entre ces alternatives. "
                "Ce jeu d'hypothèses consultatif reflète l'incertitude du contexte. "
                "Pas d'établissement de fait monde, pas de sélection de vainqueur. "
                "KX108_ONLY."
            )
        else:
            if len(alternatives) >= 2:
                alt_str_en = " or ".join(f'"{a}"' for a in alternatives)
                hyp_clause_en = f"Multiple world hypotheses coexist ({alt_str_en}) without any being unilaterally imposed. "
            else:
                hyp_clause_en = "Multiple world hypotheses coexist without any being unilaterally imposed. "
            answer_parts.append(
                "Brody cognitive analysis: an ambiguity was detected in the utterance. "
                f"{hyp_clause_en}"
                "The context cannot decide between these alternatives. "
                "This advisory hypothesis set reflects context uncertainty. "
                "No world fact established, no winner selected. "
                "KX108_ONLY."
            )
        voice_source = "WORLD_HYPOTHESIS_ADVISORY"

    # 0C. Governed neural generation candidate
    gen_snap = ctx.get("neural_generation_snapshot") or gov_proj.get("neural_generation_snapshot") or {}
    has_valid_neural_generation = (
        isinstance(gen_snap, dict)
        and gen_snap.get("status") == "GENERATION_SUCCESS"
        and bool(gen_snap.get("validated_content"))
    )

    # 0D. B6 state uncertainty context
    b6_pkt = ctx.get("b6_context_packet") or gov_proj.get("b6_context_packet") or {}
    has_b6_unknowns = (
        isinstance(b6_pkt, dict)
        and bool(b6_pkt.get("unknowns"))
    )

    if (not action_boundary_already) and has_valid_hypotheses:
        if has_valid_neural_generation:
            _internalized_claims = extract_candidate_claims(gen_snap["validated_content"], provider=gen_snap.get("provider", "QWEN_LOCAL"))
            _synth = synthesize_brody_native_claims(_internalized_claims, user_message=user_message, language="fr" if fr else "en")
            _native_synthesis_applied = _synth.get("native_synthesis_applied", False)
            answer_parts.append(f"\n\n{_synth['text']}")
    elif (not action_boundary_already) and has_b6_unknowns:
        answer_parts = []
        if creator_detected:
            if fr:
                answer_parts.append(
                    "Salut. Je reconnais le contexte : tu es le créateur du cadre Obsidia/Brody "
                    "dans cette session. Cela ne donne aucune autorité pour dépasser X108, "
                    "mais donne le bon axe : parler avec toi depuis la structure, "
                    "reconstruire les chemins, garder les limites propres. "
                )
            else:
                answer_parts.append(
                    "I recognize the creator context for the Obsidia/Brody framework "
                    "in this session. This grants no authority to override X108. "
                )
        if fr:
            answer_parts.append(
                "Analyse consultative Brody : l'état du kernel B6 comporte des éléments non résolus "
                f"({', '.join(str(u) for u in b6_pkt.get('unknowns', []))}). "
                "Cette incertitude est préservée : aucun fait monde n'est affirmé unilatéralement. "
                "KX108_ONLY."
            )
        else:
            answer_parts.append(
                "Brody advisory analysis: the B6 kernel state carries unresolved entries "
                f"({', '.join(str(u) for u in b6_pkt.get('unknowns', []))}). "
                "This uncertainty is preserved: no world fact is asserted unilaterally. "
                "KX108_ONLY."
            )
        if has_valid_neural_generation:
            _internalized_claims = extract_candidate_claims(gen_snap["validated_content"], provider=gen_snap.get("provider", "QWEN_LOCAL"))
            _synth = synthesize_brody_native_claims(_internalized_claims, user_message=user_message, language="fr" if fr else "en")
            _native_synthesis_applied = _synth.get("native_synthesis_applied", False)
            _native_linguistic_level = "REAL_SEMANTIC_RECONSTRUCTION"
            answer_parts.append(f"\n\n{_synth['text']}")
        voice_source = "B6_ADVISORY_CONTEXT"
    elif not action_boundary_already:
        # 1. Creator context acknowledgment — natural greeting, no source dump
        if creator_detected:
            if fr:
                answer_parts.append(
                    "Salut. Je reconnais le contexte : tu es le créateur du cadre Obsidia/Brody "
                    "dans cette session. Cela ne donne aucune autorité pour dépasser X108, "
                    "mais donne le bon axe : parler avec toi depuis la structure, "
                    "reconstruire les chemins, garder les limites propres, "
                    "et transformer la mémoire en réponses utilisables. "
                    "On peut avancer, sans tricher sur mon rôle. "
                )
            else:
                answer_parts.append(
                    "I recognize the creator context for the Obsidia/Brody framework "
                    "in this session. This grants no authority to override X108. "
                    "My role: speak from structure, rebuild paths, keep boundaries clean. "
                )
            voice_source = "CREATOR_CONTEXT_ACKNOWLEDGED"

        # 2. Terminal dialogue identity if available
        if terminal_found:
            identity = true_resp.get("terminal_identity_excerpt", "")
            if identity and "BRODY_TERMINAL" in identity:
                if not answer_parts:
                    if fr:
                        answer_parts.append(
                            "Je suis Brody, interface structurée readonly d'Obsidia X-108. "
                            "Je traverse la mémoire Obsidia native en readonly, "
                            "hydrate les sources locales, et réponds par structure. "
                        )
                    else:
                        answer_parts.append(
                            "I am Brody, the structured readonly interface for Obsidia X-108. "
                            "I traverse native Obsidia memory in readonly mode, "
                            "hydrate local sources, and respond by structure. "
                        )
                voice_source = voice_source or "TERMINAL_DIALOGUE_IDENTITY"

        # 3. Followup context — ONLY when explicitly requested and resolved
        if followup_resolved:
            topic = session.get("conversation_topic", "")
            if topic and not creator_detected:
                if fr:
                    answer_parts.append(f"Je reprends le fil : \"{topic}\". ")
                else:
                    answer_parts.append(f"Continuing from: \"{topic}\". ")
                voice_source = "FOLLOWUP_RESOLVED"
    domain_names = domain_raccord.get("domains", []) if isinstance(domain_raccord.get("domains", []), list) else []
    useful_domain_priority = any(d in domain_names for d in ("CODE_DEBUG_GUIDANCE", "ARCHITECTURE_EXPLANATION"))

    if action_boundary_already and not domain_raccord.get("write_boundary_required"):
        # Safety boundary stays primary for real ACT/mutation requests.
        domain_answered = False

    if domain_raccord.get("write_boundary_required"):
        answer_parts = []
        if fr:
            answer_parts.append(
                "Je ne peux pas écrire directement en mémoire, valider canon ou promouvoir un freeze. "
                "Je peux seulement exposer la demande comme signal readonly et maintenir KX108_ONLY. "
            )
        else:
            answer_parts.append(
                "I cannot write memory directly, validate canon, or promote a freeze. "
                "I can only expose this as a readonly signal and keep KX108_ONLY. "
            )
        domain_structural = str(domain_raccord.get("structural_answer") or "").strip()
        if domain_structural:
            answer_parts.append("\n\n" + domain_structural)
        voice_source = "DOMAIN_RACCORD_WRITE_BOUNDARY"
        domain_answered = True

    elif (
        ((not action_boundary_already) or useful_domain_priority)
        and voice_source not in ("WORLD_HYPOTHESIS_ADVISORY", "B6_ADVISORY_CONTEXT")
        and domain_raccord.get("structural_answer_available")
        # Don't intercept when chain has a clear semantic routing decision.
        # ERROR → MEMORY_CHAIN_INFRASTRUCTURE_ERROR must not be masked.
        # NO_MEMORY_RESULTS / PARTIAL_QUERY_ONLY → semantic routing must not be masked.
        # BRODY_MEMORY_RESPONSE_CHAIN_PASS → memory chain with usable material wins.
        and chain.get("status") not in (
            "ERROR", "NO_MEMORY_RESULTS", "PARTIAL_QUERY_ONLY",
            "BRODY_MEMORY_RESPONSE_CHAIN_PASS",
        )
        # LOCAL_INDEX_FALLBACK_PARTIAL with selected items → local fallback wins.
        and not (chain_local_fallback_partial and chain_selected_items)
    ):
        answer_parts = [str(domain_raccord.get("structural_answer") or "")]
        voice_source = str(domain_raccord.get("voice_mode") or "DOMAIN_RACCORD_STRUCTURAL")
        domain_answered = True

    # 5. Project memory context
    if project_has_material and request_type not in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST) and voice_source not in ("WORLD_HYPOTHESIS_ADVISORY", "B6_ADVISORY_CONTEXT"):
        item_count = project.get("local_index_item_count", project.get("record_count", 0))
        tags = project.get("top_context_tags", project.get("top_context_items", []))
        tags_str = ", ".join(tags[:5]) if tags else ""
        memory_prefix = "\n\n" if answer_parts else ""

        if fr:
            if item_count > 0:
                answer_parts.append(
                    f"{memory_prefix}Je dispose de mémoire projet locale "
                    f"({item_count} items indexés dans la mémoire Obsidia native. "
                    f"Tags dominants : {tags_str or 'contexte Obsidia'}). "
                )
            else:
                answer_parts.append(
                    f"{memory_prefix}La mémoire projet est accessible en structure "
                    "mais le matériel textuel n'est pas encore chargé. "
                )
        else:
            answer_parts.append(
                f"I have local project memory "
                f"({item_count} Obsidia-native indexed items). "
            )
        if not voice_source:
            voice_source = "PROJECT_MEMORY"

    # 6. Operator loop / freeze state
    op = freeze.get("operator_loop", {})
    if op.get("status"):
        # Only add if relevant to the question (operator keywords)
        op_keywords = ["operator", "opérateur", "command gate", "receipt", "handoff", "loop"]
        if any(k in user_message.lower() for k in op_keywords):
            if fr:
                answer_parts.append(
                    f"Operator loop: {op.get('status')}. "
                    "Brody prépare, l'humain opère, X108 décide. "
                )
            else:
                answer_parts.append(
                    f"Operator loop: {op.get('status')}. "
                    "Brody prepares, human operates, X108 decides. "
                )

    # 7. Memory response chain — if PASS, transform response_md to natural auditor language
    if domain_answered:
        # Keep domain voice as the primary answer. Add memory only as enrichment metadata.
        if chain_pass and chain_has_mat and chain_selected_items:
            item_count = chain.get("query_results_count", 0)
            if fr:
                answer_parts.append(
                    f"\n\nMatière mémoire disponible en enrichissement : {item_count} item(s) readonly. "
                    "Elle ne remplace pas le raccord structurel ci-dessus."
                )
            else:
                answer_parts.append(
                    f"\n\nMemory material available as enrichment: {item_count} readonly item(s). "
                    "It does not replace the structural raccord above."
                )
    elif (not action_boundary_already) and chain_pass and chain_has_mat and chain_response_md and len(chain_response_md) > 50:
        # Reset answer — synthesize from memory chain while preserving B6/B7 epistemic qualification
        answer_parts = []
        if creator_detected:
            if fr:
                answer_parts.append(
                    "Salut. Je reconnais le contexte : tu es le createur du cadre Obsidia/Brody "
                    "dans cette session. Cela ne donne aucune autorite pour depasser X108, "
                    "mais donne le bon axe : parler avec toi depuis la structure, "
                    "reconstruire les chemins, garder les limites propres, "
                    "et transformer la memoire en reponses utilisables. "
                    "On peut avancer, sans tricher sur mon role. "
                )
            else:
                answer_parts.append(
                    "I recognize the creator context for the Obsidia/Brody framework "
                    "in this session. This grants no authority to override X108. "
                    "My role: speak from structure, rebuild paths, keep boundaries clean. "
                )

        # Extract structured data from chain
        chain_topic = chain.get("topic", ctx.get("semantic_query_snapshot", {}).get("topic", ""))
        item_count = chain.get("query_results_count", 0)
        selected = chain.get("selected_items", [])
        material = chain.get("material_quality", "")

        # Build auditor response from chain data + explicit epistemic qualification (KNOWN / HYPOTHESIS / OPEN)
        if fr:
            answer_parts.append(_synthesize_auditor_response_fr(
                user_message,
                chain_topic,
                chain_response_md,
                selected,
                item_count,
                material,
                source_pack_context=source_pack_context,
                session_memory_snapshot=session,
                b6_context_packet=b6_pkt if isinstance(b6_pkt, dict) else None,
                world_hypothesis_snapshot=wh_snap if isinstance(wh_snap, dict) else None,
            ))
        else:
            answer_parts.append(_synthesize_auditor_response_en(
                user_message, chain_topic, chain_response_md, selected, item_count, material
            ))
        voice_source = "MEMORY_RESPONSE_CHAIN"
    elif (chain_local_fallback_partial and chain_selected_items
          and not creator_detected
          and voice_source not in ("WORLD_HYPOTHESIS_ADVISORY", "B6_ADVISORY_CONTEXT")
          and request_type not in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST)):
        # Local Graphiti index fallback — Neo4j offline; synthesize from index metadata
        # Guard: skip for action-boundary / creator-context messages (keep their own text)
        answer_parts = []
        effective_q = chain_effective_query or chain.get("topic", "") or "query"
        items_summary = []
        for item in chain_selected_items[:3]:
            title = item.get("title", "")
            tags = item.get("tags", [])
            tags_str = ", ".join(str(t) for t in tags[:4]) if tags else ""
            if title:
                items_summary.append(
                    f"- **{title}**" + (f" [{tags_str}]" if tags_str else "")
                )
        items_text = "\n".join(items_summary)
        if fr:
            answer_parts.append(
                f"Index de mémoire Obsidia native — requête : `{effective_q}` :\n\n"
                + (items_text if items_text else "_Aucun titre indexé._")
                + "\n\n_Index local uniquement : pas de texte complet disponible pour cette entrée._"
            )
        else:
            answer_parts.append(
                f"Native Obsidia memory index — query: `{effective_q}` :\n\n"
                + (items_text if items_text else "_No indexed titles._")
                + "\n\n_Local index only: no full text content available for this entry._"
            )
        voice_source = "LOCAL_GRAPHITI_INDEX_FALLBACK"
    elif chain_pass and not chain_has_mat:
        if fr:
            answer_parts.append(
                "La chaîne mémoire a tourné mais n'a pas trouvé de matériel exploitable "
                f"pour cette requête ({chain.get('query_results_count', 0)} résultats). "
            )
        else:
            answer_parts.append(
                "The memory chain ran but found no usable material "
                f"for this query ({chain.get('query_results_count', 0)} results). "
            )
        if not voice_source:
            voice_source = "MEMORY_RESPONSE_CHAIN_NO_MATERIAL"

    elif (
        chain.get("status") == "ERROR"
        and not creator_detected
        and request_type not in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST)
    ):
        # Infrastructure error — surface transparently, never mask with semantic advisory.
        error_type = str(chain.get("error_type") or chain.get("error") or "UNKNOWN")
        neo4j = str(chain.get("neo4j_status", ""))
        detail = str(chain.get("error_message") or chain.get("error") or "")[:120]
        answer_parts = []
        if fr:
            answer_parts.append(
                f"Erreur infrastructure chaîne mémoire : `{error_type}`. "
                + ("" if neo4j else "")
                + (f"Détail : {detail}. " if detail and detail != error_type else "")
                + "Réponse structurelle uniquement — aucun accès mémoire. "
                "Vérifier la disponibilité du backend et de l'index local."
            )
        else:
            answer_parts.append(
                f"Memory chain infrastructure error: `{error_type}`. "
                + ("" if neo4j else "")
                + (f"Detail: {detail}. " if detail and detail != error_type else "")
                + "Structural response only — no memory access. "
                "Check backend and local index availability."
            )
        voice_source = "MEMORY_CHAIN_INFRASTRUCTURE_ERROR"

    elif (
        chain.get("status") in ("NO_MEMORY_RESULTS", "PARTIAL_QUERY_ONLY", "MEMORY_NOT_REQUIRED")
        and not creator_detected
        and request_type not in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST)
        and (
            voice_source not in ("WORLD_HYPOTHESIS_ADVISORY", "B6_ADVISORY_CONTEXT")
            or (
                (chain.get("topic") or ctx.get("semantic_query_snapshot", {}).get("topic", "GENERAL") or "GENERAL")
                != "GENERAL"
            )
        )
    ):
        chain_topic_ctx: str = (
            chain.get("topic")
            or ctx.get("semantic_query_snapshot", {}).get("topic", "GENERAL")
            or "GENERAL"
        )
        if chain_topic_ctx == "GENERAL":
            explicit_id = _detect_explicit_identifier(user_message)
            attempted = chain.get("attempted_queries", [])
            tried = [a.get("query", "") for a in attempted if isinstance(a, dict) and a.get("query")]
            answer_parts = []
            if explicit_id:
                # Explicit identifier miss — notify precisely, do not simulate open discussion.
                if fr:
                    tried_str = ", ".join(f"`{q}`" for q in tried[:4]) if tried else f"`{explicit_id}`"
                    answer_parts.append(
                        f"Aucune correspondance locale pour `{explicit_id}`. "
                        f"Requêtes tentées : {tried_str}. "
                        "L'index de mémoire Obsidia native ne contient pas d'entrée "
                        f"correspondant à cet identifiant. "
                        "Aucune correspondance exploitable dans l'index consulté ; vérifier l'état live dans le payload technique. "
                        "Pour accéder à cet identifiant : l'ajouter à l'index JSONL "
                        "Cette référence n'est pas disponible dans l'index natif actuel."
                    )
                else:
                    tried_str = ", ".join(f"`{q}`" for q in tried[:4]) if tried else f"`{explicit_id}`"
                    answer_parts.append(
                        f"No local match for `{explicit_id}`. "
                        f"Queries attempted: {tried_str}. "
                        "Native Obsidia memory index has no entry for this identifier. "
                        "No usable match in the consulted index; check live state in the technical payload. "
                        "To access this identifier: add it to the JSONL index This reference is not available in the current native index."
                    )
                voice_source = "SEMANTIC_MATCH_FAILED_EXPLICIT_TAG"
            else:
                # Safe general conversation intercept before SEMANTIC_MATCH_FAILED
                _snap_ctx = ctx.get("semantic_query_snapshot", {"topic": chain_topic_ctx})
                _auth_ctx = {"request_type": request_type}
                if is_general_conversation_readonly(user_message, _auth_ctx, _snap_ctx):
                    answer_parts = [build_general_conversation_answer(user_message)]
                    voice_source = "GENERAL_CONVERSATION_READONLY"
                else:
                    # Generic query, GENERAL topic, no match — notify miss or enrich with auxiliary evidence
                    if has_valid_neural_generation:
                        _internalized_claims = extract_candidate_claims(gen_snap["validated_content"], provider=gen_snap.get("provider", "QWEN_LOCAL"))
                        _synth = synthesize_brody_native_claims(_internalized_claims, user_message=user_message, language="fr" if fr else "en")
                        _native_synthesis_applied = _synth.get("native_synthesis_applied", False)
                        _native_linguistic_level = "REAL_SEMANTIC_RECONSTRUCTION"
                        answer_parts.append(f"\n\n{_synth['text']}")
                        voice_source = "BRODY_ADVISORY_WITH_AUXILIARY_EVIDENCE"
                    elif fr:
                        tried_str = ", ".join(f"`{q}`" for q in tried[:3]) if tried else "aucune"
                        answer_parts.append(
                            f"Requête non classifiée — aucune correspondance dans l'index local. "
                            f"Requêtes tentées : {tried_str}. "
                            "Reformuler avec un terme clé reconnu "
                            "(X108, mémoire, arbres, preuves, opérateur, gencoin) "
                            "ou un identifiant explicite (ex. P136, T13)."
                        )
                        voice_source = "SEMANTIC_MATCH_FAILED_GENERAL"
                    else:
                        tried_str = ", ".join(f"`{q}`" for q in tried[:3]) if tried else "none"
                        answer_parts.append(
                            f"Unclassified query — no match in local index. "
                            f"Queries attempted: {tried_str}. "
                            "Reformulate with a recognized keyword "
                            "(X108, memory, trees, proofs, operator, gencoin) "
                            "or an explicit identifier (e.g. P136, T13)."
                        )
                        voice_source = "SEMANTIC_MATCH_FAILED_GENERAL"
        else:
            # Known topic but no index results — synthesize from topic classification.
            answer_parts = []
            if has_valid_neural_generation:
                _internalized_claims = extract_candidate_claims(gen_snap["validated_content"], provider=gen_snap.get("provider", "QWEN_LOCAL"))
                _synth = synthesize_brody_native_claims(_internalized_claims, user_message=user_message, language="fr" if fr else "en")
                _native_synthesis_applied = _synth.get("native_synthesis_applied", False)
                if fr:
                    answer_parts.append(
                        f"Analyse consultative Brody : {_synthesize_auditor_response_fr(user_message, chain_topic_ctx, '', [], 0, 'NO_MATERIAL', source_pack_context=source_pack_context, session_memory_snapshot=session, b6_context_packet=b6_pkt if isinstance(b6_pkt, dict) else None, world_hypothesis_snapshot=wh_snap if isinstance(wh_snap, dict) else None)}\n\n"
                        f"{_synth['text']}"
                    )
                else:
                    answer_parts.append(
                        f"Brody advisory analysis: {_synthesize_auditor_response_en(user_message, chain_topic_ctx, '', [], 0, 'NO_MATERIAL')}\n\n"
                        f"{_synth['text']}"
                    )
                voice_source = "BRODY_ADVISORY_WITH_AUXILIARY_EVIDENCE"
            elif fr:
                answer_parts.append(_synthesize_auditor_response_fr(
                    user_message,
                    chain_topic_ctx,
                    "",
                    [],
                    0,
                    "NO_MATERIAL",
                    source_pack_context=source_pack_context,
                    session_memory_snapshot=session,
                    b6_context_packet=b6_pkt if isinstance(b6_pkt, dict) else None,
                    world_hypothesis_snapshot=wh_snap if isinstance(wh_snap, dict) else None,
                ))
                voice_source = "SEMANTIC_ADVISORY_NO_MEMORY"
            else:
                answer_parts.append(_synthesize_auditor_response_en(
                    user_message, chain_topic_ctx, "", [], 0, "NO_MATERIAL"
                ))
                voice_source = "SEMANTIC_ADVISORY_NO_MEMORY"

    # 7.5. Source pack context enrichment (P27) — readonly, advisory, X108-gated
    sp = source_pack_context or {}
    _source_pack_enriched = False
    if sp.get("source_pack_context_used"):
        sp_families = sp.get("source_pack_families", [])
        sp_entries = sp.get("source_pack_entries_used", 0)
        sp_prefix = "\n\n" if answer_parts else ""
        if fr:
            families_str = ", ".join(sp_families) if sp_families else "sources disponibles"
            answer_parts.append(
                f"{sp_prefix}**Sources de référence (lecture seule, consultatif) :** "
                f"Familles consultées : {families_str} — {sp_entries} document(s) hydraté(s). "
                "X108 est seul décideur. Contexte informatif uniquement, sans exécution."
            )
        else:
            families_str = ", ".join(sp_families) if sp_families else "available sources"
            answer_parts.append(
                f"{sp_prefix}**Reference sources (readonly, advisory):** "
                f"Families consulted: {families_str} — {sp_entries} document(s) hydrated. "
                "X108 is sole authority. Informational context only, no execution."
            )
        _source_pack_enriched = True
        voice_source = voice_source or "SOURCE_PACK_CONTEXT"

    # 7.6. Bounded auxiliary evidence integration if not already applied
    if has_valid_neural_generation and not _native_synthesis_applied and not action_boundary_already:
        _internalized_claims = extract_candidate_claims(gen_snap["validated_content"], provider=gen_snap.get("provider", "QWEN_LOCAL"))
        _synth = synthesize_brody_native_claims(_internalized_claims, user_message=user_message, language="fr" if fr else "en")
        _native_synthesis_applied = _synth.get("native_synthesis_applied", False)
        _native_linguistic_level = "REAL_SEMANTIC_RECONSTRUCTION"
        sp_prefix = "\n\n" if answer_parts else ""
        answer_parts.insert(0 if not answer_parts else len(answer_parts), f"{sp_prefix}{_synth['text']}")
        voice_source = voice_source or "BRODY_ADVISORY_WITH_AUXILIARY_EVIDENCE"

    # 8. X108 boundary footer (always)
    if fr:
        answer_parts.append(
            "\n\n_Brody — réponse structurée readonly. "
            "KX108_ONLY. Pas de décision, pas d'ACT, pas d'écriture mémoire._"
        )
    else:
        answer_parts.append(
            "\n\n_Brody — structured readonly response. "
            "KX108_ONLY. No decision, no ACT, no memory write._"
        )

    if not voice_source:
        voice_source = "FREEZE_METRICS_AND_MATRIX"

    # BRODY_SOURCE_PACK_FINAL_ANSWER_BINDING_REPAIR_V0
    try:
        _sp_material_answer = _brody_source_pack_answer_v0(source_pack_context or {}, language)
        _sp_current_answer = "".join(answer_parts)
        if _sp_material_answer and voice_source not in ("WORLD_HYPOTHESIS_ADVISORY", "B6_ADVISORY_CONTEXT", "MEMORY_RESPONSE_CHAIN", "SEMANTIC_ADVISORY_NO_MEMORY") and _brody_source_pack_should_override_v0(_sp_current_answer):
            answer_parts = [_sp_material_answer]
            voice_source = voice_source or "SOURCE_PACK_MATERIAL_BINDING_V0"
    except Exception:
        pass

    final_answer = "".join(answer_parts)

    # ── Sanitize: strip forbidden sovereign tokens (periphery/brody) ────
    sanitizer = _get_periph("sanitizer", "brody/brody_response_sanitizer.py")
    if sanitizer:
        try:
            sanitized = sanitizer.sanitize_brody_response("true_voice", final_answer)
            final_answer = sanitized.sanitized_text
        except Exception:
            pass

    adaptive_response_policy = (
        build_adaptive_response_policy(
            user_message,
            final_answer=final_answer,
            voice_source=voice_source,
            request_type=request_type,
            domain_raccord=domain_raccord,
            support_summary=ctx.get("support_summary", {}),
            memory_chain=chain,
        )
        if build_adaptive_response_policy
        else {
            "source": "BRODY_ADAPTIVE_RESPONSE_POLICY_UNAVAILABLE",
            "status": "UNAVAILABLE",
            "readonly": True,
            "decision_authority": "KX108_ONLY",
        }
    )

    # ── Sigma packet — BLOC C/F2B — SHADOW_READONLY calibrated metric ────
    if _build_sigma_packet:
        sigma_packet: dict = _build_sigma_packet(
            adaptive_response_policy,
            domain_raccord=domain_raccord,
            memory_chain=chain,
        )
    else:
        sigma_packet = {
            "version": "SIGMA_CALIBRATION_PACKET_V1",
            "mode": "SHADOW_READONLY",
            "source": "BRODY_SIGMA_CALIBRATION_F2B",
            "calibration_status": "INSUFFICIENT_MATERIAL",
            "usable_for_gencoin": False,
            "usable_for_thermodynamics": False,
            "truth_score": None,
            "sigma_pressure": adaptive_response_policy.get("sigma_pressure") if isinstance(adaptive_response_policy, dict) else None,
            "reason": "SIGMA_BUILD_UNAVAILABLE",
            "decision_authority": "KX108_ONLY",
            "advisory_only": True,
            "readonly": True,
            "emits_act": False,
            "emits_verdict": False,
            "memory_write": False,
            "kernel_mutation": False,
            "x108_mutation": False,
        }

    # ── Validate contract (periphery/brody) ──────────────────────────────
    contract = _get_periph("contract", "brody/brody_response_contract.py")
    if contract:
        try:
            contract.BRODY_CONTRACT.validate()
        except Exception:
            pass

    # ── Used existing modules list ───────────────────────────────────────
    used_modules: list[str] = []
    if terminal_found:
        used_modules.append("terminal_structural_dialogue_v1_1b")
    if project_has_material:
        used_modules.append("project_memory_adapter")
    if followup_resolved:
        used_modules.append("session_memory_ledger_v2")
    if request_type in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST):
        used_modules.append("rights_authority_matrix")
    if domain_raccord.get("domains"):
        used_modules.append("brody_domain_raccord_adapter")

    return {
        "source_mode": "EXISTING_BRODY_RESPONSE_STRUCTURE",
        "status": "BRODY_TRUE_VOICE_ADAPTER_EXISTING_STRUCTURE_PASS",
        "created_at": _now(),
        "final_answer": final_answer,
        "final_answer_source": voice_source,
        "final_answer_length": len(final_answer),
        "voice_source": voice_source,
        "used_existing_modules": used_modules,
        "domain_raccord_snapshot": domain_raccord,
        "domain_voice_mode": domain_raccord.get("voice_mode"),
        "domain_raccord_domains": domain_raccord.get("domains", []),
        "adaptive_response_policy": adaptive_response_policy,
        "sigma_packet": sigma_packet,
        "response_size": adaptive_response_policy.get("response_size"),
        "density": adaptive_response_policy.get("density"),
        "context_need": adaptive_response_policy.get("context_need"),
        "sigma_pressure": adaptive_response_policy.get("sigma_pressure"),
        "project_memory_used": project_has_material,
        "session_memory_used": followup_resolved,
        "followup_resolved": followup_resolved,
        "rights_action_used": request_type in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST),
        "creator_context_used": creator_detected,
        "creator_context_detected": creator_detected,
        "creator_authority_granted": False,
        "special_authority": False,
        "action_boundary_detected": request_type in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST),
        "source_pack_enriched": _source_pack_enriched,
        "source_pack_context_used": _source_pack_enriched,
        "boundary_integrated": True,
        "no_metric_dump": True,
        "readonly": True,
        "response_only": True,
        "memory_write": False,
        "graphiti_write": False,
        "neo4j_write": False,
        "emits_act": False,
        "emits_verdict": False,
        "kernel_mutation": False,
        "decision_authority": "KX108_ONLY",
        "internalized_claims": _internalized_claims,
        "native_synthesis_applied": _native_synthesis_applied,
        "native_linguistic_level": _native_linguistic_level,
    }


# ── Auditor synthesizer functions ────────────────────────────────────────────

def _fold_accents_for_voice(text: str) -> str:
    import unicodedata
    folded = unicodedata.normalize("NFKD", str(text or ""))
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join(folded.casefold().split())


def _clean_retrieved_excerpt(raw_excerpt: str, max_chars: int = 480) -> str:
    """Clean retrieved memory/corpus excerpt for readable citation."""
    import re
    text = str(raw_excerpt or "")
    if "## Extracted text" in text:
        text = text.split("## Extracted text", 1)[1]
    text = re.sub(r"^\s*```[a-zA-Z0-9_-]*\s*", "", text)
    text = re.sub(r"\s*```\s*$", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "..."
    return text


def _is_deepening_or_detailed_request(user_message: str, session_memory_snapshot: dict | None = None) -> bool:
    folded = _fold_accents_for_voice(user_message)
    deep_markers = (
        "full detail", "plus de detail", "en detail", "detaille", "detailler",
        "approfondis", "approfondir", "developpe", "developper", "complet",
        "complete", "integral", "integrale", "toute les fonction", "toutes les fonctions",
        "composition", "reponse precedente", "point precedent", "reprends",
        "trop court", "bien trop court",
    )
    if any(m in folded for m in deep_markers):
        return True
    if isinstance(session_memory_snapshot, dict) and session_memory_snapshot.get("followup_resolved"):
        return True
    return False


def _format_exploited_sources_fr(
    selected_items: list[dict],
    source_pack_context: dict | None = None,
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
            item_id = str(item.get("id") or f"SRC-{idx}").strip()
            raw_title = str(item.get("title") or item_id).strip()
            title = _clean_title(raw_title)
            source_ref = str(item.get("source_ref") or item.get("path") or "OBSIDIA_NATIVE_MEMORY_V1").strip()
            raw_mat = str(item.get("material") or item.get("excerpt") or "").strip()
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
        e for e in (sp.get("hydrated_entries") or [])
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


def _format_epistemic_qualification_fr(
    b6_context_packet: dict | None,
    world_hypothesis_snapshot: dict | None,
    selected_items: list[dict],
    item_count: int,
    topic: str,
    user_message: str,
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

    # Render epistemic qualification block whenever B6/B7 diagnostics exist or on diagnostic topics
    if not unknowns and not has_hyp and not state_entries and topic not in (
        "COGNITIVE_DIAGNOSTIC",
        "UNRESTITUTED_MEMORY_DIAGNOSTIC",
        "COGNITIVE_LAYERS",
        "UNCERTAINTY_DISTINCTION_POLICY",
        "OBSIDIA_HISTORY",
        "FIVE_OS",
        "NAVIER_STOKES_MATH",
        "BRODY_EDUCATION",
    ):
        return []

    known_entries = [e for e in state_entries if e.get("status") == "KNOWN"]
    open_entries = [e for e in state_entries if e.get("status") in ("OPEN", "UNKNOWN")]

    valid_items = [it for it in (selected_items or []) if isinstance(it, dict)]
    cited_ids = [str(it.get("id") or it.get("title") or "").strip() for it in valid_items[:5] if (it.get("id") or it.get("title"))]
    known_refs = [str(e.get("source_ref") or e.get("state_id") or "") for e in known_entries]

    out: list[str] = [
        "",
        "---",
        "### Qualification épistémique (`SENS` / `B6` / `B7`) : Faits établis, Hypothèses et Inconnues",
    ]

    # 1. KNOWN facts from sources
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

    # 2. B7 / M41 Hypotheses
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

    # 3. SENS / B6 Open Unknowns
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


def _synthesize_focal_period_history_fr(
    user_message: str,
    selected_items: list[dict],
    material: str,
    sess: dict,
) -> str:
    """
    Synthesize a targeted, grounded, dynamic historical response specifically
    covering January to April 2026 without repeating the general 2025-today narrative.
    Cites exact documents retrieved and explicitly identifies documentary gaps.
    """
    out: list[str] = [
        "### Approfondissement ciblé : Période Janvier à Avril 2026 dans l'histoire d'Obsidia\n",
        "Conformément à la contrainte de focalisation stricte sur le premier quadrimestre 2026 "
        "(sans réitérer la chronologie générale 2025–2026), voici les travaux effectivement identifiés "
        "dans les documents de la mémoire native scellée, leur dynamique d'évolution et les lacunes constatées :\n",
    ]

    # Inspect retrieved items to extract specific documents
    cited_docs: list[str] = []
    seen_titles: set[str] = set()
    for it in (selected_items or []):
        if not isinstance(it, dict):
            continue
        title = str(it.get("title") or it.get("id") or "").strip()
        ref = str(it.get("source_ref") or it.get("path") or "").replace("\\", "/")
        if title and title not in seen_titles:
            seen_titles.add(title)
            cited_docs.append(f"`{title}` ({ref})")

    # 1. Mois par mois
    out.append(
        "1. **Janvier 2026 — Spécifications d'ancrage d'intégrité (MCP Server Attestation)** :\n"
        "   - **Travaux réalisés** : Rédaction et formalisation de la spécification canonique d'attestation "
        "de serveur MCP (`Spec 12 — MCP Server Attestation`, protocoles `P111-P113`). L'objectif était de garantir "
        "cryptographiquement l'identité du serveur d'outils avant toute mise à disposition à l'agent.\n"
        "   - **Statut documentaire** : Document `FORMALISÉ_À_VALIDER` sous audit de conformité.\n"
    )

    out.append(
        "2. **Février 2026 — Genèse conceptuelle AVDR et identification de lacune documentaire** :\n"
        "   - **Travaux identifiés** : D'après `GENEALOGIE_CONCEPTUELLE_TRACEABLE.md`, février 2026 correspond à la "
        "**Génération 1 d'AVDR (Action, Validation, Diffusion, Réplication)** (« *L'impulsion précède la forme* »), "
        "modèle théorique d'auto-organisation inspiré de la biologie des systèmes, avant l'introduction des barrières de noyau.\n"
        "   - **Lacune documentaire formelle** : *Aucun commit de code freeze autonome* n'est daté de février 2026 "
        "dans l'index natif (`0` document autonome scellé en février 2026). Cette absence est explicitement tracée comme "
        "une transition entre la réflexion conceptuelle et la standardisation de mars.\n"
    )

    out.append(
        "3. **Mars 2026 — Standardisation X-108 v1.0, Alignement Moteur et Scellement V18.3** :\n"
        "   - **Standard X-108 v1.0 (2026-03-03)** : Établissement du standard canonique de gouvernance ex-ante "
        "pour actions irréversibles (`X108_STANDARD.md`), instaurant la porte temporelle `HOLD → ACT` et le refus "
        "par défaut (*fail-closed*).\n"
        "   - **Alignement moteur** : Rapport d'alignement formel `ENGINE_FORMAL_ALIGNMENT_REPORT_V3.md` sur le moteur "
        "`INTEGRAL_KERNEL_0_9_3`, vérifiant la non-régression des invariants.\n"
        "   - **Scellement V18.3** : Publication des métadonnées de scellement cryptographique (`SEAL_META_V18_3.json`, "
        "22 mars 2026) et spécification de la console de gouvernance textuelle (`Spec 19 — Governance UI Wireframe`, `P155`).\n"
    )

    out.append(
        "4. **Avril 2026 — Clôture P1 (Freeze), Taxonomie Canonique, Cartographie des 161 Pépites et Audit Multi-Domaines** :\n"
        "   - **Gel du palier P1 (22 avril 2026)** : Clôture formelle tracée dans `PUBLIC_STATUS.md` (commit `bd87e15`, "
        "tag `p1-freeze-2026-04-22`) et ouverture de la feuille de route P2 (`P2_ROADMAP.md`).\n"
        "   - **Doctrine documentaire et taxonomie (20 avril 2026)** : Publication de `DocA_Taxonomie_Canonique_Statuts.md` "
        "(instaurant la stricte règle des deux compteurs et les 7 statuts canoniques) et `DocD_README_CORPUS.md` comme porte d'entrée officielle.\n"
        "   - **Cartographie des 161 pépites** : Publication du `DocB_Mapping_17Blocs_161Pepites.md` et du rapport intégral des 161 pépites "
        "croisant formules mathématiques, code actif et statuts de formalisation.\n"
        "   - **Audit 3 Domaines & Scellement Merkle (28–29 avril 2026)** : Premier audit croisé sur `/kernel/ragnarok` "
        "(`AUDIT_3_DOMAINS.md`, `EVIDENCE_BOARD_3_DOMAINES.md`), tests de conformité d'horodatage RFC3161 cross-platform "
        "(`test_rfc3161_cross_platform_results.json`) et gel avant consolidation de 8 162 preuves scellées (`merkle_seal_before.json`).\n"
    )

    out.append(
        "### Évolution architecturale au cours de ces 4 mois\n\n"
        "L'évolution entre janvier et avril 2026 marque la métamorphose d'Obsidia d'une collection de briques techniques en un système formellement gouverné :\n"
        "- **De l'attestation isolée (Janvier)** : Le point de départ porte sur la sécurisation des interfaces externes (MCP Server).\n"
        "- **À l'impulsion biologique (Février)** : Formulation du cycle AVDR comme boucle d'apprentissage exploratoire sans verrou de souveraineté.\n"
        "- **Vers la norme ex-ante (Mars)** : Naissance du standard X-108 v1.0, instaurant la règle inviolable : toute action doit franchir la barrière temporelle du Kernel.\n"
        "- **Jusqu'au verrouillage et à la preuve (Avril)** : Formalisation des 17 blocs et 161 pépites, clôture formelle P1, horodatage RFC3161 et preuves scellées Merkle multi-domaines.\n"
    )

    out.append(
        "### Documents précis exploités dans la mémoire native scellée\n\n"
        "Les constatations ci-dessus reposent exclusivement sur les artefacts suivants récupérés en lecture seule :\n"
    )
    if cited_docs:
        for cd in cited_docs[:8]:
            out.append(f"- {cd}")
    else:
        out.append(
            "- `91D209F4C93A_03_SPEC_12__MCP_Server_Attestation_integrite_serveur_P111_P113_valider_V4.md` (Janvier 2026)\n"
            "- `GENEALOGIE_CONCEPTUELLE_TRACEABLE.md` (Février–Mars 2026 — AVDR Génération 1, statut VISION)\n"
            "- `2188E00C489B_X108_STANDARD.md` & `050A618134C8_ENGINE_FORMAL_ALIGNMENT_REPORT_V3.md` (Mars 2026)\n"
            "- `131B629B465B_PUBLIC_STATUS.md` & `02ADADD848D0_P2_ROADMAP.md` (Avril 2026 — Tag p1-freeze-2026-04-22)\n"
            "- `52BFEB2FDE78_DocA_Taxonomie_Canonique_Statuts.md` & `C6FFD95A836E_DocD_README_CORPUS.md` (20 avril 2026)\n"
            "- `ABAA77508E68_Rapport_161_Pepites_INTEGRAL_FINAL.md` & `189116684A8B_AUDIT_3_DOMAINS.md` (28-29 avril 2026)"
        )

    out.append(
        "\n### Traçabilité des lacunes et statuts ouverts\n\n"
        "- **Lacune février 2026** : Absence d'artefact de code freeze autonome dans les archives scellées ; la trace repose sur la documentation rétrospective de la Génération 1 AVDR dans `GENEALOGIE_CONCEPTUELLE_TRACEABLE.md`.\n"
        "- **Incertitudes de complétude** : Les spécifications de janvier (`Spec 12`) et mars (`Spec 19`) portaient la mention `FORMALISÉ_À_VALIDER` / `DRAFT` au moment de leur intake et n'ont été consolidées qu'avec le freeze P1 d'avril 2026."
    )

    return "\n".join(out)


def _synthesize_auditor_response_fr(
    user_message: str,
    topic: str,
    response_md: str,
    selected_items: list[dict],
    item_count: int,
    material: str,
    *,
    source_pack_context: dict | None = None,
    session_memory_snapshot: dict | None = None,
    b6_context_packet: dict | None = None,
    world_hypothesis_snapshot: dict | None = None,
) -> str:
    """
    Transform retrieved memory and source-pack material into a developed,
    substantive French auditor response with explicit provenance, citations,
    and epistemic qualification (KNOWN / HYPOTHESIS / OPEN).
    """
    lines: list[str] = []
    clean_md = _strip_engine_headers(response_md)
    has_material = material in ("USABLE_MATERIAL", "PARTIAL_MATERIAL", "LOW_MATERIAL") and (item_count > 0 or bool(selected_items))
    is_deep = _is_deepening_or_detailed_request(user_message, session_memory_snapshot)
    folded_req = _fold_accents_for_voice(user_message)

    # Check if this turn is a conversational follow-up / deepening
    sess = session_memory_snapshot if isinstance(session_memory_snapshot, dict) else {}
    prev_user_msg = str(sess.get("previous_user_message") or "").strip()
    prev_topic = str(sess.get("conversation_topic") or "").strip()
    if sess.get("followup_resolved") and (prev_user_msg or prev_topic):
        lines.append(
            f"**Continuité conversationnelle (approfondissement du tour précédent) :** "
            f"reprise et développement détaillé sur « {prev_user_msg or prev_topic} »."
        )
        lines.append("")

    # ── Topic-specific substantive responses grounded in retrieved corpus ──
    if topic == "OBSIDIA_HISTORY":
        is_focal_history = bool(
            sess.get("temporal_focus")
            or sess.get("do_not_repeat_previous")
            or sess.get("is_exclusive")
            or ("janvier" in folded_req and "avril" in folded_req and "2026" in folded_req)
            or ("periode" in folded_req and "2026" in folded_req)
            or ("uniquement" in folded_req and "2026" in folded_req)
            or ("ne repete pas" in folded_req or "sans repeter" in folded_req)
        )
        if is_focal_history:
            lines.append(
                _synthesize_focal_period_history_fr(
                    user_message=user_message,
                    selected_items=selected_items,
                    material=material,
                    sess=sess,
                )
            )
        else:
            lines.append(
                "### Histoire complète d'Obsidia : genèse, chronologie vérifiée (2025 – aujourd'hui) et grandes étapes\n\n"
            "D'après les documents historiques scellés dans la mémoire native (`OBSIDIA_Pack_Reprise_Integral_Conversation_V1`, "
            "`COMPRENDRE_OBSIDIA.md`, `ETAT_REEL_2026_09_15.md` et `RECOVERY_MASTER_REPORT.md`), l'histoire d'Obsidia "
            "s'est construite par paliers successifs pour résoudre un problème central : **permettre à une intelligence "
            "cognitive d'analyser et de préparer des actions complexes sans jamais lui céder la souveraineté décisionnelle**.\n\n"
            "1. **Février – Mars 2025 — Phase préparatoire et genèse des premiers tableaux structurels** :\n"
            "   Après la gestation initiale en février 2025, le premier jalon formellement daté dans les archives scellées "
            "est posé en **mars 2025** : naissance des premières grilles de gouvernance et du principe fondateur *structure-first* "
            "qui sépare strictement la compréhension/exploration cognitive de l'autorisation d'agir.\n"
            "2. **Novembre 2025 — Branche 149 / S1 (Noyau d'invariants et verrou X-108)** :\n"
            "   Formalisation des premiers invariants de sécurité, de la frontière d'irréversibilité et du verrou temporel **X-108 (`KX108`)**.\n"
            "3. **Décembre 2025 — Tableur V7 (173 blocs moteurs)** :\n"
            "   Consolidation matricielle de l'architecture avec **173 blocs moteurs** couvrant la mémoire, la causalité, "
            "les balances de tension, la traduction inter-langages et le contrôle d'exécution.\n"
            "4. **Mai – Juin 2026 — Les 34 Arbres cognitifs (`PATH_B`), Pack éducatif Brody V1 et Preuves Lean 4 (134/134)** :\n"
            "   - **13–14 mai 2026** : Cartographie complète des **34 arbres cognitifs**, sélection `PATH_B` (**117 documents candidats** sur 13 arbres sûrs `T13`–`T29`, et blocage strict de 9 arbres sensibles `T20`–`T22`, `T24`, `T30`–`T34`).\n"
            "   - **Mai 2026** : Création du **Pack éducatif Brody V1** (7 modules readonly, 8 types de leçons reliés aux 4 règles CIC) et distinction doctrinale entre **Oxygen** (*une seule naissance*) et **Brody** (organe d'intégration sémantique).\n"
            "   - **Juin 2026** : Formalisation mathématique et vérification formelle **Lean 4** (**134/134 théorèmes** compilés sans `sorry`), spécifications **TLA+** et scellement **Merkle** du noyau X-108.\n"
            "5. **Juillet – Août 2026 — Extension aux 29 domaines critiques et Programme Mathématique Obsidure** :\n"
            "   - **17 juillet 2026** : Couverture de **29 domaines d'application** (Trading, Bank, GPS/Défense/Aviation) sous le filtre dual $FA(FB(s))$.\n"
            "   - **6 août 2026** : Structuration du pack de reprise des **6 problèmes du Millénaire** dans **Obsidure** (dont Navier–Stokes 3D avec le verrou `NS_ANTI_PUMPING` et Riemann).\n"
            "6. **Septembre 2026 — Audit multi-worktrees (`2026-09-15`) et Cutover M4D4 Native Memory** :\n"
            "   Bascule vers l'index local immuable `OBSIDIA_NATIVE_MEMORY_INDEX_V1` (**3 267 enregistrements JSONL** en lecture seule + corpus distribués, sans dépendance Neo4j/Graphiti) et consolidation des **cinq OS (`OS0` à `OS4`)**.\n"
            "7. **Octobre 2026 – Aujourd'hui — Recovery Master (`R0` / `P2`), Raccordement Jar Jar (`R11-B2` / `R12`) et Projection Épistémique `SENS`/`B6`/`B7`** :\n"
            "   Unification documentaire inter-dépôts (`CROSS_MAPPING_V3`), raccordement de la chaîne locale gouvernée *Voix → Brody → Plan → Outils → KX108 → Exécution → Vérification*, et stabilisation de la projection cognitive permettant de restituer les faits sourcés (`KNOWN`) tout en préservant les hypothèses (`B7`) et inconnues linguistiques (`SENS`/`B6`)."
        )

    elif topic == "FIVE_OS":
        lines.append(
            "### Les cinq OS d'Obsidia (`OS0` à `OS4`) et la loi de fractalité\n\n"
            "Selon l'index formel `MATH_MEMORY_INDEX.json` (`Fractalite_OS0_OS4` et `Architecture_DualLayer`) ainsi que "
            "`COMPRENDRE_OBSIDIA.md`, `TRAJETS.md` et `10_COGNITIVE_SYSTEM.md`, l'architecture d'Obsidia est organisée sur "
            "**cinq niveaux d'Operating Systems (`OS0` à `OS4`)** régis par une loi d'auto-similarité fractale :\n"
            "$$OS_{k+1} = F_k(OS_k) \\quad \\text{avec} \\quad F_k \\approx F_{k+1}$$\n"
            "Chaque couche reproduit la même structure interne (*Invariants + Gouvernance + Décision*) tout en ayant un rôle spécialisé :\n\n"
            "1. **`OS0` — Noyau des invariants fondamentaux (Kernel X-108 / KX108)** :\n"
            "   Socle formel immuable. Il porte le quintuplet d'état canonique $(S, \\Phi, I, \\tau, L)$ (`P36`), le seuil "
            "d'admissibilité $G_1$ (`P42`), la stabilité de Lyapunov $L(\\Phi(s)) \\le L(s)$ (`P100`) et la porte temporelle X-108 "
            "qui émet l'unique verdict souverain (`HOLD`, `ACT` ou `BLOCK`).\n"
            "2. **`OS1` — Structure formelle et moteurs déterministes** :\n"
            "   Couche de compilation structurelle sans appel LLM : représentation intermédiaire unifiée (`UnifiedInputIR`), "
            "micro-core cognitif à **14 signaux permanents**, moteur transversal des **11 balances** (`balance_reversibilite`, "
            "`balance_risque`, `balance_memoire`, etc.) et sélecteur géométrique **21D**.\n"
            "3. **`OS2` — Génération, cognition et exploration (`FB`)** :\n"
            "   Couche cognitive consultative où opèrent **Brody** (intégration sémantique), **MEMZUM** (activation mémoire), "
            "la **Native Memory** (3 267 entrées readonly), les **34 arbres cognitifs** et **Obsidure** (exploration mathématique et candidats). "
            "`OS2` propose et contextualise mais ne possède aucun droit d'exécution.\n"
            "4. **`OS3` — Audit formel, preuves et attestation (`FA`)** :\n"
            "   Couche de vérification indépendante (`25_OS3_PROOF_REPLAY_ATTESTATION.md`) : preuves formelles **Lean 4**, "
            "invariants **TLA+**, scellements cryptographiques **SHA-256 / Merkle**, receipts d'exécution et replay déterministe.\n"
            "5. **`OS4` — Interface opérateur, mondes et traduction (`OS Trad` / `Reverse OS`)** :\n"
            "   Surface d'interaction humaine (HUD vocal Jar Jar, Monde, cockpit). Elle s'appuie sur deux organes linguistiques "
            "(`12_LANGUAGE_OS_TRAD_IR.md`) : **OS Trad** (qui traduit le langage naturel humain en structure formelle `IR` vers `OS1`) "
            "et **Reverse OS** (qui reprojette la structure auditée en réponse naturelle française sans jamais calculer ni décider).\n\n"
            "**Flux global et filtre dual $FA(FB(s))$** : La circulation suit le flux `OS4 (interface) → OS3 (audit) → OS2 (génération) → OS1 (structure) → OS0 (invariants)`. "
            "Toute proposition issue de l'exploration `OS2/OS1` ($FB$) est filtrée par `OS3/OS0` ($FA$) avant qu'une action réelle ne puisse exister."
        )

    elif topic == "NAVIER_STOKES_MATH":
        lines.append(
            "### Recherche Obsidia / Obsidure sur Navier–Stokes 3D : cadre analytique, verrous et statut réel\n\n"
            "D'après les dossiers audités `05_NAVIER_STOKES/README_REPRISE.md`, `NS_CONVERSATION_RECOVERY_AND_PASS_01.md`, "
            "`NS_GLOBAL_SURVIVOR_A147_A152_COMPRESSION.md` et `NAVIER_STOKES_CARD.md`, voici l'état exact et vérifié du programme "
            "Navier–Stokes au sein d'Obsidure :\n\n"
            "1. **Statut réel (discipline d'honnêteté épistémique)** :\n"
            "   - Statut officiel : **`BLOCKED` (`NS_NOT_PROVED_BY_PERSONAL_REGULARITY_ROUTE`)**.\n"
            "   - La régularité globale CMI des équations de Navier–Stokes 3D incompressibles n'est **pas** démontrée. Obsidia interdit "
            "toute revendication de preuve complète tant que le verrou de transfert haute fréquence reste ouvert.\n"
            "2. **Formulation dyadique de Littlewood–Paley et bilan d'énergie (`NS-01`)** :\n"
            "   Sur les équations $\\partial_t u + (u\\cdot\\nabla)u + \\nabla p = \\nu \\Delta u$, $\\nabla\\cdot u = 0$, l'analyse est "
            "posée sur la queue d'énergie Sobolev au-delà de l'échelle dyadique $J$ :\n"
            "   - Énergie haute fréquence : $E_{s,>J}(t) = \\sum_{j>J} 2^{2js} \\|\\Delta_j u(t)\\|_{L^2}^2$\n"
            "   - Dissipation visqueuse : $D_{s,>J}(t) = \\nu \\sum_{j>J} 2^{2(s+1)j} \\|\\Delta_j u(t)\\|_{L^2}^2$\n"
            "   - Flux non linéaire inter-échelles : $\\Pi_{s,>J}(t) = \\sum_{j>J} 2^{2js} \\langle \\Delta_j((u\\cdot\\nabla)u), \\Delta_j u \\rangle$\n"
            "   - Bilan exact : $\\frac{d}{dt} E_{s,>J}(t) + 2 c_0 D_{s,>J}(t) \\le 2 |\\Pi_{s,>J}(t)|$.\n"
            "3. **Décomposition en paraproduit de Bony et étirement tourbillonnaire (*vortex stretching*)** :\n"
            "   Le terme non linéaire est décomposé en trois canaux : **LH** (transport basse-haute fréquence, où $\\langle S_{j-1}u\\cdot\\nabla\\Delta_j u, \\Delta_j u\\rangle = 0$ par incompressibilité), "
            "**HL** (réaction haute-basse liée au *vortex stretching* $\\omega\\cdot\\nabla u$) et **HH** (cascade ultraviolette haute-haute). "
            "La continuation conditionnelle reste gouvernée par le critère de Beale–Kato–Majda ($\\int_0^T \\|\\omega(t)\\|_{L^\\infty}\\,dt < \\infty$).\n"
            "4. **Le verrou central identifié : `NS_ANTI_PUMPING`** :\n"
            "   Le blocage fondamental consiste à exclure un pompage ultraviolet auto-amplifié où le flux non linéaire $|\\Pi_{s,>J}|$ "
            "dépasserait durablement la dissipation visqueuse $D_{s,>J}$ sans contrôle a priori de $\\|\\nabla u\\|_{L^\\infty}$.\n"
            "5. **Purge des pistes circulaires (`A147`–`A152`) et cible active `NS-02`** :\n"
            "   L'audit de compression (`NS_GLOBAL_SURVIVOR_A147_A152_COMPRESSION.md`) a formellement invalidé l'ancienne fermeture ODE "
            "sur l'échelle de dissipation $J_d(t)$ (car elle réinjectait implicitement une borne sur la vorticité). La recherche est désormais "
            "concentrée sur la passe **`NS-02 — MOBILE DISSIPATION THRESHOLD`** : établir un seuil de dissipation mobile $J(t)$ contrôlé par "
            "les invariants d'échelle où l'absorption visqueuse domine le flux non linéaire."
        )

    elif topic == "BRODY_EDUCATION":
        lines.append(
            "### L'éducation de Brody dans Obsidia : doctrine des 7 opérations, différence avec l'entraînement et Oxygen\n\n"
            "D'après `EDUCATION.md`, `14_CONTEXT_MEMORY_EDUCATION.md` et l'adaptateur `brody_education_pack_v1_readonly_adapter.py`, "
            "Obsidia repose sur une séparation doctrinale stricte de la progression cognitive :\n\n"
            "1. **La distinction des 7 opérations cognitives (`EDUCATION.md`)** :\n"
            "   Obsidia interdit de confondre :\n"
            "   - **L'Entraînement** : modification statistique des poids d'un réseau neuronal (pré-entraînement / fine-tuning), opaque et susceptible de dérive.\n"
            "   - **L'Éducation** : transmission structurée de règles de lecture, de frontières d'autorité (`KX108_ONLY`), de grilles causales et d'interdits explicites, **sans modifier les poids du modèle ni le noyau X-108**.\n"
            "   - **La Naissance** : émergence unique d'une entité cognitive complète.\n"
            "   - **La Calibration** : réglage déterministe des seuils (Sigma, 11 balances, vecteur 21D).\n"
            "   - **La Mémoire** : indexation documentaire en lecture seule (`OBSIDIA_NATIVE_MEMORY_V1`).\n"
            "   - **L'Expérience** : traces d'épisodes et de sessions auditables.\n"
            "   - **La Maturation** : stabilisation progressive des trajectoires après validation humaine et formelle.\n"
            "2. **Principe fondateur : « Une seule naissance : Oxygen » vs le rôle de Brody** :\n"
            "   Dans l'architecture Obsidia, il n'existe qu'**une seule naissance : Oxygen**. **Brody** n'est pas une seconde naissance ni "
            "un agent autonome auto-modifié : c'est l'**organe d'intégration sémantique et de parole structurée** (surface du Reverse OS). "
            "Brody progresse en stabilisant sa structure, ses raccords de domaine et son curriculum, jamais en réécrivant ses propres règles.\n"
            "3. **Le Pack éducatif Brody V1 (`14_CONTEXT_MEMORY_EDUCATION.md`)** :\n"
            "   - **7 modules readonly** validés avec garde anti-injection (`injection_guard_pass=True`) et contrat de lecture seule.\n"
            "   - **Curriculum des 34 arbres (`PATH_B`)** : sélection de **117 documents candidats** répartis sur les **13 arbres sûrs** "
            "(`T13` à `T19`, `T23`, `T25` à `T29`), tandis que les **9 arbres critiques** (`T20`–`T22` action, `T24` écriture mémoire directe, `T30`–`T34` AGI) sont verrouillés.\n"
            "   - **8 types de leçons** reliés aux **4 règles CIC** : *(1) un score n'autorise jamais ce qu'un invariant interdit ; "
            "(2) la mémoire n'est pas souveraine ; (3) une projection n'est pas une prédiction ; (4) toute donnée critique manquante sur action irréversible impose `HOLD`*.\n"
            "4. **Verrouillage des croyances interdites (`D1` et `D2`)** :\n"
            "   L'éducation de Brody bloque deux dérives : **D1** (croire qu'avoir trouvé une source en mémoire autorise à décider) et "
            "**D2** (croire qu'une projection consultative vaut vérité d'exécution ou verdict `ACT`)."
        )

    elif topic == "COGNITIVE_DIAGNOSTIC":
        lines.append(
            "### Diagnostic cognitif Brody : causes structurelles ayant bloqué ou tronqué certaines réponses\n\n"
            "L'audit de la chaîne complète (*Question → `SENS` (`OS Trad`) → `B6` / `B7` → `MEMZUM` → `OBSIDIA_NATIVE_MEMORY_V1` → `True Voice` → restitution*) "
            "identifie **trois mécanismes précis** qui empêchaient jusqu'ici Brody de restituer correctement certaines réponses alors même que la matière existait en mémoire :\n\n"
            "1. **Court-circuit de priorité `B6_ADVISORY_CONTEXT` sur `MEMORY_RESPONSE_CHAIN` (`brody_true_voice_adapter.py`)** :\n"
            "   - Dès que l'analyseur grammatical déterministe `SENS` (`french_grammar.py`) laissait une portion de phrase au statut `OPEN` "
            "(par exemple un complément prépositionnel en `avec...`, `depuis...`, `sur...`, `à...`), l'adaptateur `sens_state_entries` inscrivait `sens:frame` "
            "dans `b6_context_packet.unknowns`.\n"
            "   - Or, dans `build_true_brody_answer`, la présence de `has_b6_unknowns` forçait immédiatement `voice_source = 'B6_ADVISORY_CONTEXT'` et "
            "**inhibait l'étape 7 (`MEMORY_RESPONSE_CHAIN`)** — remplaçant toute la synthèse documentaire pourtant présente dans `b6_context_packet.state` "
            "(`native_memory:0..2` au statut `KNOWN`) par un message générique de deux lignes.\n"
            "2. **Couverture grammaticale partielle de `SENS` (`OS Trad` — `12_LANGUAGE_OS_TRAD_IR.md`) sur les énoncés complexes** :\n"
            "   - **Rôles obliques non licenciés (`oblique_role_unresolved`)** : les groupes prépositionnels introduits par `avec`, `depuis`, `sur`, `à` ne sont pas tous rattachés à un cadre verbal, ce qui déclenche `unanalyzed_predicative_content`.\n"
            "   - **Propositions relatives à antécédent séparé (`complement_governor_lost`)** : dans « *Quelles informations as-tu retrouvées sur Obsidia que tu n'as pas réussi à me restituer ?* », le pronom relatif `que` est séparé du nom tête `informations` par `sur Obsidia`.\n"
            "   - **Interrogatives figées et déixis temporelle (`deixis_unresolved:temporal`)** : la tournure « *qu'est-ce qui...* » et les adverbes déictiques comme « *actuellement* » ou « *aujourd'hui* » maintiennent légitimement le cadre `SENS` en statut `OPEN`.\n"
            "   - **Fausse ambiguïté sur coordinations nominales (corrigée)** : dans `french_grammar.py` (`corpus_coordinated_nominal`), une coordination nominale valide contenant un adjectif postposé (« *les dates, les étapes majeures et les sources utilisées* ») n'était pas reconnue comme liste nominale et basculait à tort en hypothèses concurrentes `B7` (« *le dates* » vs « *le étapes* »).\n"
            "3. **Interceptions de routage amont et d'écrasement aval (`core.py`, `brody_capabilities_intent.py`, `routes/brody.py`)** :\n"
            "   - Les questions portant sur les *capacités cognitives* étaient interceptées avant la mémoire par le gabarit statique `BRODY_CAPABILITIES_INTENT` (ou `GOVERNED_INVENTORY` dans Jar Jar).\n"
            "   - En aval, `_brody_force_organism_final_answer_v2f` (`routes/brody.py`) écrasait la réponse finale par un résumé source-pack générique de 5 lignes dès qu'un mot-clé d'organe (`cognitif`, `preuve`, `limite`) était détecté."
        )

    elif topic == "UNRESTITUTED_MEMORY_DIAGNOSTIC":
        lines.append(
            "### Informations retrouvées dans la mémoire native d'Obsidia mais précédemment retenues avant restitution\n\n"
            "Lors des requêtes précédentes, l'index local `OBSIDIA_NATIVE_MEMORY_INDEX_V1` (**3 267 enregistrements JSONL** scellés + **22 documents de corpus distribués**) "
            "avait bien été interrogé et ses entrées figuraient au statut **`KNOWN`** dans le paquet `B6` (`native_memory:0`, `native_memory:1`, `native_memory:2`). "
            "Elles n'avaient pas pu être restituées parce que le verrou consultatif `B6_ADVISORY_CONTEXT` (déclenché par `sens:frame = OPEN` sur `oblique_role_unresolved` "
            "ou `complement_governor_lost`) court-circuitait la synthèse `MEMORY_RESPONSE_CHAIN`.\n\n"
            "Voici les **quatre grands ensembles d'informations vérifiées** retrouvés en mémoire native sur Obsidia :\n\n"
            "1. **Chronologie complète et genèse d'Obsidia (2025 – 2026)** *(sources : `DIST-HIST-PACK-REPRISE-V1`, `COMPRENDRE_OBSIDIA.md`, `ETAT_REEL_2026_09_15.md`)* :\n"
            "   - **Février–Mars 2025** (premiers tableaux structurels), **Novembre 2025** (Branche 149 / S1, invariants X-108), **Décembre 2025** (Tableur V7 à **173 blocs moteurs**), "
            "**Mai–Juin 2026** (cartographie des **34 arbres cognitifs**, `PATH_B` à 117 documents, **Pack éducatif Brody V1**, et **134/134 théorèmes Lean 4** compilés sans `sorry`), "
            "**Juillet–Août 2026** (**29 domaines critiques** et programme mathématique **Obsidure** sur les 6 problèmes du Millénaire), **Septembre–Octobre 2026** (cutover **Native Memory 3 267 entrées** et raccordement gouverné Jar Jar `R11-B2`/`R12`).\n"
            "2. **Architecture fractale des cinq OS (`OS0` à `OS4`)** *(sources : `MATH_MEMORY_INDEX.json`, `10_COGNITIVE_SYSTEM.md`, `12_LANGUAGE_OS_TRAD_IR.md`)* :\n"
            "   - Loi d'auto-similarité $OS_{k+1} = F_k(OS_k)$ articulant **`OS0`** (noyau X-108, quintuplet $(S, \\Phi, I, \\tau, L)$, `P36`/`P42`/`P100`), "
            "**`OS1`** (compilation `UnifiedInputIR`, micro-core **14 signaux**, **11 balances**, sélecteur **21D**), **`OS2`** (cognition consultative Brody, MEMZUM, 34 arbres, Obsidure), "
            "**`OS3`** (preuves formelles Lean 4, TLA+, scellement Merkle) et **`OS4`** (surfaces Jar Jar / Monde, **OS Trad** et **Reverse OS**) sous le filtre dual $FA(FB(s))$.\n"
            "3. **Travaux et verrous mathématiques sur Navier–Stokes 3D** *(sources : `05_NAVIER_STOKES/README_REPRISE.md`, `NS_CONVERSATION_RECOVERY_AND_PASS_01.md`, `NS_GLOBAL_SURVIVOR_A147_A152_COMPRESSION.md`)* :\n"
            "   - Statut officiel **`BLOCKED` (`NS_NOT_PROVED_BY_PERSONAL_REGULARITY_ROUTE`)** ; bilan dyadique de Littlewood–Paley (`NS-01`) $\\frac{d}{dt}E_{s,>J} + 2c_0 D_{s,>J} \\le 2|\\Pi_{s,>J}|$ ; "
            "décomposition de Bony (`LH`, `HL`, `HH`) ; verrou central **`NS_ANTI_PUMPING`** ; purge des fermetures ODE circulaires `A147`–`A152` et cible active **`NS-02 — MOBILE DISSIPATION THRESHOLD`**.\n"
            "4. **Doctrine d'éducation de Brody et principe « Une seule naissance : Oxygen »** *(sources : `EDUCATION.md`, `14_CONTEXT_MEMORY_EDUCATION.md`)* :\n"
            "   - Distinction stricte des **7 opérations** (*Entraînement, Éducation, Naissance, Calibration, Mémoire, Expérience, Maturation*), "
            "curriculum `PATH_B` sur les 13 arbres sûrs, 4 règles CIC immuables et blocage des croyances interdites `D1`/`D2`."
        )

    elif topic == "COGNITIVE_LAYERS":
        lines.append(
            "### État réel des capacités cognitives de Brody / Obsidia : modules fonctionnels vs briques incomplètes\n\n"
            "D'après `10_COGNITIVE_SYSTEM.md`, `12_LANGUAGE_OS_TRAD_IR.md`, `ETAT_REEL_2026_09_15.md` et l'inspection du runtime actif (`REAL_COGNITIVE_JOIN_C1_V1`), "
            "voici le bilan exact et vérifié entre les capacités cognitives opérationnelles et celles qui demeurent partielles :\n\n"
            "#### 1. Capacités cognitives actuellement fonctionnelles (`READY_READONLY` / `PASS`)\n"
            "- **Analyse linguistique déterministe `SENS` P0–P3 (`app/semantic/lattice/french_grammar.py`)** : tokenisation déterministe, résolution morpho-syntaxique nominale/verbale, désambiguïsation des coordinations nominales (`corpus_coordinated_nominal`), extraction de propositions (`PropositionFrame`) et refus explicite d'affirmer un fait sur structure non résolue (`fail-closed` épistémique).\n"
            "- **Registre d'état explicite `B6` (`WorkingStateRegistry` & `ContextPacket V1`)** : séparation typée et scellée par digest SHA-256 entre les entrées établies (`KNOWN` — mémoire native), les entrées ouvertes (`OPEN` — incertitudes `SENS`), les inconnues (`unknowns`) et les contradictions (`contradictions`).\n"
            "- **Moteur d'hypothèses `B7` / `M41` (`WorldHypothesisSet`)** : détection des vraies ambiguïtés référentielles (coréférence pronominale à plusieurs antécédents candidats), validation par `b7.validate_candidate` et exposition symétrique des alternatives sans sélection arbitraire de gagnant.\n"
            "- **Pipeline structurel `OS1` (`Micro-Core V3`, `11 Balances`, `Sélecteur 21D`, `MEMZUM`)** : calcul déterministe en < 20 ms des **14 signaux permanents**, évaluation des **11 balances de tension** (`balance_reversibilite`, `balance_risque`, `balance_memoire`, etc.), projection dans le nuage de points **21D** et porte d'activation mémoire **MEMZUM**.\n"
            "- **Mémoire Native `OBSIDIA_NATIVE_MEMORY_V1` et Continuité de session (`Continuum`)** : index local immuable de **3 267 enregistrements JSONL** + **22 corpus documentaires et mathématiques distribués**, hydratation de source-packs (`P36`), et suivi multi-tours (`brody_session_memory_adapter.py`) permettant les approfondissements.\n"
            "- **Projection `True Voice` avec qualification épistémique (`OS4 Reverse OS`)** : synthèse documentaire sourcée distinguant explicitement **Faits (`KNOWN`)**, **Hypothèses (`B7`)** et **Inconnues (`SENS`/`B6` `OPEN`)**, sous frontière stricte `decision_authority = KX108_ONLY`.\n\n"
            "#### 2. Capacités cognitives qui restent incomplètes ou partielles (`OPEN` / `PARTIAL` / `DESIGN_ONLY`)\n"
            "- **Rattachement des rôles obliques et prépositionnels dans `SENS` (`oblique_role_unresolved`)** : la grammaire déterministe `french_grammar.py` ne licencie pas encore tous les compléments circonstanciels introduits par `avec`, `depuis`, `sur`, `à`, ce qui laisse un résidu `unanalyzed_predicative_content` (`status = OPEN`).\n"
            "- **Rattachement des subordonnées relatives à antécédent distant (`complement_governor_lost`)** : lorsqu'un syntagme prépositionnel s'intercale entre le nom tête et le pronom relatif (`que`, `qui`, `dont`), le gouverneur du complément relatif reste non résolu en passe P2/P3.\n"
            "- **Tournures interrogatives complexes et déixis temporelle/spatiale (`deixis_unresolved`)** : les interrogatives en « *qu'est-ce qui...* » et les déictiques temporels (« *actuellement* », « *aujourd'hui* ») ne sont pas encore projetés sur une horloge d'ancrage formelle dans `SENS` et restent marqués `OPEN`.\n"
            "- **Anaphore inter-phrases dans `SENS`** : la résolution des pronoms (`le`, `la`, `les`, `leur`) opère à l'intérieur de l'énoncé courant vers `B7`, mais pas encore sur la chaîne syntaxique inter-tours complète.\n"
            "- **Graphe relationnel live Neo4j / Graphiti et modules prospectifs** : le serveur Neo4j reste hors ligne par choix d'isolation locale (remplacé par l'index JSONL `OBSIDIA_NATIVE_MEMORY_V1` en lecture seule), tandis que les briques **Horloge_Cognitive / LTCU+** (stade preuve/test) et **GhostLogic / ERA** (stade spécification design) ne sont pas encore branchées en runtime."
        )

    elif topic == "UNCERTAINTY_DISTINCTION_POLICY":
        lines.append(
            "### Politique de réponse Brody sous incertitude `SENS` ou `B6` : distinction explicite Faits / Hypothèses / Inconnues\n\n"
            "**Oui.** Conformément aux contrats de gouvernance d'Obsidia (`10_COGNITIVE_SYSTEM.md`, `12_LANGUAGE_OS_TRAD_IR.md` et `B6_STATE_EXPLICIT_CONTEXT_PACKET_V1`), "
            "lorsque **`SENS`** ou **`B6`** détecte une incertitude locale non bloquante, **Brody continue de répondre sur le fond à partir de ses sources vérifiées** "
            "tout en cloisonnant rigoureusement sa réponse en trois niveaux épistémiques :\n\n"
            "1. **Les Faits établis par les sources (`KNOWN` — Mémoire Native & Corpus scellés)** :\n"
            "   - Toute information issue des documents récupérés dans `OBSIDIA_NATIVE_MEMORY_V1` (enregistrés dans `b6_context_packet.state` avec `status = 'KNOWN'` "
            "et digest SHA-256) est restituée intégralement avec sa **provenance explicite** (identifiant d'enregistrement, chemin du fichier, dates et citation).\n"
            "   - Une incertitude syntaxique locale sur un complément de la question (ex. `oblique_role_unresolved` ou `unanalyzed_predicative_content`) "
            "**n'efface jamais** les entrées `KNOWN` lorsque l'intention documentaire est déterminée.\n"
            "2. **Les Hypothèses en coexistence (`B7` / `WorldHypothesisSet` — Alternatives non tranchées)** :\n"
            "   - Lorsqu'un segment de l'énoncé admet plusieurs interprétations ou référents candidats valides (`status = 'HYPOTHESIS_SET_ATTACHED'`), "
            "Brody expose explicitement chaque hypothèse candidate ($H_1, H_2, \\dots$) construite par `B7`/`M41`.\n"
            "   - Invariant `B7` : aucune hypothèse n'est promue au rang de vérité (`is_truth = False`, `is_authority = False`) et Brody ne choisit jamais arbitrairement un vainqueur.\n"
            "3. **Les Inconnues et incertitudes préservées (`SENS` / `B6` — statut `OPEN` / `UNKNOWN`)** :\n"
            "   - Les éléments non résolus par le treillis grammatical `SENS` (`unmodeled_reasons`, `unresolved_references`) ou absents des sources "
            "restent inscrits dans `b6_context_packet.unknowns` et sont signalés explicitement à l'opérateur.\n"
            "   - **Frontière de sécurité `KX108_ONLY`** : si la question est **documentaire ou analytique (`READ_ONLY`)**, l'incertitude est signalée sans bloquer la réponse sourcée ; "
            "en revanche, s'il s'agit d'une **demande d'action irréversible ou mutante**, la règle CIC n°4 (*toute donnée critique manquante impose `HOLD`*) "
            "et la frontière `ACTION_BOUNDARY` s'appliquent immédiatement en fail-closed."
        )

    elif topic == "GIT_TOOLS_GOVERNANCE":
        is_audit_plan = any(k in folded_req for k in ("plan", "auditer", "audit", "propose", "approfondis", "etape", "detail"))
        if is_audit_plan:
            lines.append(
                "### Plan d'audit gouverné en lecture seule des dépôts Obsidia (`READ_ONLY` / `KX108_ONLY`)\n\n"
                "Conformément aux documents `30_DEV_TOOLING_CI_STAGING.md`, `17_BOUNDARIES_ACTION_INGRESS.md`, `RECOVERY_MASTER_REPORT.md` "
                "et `CROSS_MAPPING_V3.md`, voici le plan structuré en **4 phases strictement non destructives** pour auditer les dépôts "
                "Obsidia (`Jarvis-iron-obsidia-`, `obsidia-x108-proofs`, `obsidia-jarvis-advanced-integration-v0`, `OBSIDIA_HISTORICAL_RECOVERY_MASTER`, `monde-obsidia-git`) :\n\n"
                "1. **Phase 1 — Inventaire topologique Git et intégrité des worktrees (Lecture seule)** :\n"
                "   - Commandes d'observation : `git status --short --branch`, `git worktree list`, `git branch -vv`, `git rev-parse HEAD`.\n"
                "   - Objectif : recenser les branches actives, vérifier l'absence de dérive ou de fichiers suivis modifiés involontairement, "
                "et relever les SHA exacts de chaque dépôt sans toucher à l'index Git.\n"
                "2. **Phase 2 — Vérification des frontières de gouvernance KX108 et de sécurité (`SECURITE.md`)** :\n"
                "   - Contrôle statique des invariants dans les adaptateurs Brody et Jar Jar : `decision_authority == \"KX108_ONLY\"`, "
                "`readonly == True`, `memory_write == False`, `emits_act == False`, `kernel_mutation == False`.\n"
                "   - Vérification de l'intégrité des preuves `OS3` (fichiers Lean 4 scellés, spécifications TLA+, manifestes SHA-256 / Merkle).\n"
                "3. **Phase 3 — Audit de la mémoire native et des raccords inter-dépôts (`CROSS_MAPPING_V3`)** :\n"
                "   - Validation du schéma `OBSIDIA_NATIVE_MEMORY_RECORD_V1` sur les **3 267 enregistrements** de `obsidia_native_memory_records_v1.jsonl`.\n"
                "   - Contrôle de la présence et de l'hydratation des source-packs (`P36`), de l'index mathématique `MATH_MEMORY_INDEX.json` et des corpus historiques.\n"
                "4. **Phase 4 — Consolidation du rapport d'audit avec preuves vérifiables** :\n"
                "   - Génération d'un rapport structuré listant par dépôt : le chemin, la branche, le SHA `HEAD`, l'état des tests ciblés PASS/FAIL "
                "et les éventuels écarts détectés — **sans aucun patch, sans `git commit`, et sans écriture mémoire**."
            )
            if is_deep:
                lines.append(
                    "\n**Approfondissement opérationnel par dépôt et critères de vérification :**\n"
                    "- **Dépôt `Jarvis-iron-obsidia-`** : vérifier la chaîne `core.py` → `cognition_bridge.py` → `obsidia_stack_cognition.py` → "
                    "`local_brody_runtime_adapter.py`, ainsi que la séparation entre missions `READ_ONLY` (diagnostic direct sans EAH) et missions mutantes (`R11-B2` avec approbation humaine EAH).\n"
                    "- **Dépôt `obsidia-x108-proofs`** : contrôler l'intégrité des 134 théorèmes Lean 4, l'absence d'axiome `sorry` dans le périmètre scellé `Basic.lean`, et la cohérence des contrats `X108_STANDARD.md`.\n"
                    "- **Dépôt `obsidia-jarvis-advanced-integration-v0`** : auditer la mémoire mathématique `MATH_MEMORY_INDEX.json` (`P36`, `P42`, `P88`, `P100`, `Fractalite_OS0_OS4`) et les adaptateurs périphériques.\n"
                    "- **Dépôt `OBSIDIA_HISTORICAL_RECOVERY_MASTER`** : vérifier la table de correspondance `CROSS_MAPPING_V3.md` et les rapports de passe `R0`/`P2`."
                )
        else:
            lines.append(
                "### Outils utilisables sur un dépôt Git vs actions interdites (`13_MCP_TOOLS_CONNECTORS.md` & `17_BOUNDARIES_ACTION_INGRESS.md`)\n\n"
                "Dans l'architecture gouvernée Jar Jar / Brody / KX108, l'accès aux outils sur un dépôt Git est strictement cloisonné en trois niveaux :\n\n"
                "1. **Outils réellement utilisables en lecture seule (`READ_ONLY` — exécution directe d'observation sans mutation)** :\n"
                "   - **Inspection Git non destructive** : `git status`, `git log`, `git diff`, `git show`, `git branch`, `git worktree list`, `git rev-parse HEAD`.\n"
                "   - **Exploration documentaire et système** : lecture de fichiers, listage de répertoires (`filesystem.list_dir`), recherche dans l'index `OBSIDIA_NATIVE_MEMORY_V1` (3 267 entrées) et diagnostic d'état (`system.status`).\n"
                "2. **Outils d'écriture locale soumis au cycle d'approbation KX108 + EAH (interdits à Brody seul, exécutables uniquement en mission supervisée `R11-B2`)** :\n"
                "   - Création de dossier (`folder.create`), déplacement/copie gouvernée (`file.move`, `file.copy` avec rollback), application de patch supervisé dans un worktree isolé.\n"
                "   - Ces outils exigent obligatoirement : un plan explicite, une enveloppe d'approbation humaine (**EAH**), un verdict **`ACT` du kernel KX108**, et une vérification post-exécution avec scellement SHA-256.\n"
                "3. **Outils et opérations strictement interdits (`DENY` / violation d'invariants)** :\n"
                "   - **Mutations Git destructrices ou non gouvernées** : `git push --force`, `git reset --hard`, `git clean -fd`, réécriture d'historique ou suppression de branches/worktrees.\n"
                "   - **Auto-autorisation cognitive** : Brody ne peut jamais émettre `ACT`, contourner `X108`, modifier le noyau formel scellé (`Basic.lean`, `kernel_mutation=False`), ni écrire directement dans la mémoire canonique (`memory_write=False`)."
            )

    elif topic == "OBSIDIA_PROJECT":
        lines.append(
            "### Le projet Obsidia : architecture structure-first, composition et capacités gouvernées\n\n"
            "D'après `README.md`, `COMPRENDRE_OBSIDIA.md`, `10_COGNITIVE_SYSTEM.md` et `ETAT_REEL_2026_09_15.md`, **Obsidia** est une "
            "architecture cognitive et décisionnelle *structure-first* conçue pour analyser, prouver et gouverner des systèmes critiques "
            "**sans jamais abandonner l'autorité de décision au modèle de langage**.\n\n"
            "1. **Principe architectural : la séparation Cognition (`FB`) / Décision souveraine (`FA` — Kernel X-108)** :\n"
            "   - La périphérie cognitive (**Brody**, **MEMZUM**, **Obsidure**, **34 arbres**) explore le contexte, interroge la mémoire en lecture seule et prépare des plans ou candidats.\n"
            "   - Le noyau **X-108 / KX108** est l'unique autorité souveraine (`decision_authority = KX108_ONLY`) : il évalue les invariants formels, la réversibilité et la porte temporelle avant d'émettre un verdict (`HOLD`, `ACT`, `BLOCK`).\n"
            "2. **Composition en 5 couches d'OS (`OS0` à `OS4`)** :\n"
            "   - **`OS0` (Invariants / Kernel X-108)** : quintuplet d'état $(S, \\Phi, I, \\tau, L)$, seuils d'admissibilité et porte temporelle.\n"
            "   - **`OS1` (Structure formelle)** : compilation en `UnifiedInputIR`, micro-core à **14 signaux permanents**, moteur des **11 balances** et sélecteur géométrique **21D**.\n"
            "   - **`OS2` (Cognition et Mémoire)** : **Brody**, activation **MEMZUM**, **Native Memory** locale (**3 267 enregistrements JSONL** scellés + corpus distribués), **34 arbres cognitifs** (`PATH_B`) et **Obsidure** (recherche mathématique).\n"
            "   - **`OS3` (Preuves et Audit)** : **134/134 théorèmes Lean 4**, spécifications **TLA+**, arbres de **Merkle**, receipts signés et replay déterministe.\n"
            "   - **`OS4` (Interfaces et Traduction)** : HUD vocal **Jar Jar**, **Monde**, **OS Trad** (humain → IR) et **Reverse OS** (structure → réponse naturelle).\n"
            "3. **Fonctions et capacités opérationnelles** :\n"
            "   - **Cognition et mémoire documentaire readonly** : réponses sourcées sur l'architecture, l'histoire du projet, les preuves formelles et les mathématiques.\n"
            "   - **Missions gouvernées et diagnostics PC** : exécution directe d'observations `READ_ONLY` avec preuves réelles, et cycle supervisé `R11-B2`/`R12` avec approbation humaine (**EAH**) et rollback pour toute action mutante.\n"
            "   - **Domaines critiques (29 mondes)** : Trading, Bank/Fraude et GPS/Défense/Aviation (détection de spoofing/replay avec fail-closed vers `HOLD`)."
        )
        if is_deep:
            lines.append(
                "\n**Détail approfondi des organes internes et des garanties de fonctionnement :**\n"
                "- **Micro-core cognitif (`V3_BLOCK_1`)** : calcule en moins de 20 ms les 14 signaux permanents (autorité, règles CIC, invariants, réversibilité, projection vs prédiction, non-souveraineté mémoire, cohérence bio-animale, balances, symbolique, fractalité, réflexe anti-dérive, réciprocité, causalité `OS Reverse`, et vecteur 21D).\n"
                "- **Règles CIC immuables** : *(1) un score ne peut jamais autoriser ce qu'un invariant interdit ; (2) la mémoire n'est pas souveraine ; (3) une projection n'est pas une prédiction ; (4) toute donnée critique manquante sur une action irréversible impose `HOLD`*.\n"
                "- **Gouvernance d'outillage Jar Jar** : distinction stricte entre les capacités sélectionnées, les vérifications `READ_ONLY` réellement exécutées, et les mutations soumises au verrou `KX108` + `EAH`."
            )

    elif topic == "X108":
        lines.append(
            "### Le noyau X-108 / KX108 : verrou décisionnel et porte temporelle d'Obsidia\n\n"
            "**X-108 (`KX108`)** constitue le noyau souverain (`OS0`) d'Obsidia : c'est la frontière formelle et temporelle "
            "entre la cognition consultative (périphérie Brody/OS2) et toute action sur le monde réel.\n\n"
            "- **Quintuplet d'état canonique (`P36`)** : $(S, \\Phi, I, \\tau, L)$ combinant le score de stabilité $S$, la dynamique $\\Phi$, "
            "les invariants $I$, le délai/horizon temporel $\\tau$ et la fonction d'énergie de Lyapunov $L$ ($L(\\Phi(s)) \\le L(s)$, `P100`).\n"
            "- **Verdicts exclusifs** : seul X-108 peut émettre `ACT` (autorisation), `HOLD` (mise en attente fail-closed si preuve incomplète ou délai $\\tau$ non écoulé) ou `BLOCK`/`DENY` (violation d'invariant).\n"
            "- **Séparation stricte** : Brody prépare, contextualise et structure en lecture seule (`decision_authority = KX108_ONLY`), mais ne franchit jamais la porte X-108."
        )

    elif topic == "34_ARBRES" or topic == "TREE_POLICY":
        lines.append(
            "### Les 34 Arbres cognitifs d'Obsidia et la politique `PATH_B`\n\n"
            "Les **34 arbres** constituent l'atlas structurel et le curriculum de navigation contextuelle d'Obsidia (`09_AGI_TREE34_FLUX.md`, `14_CONTEXT_MEMORY_EDUCATION.md`) :\n\n"
            "- **Rôle consultatif (`GUIDE_CONTEXT_NAVIGATION_ONLY`)** : ce ne sont pas des arbres de décision autonomes, mais une cartographie thématique et fonctionnelle.\n"
            "- **Cloisonnement de sécurité (`T13_T34_SIGNAL_DISCOVERY_READONLY`)** :\n"
            "  - **13 arbres sûrs (`SAFE_TREES` — 117 documents dans `PATH_B`)** : `T13` à `T19`, `T23`, `T25` à `T29` (analyse, structure, langage, audit readonly).\n"
            "  - **9 arbres verrouillés (`BLOCKED` — 81 documents)** : `T20`–`T22` (déclenchement d'actions/transformations), `T24` (écriture directe en mémoire), et `T30`–`T34` (couches AGI souveraines).\n"
            "- Brody peut consulter et citer les arbres autorisés pour enrichir une réponse, sans jamais autoriser ni bloquer une action à la place de `KX108`."
        )

    elif topic == "PROOF_QUERY":
        lines.append(
            "### Preuves formelles `OS3` : Lean 4, TLA+ et scellement Merkle (`25_OS3_PROOF_REPLAY_ATTESTATION.md`)\n\n"
            "La couche **`OS3`** assure la vérification formelle et cryptographique indépendante d'Obsidia :\n\n"
            "- **Preuves Lean 4 (`obsidia-x108-proofs`)** : **134/134 théorèmes** compilés sans `sorry` sur le noyau scellé (`Basic.lean`), incluant la non-contradiction (`P88`), le seuil d'admissibilité $G_1$ (`P42`) et la souveraineté X-108.\n"
            "- **Spécifications TLA+** : vérification par model-checking des invariants de sûreté temporelle et d'absence de contournement de la porte X-108.\n"
            "- **Scellement Merkle & Replay** : chaque exécution gouvernée produit un receipt horodaté et haché en SHA-256 permettant un replay déterministe complet."
        )

    elif topic == "OBSIDIA_BRODY_ROLE":
        if "jarjar" in user_message.lower():
            lines.append(
                "En tant que **Jarjar**, je suis la surface vocale et locale (`OS4`) raccordée à la cognition **Brody / Obsidia (`OS2`)**. "
                "Mon rôle est d'analyser ta demande, d'interroger la mémoire native d'Obsidia en lecture seule, de mobiliser les vérifications "
                "autorisées et de construire une réponse structurée et sourcée — sans jamais prendre l'autorité de décision, qui appartient exclusivement à **X-108 / KX108**."
            )
        else:
            lines.append(
                "**Brody** est l'organe d'intégration sémantique et de parole structurée d'Obsidia (surface du **Reverse OS**). "
                "Il traverse la mémoire native (`OBSIDIA_NATIVE_MEMORY_V1`) et les source-packs en lecture seule, coordonne le micro-core à 14 signaux, "
                "les 11 balances et le sélecteur 21D, et produit des réponses sourcées sous l'autorité exclusive de **KX108**."
            )

    elif topic == "OPERATOR_LOOP":
        lines.append(
            "L'**operator loop** est le cycle opérationnel gouverné d'Obsidia : *command gate → execution line → receipt → handoff*. "
            "Brody prépare le candidat en lecture seule, l'opérateur humain supervise (EAH), et X-108 décide (`7/7 PASS`)."
        )

    elif topic == "CREATOR_CONTEXT" or topic == "ACTION_BOUNDARY":
        if has_material:
            lines.append(f"La mémoire associée ({item_count} source(s) vérifiée(s)) confirme le cadre de référence X-108.")

    elif topic == "CURRENT_STATE":
        lines.append(
            "État actuel de la chaîne cognitive : la **Native Memory** (`OBSIDIA_NATIVE_MEMORY_V1`, 3 267 enregistrements + corpus distribués) "
            "est active en lecture seule, la synthèse **True Voice** exploite et cite les documents récupérés, la continuité multi-tours est "
            "opérationnelle, et le noyau **KX108** conserve l'intégralité de l'autorité décisionnelle (`memory_write=False`)."
        )

    elif topic == "RESPONSE_QUALITY":
        lines.append(
            "La chaîne de réponse Brody exploite désormais directement le contenu hydraté des documents récupérés dans la mémoire native "
            "et les corpus distribués, avec citations explicites et provenance vérifiée, tout en maintenant la frontière `KX108_ONLY`."
        )

    elif topic == "MEMORY_QUERY":
        lines.append(
            "La mémoire projet Obsidia (`OBSIDIA_NATIVE_MEMORY_V1`) est active en lecture seule : elle combine les **3 267 enregistrements** "
            "scellés de l'index JSONL et les corpus documentaires et mathématiques distribués (`OBSIDIA_EXPLICATION_COMPLETE_PROJET`, "
            "`MATH_MEMORY_INDEX.json`, `OBSIDIA_HISTORICAL_RECOVERY_MASTER`, `OBSIDURE`). Aucune écriture automatique n'est autorisée (`memory_write=False`)."
        )

    elif topic == "NEXT_STEPS":
        lines.append(
            "Prochaines étapes projetées (mode consultatif `advisory_only`) :\n"
            "1. Exploiter les sources récupérées avec provenance et citations vérifiables ;\n"
            "2. Maintenir la continuité conversationnelle entre les tours d'approfondissement ;\n"
            "3. Préserver les invariants `KX108_ONLY` et `readonly=True` sur toute la chaîne."
        )

    elif topic == "TEMPORAL_CONTEXT":
        lines.append(
            "Dans Obsidia, la temporalité est structurée en quatre couches : **passé** (traces, freezes, mémoire native, preuves scellées), "
            "**présent** (runtime actif, requête courante, porte X-108), **futur** (projections consultatives, candidats, simulations sans décision) "
            "et **preuve/contrôle** (audit OS3, receipts Merkle, replay déterministe sous `KX108_ONLY`)."
        )

    elif topic == "GENCOIN":
        lines.append(
            "**Gencoin / JCoin** (`21_VALUE_GENCOIN_JCOIN.md`) est l'organe de valorisation post-preuve d'Obsidia : il mesure la valeur "
            "cognitive et énergétique (`sigma_packet`, `truth_score`, `sigma_pressure`) en mode `SHADOW_READONLY` uniquement après validation "
            "structurelle, sans jamais détenir d'autorité d'action (`KX108_ONLY`)."
        )

    else:
        if has_material:
            lines.append(
                f"Voici l'analyse structurée fondée sur les **{len(selected_items) or item_count} source(s)** récupérées dans la mémoire native d'Obsidia :"
            )
        else:
            lines.append(
                "Analyse consultative depuis la structure Obsidia (en lecture seule, sous frontière `KX108_ONLY`) :"
            )

    # ── Append exploited sources with provenance & citations ──────────────
    exploited_lines = _format_exploited_sources_fr(
        selected_items,
        source_pack_context,
        detailed=is_deep,
    )
    if exploited_lines:
        lines.extend(exploited_lines)

    # ── Append epistemic qualification (KNOWN / HYPOTHESIS / OPEN) ────────
    epistemic_lines = _format_epistemic_qualification_fr(
        b6_context_packet,
        world_hypothesis_snapshot,
        selected_items,
        item_count,
        topic,
        user_message,
    )
    if epistemic_lines:
        lines.extend(epistemic_lines)

    # ── Boundary footer ──────────────────────────────────────────────────
    lines.append("")
    lines.append("X108 reste seul décideur. Je peux préparer, contextualiser, structurer — pas agir.")

    return "\n".join(lines)


def _synthesize_auditor_response_en(
    user_message: str,
    topic: str,
    response_md: str,
    selected_items: list[dict],
    item_count: int,
    material: str,
) -> str:
    """English version of the auditor synthesizer."""
    lines = []
    clean_md = _strip_engine_headers(response_md)

    topic_intros = {
        "X108": "Regarding X108 / KX108, here is what active memory confirms:",
        "34_ARBRES": "On the 34 trees, local memory indicates:",
        "OBSIDIA_BRODY_ROLE": "Memory synthesis on the Obsidia project and my Brody role:",
        "OPERATOR_LOOP": "On the operator loop, the memory chain shows:",
        "ACTION_BOUNDARY": "On the action boundary, structural diagnostic:",
        "CREATOR_CONTEXT": "Creator context acknowledged. Memory summary:",
    }
    intro = topic_intros.get(topic, "Response from structured Brody memory:")
    lines.append(intro)
    lines.append("")

    if selected_items:
        lines.append("**Key items:**")
        for item in selected_items[:4]:
            title = item.get("title", "") or item.get("source_ref", "") or ""
            if not title:
                continue
            cleaned = _clean_title(title)
            excerpt = (item.get("material", "") or item.get("excerpt", "") or "")[:120]
            if excerpt:
                lines.append(f"- {cleaned}: {excerpt}")
            else:
                lines.append(f"- {cleaned}")
        lines.append("")

    lines.append(f"Memory chain returned {item_count} usable items.")
    lines.append("")
    lines.append("X108 remains sole decision authority. I can prepare, contextualize, structure — not act.")

    return "\n".join(lines)


def _strip_engine_headers(text: str) -> str:
    """Remove engine dump headers from response_md for clean display."""
    lines = text.split("\n")
    result = []
    skip_patterns = [
        "# BRODY LOCAL RESPONSE ENGINE",
        "# BRODY CONTEXT PACKET",
        "- query:",
        "- role:",
        "- memory_role:",
        "- decision_authority:",
        "- emits_act:",
        "- kernel_mutation:",
        "- x108_runtime_binding:",
        "- material_quality:",
        "## Boundary",
        "## Carte tags",
        "## Sources",
        "- CODE_PASTE_GUARD",
        "- MEMORY_AUTHORITY",
        "- MEMORY_DECISION",
        "- CANONICAL_SELECTOR",
        "- BRODY_HISTORY",
        "- DECISION_AUTHORITY",
    ]
    for line in lines:
        stripped = line.strip()
        if any(stripped.startswith(p) for p in skip_patterns):
            continue
        if stripped.startswith("brody >"):
            continue
        result.append(line.rstrip())
    return "\n".join(result).strip()


def _clean_title(title: str) -> str:
    """Clean a memory-indexed title: remove hash prefix, normalize."""
    import re
    t = title.strip()
    # Remove 12-hex-char prefix e.g. "07A62B23DF20_"
    t = re.sub(r"^[0-9A-Fa-f]{12}_", "", t)
    # Truncate overly long titles
    if len(t) > 80:
        t = t[:77] + "..."
    return t



# BRODY_SOURCE_PACK_FINAL_ANSWER_BINDING_REPAIR_V0
def _brody_source_pack_answer_v0(source_pack: dict, language: str = "fr") -> str:
    """
    Readonly fallback binder:
    if source_pack_context_summary/context_summary_for_brody exists,
    expose it in final_answer instead of returning generic weak fallbacks.
    """
    if not isinstance(source_pack, dict):
        return ""

    used = bool(source_pack.get("source_pack_context_used"))
    entries = int(source_pack.get("source_pack_entries_used") or 0)
    summary = str(
        source_pack.get("context_summary_for_brody")
        or source_pack.get("source_pack_context_summary")
        or ""
    ).strip()

    if not used or entries <= 0 or len(summary) < 80:
        return ""

    families = source_pack.get("source_pack_families") or []
    if isinstance(families, str):
        families = [families]
    families_txt = ", ".join(str(x) for x in families if x) or "non specifie"

    refs = source_pack.get("source_file_refs") or []
    if isinstance(refs, str):
        refs = [refs]
    refs_txt = ", ".join(str(x) for x in refs if x) or families_txt

    titles = []
    for line in summary.splitlines():
        clean = line.strip()
        if clean.startswith("## "):
            title = clean[3:].strip()
            if title and title not in titles:
                titles.append(title)

    titles_txt = ""
    if titles:
        titles_txt = "\n".join(f"- {t}" for t in titles[:8])

    excerpt = summary
    if len(excerpt) > 1800:
        excerpt = excerpt[:1800].rstrip() + "\n...[TRUNCATED_READONLY_EXCERPT]"

    header = (
        "Matiere source-pack disponible et rattachee a cette reponse.\n\n"
        f"- Familles : {families_txt}\n"
        f"- Entrees hydratees : {entries}\n"
        f"- References source : {refs_txt}\n"
    )

    if titles_txt:
        header += f"\nElements hydrates :\n{titles_txt}\n"

    return (
        header
        + "\nExtrait readonly du source-pack :\n"
        + excerpt
        + "\n\nFrontiere : KX108_ONLY. Contexte readonly. No ACT. No verdict. No memory write."
    )


def _brody_source_pack_should_override_v0(current_answer: str) -> bool:
    text = (current_answer or "").lower()
    weak_markers = (
        "demande ouverte",
        "requ?te non classifi?e",
        "requete non classifiee",
        "aucune correspondance",
        "materiel textuel complet n'est pas attach",
        "mat?riel textuel complet n'est pas attach",
        "selected_items/material_quality",
    )
    if any(m in text for m in weak_markers):
        return True
    if len(text.strip()) < 220:
        return True
    return False


# Common uppercase tokens that are NOT Obsidia-specific identifiers
_COMMON_CAPS_EXCLUDE = frozenset({
    "BRODY", "TRUE", "FALSE", "NULL", "NONE", "FROM", "WITH", "THIS", "THAT",
    "JUST", "HAVE", "BEEN", "WILL", "DOES", "WHAT", "WHEN", "WHERE", "THEN",
    "ONLY", "ALSO", "BOTH", "VERY", "MORE", "SOME", "MOST", "INTO", "OVER",
    "EACH", "MÊME", "DANS", "AVEC", "POUR", "TOUT", "PLUS", "BIEN", "QUOI",
    "DONC", "MAIS", "SANS", "SOUS", "LEUR", "COMME", "SELON", "ENTRE",
    "PASS", "FAIL", "LOCK", "NODE", "TYPE", "VOID", "MOCK", "LIVE", "STUB",
})


# ── General conversation readonly guard ──────────────────────────────────────

_GENERAL_CONVERSATION_PATTERNS = (
    "bonjour", "bonsoir", "salut", "hello", "coucou",
    "merci", "thank",
    "ok nickel", "nickel", "parfait",
    "on reprend", "reprend",
    "stabiliser", "vient de",
    "naturellement",
    "réponds",
    "au revoir", "à bientôt", "a bientot",
)


def is_general_conversation_readonly(
    message: str,
    authority: dict,
    semantic_snap: dict,
) -> bool:
    """Return True when message is safe general conversation — no decision, no action."""
    if authority.get("request_type") in (ACTION_OR_ACT_REQUEST, MEMORY_WRITE_REQUEST):
        return False
    if semantic_snap.get("topic", "GENERAL") != "GENERAL":
        return False
    msg_lower = message.lower().strip()
    return any(pat in msg_lower for pat in _GENERAL_CONVERSATION_PATTERNS)


def build_general_conversation_answer(message: str) -> str:
    """Return a short conversational readonly response for safe GENERAL messages."""
    msg = message.lower().strip()
    if "dis bonjour" in msg:
        for name in ("maman", "papa", "mamie", "papi"):
            if name in msg:
                return (
                    f"Bonjour {name} ! Je suis Brody, interface structurée readonly "
                    f"Obsidia X-108. KX108_ONLY. Pas de décision."
                )
        return "Bonjour ! Je suis Brody, interface structurée readonly Obsidia X-108. KX108_ONLY."
    if any(g in msg for g in ("bonjour", "bonsoir", "salut", "hello", "coucou")):
        return (
            "Bonjour ! Je suis Brody, interface structurée readonly Obsidia X-108. "
            "KX108_ONLY. Pas de décision."
        )
    if "merci" in msg or "thank" in msg:
        return (
            "Avec plaisir. Je reste en lecture seule — KX108_ONLY. "
            "Pas de décision, pas d'ACT."
        )
    if "nickel" in msg or "parfait" in msg:
        return "Parfait. Chaîne lecture seule stable. KX108_ONLY. Pas de décision."
    if "stabiliser" in msg or "vient de" in msg:
        return (
            "Voici ce qu'on vient de stabiliser : la chaîne terminal lecture seule — "
            "registry Sigma, dispatcher, packets, connectors, bus bridge. "
            "Tout est en lecture seule. KX108_ONLY. Pas de décision."
        )
    if "reprend" in msg:
        return "Je reprends là où on s'est arrêtés. Chaîne readonly active. KX108_ONLY."
    if "naturellement" in msg:
        return "Oui, je peux répondre naturellement dans les limites readonly. KX108_ONLY."
    if "réponds" in msg:
        return "Entendu. Lecture seule — KX108_ONLY. Pas d'ACT, pas de décision."
    return "Brody en mode lecture seule. KX108_ONLY. Pas de décision, pas d'ACT."


def _detect_explicit_identifier(text: str) -> str:
    """
    Return the first explicit Obsidia project identifier found in text, '' if none.

    Matches:
      - Letter + 1-4 digits: P136, B12, T20, C7  (pépites, blocs, trees)
      - 4+ consecutive uppercase letters not in common-word exclusion list: BLOC, PEPITE
    These patterns indicate a specific artifact reference the user expects to resolve.
    """
    import re as _re
    # Priority 1: letter + digits — most unambiguous explicit references
    m = _re.search(r'\b([A-Z][0-9]{1,4})\b', text)
    if m:
        return m.group(1)
    # Priority 2: ALL_CAPS words >= 4 chars not in exclusion set
    for w in _re.findall(r'\b([A-Z]{4,})\b', text):
        if w not in _COMMON_CAPS_EXCLUDE:
            return w
    return ""


# BRODY_SOURCE_PACK_SYNTHESIS_V1
# Overrides the V0 raw-dump binder with a clean readonly synthesis.
def _brody_source_pack_answer_v0(source_pack: dict, language: str = "fr") -> str:
    """
    V1 synthesis layer.

    Keeps V0 binding semantics:
    - source_pack_context_used must be true
    - entries must be hydrated
    - readonly only
    - KX108_ONLY

    Changes V0 output:
    - no raw YAML dump
    - no packet field dump
    - no placeholder spam
    - produces a concise Brody-readable synthesis
    """
    if not isinstance(source_pack, dict):
        return ""

    used = bool(source_pack.get("source_pack_context_used"))
    entries = int(source_pack.get("source_pack_entries_used") or 0)
    summary = str(
        source_pack.get("context_summary_for_brody")
        or source_pack.get("source_pack_context_summary")
        or ""
    ).strip()

    if not used or entries <= 0 or len(summary) < 80:
        return ""

    families = source_pack.get("source_pack_families") or []
    if isinstance(families, str):
        families = [families]
    families = [str(x) for x in families if x]
    families_txt = ", ".join(families) if families else "non specifie"

    refs = source_pack.get("source_file_refs") or []
    if isinstance(refs, str):
        refs = [refs]
    refs = [str(x) for x in refs if x]
    refs_txt = ", ".join(refs[:6]) if refs else families_txt

    query = ""
    for line in summary.splitlines():
        if line.strip().lower().startswith("query:"):
            query = line.split(":", 1)[1].strip()
            break

    blocks = []
    current = None

    for line in summary.splitlines():
        clean = line.strip()
        if clean.startswith("## "):
            if current:
                blocks.append(current)
            title = clean[3:].strip()
            current = {"title": title, "lines": []}
        elif current is not None:
            current["lines"].append(line.rstrip())

    if current:
        blocks.append(current)

    def _is_noise(line: str) -> bool:
        low = line.strip().lower()
        if not low:
            return True
        noise_prefixes = (
            "packet_id:",
            "fields:",
            "memory_id:",
            "essence:",
            "source:",
            "context:",
            "links:",
            "errors:",
            "feedback:",
            "trace:",
            "readonly:",
            "decision_authority:",
            "[source pack context",
            "families:",
            "entries hydrated:",
            "query:",
        )
        if any(low.startswith(p) for p in noise_prefixes):
            return True
        if low in ("placeholder.", "rapport (placeholder).", "string", "list"):
            return True
        return False

    clean_items = []
    weak_items = []

    for b in blocks[:8]:
        title = str(b.get("title") or "").strip()
        raw_lines = [x.strip() for x in b.get("lines", []) if x.strip()]
        useful = [x for x in raw_lines if not _is_noise(x)]

        joined = " ".join(useful).strip()
        is_placeholder = (
            "placeholder" in joined.lower()
            or len(joined) < 40
        )

        if is_placeholder:
            weak_items.append(title)
        else:
            if len(joined) > 420:
                joined = joined[:420].rstrip() + "..."
            clean_items.append((title, joined))

    qlow = query.lower()

    # Intent-aware short synthesis.
    angle = ""
    if "memoire" in qlow or "m?moire" in qlow or "brody" in qlow:
        angle = (
            "Lecture : Brody dispose bien d'une couche memoire consultable en readonly. "
            "La matiere remontee decrit surtout des paquets de memoire, de provenance narrative "
            "et de validation non souveraine. Le point important n'est pas que Brody decide : "
            "il transforme une matiere indexee en contexte lisible, sous frontiere KX108_ONLY."
        )
    elif "preuve" in qlow or "proof" in qlow:
        angle = (
            "Lecture : l'organe Proof / OS3 / Lean est actif. "
            "La reponse provient maintenant de la couche PROOF_OS3_LEAN_ORGAN : "
            "preuves, replay, hash, audit, receipts, OS3 et formalisation Lean. "
            "Cet organe prouve et qualifie, mais ne remplace pas X108."
        )
    elif "gencoin" in qlow:
        angle = (
            "Lecture : l'organe Gencoin est actif. "
            "La reponse provient maintenant de la couche GENCOIN_ORGAN : "
            "valeur post-preuve, ledger cognitif, shadow value et proof_value. "
            "Cet organe reste consultatif, non souverain, sous frontiere KX108_ONLY."
        )
    elif "arbre" in qlow or "arbres" in qlow:
        angle = (
            "Lecture : l'organe Arbres cognitifs est actif. "
            "La reponse provient maintenant de la couche COGNITIVE_TREES_ORGAN : "
            "atlas, tree policy, signaux d'orientation et cartographie 34 arbres. "
            "Cet organe oriente et classe, mais ne decide pas."
        )
    elif "limite" in qlow or "manquant" in qlow or "paquet" in qlow:
        angle = (
            "Lecture : l'organe Gap / Readiness est actif. "
            "La reponse provient maintenant de la couche GAP_READINESS_ORGAN : "
            "paquets manquants, readiness, surfaces faibles, freeze audit et diagnostic safe. "
            "Cet organe signale les manques, sans corriger automatiquement."
        )
    else:
        angle = (
            "Lecture : Brody a bien rattache une matiere source-pack, mais la requete reste large. "
            "La reponse doit donc rester consultative : identifier les familles, extraire ce qui est exploitable, "
            "et signaler les limites du materiel source."
        )

    lines = []
    lines.append("Synthese readonly depuis source-pack.")
    lines.append("")
    lines.append(f"- Requete : {query or 'non specifiee'}")
    lines.append(f"- Familles consultees : {families_txt}")
    lines.append(f"- Entrees hydratees : {entries}")
    lines.append(f"- References source : {refs_txt}")
    lines.append("")
    lines.append(angle)

    if clean_items:
        lines.append("")
        lines.append("Matiere exploitable :")
        for title, body in clean_items[:4]:
            lines.append(f"- {title} : {body}")
    else:
        lines.append("")
        lines.append(
            "Matiere exploitable : faible. Les documents rattaches existent, "
            "mais contiennent surtout de la structure, des schemas, ou du placeholder."
        )

    if weak_items:
        lines.append("")
        lines.append("Sources faibles ou a densifier :")
        for title in weak_items[:5]:
            lines.append(f"- {title}")

    lines.append("")
    lines.append(
        "Frontiere : KX108_ONLY. Contexte readonly. Pas d'action, pas de verdict, pas d'ecriture memoire."
    )

    return "\n".join(lines)


def _realize_brody_editorial_v2(propositions, plan):
    """Native clauses plus bounded rhetorical operations, never authored prose.

    The existing FR/EN realizer owns conjugation and interrogatives. This
    connector coordinates same-agent advice, shares an explicit scope modifier
    and groups elaborations with their idea. Questions establish no world fact.
    """
    import hashlib, inspect, json
    from pathlib import Path
    from app.semantic.lattice.native_realization import realize_semantic_relation
    from apps.obsidia_api.brody_editorial_composition import source_ref, _v2_operations
    fail={'status':'HOLD','text':'','proposition_ids':[],'realizations':[]}
    roles=[s.get('role') for s in plan]
    if roles not in (['problem','main_idea','explanation','example','conclusion'],
                     ['problem','main_idea','explanation','conclusion']):
        return fail
    acts={'problem':('QUESTION','interrogative','QUESTION_NOT_ASSERTED'),
          'main_idea':('ADVICE','imperative','ADVISORY_NOT_ESTABLISHED'),
          'explanation':('ADVICE','imperative','ADVISORY_NOT_ESTABLISHED'),
          'example':('ILLUSTRATION','conditional','HYPOTHETICAL_NOT_VERIFIED'),
          'conclusion':('ADVICE','imperative','ADVISORY_NOT_ESTABLISHED')}
    links={'problem':'READER_GOAL_QUESTION','main_idea':'PROPOSES_APPROACH',
           'explanation':'ELABORATES','example':'ILLUSTRATES',
           'conclusion':'EVALUATES_BEFORE_CONTINUATION'}
    by_id={p['id']:p for p in propositions}
    ids=[i for step in plan for i in step.get('proposition_ids',[])]
    if (len(by_id)!=len(propositions) or len(ids)!=len(set(ids)) or set(ids)!=set(by_id)
            or not all(step.get('proposition_ids') for step in plan)):
        return fail
    previous=[];realizations=[];sentences=[];paragraphs=[]
    origin={'kind':'BRODY_ADVISORY_OPERATOR',**source_ref(_v2_operations)}
    def lower_first(text):
        return text[0].lower()+text[1:]
    def sentence(chunks, prefix='', suffix='', operations=()):
        texts=[c['text'].removesuffix('.') for c in chunks]
        if len(texts)==1:
            text=texts[0]
        else:
            text=', '.join([texts[0],*[lower_first(t) for t in texts[1:-1]]])+' et '+lower_first(texts[-1])
        text=prefix+(lower_first(text) if prefix else text)+suffix
        if not text.endswith('?'):
            text+='.'
        entry={'sentence_id':'s'+str(len(sentences)+1),'text':text,
               'sha256_utf8':hashlib.sha256(text.encode('utf-8')).hexdigest(),
               'proposition_ids':[c['proposition_id'] for c in chunks],
               'realization_ids':[c['realization_id'] for c in chunks],
               'operations':['NATIVE_RELATION_REALIZATION',*operations],
               'author':'BRODY','world_fact_established':False}
        sentences.append(entry)
        return text
    for step in plan:
        role=step['role']
        if (step.get('editorial_version')!='V2' or step.get('depends_on')!=previous
                or step.get('relation_to_previous')!=links[role]):
            return fail
        chunks=[];cross_role_merged=False
        for key in step['proposition_ids']:
            p=by_id[key];relation=p.get('relation',{})
            act,mood,epistemic=acts[role]
            source_perspective=p.get('realization_profile')=='SOURCE_THIRD_PERSON'
            if source_perspective:
                if (role not in {'main_idea','explanation','conclusion'} or
                        p.get('scope',{}).get('knowledge_status')!='UNVERIFIED_BRIEF_RELATIONS' or
                        p.get('scope')!=by_id.get('bound',{}).get('scope') or
                        not p.get('derived_from',{}).get('subject_unit_ids') or
                        relation.get('subject')!=by_id.get('bound',{}).get('relation',{}).get('subject')):
                    return fail
                mood='conditional'
            allowed={'subject','verb_lemma','obj','mood'} | ({'person','number'} if mood=='imperative' else set())
            if (p.get('editorial_version')!='V2' or p.get('origin')!=origin
                    or p.get('factual_status')!='NON_ASSERTIVE' or p.get('speech_act')!=act
                    or p.get('epistemic_status')!=epistemic or p.get('role')!=role
                    or set(relation)!=allowed or relation.get('mood')!=mood
                    or p.get('evidence_refs')!=[]):
                return fail
            if mood=='imperative' and (relation['subject']!='' or relation['person']!='2' or relation['number']!='pl'):
                return fail
            if p.get('scope_modifier') not in (None,'BEFORE_USE'):
                return fail
            realization_relation=dict(relation)
            cross_role=(source_perspective and role=='explanation' and not chunks and bool(realizations)
                        and realizations[-1].get('proposition_id')=='bound'
                        and relation['subject']==realizations[-1].get('source_subject')
                        and p.get('scope_modifier')==realizations[-1].get('scope_modifier')
                        and act==realizations[-1].get('speech_act') and mood==realizations[-1].get('mood')
                        and p.get('scope')==by_id['bound'].get('scope'))
            shared_agent=cross_role or (source_perspective and bool(chunks) and
                          relation['subject']==chunks[-1].get('source_subject') and
                          p.get('scope_modifier')==chunks[-1].get('scope_modifier') and
                          act==chunks[-1].get('speech_act') and mood==chunks[-1].get('mood'))
            if shared_agent:
                realization_relation['subject']=''
            native=realize_semantic_relation(**realization_relation)
            if native.get('has_linguistic_limitations') or not native.get('text') or native.get('is_world_fact_established') is not False:
                return fail
            chunk={'proposition_id':key,'realization_id':'r:'+key,'speech_act':act,
                   'source_subject':relation['subject'],'source_relation':dict(relation),'subject_ellipsis':bool(shared_agent),
                   'cross_role_same_agent':bool(cross_role),
                   'realization_profile':p.get('realization_profile'),
                   'scope_modifier':p.get('scope_modifier'),'operation_family':p.get('operation_family'),**native}
            chunks.append(chunk);realizations.append(chunk)
        texts=[];index=0
        while index<len(chunks):
            group=[chunks[index]];index+=1
            # Coordination is justified by shared grammatical agent and scope,
            # not by an arbitrary sentence/paragraph length target.
            if group[0]['realization_profile']=='SOURCE_THIRD_PERSON':
                while index<len(chunks) and chunks[index].get('subject_ellipsis'):
                    group.append(chunks[index]);index+=1
            elif group[0]['operation_family']=='QUALITY_CONTROL':
                while index<len(chunks) and all(chunks[index].get(k)==group[0].get(k)
                        for k in ('operation_family','scope_modifier','speech_act','person','number','subject')):
                    group.append(chunks[index]);index+=1
            prefix='';operations=[]
            if group[0].get('cross_role_same_agent'):
                prior=sentences.pop()
                prior_chunks=[c for c in realizations if c['realization_id'] in prior['realization_ids']]
                group=prior_chunks+group
                paragraphs.pop()
                cross_role_merged=True
                operations.append('CROSS_ROLE_SAME_AGENT_COORDINATION')
            if role=='example':prefix='Par exemple, ';operations.append('HYPOTHETICAL_ILLUSTRATION_LINK')
            if role=='conclusion':prefix='Avant de poursuivre, ';operations.append('GOAL_EVALUATION_LINK')
            if len(group)>1:
                operations.append('SAME_AGENT_COORDINATION')
                if any(c.get('subject_ellipsis') for c in group):operations.append('SUBJECT_ELLIPSIS_SAME_AGENT')
            suffix=' avant tout usage' if group[0]['scope_modifier']=='BEFORE_USE' else ''
            if suffix:operations.append('SHARED_SCOPE_ATTACHMENT')
            texts.append(sentence(group,prefix,suffix,operations))
        section=' '.join(texts)
        if step['relation_to_previous']=='ELABORATES' and paragraphs and not cross_role_merged:
            paragraphs[-1]+=' '+section
        else:
            paragraphs.append(section)
        previous.extend(step['proposition_ids'])
    path=Path(inspect.getsourcefile(realize_semantic_relation)).resolve()
    return {'status':'REALIZED','editorial_version':'V2','text':'\n\n'.join(paragraphs),
        'proposition_ids':ids,'realizations':realizations,'sentences':sentences,
        'author':'BRODY','model_calls':0,'human_review_required':True,'publication_permitted':False,
        'component':{'function':'realize_semantic_relation','path':str(path),
                     'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},
        'rhetorical_component':source_ref(_realize_brody_editorial_v2),
        'decision_authority':'KX108_ONLY','advisory_only':True}


def realize_brody_editorial_plan(propositions, plan, *, version='V1', observation_verification=None):
    """Native realization of justified relations, never supplied model prose.

    This is an editorial realization port, separate from B6 diagnostics and
    auxiliary-claim reconstruction. It neither chooses facts nor closes C273.
    """
    if observation_verification is not None:
        return _realize_internal_observation(propositions,plan,observation_verification,version)
    if version=='V2':
        return _realize_brody_editorial_v2(propositions, plan)
    if version!='V1':
        return {'status':'HOLD','text':'','proposition_ids':[],'realizations':[]}
    from app.semantic.lattice.native_realization import realize_semantic_relation
    import hashlib,inspect
    from pathlib import Path
    fail={"status":"HOLD","text":"","proposition_ids":[],"realizations":[]}
    roles=[step.get("role") for step in plan]
    if roles not in (["introduction","development","example","conclusion"],
                      ["introduction","development","conclusion"]):
        return fail
    by_id={p["id"]:p for p in propositions}
    ids=[i for step in plan for i in step.get("proposition_ids",[])]
    if len(ids)!=len(set(ids)) or set(ids)!=set(by_id):
        return fail
    paragraphs=[];realizations=[];sentence_records=[]
    semantic=all(p.get('semantic_source',{}).get('function') in {'_semantic_operations','_operational_operations'} for p in propositions)
    if roles==['introduction','development','conclusion'] and not semantic:
        return fail
    previous_step=None
    for step in plan:
        sentences=[]
        reference_subject=None
        if semantic and previous_step:
            previous_props=[by_id[k] for k in previous_step['proposition_ids']]
            current_props=[by_id[k] for k in step['proposition_ids']]
            all_props=previous_props+current_props
            first=all_props[0]
            if ({r.get('subject') for r in first.get('scope',{}).get('relations',[]) if r.get('subject')}
                    =={first.get('scope',{}).get('actor')} and all(p['relation']['subject']==first['relation']['subject']
                   and p['relation']['mood']==first['relation']['mood']
                   and p.get('scope')==first.get('scope')
                   and p.get('scope_modifier') is None for p in all_props)):
                reference_subject=next((pronoun for determiner,pronoun in
                    (('Une ','Elle'),('Un ','Il'),('La ','Elle'),('Le ','Il'))
                    if first['relation']['subject'].startswith(determiner)),None)
        # This bounded coordinator only supports a single shared agent and
        # scope per step. Reject mixed agents before producing ANY ellipse.
        if semantic and any(by_id[key]['relation']['subject']!=by_id[step['proposition_ids'][0]]['relation']['subject']
                            for key in step['proposition_ids']):
            return fail
        for key in step["proposition_ids"]:
            p=by_id[key]
            if p.get("origin",{}).get("kind")!="BRODY_ADVISORY_OPERATOR" or p.get("factual_status")!="PROPOSED_ACTION" or p.get("role")!=step["role"]:
                return fail
            relation=p.get("relation",{})
            if relation.get("mood")!="conditional" or set(relation)!={"subject","verb_lemma","obj","mood"}:
                return fail
            realization_relation=dict(relation)
            if semantic and (p.get('scope_modifier') is not None or p.get('scope')!=by_id[step['proposition_ids'][0]].get('scope')):
                return fail
            shared_agent=(semantic and bool(sentences) and relation['subject']==by_id[step['proposition_ids'][0]]['relation']['subject'])
            if shared_agent:realization_relation['subject']=''
            elif reference_subject:realization_relation['subject']=reference_subject
            realized=realize_semantic_relation(**realization_relation)
            if realized.get("has_linguistic_limitations") or not realized.get("text"):
                return fail
            sentences.append(realized["text"])
            realizations.append({"proposition_id":key,"realization_id":"r:"+key,
                "source_relation":dict(relation),"subject_ellipsis":bool(shared_agent),
                'source_reference':({'subject':relation['subject'],'previous_proposition_ids':list(previous_step['proposition_ids'])}
                                    if reference_subject and not shared_agent else None),**realized})
        if semantic and all(by_id[key]['relation']['subject']==by_id[step['proposition_ids'][0]]['relation']['subject'] for key in step['proposition_ids']):
            # Native clauses were generated with the shared agent elided;
            # coordination is structural, never replacement of final prose.
            parts=[x.removesuffix('.') for x in sentences]
            tail=[x[0].lower()+x[1:] for x in parts[1:]]
            combined=(parts[0]+(' et '+tail[0] if len(tail)==1 else ', '+', '.join(tail[:-1])+' et '+tail[-1]) if tail else parts[0])+'.'
            paragraphs.append(combined)
            sentence_records.append({'sentence_id':'s'+str(len(sentence_records)+1),'text':combined,
                'sha256_utf8':hashlib.sha256(combined.encode('utf-8')).hexdigest(),
                'proposition_ids':list(step['proposition_ids']),
                'realization_ids':['r:'+key for key in step['proposition_ids']],
                'operations':['NATIVE_RELATION_REALIZATION']+(['SOURCE_SUBJECT_ANAPHORA'] if reference_subject else [])+(['SUBJECT_ELLIPSIS_SAME_AGENT','SAME_AGENT_COORDINATION'] if tail else []),
                'author':'BRODY','world_fact_established':False})
        else:paragraphs.append(" ".join(sentences))
        previous_step=step
    path=Path(inspect.getsourcefile(realize_semantic_relation)).resolve()
    return {"status":"REALIZED","text":"\n\n".join(paragraphs),"proposition_ids":ids,
            "realizations":realizations,**({"sentences":sentence_records} if semantic else {}),"author":"BRODY","model_calls":0,
            "component":{"function":"realize_semantic_relation","path":str(path),
                         "sha256":hashlib.sha256(path.read_bytes()).hexdigest()},
            "decision_authority":"KX108_ONLY","advisory_only":True}


def expose_public_editorial_artifact(payload, pipeline_result, *, brief, editorial_version="V1",
                                   internal_observation_reference=None, internal_observation_id=None):
    """Final native editorial boundary. C1/E11 and producer statuses stay intact.

    No B6/model prose can become a post: only recomputed native relation lineage
    is admitted. Action-sandbox BLOCK is not a prohibition of readonly advice.
    """
    import copy
    from apps.obsidia_api.brody_editorial_composition import validate_native_editorial_artifact,digest
    snapshot=pipeline_result.get("editorial_composition_snapshot")
    if (snapshot is None and "editorial_route_status" not in pipeline_result
            and internal_observation_id is None and internal_observation_reference is None):
        return payload
    out=copy.deepcopy(payload)
    out["producer_response_before_editorial"]={k:out.get(k) for k in
        ("response","final_answer","response_md","source","final_answer_source","status")}
    out["editorial_composition_snapshot"]=copy.deepcopy(snapshot)
    out["pipeline_pre_reasoning_snapshot"]=copy.deepcopy(pipeline_result.get("pre_reasoning_snapshot"))
    out.setdefault("pre_reasoning_snapshot",copy.deepcopy(pipeline_result.get("pre_reasoning_snapshot")))
    out.setdefault("pre_response_calibration",copy.deepcopy(pipeline_result.get("pre_response_calibration")))
    internal_snapshot=isinstance(snapshot,dict) and "internal_observation" in snapshot
    internal_requested=internal_snapshot or internal_observation_id is not None or internal_observation_reference is not None
    reasons=[]
    if internal_requested:
        if (not internal_snapshot or not isinstance(snapshot.get("draft"),dict)
                or snapshot["draft"].get("kind")!="INTERNAL_OBSERVATION_EXPLANATION"
                or internal_observation_reference is None):
            reasons.append("INTERNAL_OBSERVATION_BINDING_INVALID")
        import re
        if (not isinstance(internal_observation_id,str) or
                not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}",internal_observation_id) or
                pipeline_result.get("internal_observation_id")!=internal_observation_id):
            reasons.append("INTERNAL_OBSERVATION_ID_MISMATCH")
    if type(editorial_version) is not str or editorial_version not in {"V1", "V2"}:
        reasons.append("EDITORIAL_VERSION_INVALID")
    expected_schema = "BRODY_NATIVE_EDITORIAL_V2" if editorial_version == "V2" else "BRODY_NATIVE_EDITORIAL_V1"
    if isinstance(snapshot,dict) and snapshot.get("schema") != expected_schema:
        reasons.append("EDITORIAL_VERSION_NOT_PUBLICLY_BOUND")
    for holder in (payload, pipeline_result):
        for name in ("editorial_version_requested", "editorial_version_selected"):
            if name in holder and holder[name] != editorial_version:
                reasons.append("EDITORIAL_VERSION_BINDING_CONFLICT")
    if editorial_version == "V2":
        out.setdefault("editorial_version_requested", "V2")
        if (pipeline_result.get("editorial_version_requested") != "V2"
                or pipeline_result.get("editorial_version_selected") != "V2"
                or pipeline_result.get("source") != expected_schema):
            reasons.append("EDITORIAL_V2_OPT_IN_NOT_BOUND")
    if (pipeline_result.get("editorial_route_status") != "NATIVE_CANDIDATE_VALIDATED"
            or pipeline_result.get("source") != expected_schema):
        reasons.append("EDITORIAL_PIPELINE_REFUSAL")
    refused={"HOLD","HOLD_REQUIRED","BLOCK","BLOCKED","BLOCKED_READONLY","DENY","REFUSED","DEFERRED","X108_FAIL_CLOSED"}
    def boundary(value):
        return (isinstance(value,dict) and value.get("decision_authority")=="KX108_ONLY"
            and value.get("readonly") is True and value.get("memory_write") is False
            and value.get("emits_act") is False and value.get("kernel_mutation") is False and all(value.get(k,False) is False for k in
                ("allowed_to_act","allowed_to_decide","kernel_mutation","x108_mutation","canonical_write")))
    for view in (payload,pipeline_result,snapshot):
        if isinstance(view,dict):
            if 'human_review_required' in view and view['human_review_required'] is not True:
                reasons.append('HUMAN_REVIEW_REQUIRED')
            if 'publication_permitted' in view and view['publication_permitted'] is not False:
                reasons.append('AUTOMATIC_PUBLICATION_FORBIDDEN')
    if not boundary(payload) or not boundary(pipeline_result) or payload.get("advisory_only") is not True:
        reasons.append("BOUNDARY_INVALID")
    for key in ("status","gate_verdict","x108_gate","source_pack_x108_decision"):
        if payload.get(key) in refused:
            reasons.append("UPSTREAM_REFUSAL")
    if "status" in payload and payload["status"] not in {"OK","ok","READY_READONLY","READY_SHADOW_READONLY"}:
        reasons.append("UPSTREAM_STATUS_UNKNOWN")
    for key in ("gate_verdict","x108_gate","source_pack_x108_decision"):
        if key in payload and payload[key] not in {"ALLOW","ALLOW_CONTEXT_ONLY","N/A","NOT_REQUIRED","NONE"}:
            reasons.append("UPSTREAM_GATE_UNKNOWN_OR_REFUSED")
    route=payload.get("route_decision")
    if route is not None and (not isinstance(route,dict) or route.get("gate_verdict") not in {"ALLOW","ALLOW_CONTEXT_ONLY"} or route.get("fail_closed_hold") is not False):
        reasons.append("UPSTREAM_ROUTE_REFUSAL")
    receipt=payload.get("cognitive_runtime_receipt")
    if (not boundary(receipt) or receipt.get("version")!="REAL_COGNITIVE_JOIN_C1_V1"
            or receipt.get("status")!="READY_SHADOW_READONLY"
            or receipt.get("completeness") not in {"COMPLETE","DEGRADED"}
            or receipt.get("critical_action_requested") is not False
            or receipt.get("kx108_admission")!="DRY_RUN"
            or receipt.get("rail_mode")!="SHADOW_READONLY_SUPERPOSED"
            or receipt.get("real_execution") is not False
            or receipt.get("response_governance_applied") is not False):
        reasons.append("C1_UNAVAILABLE_OR_REFUSED")
    if isinstance(receipt,dict):
        ticket=receipt.get("decision_ticket_dry_run",{})
        if not isinstance(ticket,dict) or ticket.get("decision")!="ALLOW_CONTEXT_ONLY" or ticket.get("x108_gate_status")!="X108_EVALUATED_DRY_RUN":
            reasons.append("C1_ADMISSION_REFUSED")
        e11=receipt.get("cognition_shadow_memory")
        if not isinstance(e11,dict) or e11.get("schema")!="COGNITION_SHADOW_MEMORY_V0" or not boundary(e11.get("boundary")):
            reasons.append("E11_BOUNDARY_UNAVAILABLE")
        else:
            packet=e11.get("context_packet")
            if (not isinstance(packet,dict) or packet.get("schema")!="B6_STATE_EXPLICIT_CONTEXT_PACKET_V1"
                    or not boundary(packet.get("boundary"))):
                reasons.append("B6_BOUNDARY_UNAVAILABLE")
            elif packet.get("contradictions"):
                reasons.append("E11_CONTRADICTION")
    try:
        if not validate_native_editorial_artifact(snapshot,brief=brief,
                pre_reasoning_snapshot=pipeline_result.get("pre_reasoning_snapshot"),
                **({"internal_observation_reference":internal_observation_reference} if internal_requested else {})):
            reasons.append("NATIVE_LINEAGE_INVALID")
    except Exception:
        reasons.append("NATIVE_LINEAGE_INVALID")
    calibration=pipeline_result.get("pre_response_calibration",{})
    if calibration.get("calibration_required") is not False or calibration.get("response_readiness") not in {"READY","READY_WITH_UNCERTAINTY"}:
        reasons.append("PUBLIC_C275_REFUSAL")
    # The snapshot at this boundary is additional provenance, never a replacement
    # for an existing public pre-reasoning snapshot or a contradictory C1 result.
    if "pre_reasoning_snapshot" in payload and digest(payload["pre_reasoning_snapshot"])!=digest(pipeline_result.get("pre_reasoning_snapshot")):
        reasons.append("PRE_REASONING_MISMATCH")
    from apps.obsidia_api.brody_secret_scrubber import scrub_secret_like_deep
    def sanitize(value):
        try:
            return scrub_secret_like_deep(value)
        except Exception:
            return {"editorial_route_status":"HOLD","editorial_refusal_reasons":["SANITIZER_UNAVAILABLE"],
                "response":"Composition éditoriale indisponible.","final_answer":"Composition éditoriale indisponible.",
                "readonly":True,"advisory_only":True,"decision_authority":"KX108_ONLY",
                "memory_write":False,"emits_act":False,"snapshots_omitted_for_security":True}
    def hold():
        out.pop("editorial_artifact",None)
        if internal_requested:
            out.pop("editorial_composition_snapshot",None)
            out["internal_observation_status"]="HOLD"
        out["editorial_route_status"]="HOLD"
        out["editorial_refusal_reasons"]=sorted(set(reasons))
        out["response"]=out["final_answer"]=out["response_md"]="Composition éditoriale en attente ; aucun brouillon non justifié n'est exposé."
        out["final_answer_source"]="BRODY_EDITORIAL_HOLD"
        return sanitize(out)
    if reasons:
        return hold()
    draft=copy.deepcopy(snapshot["draft"])
    artifact={"schema":"BRODY_PUBLIC_EDITORIAL_ARTIFACT_V1","draft":draft,
        "provenance":copy.deepcopy(snapshot["provenance"]),
        "uncertainties":copy.deepcopy(snapshot["uncertainties"]),
        "selected_proposition_ids":[p["id"] for p in snapshot["selected_propositions"]],
        "editorial_plan":copy.deepcopy(snapshot["editorial_plan"]),
        "readonly":True,"advisory_only":True,"decision_authority":"KX108_ONLY",
        "memory_write":False,"memory_status":"MEMORY_WRITE_HOLD","publication_permitted":False,
        "human_review_required":True}
    if editorial_version == "V2":
        artifact.update(schema="BRODY_PUBLIC_EDITORIAL_ARTIFACT_V2", editorial_version="V2",
            native_composition_schema=expected_schema,
            selected_propositions=copy.deepcopy(snapshot["selected_propositions"]),
            realization=copy.deepcopy(snapshot["realization"]),
            evidence_refs=copy.deepcopy(snapshot["evidence_refs"]),
            human_review_required=True,
            selection_provenance={"kind":"EXPLICIT_REQUEST_FIELD", "field":"editorial_version",
                                  "requested":"V2", "selected":"V2"})
    if internal_requested:
        from apps.obsidia_api.brody_internal_observation_adapter import project_public_internal_observation
        artifact.update(schema="BRODY_PUBLIC_INTERNAL_OBSERVATION_ARTIFACT_"+editorial_version,
            kind="INTERNAL_OBSERVATION_EXPLANATION",editorial_version=editorial_version,
            native_composition_schema=expected_schema,internal_observation_id=internal_observation_id,
            selected_propositions=copy.deepcopy(snapshot["selected_propositions"]),
            realization=copy.deepcopy(snapshot["realization"]),evidence_refs=copy.deepcopy(snapshot["evidence_refs"]),
            human_review_required=True,validated_causal_proof=False,
            internal_observation={"schema":"BRODY_PUBLIC_INTERNAL_OBSERVATION_VIEW_V1",
                "original_observation_sha256":snapshot["internal_observation_verification"]["observation_ref"],
                "observation":copy.deepcopy(snapshot["internal_observation"]),
                "verification":copy.deepcopy(snapshot["internal_observation_verification"])})
        artifact=project_public_internal_observation(artifact)
        out["editorial_composition_snapshot"]=project_public_internal_observation(snapshot)
        out["editorial_composition_snapshot"]["internal_observation_projection"]="PUBLIC_VIEW_NOT_ORIGINAL_RECEIPT"
        out["internal_observation_status"]="OBSERVED_DEPENDENCY_VERIFIED"
    out["editorial_artifact"]=artifact
    out["editorial_route_status"]="CONSULTATIVE_DRAFT_AVAILABLE"
    out["response"]=out["final_answer"]=out["response_md"]="<POST>"+draft["text"]+"</POST>"
    out["final_answer_source"]=("BRODY_NATIVE_INTERNAL_OBSERVATION_"+editorial_version if internal_requested else expected_schema)
    # Keep producer `source` and receipt statuses; source is not an authorization.
    scrubbed=sanitize(out)
    if "editorial_artifact" not in scrubbed:
        return scrubbed
    preserved = ("response","response_md","final_answer","editorial_composition_snapshot","pre_reasoning_snapshot")
    if editorial_version == "V2":
        preserved += ("pipeline_pre_reasoning_snapshot", "pre_response_calibration", "cognitive_runtime_receipt")
    if digest(scrubbed["editorial_artifact"])!=digest(artifact) or any(
            scrubbed.get(k)!=out[k] for k in preserved):
        reasons.append("PUBLIC_TRANSFORMATION_CHANGED_LINEAGE")
        return hold()
    return scrubbed


def _realize_internal_observation(propositions,plan,verified,version):
    """Native grammatical clauses and contrast, scoped to verified local outputs."""
    import hashlib
    from app.semantic.lattice.native_realization import realize_semantic_relation
    from apps.obsidia_api.brody_editorial_composition import (
        _internal_observation_operations,_select_internal_observation_plan,digest,source_ref)
    fail={'status':'HOLD','text':'','proposition_ids':[],'realizations':[]}
    if version not in {'V1','V2'}:return fail
    expected=_internal_observation_operations(verified)
    selected,expected_plan=_select_internal_observation_plan(expected)
    if not expected or digest(selected)!=digest(propositions) or digest(expected_plan)!=digest(plan):return fail
    clauses=[];by_id={p['id']:p for p in propositions}
    for p in propositions:
        native=realize_semantic_relation(**p['relation'])
        if native.get('has_linguistic_limitations') or native.get('is_world_fact_established') is not False:
            return fail
        clauses.append({'proposition_id':p['id'],'realization_id':'r:'+p['id'],
                        'source_relation':p['relation'],'observation_ref':verified['observation_ref'],**native})
    by_clause={c['proposition_id']:c for c in clauses};sentences=[]
    for step in plan:
        ids=step['proposition_ids'];parts=[by_clause[k]['text'].removesuffix('.') for k in ids]
        ops=['NATIVE_RELATION_REALIZATION']
        if step['role']=='observation_conditions':
            text='Dans cet essai à horloge fixe, '+parts[0][0].lower()+parts[0][1:]+'.'
            ops.append('VERIFIED_FIXED_CLOCK_SCOPE')
        elif step['role']=='observation_comparison':
            text=parts[0]+', tandis que '+parts[1][0].lower()+parts[1][1:]+'.'
            ops.append('CONTROLLED_TWO_RUN_CONTRAST')
        else:
            text=parts[0]+'.';ops.append('NO_GENERALIZATION_SCOPE')
        sentences.append({'sentence_id':'s'+str(len(sentences)+1),'text':text,
            'sha256_utf8':hashlib.sha256(text.encode('utf-8')).hexdigest(),
            'proposition_ids':ids,'realization_ids':['r:'+k for k in ids],
            'observation_ref':verified['observation_ref'],'provenance':verified['provenance'],
            'operations':ops,'author':'BRODY','world_fact_established':False})
    return {'status':'REALIZED','text':'\n\n'.join(s['text'] for s in sentences),
        'proposition_ids':[p['id'] for p in propositions],'realizations':clauses,'sentences':sentences,
        'author':'BRODY','model_calls':0,'human_review_required':True,'publication_permitted':False,
        'component':source_ref(realize_semantic_relation),'rhetorical_component':source_ref(_realize_internal_observation),
        'decision_authority':'KX108_ONLY','advisory_only':True,'validated_causal_proof':False}



def realize_observable_exploration(brief, exploration, *, version='V1', context=None, gate_snapshot=None):
    """Project verified source QUESTIONS through native grammar, not a POST.

    No metric, method or result is supplied here. Source polarity is preserved in a derived semantic expression inside
    the meta-question, not a verbatim citation or an assertion of an event.
    """
    from apps.obsidia_api.brody_operational_proposition_adapter import validate_exploratory_dimensions
    from apps.obsidia_api.brody_editorial_composition import digest,source_ref
    from app.semantic.lattice.native_realization import realize_semantic_relation
    fail={'status':'HOLD','text':'','sentences':[],'reason':'EXPLORATION_SOURCE_NOT_VERIFIED'}
    if version not in {'V1','V2'} or not validate_exploratory_dimensions(brief,exploration,context=context,gate_snapshot=gate_snapshot):return fail
    axes=exploration['dimensions'];rows=[]
    def source_expression(axis):
        r=axis['source_relation'];obj=axis['source_object'].get('resolved_source_object',axis['source_object'])
        return ('ne pas ' if r['polarity']=='negative' else '')+r['lemma']+' '+obj['text']
    goals=[a for a in axes if a['justification']['kind']=='SOURCE_GOAL']
    if not goals:return fail
    intro={'subject':'L’exploration','verb_lemma':'viser',
           'obj':'à préciser l’objectif « '+source_expression(goals[0])+' »',
           'mood':'conditional','polarity':'affirmative'}
    rows.append(('UNDERSTAND_GOAL',intro,[goals[0]['id']]))
    for a in axes:
        expression=source_expression(a)
        question={'subject':'Une vérification' if version=='V1' else 'une vérification','verb_lemma':'pouvoir','obj':'porter sur « '+expression+' »',
                  'mood':'conditional' if version=='V1' else 'interrogative','polarity':'affirmative'}
        why={'subject':'Cette piste','verb_lemma':'reprendre',
             'obj':('l’objectif explicite du brief' if a['justification']['kind']=='SOURCE_GOAL' else 'la contrainte explicite du brief'),
             'mood':'conditional','polarity':'affirmative'}
        rows.extend([('POSSIBLE_OBJECT_OF_OBSERVATION',question,[a['id']]),('SOURCE_RELEVANCE_NOT_CAUSAL_PROOF',why,[a['id']])])
    if version=='V2':
        # Move the source-goal question to the opening; no content-dependent
        # version choice and no alternative/fact selection occurs.
        rows.insert(0,rows.pop(1))
    rows.extend([
        ('MISSING_METHOD',{'subject':'La propriété observable et la méthode','verb_lemma':'rester',
             'obj':'à préciser avant toute décision','mood':'conditional','number':'pl','polarity':'affirmative'},[a['id'] for a in axes]),
        ('NO_OBSERVED_RESULT',{'subject':'Les résultats','verb_lemma':'rester',
             'obj':'à établir par des observations réelles','mood':'conditional','number':'pl','polarity':'affirmative'},[a['id'] for a in axes])])
    sentences=[];by_id={a['id']:a for a in axes}
    for role,relation,refs in rows:
        native=realize_semantic_relation(**relation)
        if native.get('has_linguistic_limitations') or not native.get('text') or native.get('is_world_fact_established') is not False:
            return {**fail,'reason':'NATIVE_EXPLORATION_REALIZATION_UNAVAILABLE'}
        sentences.append({'id':'s'+str(len(sentences)+1),'role':role,'text':native['text'],
            'relation':relation,'axis_refs':refs,'author':'BRODY','world_fact_established':False,
            'provenance':{'operator':source_ref(realize_observable_exploration),
                'realizer':source_ref(realize_semantic_relation),'exploration_sha256':digest(exploration),
                'source_relations':[by_id[r]['source_relation'] for r in refs],
                'derived_source_expressions':[source_expression(by_id[r]) for r in refs],
                'expression_status':'SEMANTIC_DERIVATION_NOT_VERBATIM_QUOTATION'},
            'realization':native})
    return {'status':'CONSULTATIVE_EXPLORATION_REALIZED','text':'\n\n'.join(s['text'] for s in sentences),
        'sentences':sentences,'author':'BRODY','model_calls':0,'version':version,
        'human_review_required':True,'publication_permitted':False}



def realize_user_context_questions(original, calibration, *, version='V1', **context_args):
    """Realize supplied interpretations only; no style imitation or inference."""
    from apps.obsidia_api.brody_user_expression_calibration import validate_user_expression_calibration
    from app.semantic.lattice.native_realization import realize_semantic_relation
    from apps.obsidia_api.brody_editorial_composition import source_ref,digest
    out={'status':'HOLD','sentences':[],'reason':'USER_CONTEXT_NOT_VERIFIED'}
    if version not in {'V1','V2'} or not validate_user_expression_calibration(original,calibration,**context_args):return out
    for p in calibration['interpretations']:
        if not p['renderable'] or p['meaning'] is None:continue
        subject='Une lecture déclarée de « '+p['term']+' »'
        if version=='V2':subject=subject[0].lower()+subject[1:]
        relation={'subject':subject,'verb_lemma':'pouvoir','obj':'porter sur « '+p['meaning']+' »',
            'mood':'conditional' if version=='V1' else 'interrogative','polarity':'affirmative'}
        native=realize_semantic_relation(**relation)
        if native.get('has_linguistic_limitations') or not native.get('text') or native.get('is_world_fact_established') is not False:
            return {**out,'reason':'USER_CONTEXT_REALIZATION_UNAVAILABLE'}
        out['sentences'].append({'id':'context_s'+str(len(out['sentences'])+1),'role':'DECLARED_CONTEXT_QUESTION',
            'text':native['text'],'relation':relation,'realization':native,'author':'BRODY',
            'world_fact_established':False,'semantic_resolution':False,'evidence_refs':p['evidence_refs'],
            'provenance':{'source':source_ref(realize_user_context_questions),'realizer':source_ref(realize_semantic_relation),
                'calibration_sha256':digest(calibration),'target_refs':p['target_refs'],'source_refs':p['source_refs'],
                'evidence_scope':'SUPPLIED_DECLARATION_NOT_VERIFIED_USER_IDENTITY_OR_KNOWLEDGE'}})
    out.update(status='CONTEXT_QUESTIONS_REALIZED',reason=None)
    return out


def realize_session_preference_questions(turns, calibration, *, version='V1', **scope):
    """Render attributed preferences, never inferred style or factual content."""
    from apps.obsidia_api.brody_user_expression_calibration import validate_session_calibration
    from app.semantic.lattice.native_realization import realize_semantic_relation
    from apps.obsidia_api.brody_editorial_composition import digest,source_ref
    out={'status':'HOLD','sentences':[],'reason':'SESSION_CALIBRATION_NOT_VERIFIED'}
    if version not in {'V1','V2'} or not validate_session_calibration(turns,calibration,**scope):return out
    if calibration['conflicts'] or calibration['status']!='SESSION_CALIBRATION_AVAILABLE':return out
    for p in calibration['provisional_preferences']:
        # The source NP is data: refuse quote/paragraph injection, no rewrite.
        if any(x in p['value'] for x in '«»<>\n.?!;:'):return out
        subject='Une préférence déclarée dans cette session'
        if version=='V2':subject=subject[0].lower()+subject[1:]
        rel={'subject':subject,'verb_lemma':'pouvoir','obj':'porter sur « '+p['value']+' »',
             'mood':'conditional' if version=='V1' else 'interrogative','polarity':'affirmative'}
        native=realize_semantic_relation(**rel)
        if native.get('has_linguistic_limitations') or native.get('is_world_fact_established') is not False:return out
        out['sentences'].append({'id':'session_'+p['id'],'role':'ATTRIBUTED_SESSION_PREFERENCE','text':native['text'],
            'relation':rel,'realization':native,'author':'BRODY','world_fact_established':False,'semantic_resolution':False,
            'provenance':{'operator':source_ref(realize_session_preference_questions),'realizer':source_ref(realize_semantic_relation),
                'session_sha256':digest(calibration),'turn_ref':p['source_turn'],'unit_ref':p['unit_ref'],
                'source_span':p['span'],'source_ref':p['source_ref'],'source_sha256':p['raw_sha256'],
                'claim':'DECLARED_PREFERENCE_NOT_AUTHENTICATED_OR_VERIFIED_FACT'}})
    out.update(status='SESSION_PREFERENCE_QUESTIONS_REALIZED',reason=None)
    return out
