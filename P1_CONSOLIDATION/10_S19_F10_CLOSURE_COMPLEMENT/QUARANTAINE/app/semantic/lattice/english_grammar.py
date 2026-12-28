"""Bounded English structural grammar analysis using English-only evidence.

This module is the English branch of the existing native language parser. The
current French parser has French-specific segmentation and lexical assumptions;
dispatch is explicit so English rows can never be treated as French readings.
This subset describes syntax and morphology only, not world facts or decisions.
"""
from __future__ import annotations

import hashlib
import re

from app.semantic.lattice.primitives import UtteranceFrame

_TOKEN = re.compile(r"[^\W\d_]+n't|[^\W_]+'|[^\W_]+|[?!.,;:]", re.UNICODE)
_SUBJECTS = {
    "i": ("1", "sg"), "we": ("1", "pl"), "you": ("2", None),
    "he": ("3", "sg"), "she": ("3", "sg"), "it": ("3", "sg"),
    "they": ("3", "pl"),
}
_BE = {
    "am": {("1", "sg")}, "is": {("3", "sg")},
    "are": {("2", "sg"), ("1", "pl"), ("2", "pl"), ("3", "pl")},
    "was": {("1", "sg"), ("3", "sg")},
    "were": {("2", "sg"), ("1", "pl"), ("2", "pl"), ("3", "pl")},
}
_HAVE = {
    "have": {("1", "sg"), ("2", "sg"), ("1", "pl"), ("2", "pl"), ("3", "pl")},
    "has": {("3", "sg")},
}
_DO = {
    "do": {("1", "sg"), ("2", "sg"), ("1", "pl"), ("2", "pl"), ("3", "pl")},
    "does": {("3", "sg")},
}
_CONTRACTIONS = {
    "don't": ("do", "do", True), "doesn't": ("do", "does", True),
    "didn't": ("do", "did", True), "isn't": ("be", "is", True),
    "aren't": ("be", "are", True), "wasn't": ("be", "was", True),
    "weren't": ("be", "were", True), "haven't": ("have", "have", True),
    "hasn't": ("have", "has", True), "hadn't": ("have", "had", True),
}


def _lookup(word: str, language: str):
    from app.semantic.lattice.lexical_corpus import lookup_surface_form
    return lookup_surface_form(word, lang=language)


