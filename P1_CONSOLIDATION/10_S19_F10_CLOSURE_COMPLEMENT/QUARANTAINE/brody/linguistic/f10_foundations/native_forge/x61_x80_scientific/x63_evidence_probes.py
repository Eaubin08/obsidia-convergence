
import hashlib
import json

from brody.linguistic import (
    communication,
    expressive_structures,
)

from brody.linguistic.english_grammar import (
    parse_english_utterance,
)

from brody.linguistic.french_grammar import (
    parse_utterance,
)

from brody.linguistic.lexical_corpus import (
    get_senses_and_synonyms,
)

def parser(lang, text):
    return parse_utterance(text, language="fr") if lang == "fr" else parse_english_utterance(text)

def lexical_multiword_candidates(frame, lang):
    tokens = [t for t in frame.structural_analysis["tokens"]
              if t.get("selected_nature") != "PUNCTUATION"]
    found = []
    for start in range(len(tokens)):
        for stop in range(start + 2, min(start + 8, len(tokens)) + 1):
            seq = tokens[start:stop]
            phrase = frame.raw[seq[0]["span"][0]:seq[-1]["span"][1]]
            if " ".join(phrase.casefold().split()) != " ".join(t["normalized"] for t in seq):
                continue
            senses = get_senses_and_synonyms(phrase.casefold(), lang)
            if senses:
                found.append((phrase, [s.source_id for s in senses]))
    return found

def audit_case(row):
    lang, text, family = row["language"], row["text"], row["family"]
    frame = parser(lang, text)
    tokens = frame.structural_analysis["tokens"]
    base = dict(id=row["id"], family=family, language=lang, series=row["series"],
                x62_full_status="HOLD", x63_full_status="HOLD", text_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())
    if family == "pronouns_coreference":
        projected = communication.project_communication(frame)
        return {**base, "probe": "ISOLATED_REFERENCE_CANDIDATES", "probe_status": "NO_PRIOR_TURN_CONTEXT",
                "mentions": len(projected["mentions"]), "references": len(projected["references"]),
                "open_references": sum(r.get("selected_ref") is None for r in projected["references"]),
                "evidence": ";".join(sorted({r["status"] for r in projected["references"]}))}
    if family == "grammatical_ambiguity":
        ambiguous = [(t["normalized"], len(t.get("nature_analyses", [])))
                     for t in tokens if len(t.get("nature_analyses", [])) > 1]
        return {**base, "probe": "LEXICAL_ALTERNATIVE_PRESERVATION", "probe_status": "PARTIAL_EVIDENCE_ONLY",
                "mentions": len(ambiguous), "references": sum(n for _, n in ambiguous), "open_references": 0,
                "evidence": json.dumps(ambiguous, ensure_ascii=False, separators=(",", ":"))}
    if family == "idioms":
        if lang == "fr":
            projected = expressive_structures.project_expressive_structures(frame)
            candidates = [{"text": e["text"], "sources": sorted({s["source_id"] for s in e["lexical_evidence"]}),
                           "spans": e["spans"], "status": e["status"], "alternatives": e["alternatives"]}
                          for e in projected["expressions"]]
            status = "ATTESTATION_WITH_LITERAL_AND_IDIOMATICITY_UNRESOLVED" if candidates else "NO_ATTESTED_MULTIWORD_MATCH"
        else:
            candidates = [{"text": p, "sources": sorted(set(src))}
                          for p, src in lexical_multiword_candidates(frame, "en")]
            status = "LEXICON_ATTESTATION_ONLY_EN_PROJECTOR_SCHEMA_HOLD"
        return {**base, "probe": "MULTIWORD_LEXICAL_ATTESTATION", "probe_status": status,
                "mentions": len(candidates), "references": 0, "open_references": 0,
                "evidence": json.dumps(candidates, ensure_ascii=False, separators=(",", ":"))}
    if family == "discourse_context":
        projected = communication.project_communication(frame)
        return {**base, "probe": "SINGLE_TURN_COMMUNICATION_STRUCTURE", "probe_status": "MISSING_PRIOR_TURNS_AND_DIALOGUE_STATE",
                "mentions": len(projected["mentions"]), "references": len(projected["references"]),
                "open_references": sum(r.get("selected_ref") is None for r in projected["references"]),
                "evidence": ";".join(s["kind"] for s in projected["contexts"])}
    raise ValueError(f"unsupported family {family}")