def parse_english_utterance(raw: str) -> UtteranceFrame:
    from periphery.language.lexical_corpus import corpus_identity

    identity = corpus_identity()
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if identity.get("status") != "READY":
        return UtteranceFrame(raw=raw, normalized=raw,
            missing=("english_lexical_corpus_unavailable",),
            structural_analysis={"schema": "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1",
                "original": raw, "language": "en", "status": "HOLD", "tokens": [],
                "groups": [], "dependencies": [], "agreements": [],
                "unresolved": [{"kind": "RESOURCE_UNAVAILABLE", "resource": "english_lexical_corpus"}],
                "provenance": {"language_selection": "explicit_caller_argument",
                    "source_sha256": digest, "corpus_identity": identity},
                "authority": "KX108_ONLY", "verified_fact": False})

    lowered = "".join("'" if c in "’‘ʼ`´" else c.lower() for c in raw)
    matches = list(_TOKEN.finditer(lowered))
    words = [m.group() for m in matches]
    rows_by_word = {word: _lookup(word, "en") for word in set(words)}
    tokens = []
    for i, (match, word) in enumerate(zip(matches, words), 1):
        rows = rows_by_word[word]
        positions = {r.pos.lower() for r in rows}
        if word in _SUBJECTS:
            positions.add("pronoun")
        if word in _CONTRACTIONS or word in _BE or word in _HAVE or word in _DO:
            positions.add("auxiliary")
        if word == "not":
            positions.add("negation")
        selected = ("PRONOUN" if word in _SUBJECTS else
                    "AUXILIARY" if "auxiliary" in positions else
                    "NEGATION" if word == "not" else
                    "ADJECTIVE" if "adj" in positions else "UNKNOWN")
        tokens.append({"id": f"t{i}", "raw": raw[match.start():match.end()],
            "normalized": word, "span": [match.start(), match.end()],
            "nature_candidates": sorted(positions or {"UNKNOWN"}), "selected_nature": selected,
            "functions": [], "lexical_status": "ATTESTED" if rows else
                "CLOSED_CLASS" if word in (set(_SUBJECTS) | {"not", ".", "!", "?", ","}) else "UNATTESTED",
            "nature_analyses": [r.to_dict() | {"verified_fact": False} for r in rows],
            "morphological_alternatives": [{"lemma": r.lemma, "pos": r.pos,
                "mood": r.mood, "tense": r.tense, "person": r.person,
                "number": r.number, "source_id": r.source_id} for r in rows]})

    content_indices = [i for i, word in enumerate(words) if word not in {".", "!", "?", ",", ";", ":"}]
    subj_i = next((i for i in content_indices if words[i] in _SUBJECTS), None)
    if subj_i is None:
        return UtteranceFrame(raw=raw, normalized=" ".join(words),
            missing=("english_subject_not_recognized",),
            structural_analysis={"schema": "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1",
                "original": raw, "language": "en", "status": "PARTIAL", "tokens": tokens,
                "groups": [], "dependencies": [], "agreements": [],
                "unresolved": [{"kind": "SUBJECT_UNRESOLVED"}],
                "provenance": {"language_selection": "explicit_caller_argument",
                    "source_sha256": digest, "corpus_identity": identity},
                "authority": "KX108_ONLY", "verified_fact": False})

    subject = words[subj_i]
    expected = _SUBJECTS[subject]
    tail = words[subj_i + 1:]
    aux_i = next((i for i, w in enumerate(tail) if w in _BE or w in _HAVE or w in _DO
                  or w in _CONTRACTIONS), None)
    chain = None
    agreement = "UNKNOWN"
    if aux_i is not None:
        surface = tail[aux_i]
        contracted = _CONTRACTIONS.get(surface)
        if contracted:
            family, finite_surface, negated = contracted
        else:
            family = "be" if surface in _BE else "have" if surface in _HAVE else "do" if surface in _DO else ""
            finite_surface, negated = surface, False
        paradigms = {"be": _BE, "have": _HAVE, "do": _DO}
        observed = paradigms.get(family, {}).get(finite_surface, set())
        if finite_surface in {"did", "had"}:
            observed = {(p, n) for p in ("1", "2", "3") for n in ("sg", "pl")}
        if expected[1] is not None and observed:
            agreement = "COMPATIBLE" if expected in observed else "INCOMPATIBLE"

        remainder = tail[aux_i + 1:]
        negated = negated or "not" in remainder
        aux_span = tokens[subj_i + 1 + aux_i]["span"]
        if family == "be":
            attr = next((w for w in reversed(remainder) if w not in {"not", ".", "!", "?", ","}), None)
            attr_rows = _lookup(attr, "en") if attr else ()
            if attr and any(r.pos.lower() in {"adj", "adjective"} for r in attr_rows):
                chain = {"finite_auxiliary": {"surface": surface, "lemma": "be", "span": aux_span},
                    "lexical_part": {"surface": attr, "lemma": attr, "form": "adjective"},
                    "aspect": "COPULAR", "tense": "PAST" if finite_surface in {"was", "were"} else "PRESENT"}
        elif family == "do":
            lexical = next((w for w in remainder if w != "not"), None)
            lexical_rows = _lookup(lexical, "en") if lexical else ()
            if lexical and any(r.pos.lower() == "verb" and r.mood == "infinitive" for r in lexical_rows):
                chain = {"finite_auxiliary": {"surface": surface, "lemma": "do", "span": aux_span},
                    "lexical_part": {"surface": lexical, "lemma": lexical, "form": "base"},
                    "aspect": "SIMPLE", "tense": "PAST" if finite_surface == "did" else "PRESENT"}
        elif family == "have" and remainder[:1] == ["been"] and len(remainder) > 1:
            lexical = remainder[1]
            lexical_rows = _lookup(lexical, "en")
            lemmas = {r.lemma for r in lexical_rows if r.pos.lower() == "verb"
                      and r.mood == "participle" and r.tense == "present"}
            if lemmas:
                chain = {"finite_auxiliary": {"surface": surface, "lemma": "have", "span": aux_span},
                    "middle_auxiliary": {"surface": "been", "lemma": "be", "form": "past_participle"},
                    "lexical_part": {"surface": lexical, "lemma": next(iter(lemmas)) if len(lemmas) == 1 else None,
                                     "lemma_candidates": sorted(lemmas),
                                     "form": "present_participle"},
                    "aspect": "PERFECT_PROGRESSIVE", "tense": "PRESENT"}

    if chain is not None:
        chain.update(language="en", subject=subject, negative=negated,
            agreement=agreement, source_text=raw, verified_fact=False,
            authority="KX108_ONLY", selected_referent=None)
        aux_surface = chain["finite_auxiliary"]["surface"]
        for token in tokens:
            if token["normalized"] == aux_surface:
                token["selected_nature"] = "AUXILIARY"
                if "FINITE_AUXILIARY" not in token["functions"]:
                    token["functions"].append("FINITE_AUXILIARY")
            if token["normalized"] == chain.get("middle_auxiliary", {}).get("surface"):
                token["selected_nature"] = "AUXILIARY"
                if "AUXILIARY_PARTICIPLE" not in token["functions"]:
                    token["functions"].append("AUXILIARY_PARTICIPLE")
            if token["normalized"] == chain["lexical_part"]["surface"]:
                part_form = chain["lexical_part"]["form"]
                if part_form in {"base", "present_participle"}:
                    token["selected_nature"] = "VERB"
                    token["functions"].append("LEXICAL_PREDICATE" if part_form == "base"
                                               else "LEXICAL_PARTICIPLE")
        for i in range(subj_i + 1, len(tokens)):
            if tokens[i]["normalized"] in _CONTRACTIONS or tokens[i]["normalized"] == "not":
                tokens[i]["functions"].append("NEGATION")
    if chain is None:
        status = "PARTIAL"
        groups = [{"id": "g1", "kind": "UTTERANCE", "span": [0, len(raw)],
                   "raw": raw, "function": "UTTERANCE", "status": "GROUNDED_IN_SOURCE"}]
        dependencies, agreements = [], []
        unresolved = [{"kind": "VERBAL_CHAIN_UNRESOLVED", "source_span": [0, len(raw)]}]
    else:
        status = "STRUCTURALLY_ANALYZED"
        start, end = matches[subj_i].start(), len(raw.rstrip(".!?;:"))
        groups = [{"id": "g1", "kind": "UTTERANCE", "span": [0, len(raw)], "raw": raw,
                   "function": "UTTERANCE", "status": "GROUNDED_IN_SOURCE"},
                  {"id": "g2", "kind": "CLAUSE", "span": [start, end], "raw": raw[start:end],
                   "function": "CLAUSE", "parent": "g1", "status": status},
                  {"id": "g3", "kind": "VERBAL_CHAIN", "span": [start, end], "raw": raw[start:end],
                   "function": "VERBAL_CHAIN", "parent": "g2", "status": status,
                   "verbal_chain": chain}]
        dependencies = [{"relation": "SUBJECT", "head": "g3", "dependent": f"t{subj_i + 1}",
                         "source_rule": "english_written_subject_pronoun"}]
        agreements = [{"kind": "SUBJECT_AUXILIARY", "subject": subject,
            "expected_person": expected[0], "expected_number": expected[1],
            "observed_auxiliary": chain["finite_auxiliary"]["surface"],
            "status": agreement, "verified_fact": False,
            "evidence": "closed_english_auxiliary_paradigm"}]
        unresolved = []
    return UtteranceFrame(raw=raw, normalized=" ".join(words),
        missing=tuple(item["kind"] for item in unresolved),
        structural_analysis={"schema": "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1",
            "original": raw, "language": "en", "status": status, "tokens": tokens,
            "groups": groups, "dependencies": dependencies, "agreements": agreements,
            "unresolved": unresolved, "verbal_chain": chain,
            "provenance": {"language_selection": "explicit_caller_argument",
                "source_sha256": digest, "corpus_identity": identity,
                "analysis_sources": "english_only_corpus_rows_and_closed_auxiliary_paradigm"},
            "authority": "KX108_ONLY", "verified_fact": False,
            "boundary": {"readonly": True, "decision_authority": "KX108_ONLY",
                "memory_write": False, "emits_act": False}})
