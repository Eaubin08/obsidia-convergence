"""Bounded English structural grammar analysis using English-only evidence.

This module is the English branch of the existing native language parser. The
current French parser has French-specific segmentation and lexical assumptions;
dispatch is explicit so English rows can never be treated as French readings.
This subset describes syntax and morphology only, not world facts or decisions.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import replace

from brody.linguistic.primitives import UtteranceFrame
from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific.x66_clause_scope import coordination_groupings, temporal_host_domains
from brody.linguistic.adverbial_domain import fronted_adverb, is_adverbial_run
from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific.x68_reference_candidates import antecedent_candidates, anchor_voice_alternatives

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
_ALL_PERSON_NUMBER = {(person, number) for person in ("1", "2", "3") for number in ("sg", "pl")}
_MODALS = {"can", "could", "will", "would", "shall", "should", "may", "might", "must"}
_DETERMINERS = {"the", "a", "an", "this", "that", "these", "those"}
_PREPOSITIONS = {"to", "in", "on", "at", "by", "for", "from", "with", "of", "into", "under", "over", "near"}
# Narrow grammar-side evidence for the temporal use of this attested surface;
# the current morphology corpus tags it only as a noun.
_TIME_ADVERBIALS = {"yesterday"}
_NEGATORS = {"not", "never", "don't", "doesn't", "didn't", "isn't", "aren't",
             "wasn't", "weren't", "haven't", "hasn't", "hadn't"}
_CONTRACTIONS = {
    "don't": ("do", "do", True), "doesn't": ("do", "does", True),
    "didn't": ("do", "did", True), "isn't": ("be", "is", True),
    "aren't": ("be", "are", True), "wasn't": ("be", "was", True),
    "weren't": ("be", "were", True), "haven't": ("have", "have", True),
    "hasn't": ("have", "has", True), "hadn't": ("have", "had", True),
}


def _lookup(word: str, language: str):
    from brody.linguistic.lexical_corpus import lookup_surface_form
    return lookup_surface_form(word, lang=language)


def _parse_english_single(raw: str) -> UtteranceFrame:
    from brody.linguistic.lexical_corpus import corpus_identity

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
                "authority": "KX108_ONLY", "verified_fact": False,
                "boundary": {"readonly": True, "decision_authority": "KX108_ONLY",
                             "memory_write": False, "verified_fact": False,
                             "execution_authorized": False, "semantic_resolution": False}})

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
        if word in _DETERMINERS:
            positions.add("determiner")
        if word in _PREPOSITIONS:
            positions.add("preposition")
        if word in _CONTRACTIONS or word in _BE or word in _HAVE or word in _DO \
                or word in _MODALS or word in {"did", "had"}:
            positions.add("auxiliary")
        if word == "not":
            positions.add("negation")
        selected = ("PRONOUN" if word in _SUBJECTS else
                    "AUXILIARY" if "auxiliary" in positions else
                    "DETERMINER" if "determiner" in positions else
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

    punctuation = {".", "!", "?", ",", ";", ":"}
    content_indices = [i for i, word in enumerate(words) if word not in punctuation]
    def nominal_extent(start, preferred_number=None, operator_selects_base=False,
                       inverted_auxiliary=None, allow_ambiguous_number=False, in_subject=False):
        if start >= len(words):
            return None
        # A capitalized unattested source mention is one bounded NP candidate;
        # do not swallow a following determiner into it merely because that
        # determiner has a homographic corpus noun reading (e.g. "Noah a ticket").
        if words[start] not in _DETERMINERS and not rows_by_word.get(words[start]):
            source_name = source_bound_unattested_name_extent(start)
            if source_name is not None:
                return source_name
        # A source NP may contain one or more pre-head modifiers. Scan only
        # within the nominal domain and use the rightmost corpus-supported noun
        # as its head; never extend across a predicate, PP, coordinator or clause
        # boundary. This preserves the full written span (e.g. "the old doors").
        stop_words = (set(_BE) | set(_HAVE) | set(_DO) | set(_MODALS) | set(_PREPOSITIONS)
                      | set(_NEGATORS) | {"did", "had", "and", "but", "when", "because",
                                         "although", "if", "while", "after", "before"})
        noun_candidates = []
        seen_noun = False
        determined_np = words[start] in _DETERMINERS
        for head_i in range(start, len(words)):
            word = words[head_i]
            if word in punctuation or word in stop_words or word in _TIME_ADVERBIALS:
                break
            if head_i > start and seen_noun and word in _DETERMINERS:
                break
            noun_rows = [row for row in rows_by_word.get(word, ())
                         if row.pos.lower() in {"noun", "n"}]
            written_plural_determiner = words[start] in {"these", "those"}
            # An overt plural copula licenses the regular noun analysis of a
            # written -s homograph under the definite article. Require a
            # witnessed surface and its same-lemma singular noun base.
            overt_plural_copula = (words[start] == "the" and head_i + 1 < len(words)
                                  and words[head_i + 1] in {"are", "were"})
            if (not noun_rows and determined_np and (written_plural_determiner or overt_plural_copula or (allow_ambiguous_number and words[start] in {"the", "these", "those"}))
                    and len(word) > 3 and word.endswith("s") and not word.endswith("ss")):
                from brody.linguistic.lexical_corpus import LinguisticAnalysis
                sg_nouns = [r for r in _lookup(word[:-1], "en")
                            if r.pos.lower() in {"noun", "n"} and r.number == "sg"]
                if not written_plural_determiner and not allow_ambiguous_number:
                    witnessed = {r.lemma for r in rows_by_word.get(word, ())
                                 if r.pos.lower() == "verb" and r.mood == "indicative"}
                    sg_nouns = [r for r in sg_nouns if r.lemma in witnessed]
                if sg_nouns and (written_plural_determiner or allow_ambiguous_number or len({r.lemma for r in sg_nouns}) == 1):
                    noun_rows = [LinguisticAnalysis(
                        surface_form=word, lemma=sg_nouns[0].lemma, lang="en",
                        pos="noun", mood="", tense="", person="", number="pl", gender="",
                        morpho_tag="N;PL;REGULAR_FROM_ATTESTED_SG", source_id=sg_nouns[0].source_id,
                    )]
            finite_verb_rows = [row for row in rows_by_word.get(word, ())
                                if row.pos.lower() == "verb"
                                and row.mood in {"indicative", "infinitive"}]
            # A verb/noun homograph can end a subject NP when its verb form
            # agrees with the already observed nominal head ("the children
            # walk", "the guard walks"). A noun immediately licensed by a
            # determiner ("a book") remains eligible as the NP head.
            preceding_determiner = head_i > start and words[head_i - 1] in _DETERMINERS
            preceding_adjective = (head_i > start and any(
                row.pos.lower() in {"adj", "adjective"}
                for row in rows_by_word.get(words[head_i - 1], ())))
            prior_numbers = ({row.number for _, rows in noun_candidates for row in rows
                              if row.number in {"sg", "pl"}})
            verb_can_be_finite = any(
                (row.mood == "indicative" and
                 (not row.number or row.number in prior_numbers))
                or (row.mood == "infinitive" and "pl" in prior_numbers)
                for row in finite_verb_rows)
            noun_reading = bool(noun_rows)
            if (seen_noun and inverted_auxiliary in (set(_BE) | set(_HAVE) | {"had"})
                    and not preceding_determiner
                    and (word == "being" if inverted_auxiliary in _BE else word == "been")
                    and head_i + 1 < len(words)):
                break
            if seen_noun and inverted_auxiliary in _BE and not preceding_determiner:
                postsubject_rows = rows_by_word.get(word, ())
                participle = any(row.pos.lower() == "verb" and row.mood == "participle"
                                 for row in postsubject_rows)
                bare_attribute = (head_i == content_indices[-1] or not noun_reading) and any(
                    row.pos.lower() in {"adj", "adjective"} for row in postsubject_rows)
                if participle or bare_attribute:
                    break
            base_after_operator = (operator_selects_base and head_i > start
                and any(row.mood == "infinitive" for row in finite_verb_rows))
            if (seen_noun and base_after_operator and not preceding_determiner
                    and not preceding_adjective):
                break
            has_later_verb = any(
                words[k] in (set(_BE) | set(_HAVE) | set(_DO) | _MODALS | {"had"})
                or any(r.pos.lower() == "verb" and r.mood in {"indicative", "infinitive"}
                       for r in rows_by_word.get(words[k], ()))
                for k in range(head_i + 1, len(words)))
            followed_by_det = head_i + 1 < len(words) and words[head_i + 1] in _DETERMINERS
            if seen_noun and finite_verb_rows and not preceding_determiner and (
                    not noun_reading
                    or (in_subject and followed_by_det)
                    or (not allow_ambiguous_number and not inverted_auxiliary
                        and verb_can_be_finite and (not preceding_adjective or not has_later_verb or followed_by_det))):
                break
            if noun_rows:
                noun_candidates.append((head_i, noun_rows))
                seen_noun = True
            elif head_i > start and finite_verb_rows:
                break
        if not noun_candidates:
            return None
        head_i, noun_rows = noun_candidates[-1]
        numbers = {row.number for row in noun_rows if row.number in {"sg", "pl"}}
        raw_numbers = sorted(numbers)
        if words[start] in {"these", "those"} and "pl" in numbers:
            numbers = {"pl"}
        elif words[start] in {"this", "that", "a", "an"} and "sg" in numbers:
            numbers = {"sg"}
        elif preferred_number in numbers:
            numbers = {preferred_number}
        if len(numbers) != 1:
            after = head_i + 1
            if not (numbers and determined_np and (allow_ambiguous_number
                    or (after + 1 < len(words) and words[after] == "of"
                        and words[after+1] in _DETERMINERS))):
                return None
        number = next(iter(numbers)) if len(numbers) == 1 else None
        start_span = matches[start].start()
        end_span = matches[head_i].end()
        return {"start_i": start, "head_i": head_i, "end_i": head_i + 1,
                "text": raw[start_span:end_span], "span": [start_span, end_span],
                "head": words[head_i], "number": number,
                "number_candidates": raw_numbers,
                "head_token_ref": f"t{head_i + 1}",
                "morphological_analyses": [row.to_dict() for row in noun_rows]}

    def source_bound_unattested_name_extent(start):
        """Keep a capitalized source mention as a syntactic candidate, not identity evidence."""
        if start >= len(words):
            return None
        surface = raw[matches[start].start():matches[start].end()]
        if not (len(surface) > 1 and surface[0].isupper() and surface[1:].islower()):
            return None
        if words[start] in (_DETERMINERS | set(_SUBJECTS) | _PREPOSITIONS | set(_BE) | set(_HAVE)
                            | set(_DO) | _MODALS | _NEGATORS):
            return None
        if rows_by_word.get(words[start]):
            return None
        return {"start_i": start, "head_i": start, "end_i": start + 1,
                "text": surface, "span": [matches[start].start(), matches[start].end()],
                "head": words[start], "number": None, "head_token_ref": f"t{start + 1}",
                "morphological_analyses": [], "lexical_status": "UNATTESTED",
                "entity_identity": "UNVERIFIED", "source_name_candidate": True}

    def nominal_subject_extent(start):
        leading_operator = (words[content_indices[0]] if content_indices else "")
        operator_selects_base = (start == (content_indices[0] + 1 if content_indices else -1)
                                 and (leading_operator in _DO or leading_operator == "did"
                                      or leading_operator in _MODALS))
        inverted_auxiliary = leading_operator if start == content_indices[0] + 1 else None
        extent = nominal_extent(start, operator_selects_base=operator_selects_base,
                                inverted_auxiliary=inverted_auxiliary)
        if extent is not None:
            # Agreement can disambiguate number at a written head. It cannot
            # turn an earlier adjectival homograph into the head and drop the
            # noun that follows it, even when the auxiliary disagrees.
            return extent
        # Re-evaluate the same NP prefix with the number licensed by a
        # finite BE at its right boundary, without discarding noun readings.
        # Looking only at the first token after the determiner loses
        # modified NPs when their rightmost noun is number-ambiguous.
        if inverted_auxiliary in _BE:
            be_i = content_indices[0]
        else:
            be_i = next((i for i in range(start + 1, len(words))
                         if words[i] in _BE or words[i] in punctuation), None)
        if be_i is not None and words[be_i] in _BE:
            numbers = {number for person, number in _BE[words[be_i]] if person == "3"}
            if len(numbers) != 1:
                return None
            extent = nominal_extent(start, preferred_number=next(iter(numbers)),
                                    operator_selects_base=operator_selects_base,
                                    inverted_auxiliary=inverted_auxiliary)
            if extent is None or (inverted_auxiliary not in _BE and extent["end_i"] != be_i):
                return None
            if extent["number"] not in numbers:
                return None
            extent["number_resolution"] = {
                "evidence": "adjacent_finite_be_agreement",
                "auxiliary": words[be_i],
                "source_id": "closed_english_be_paradigm",
            }
            return extent
        # Fallback for number-ambiguous determined NPs (e.g. "the sheep") followed by a finite main verb
        if words[start] not in _DETERMINERS:
            return None
        for v_i in range(start + 1, len(words)):
            if words[v_i] in punctuation:
                break
            vrows = [r for r in rows_by_word.get(words[v_i], ())
                     if r.pos.lower() == "verb" and r.mood in {"indicative", "infinitive"}]
            if not vrows:
                continue
            numbers = set()
            for vr in vrows:
                if vr.mood == "indicative" and vr.number in {"sg", "pl"}:
                    numbers.add(vr.number)
                elif vr.mood == "infinitive":
                    numbers.add("pl")
                elif vr.tense == "past":
                    numbers.update({"sg", "pl"})
            if not numbers:
                continue
            extent = (nominal_extent(start, preferred_number=next(iter(numbers)),
                                     operator_selects_base=operator_selects_base,
                                     inverted_auxiliary=inverted_auxiliary)
                      if len(numbers) == 1 else
                      nominal_extent(start, allow_ambiguous_number=True,
                                     operator_selects_base=operator_selects_base,
                                     inverted_auxiliary=inverted_auxiliary))
            if extent is not None and extent["end_i"] == v_i:
                return extent
        return None

    def nominal_descriptor(extent):
        descriptor = {key: extent[key] for key in ("text", "span", "head", "number",
                                                   "head_token_ref", "morphological_analyses")}
        for key in ("lexical_status", "entity_identity", "source_name_candidate"):
            if key in extent:
                descriptor[key] = extent[key]
        return descriptor

    nominal_tails = {}

    def extend_nominal(extent, depth=0, in_subject=False):
        if extent is None or depth >= 8:
            return extent
        marker = extent["end_i"]
        if marker + 1 >= len(words) or words[marker] != "of" or words[marker+1] not in _DETERMINERS:
            return extent
        child = extend_nominal(nominal_extent(marker+1, allow_ambiguous_number=True, in_subject=in_subject), depth+1, in_subject=in_subject)
        if child is None or child.get("source_name_candidate"):
            return extent
        start, end = extent["span"][0], child["span"][1]
        nominal_tails[(start,end)] = (marker, child)
        return {**extent, "end_i": child["end_i"], "span": [start,end], "text": raw[start:end]}

    def noun_phrase_after(start):
        extent = extend_nominal(nominal_extent(start, allow_ambiguous_number=True))
        if extent is None:
            return None
        if any(word not in punctuation for word in words[extent["end_i"]:]):
            return None
        return extent

    def past_participle_rows(word):
        return [row for row in _lookup(word, "en") if row.pos.lower() == "verb"
                and row.mood == "participle" and row.tense == "past"]

    def agent_after_by():
        by_i = next((i for i in range(subject_end, len(words)) if words[i] == "by"), None)
        if by_i is None:
            return None
        return noun_phrase_after(by_i + 1)

    auxiliary_words = set(_BE) | set(_HAVE) | set(_DO) | set(_CONTRACTIONS) | _MODALS | {"did", "had"}
    subj_i = next((i for i in content_indices if words[i] in _SUBJECTS), None)
    nominal_subject = None
    inverted_subject_start = (content_indices[0] + 1
                              if content_indices and words[content_indices[0]] in auxiliary_words
                              else None)
    if subj_i is None:
        for start in content_indices:
            if (words[start] in auxiliary_words or words[start] in _PREPOSITIONS
                    or words[start] in {"when", "because", "although", "if", "while", "after", "before"}
                    or (start > 0 and words[start - 1] in auxiliary_words
                        and start != inverted_subject_start)):
                continue
            candidate = extend_nominal(nominal_subject_extent(start), in_subject=True)
            if candidate is None and start == content_indices[0]:
                source_name = source_bound_unattested_name_extent(start)
                following_allowlisted_verb = any(
                    row.pos.lower() == "verb" and row.mood == "indicative"
                    and row.lemma in {"show", "offer"}
                    for word in words[start + 1:] for row in rows_by_word.get(word, ()))
                if source_name is not None and following_allowlisted_verb:
                    candidate = source_name
            if candidate is None:
                continue
            has_following_predicate = any(
                word in (set(_BE) | set(_HAVE) | set(_DO) | _MODALS | {"did", "had"})
                or any(row.pos.lower() == "verb" for row in rows_by_word.get(word, ()))
                for word in words[candidate["end_i"]:] if word not in punctuation)
            # A leading BE supplies the finite head even when its written
            # complement is adjectival. Require a local postsubject attribute.
            after_subject = candidate["end_i"]
            while after_subject < len(words) and words[after_subject] in _NEGATORS:
                after_subject += 1
            inverted_attribute = (
                start == inverted_subject_start
                and after_subject < len(words)
                and (
                    (words[content_indices[0]] in _BE and (
                        words[after_subject] == "being"
                        or any(row.pos.lower() in {"adj", "adjective"}
                               for row in rows_by_word.get(words[after_subject], ()))))
                    or (words[content_indices[0]] in (set(_HAVE) | {"had"})
                        and words[after_subject] == "been")
                )
            )
            if has_following_predicate or inverted_attribute:
                nominal_subject = candidate
                subj_i = candidate["head_i"]
                break
    if subj_i is None:
        return UtteranceFrame(raw=raw, normalized=" ".join(words),
            missing=("english_subject_not_recognized",),
            structural_analysis={"schema": "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1",
                "original": raw, "language": "en", "status": "PARTIAL", "tokens": tokens,
                "groups": [], "dependencies": [], "agreements": [],
                "unresolved": [{"kind": "SUBJECT_UNRESOLVED"}],
                "provenance": {"language_selection": "explicit_caller_argument",
                    "source_sha256": digest, "corpus_identity": identity},
                "authority": "KX108_ONLY", "verified_fact": False,
                "boundary": {"readonly": True, "decision_authority": "KX108_ONLY",
                             "memory_write": False, "verified_fact": False,
                             "execution_authorized": False, "semantic_resolution": False}})

    subject_end = nominal_subject["end_i"] if nominal_subject else subj_i + 1
    subject = words[subj_i] if nominal_subject is None else nominal_subject["text"]
    expected = _SUBJECTS.get(subject, ("3", nominal_subject["number"] if nominal_subject else None))
    subject_descriptor = (nominal_descriptor(nominal_subject) if nominal_subject else {
        "text": raw[matches[subj_i].start():matches[subj_i].end()],
        "span": [matches[subj_i].start(), matches[subj_i].end()], "head": subject,
        "number": expected[1], "head_token_ref": f"t{subj_i + 1}"})
    leading_aux_i = next((i for i in range(subj_i) if words[i] in auxiliary_words), None)
    following_aux_i = next((i for i in range(subject_end, len(words))
                            if words[i] in auxiliary_words), None)
    aux_word_i = leading_aux_i if leading_aux_i is not None else following_aux_i
    chain = None
    agreements = []
    alternatives = []
    if (nominal_subject and nominal_subject.get("number_resolution")
            and len(nominal_subject.get("number_candidates", [])) > 1):
        alternatives.append({
            "kind": "NOMINAL_NUMBER_AMBIGUITY",
            "span": nominal_subject["span"],
            "head": nominal_subject["head"],
            "selected": None,
            "candidates": list(nominal_subject["number_candidates"]),
            "preferred_by_auxiliary": nominal_subject["number"],
            "source_rule": "closed_english_be_paradigm",
            "verified_fact": False,
        })
    negative = False
    subject_agreement = "UNKNOWN"
    active_predicate_i = None
    if aux_word_i is not None:
        surface = words[aux_word_i]
        contracted = _CONTRACTIONS.get(surface)
        if contracted:
            family, finite_surface, negative = contracted
        elif surface in _MODALS:
            family, finite_surface = "modal", surface
        else:
            family = ("be" if surface in _BE else "have" if surface in _HAVE or surface == "had"
                      else "do" if surface in _DO or surface == "did" else "")
            finite_surface = surface
        if leading_aux_i is not None:
            remainder = words[subject_end:]
        else:
            remainder = words[aux_word_i + 1:]
        negative = negative or any(word in _NEGATORS or word == "not" for word in remainder)
        aux_span = tokens[aux_word_i]["span"]
        paradigms = {"be": _BE, "have": _HAVE, "do": _DO}
        observed = paradigms.get(family, {}).get(finite_surface, set())
        if finite_surface in {"did", "had"}:
            observed = _ALL_PERSON_NUMBER
        if family == "modal":
            subject_agreement = "COMPATIBLE"  # closed invariant modal in this target set
        elif expected[1] is not None and observed:
            subject_agreement = "COMPATIBLE" if expected in observed else "INCOMPATIBLE"
        if family:
            aux_lemma = surface if family == "modal" else family
            agreements.append({"kind": "SUBJECT_AUXILIARY", "subject": subject,
                "expected_person": expected[0], "expected_number": expected[1],
                "observed_auxiliary": surface, "status": subject_agreement,
                "evidence": "closed_english_auxiliary_paradigm" if family != "modal"
                            else "closed_english_invariant_modal_paradigm",
                "verified_fact": False})
            if surface == "don't":
                agreements[-1].update(register_scope="STANDARD_ENGLISH",
                                      dialectal_impossibility_claimed=False)
        else:
            aux_lemma = surface
        remainder = [word for word in remainder if word not in punctuation]
        # Recognize a local inflected copula followed by an independently
        # attested adjective. A participial competitor stays on the existing
        # passive/progressive paths and keeps their ambiguity handling.
        local_indices = [i for i in range(max(aux_word_i + 1, subject_end), len(words))
                         if words[i] not in punctuation and words[i] not in _NEGATORS]
        local_words = tuple(words[i] for i in local_indices)
        prefix = local_words[:-1]
        compound_copula_aspect = {
            ("have", ("been",)): "PERFECT",
            ("be", ("being",)): "PROGRESSIVE",
            ("have", ("been", "being")): "PERFECT_PROGRESSIVE",
        }.get((family, prefix))
        adjective = local_words[-1] if compound_copula_aspect else None
        attribute_rows = _lookup(adjective, "en") if adjective else ()
        adjective_evidence = [r for r in attribute_rows if r.pos.lower() in {"adj", "adjective"}]
        competing_participle = any(r.pos.lower() == "verb" and r.mood == "participle"
                                   for r in attribute_rows)
        if adjective_evidence and not competing_participle:
            head_i, attribute_i = local_indices[-2:]
            head = words[head_i]
            head_token = tokens[head_i]
            if not any(a.get("lemma") == "be" and a.get("pos") == "verb"
                       for a in head_token["nature_analyses"]):
                # Productive closed English BE paradigm, independently of
                # corpus coverage of the homographic noun "being".
                head_token["nature_analyses"].append({
                    "surface_form": head, "lemma": "be", "lang": "en",
                    "pos": "verb", "mood": "participle",
                    "tense": "past" if head == "been" else "present",
                    "source_id": "closed_english_be_paradigm", "verified_fact": False,
                })
                head_token["nature_candidates"] = sorted(set(head_token["nature_candidates"]) | {"verb"})
            chain = {
                "finite_auxiliary": {"surface": surface, "lemma": aux_lemma, "span": aux_span},
                "lexical_part": {"surface": head, "lemma": "be",
                                 "form": "past_participle" if head == "been" else "present_participle",
                                 "span": tokens[head_i]["span"]},
                "predicative_attribute": {"surface": adjective, "lemma": adjective, "form": "adjective",
                                           "span": tokens[attribute_i]["span"]},
                "aspect": compound_copula_aspect,
                "tense": "PAST" if finite_surface in {"had", "was", "were"} else "PRESENT",
                "voice": "COPULAR", "agent": None, "patient": None,
            }
            if len(prefix) == 2:
                middle_i = local_indices[0]
                chain["middle_auxiliary"] = {"surface": "been", "lemma": "be", "form": "past_participle",
                                              "span": tokens[middle_i]["span"]}
        elif family == "be":
            lexical_indices = [i for i in range(max(aux_word_i + 1, subject_end), len(words))
                               if words[i] not in punctuation and words[i] not in _NEGATORS]
            being_i = next((i for i in lexical_indices if words[i] == "being"), None)
            passive_i = (next((i for i in lexical_indices if i > being_i and past_participle_rows(words[i])), None)
                         if being_i is not None else
                         next((i for i in lexical_indices if past_participle_rows(words[i])), None))
            agent = agent_after_by() if any(words[i] == "by" for i in lexical_indices) else None
            agent_marker = next((i for i in lexical_indices if words[i] == "by"), None)
            has_passive_support = (being_i is not None or agent is not None or
                                   finite_surface in {"is", "are", "was", "were"})
            if passive_i is not None and has_passive_support:
                lexical = words[passive_i]
                pp_rows = past_participle_rows(lexical)
                lexical_span = [matches[passive_i].start(), matches[passive_i].end()]
                lexical_adjective=any(row.pos.lower() in {"adj","adjective"}
                                      for row in _lookup(lexical,"en"))
                # A bare finite BE + participle also permits a resultant
                # predication without a separate adjectival lexicon entry.
                bare_resultative=(subject_descriptor is not None and being_i is None
                                  and agent_marker is None and lexical_indices==[passive_i])
                ambiguous_state=agent is None and (lexical_adjective or bare_resultative)
                voice = "AMBIGUOUS" if ambiguous_state else "PASSIVE"
                chain = {"finite_auxiliary": {"surface": surface, "lemma": "be", "span": aux_span},
                    "lexical_part": {"surface": lexical,
                        "lemma": next(iter(sorted({row.lemma for row in pp_rows}))) if len({row.lemma for row in pp_rows}) == 1 else None,
                        "lemma_candidates": sorted({row.lemma for row in pp_rows}),
                        "form": "past_participle", "span": lexical_span,
                        "morphological_analyses": [row.to_dict() for row in pp_rows]},
                    "voice": voice,
                    "aspect": "PROGRESSIVE_PASSIVE" if being_i is not None else
                              "AMBIGUOUS" if ambiguous_state else "SIMPLE_PASSIVE",
                    "tense": "PAST" if finite_surface in {"was", "were"} else "PRESENT",
                    "agent": {"text": agent["text"], "span": agent["span"],
                              "head": agent["head"], "head_token_ref": agent["head_token_ref"],
                              "status": "SOURCE_BOUND"} if agent else None,
                    "patient": None if ambiguous_state else subject_descriptor,
                    "by_token_span": ([matches[agent_marker].start(), matches[agent_marker].end()]
                                      if agent_marker is not None else None)}
                if being_i is not None:
                    chain["middle_auxiliary"] = {"surface": "being", "lemma": "be", "form": "present_participle",
                        "span": [matches[being_i].start(), matches[being_i].end()]}
                if ambiguous_state:
                    alternatives.append({"kind": "PASSIVE_EVENT_OR_RESULT_STATE",
                        "span": lexical_span, "selected": None,
                        "candidates": [{"voice": "PASSIVE", "patient_candidate": subject_descriptor,
                                        "agent": None},
                                       {"voice": "COPULAR", "attribute": lexical,
                                        "evidence": "lexical_adjective" if lexical_adjective else "bare_participial_predication"}],
                        "verified_fact": False})
            else:
                present_participle_i = next((i for i in lexical_indices
                    if any(row.pos.lower() == "verb" and row.mood == "participle"
                           and row.tense == "present" for row in _lookup(words[i], "en"))), None)
                attr_i = (present_participle_i if present_participle_i is not None else
                          next((i for i in reversed(lexical_indices)
                                if words[i] not in _NEGATORS), None))
                attr = words[attr_i] if attr_i is not None else None
                attr_rows = _lookup(attr, "en") if attr else ()
                participle_rows = [row for row in attr_rows if row.pos.lower() == "verb"
                                   and row.mood == "participle" and row.tense == "present"]
                adjective_rows = [row for row in attr_rows
                                  if row.pos.lower() in {"adj", "adjective"}]
                pp_rows = past_participle_rows(attr) if attr else ()
                past_verb_lemmas = {row.lemma for row in attr_rows
                                    if row.pos.lower() == "verb" and row.tense == "past"}
                pp_lemmas = {row.lemma for row in pp_rows}
                if (attr and pp_rows and adjective_rows and len(pp_lemmas) == 1
                        and past_verb_lemmas == pp_lemmas):
                    lexical_span = ([matches[attr_i].start(), matches[attr_i].end()]
                                    if attr_i is not None else None)
                    pp_lemmas = sorted(pp_lemmas)
                    adjective_lemmas = sorted({row.lemma for row in adjective_rows})
                    token_ref = next((token["id"] for token in tokens
                                      if token["span"] == lexical_span), None)
                    chain = {"finite_auxiliary": {"surface": surface, "lemma": "be", "span": aux_span},
                        "lexical_part": {"surface": attr,
                            "lemma": pp_lemmas[0] if len(pp_lemmas) == 1 else None,
                            "lemma_candidates": pp_lemmas, "form": "past_participle_or_adjective",
                            "span": lexical_span,
                            "morphological_analyses": [row.to_dict() for row in pp_rows + adjective_rows]},
                        "aspect": "AMBIGUOUS",
                        "tense": "PAST" if finite_surface in {"was", "were"} else "PRESENT",
                        "voice": "AMBIGUOUS", "agent": None, "patient": None}
                    alternatives.append({"kind": "PASSIVE_EVENT_OR_RESULT_STATE",
                        "token_ref": token_ref, "span": lexical_span, "selected": None,
                        "candidates": [{"voice": "PASSIVE", "patient_candidate": subject_descriptor,
                                        "agent": None},
                                       {"voice": "COPULAR", "attribute": attr,
                                        "lemma_candidates": adjective_lemmas}],
                        "verified_fact": False})
                elif attr and participle_rows:
                    lexical_span = ([matches[attr_i].start(), matches[attr_i].end()]
                                    if attr_i is not None else None)
                    lexical_lemmas = sorted({row.lemma for row in participle_rows})
                    chain = {"finite_auxiliary": {"surface": surface, "lemma": "be", "span": aux_span},
                        "lexical_part": {"surface": attr,
                            "lemma": lexical_lemmas[0] if len(lexical_lemmas) == 1 else None,
                            "lemma_candidates": lexical_lemmas, "form": "present_participle",
                            "span": lexical_span,
                            "morphological_analyses": [row.to_dict() for row in participle_rows]},
                        "aspect": "PROGRESSIVE",
                        "tense": "PAST" if finite_surface in {"was", "were"} else "PRESENT",
                        "voice": "ACTIVE", "agent": None, "patient": None}
                    if adjective_rows:
                        token_ref = next((token["id"] for token in tokens
                                          if token["span"] == lexical_span), None)
                        alternatives.append({"kind": "PROGRESSIVE_OR_ADJECTIVAL_PREDICATION",
                            "token_ref": token_ref, "span": lexical_span, "selected": None,
                            "candidates": [
                                {"aspect": "PROGRESSIVE", "form": "present_participle",
                                 "lemma_candidates": lexical_lemmas},
                                {"aspect": "COPULAR", "form": "adjective",
                                 "lemma_candidates": sorted({row.lemma for row in adjective_rows})}],
                            "verified_fact": False})
                elif attr and adjective_rows:
                    lexical_span = [matches[attr_i].start(), matches[attr_i].end()]
                    chain = {"finite_auxiliary": {"surface": surface, "lemma": "be", "span": aux_span},
                        "lexical_part": {"surface": attr, "lemma": attr, "form": "adjective",
                                         "span": lexical_span},
                        "aspect": "SIMPLE" if finite_surface in {"was", "were"} else "COPULAR",
                        "tense": "PAST" if finite_surface in {"was", "were"} else "PRESENT",
                        "voice": "COPULAR", "agent": None, "patient": None}
        elif family in {"do", "modal"}:
            lexical_index = next((i for i in range(max(aux_word_i + 1, subject_end), len(words))
                                  if words[i] not in punctuation and words[i] not in _NEGATORS), None)
            lexical = words[lexical_index] if lexical_index is not None else None
            lexical_rows = _lookup(lexical, "en") if lexical else ()
            verb_rows = [row for row in lexical_rows if row.pos.lower() == "verb"]
            base_rows = [row for row in verb_rows if row.mood == "infinitive"]
            if lexical and verb_rows:
                complement_status = "COMPATIBLE" if base_rows else "INCOMPATIBLE"
                lexical_lemmas = sorted({row.lemma for row in (base_rows or verb_rows)})
                lexical_span = tokens[lexical_index]["span"]
                chain = {"finite_auxiliary": {"surface": surface, "lemma": aux_lemma, "span": aux_span},
                    "lexical_part": {"surface": lexical,
                        "lemma": lexical_lemmas[0] if len(lexical_lemmas) == 1 else None,
                        "lemma_candidates": lexical_lemmas, "form": "base" if base_rows else "non_base_after_operator",
                        "span": lexical_span, "morphological_analyses": [row.to_dict() for row in verb_rows]},
                    "aspect": "MODAL" if family == "modal" else "SIMPLE",
                    "tense": "MODAL" if family == "modal" else "PAST" if finite_surface == "did" else "PRESENT"}
                agreements.append({"kind": "AUXILIARY_COMPLEMENT", "auxiliary": surface,
                    "complement": lexical, "status": complement_status,
                    "expected_form": "BASE", "observed_forms": sorted({row.mood for row in verb_rows}),
                    "evidence": "english_base_form_after_do_or_modal", "verified_fact": False})
        elif family == "have":
            if remainder[:1] == ["been"] and len(remainder) > 1 and past_participle_rows(remainder[1]):
                lexical = remainder[1]
                pp_rows = past_participle_rows(lexical)
                lexical_index = next((i for i in range(aux_word_i + 1, len(words))
                                      if words[i] == lexical), None)
                agent = agent_after_by()
                adjective_rows = [row for row in _lookup(lexical, "en")
                                  if row.pos.lower() in {"adj", "adjective"}]
                ambiguous_state = agent is None and bool(adjective_rows)
                lexical_span = ([matches[lexical_index].start(), matches[lexical_index].end()]
                                if lexical_index is not None else None)
                by_marker_i = next((i for i in range(aux_word_i + 1, len(words))
                                    if words[i] == "by"), None)
                chain = {"finite_auxiliary": {"surface": surface, "lemma": "have", "span": aux_span},
                    "middle_auxiliary": {"surface": "been", "lemma": "be", "form": "past_participle",
                        "span": [matches[aux_word_i + 1].start(), matches[aux_word_i + 1].end()]},
                    "lexical_part": {"surface": lexical,
                        "lemma": next(iter(sorted({row.lemma for row in pp_rows}))) if len({row.lemma for row in pp_rows}) == 1 else None,
                        "lemma_candidates": sorted({row.lemma for row in pp_rows}),
                        "form": "past_participle", "span": lexical_span,
                        "morphological_analyses": [row.to_dict() for row in pp_rows]},
                    "voice": "AMBIGUOUS" if ambiguous_state else "PASSIVE",
                    "aspect": "AMBIGUOUS" if ambiguous_state else "PERFECT_PASSIVE",
                    "tense": "PAST" if finite_surface == "had" else "PRESENT",
                    "agent": {"text": agent["text"], "span": agent["span"],
                              "head": agent["head"], "head_token_ref": agent["head_token_ref"],
                              "status": "SOURCE_BOUND"} if agent else None,
                    "patient": None if ambiguous_state else subject_descriptor,
                    "by_token_span": ([matches[by_marker_i].start(), matches[by_marker_i].end()]
                                      if by_marker_i is not None else None)}
                if ambiguous_state:
                    alternatives.append({"kind": "PASSIVE_EVENT_OR_RESULT_STATE",
                        "span": lexical_span, "selected": None,
                        "candidates": [{"voice": "PASSIVE", "patient_candidate": subject_descriptor,
                                        "agent": None},
                                       {"voice": "COPULAR", "attribute": lexical}],
                        "verified_fact": False})
            elif remainder[:1] == ["been"] and len(remainder) > 1:
                lexical = remainder[1]
                lexical_rows = _lookup(lexical, "en")
                lemmas = {row.lemma for row in lexical_rows if row.pos.lower() == "verb"
                          and row.mood == "participle" and row.tense == "present"}
                if lemmas:
                    chain = {"finite_auxiliary": {"surface": surface, "lemma": "have", "span": aux_span},
                        "middle_auxiliary": {"surface": "been", "lemma": "be", "form": "past_participle"},
                        "lexical_part": {"surface": lexical, "lemma": next(iter(lemmas)) if len(lemmas) == 1 else None,
                                         "lemma_candidates": sorted(lemmas), "form": "present_participle"},
                        "aspect": "PERFECT_PROGRESSIVE", "tense": "PRESENT"}
            else:
                lexical = next((word for word in remainder if word not in _NEGATORS), None)
                lexical_rows = _lookup(lexical, "en") if lexical else ()
                participles = [row for row in lexical_rows if row.pos.lower() == "verb"
                               and row.mood == "participle" and row.tense == "past"]
                if lexical and participles:
                    lemmas = sorted({row.lemma for row in participles})
                    lexical_span = next((token["span"] for token in tokens
                                         if token["normalized"] == lexical), None)
                    chain = {"finite_auxiliary": {"surface": surface, "lemma": "have", "span": aux_span},
                        "lexical_part": {"surface": lexical,
                            "lemma": lemmas[0] if len(lemmas) == 1 else None,
                            "lemma_candidates": lemmas, "form": "past_participle", "span": lexical_span,
                            "morphological_analyses": [row.to_dict() for row in participles]},
                        "aspect": "PERFECT", "tense": "PAST" if finite_surface == "had" else "PRESENT"}

    if chain is None and aux_word_i is None:
        candidate_i = next((i for i in range(subject_end, len(words))
            if not (i > 0 and words[i - 1] in _DETERMINERS)
            and any(row.pos.lower() == "verb" and row.mood in {"indicative", "infinitive"}
                   for row in rows_by_word.get(words[i], ()))), None)
        if candidate_i is not None:
            lexical = words[candidate_i]
            lexical_rows = [row for row in rows_by_word.get(lexical, ()) if row.pos.lower() == "verb"]
            present_rows = [row for row in lexical_rows if row.mood == "indicative" and row.tense == "present"]
            past_rows = [row for row in lexical_rows if row.mood == "indicative" and row.tense == "past"]
            base_rows = [row for row in lexical_rows if row.mood == "infinitive"]
            finite_rows = present_rows or past_rows
            lexical_span = tokens[candidate_i]["span"]
            lemmas = sorted({row.lemma for row in (finite_rows or base_rows or lexical_rows)})
            tense_candidates = []
            if present_rows:
                tense_candidates = ["PRESENT"]
                pairs = {(row.person, row.number) for row in present_rows if row.person and row.number}
                status = ("COMPATIBLE" if expected in pairs else "INCOMPATIBLE") if pairs else "UNKNOWN"
            elif past_rows and base_rows:
                tense_candidates = ["PAST", "PRESENT"] if expected[0] != "3" or expected[1] != "sg" else ["PAST"]
                status = "COMPATIBLE" if len(tense_candidates) > 1 else "UNKNOWN"
            elif past_rows:
                tense_candidates = ["PAST"]
                status = "COMPATIBLE"  # English simple past is invariant for person/number.
            elif base_rows:
                tense_candidates = ["PRESENT"]
                status = "INCOMPATIBLE" if expected == ("3", "sg") else "COMPATIBLE"
            else:
                status = "UNKNOWN"
            if lexical_rows:
                chain = {"finite_verb": {"surface": lexical, "lemma": lemmas[0] if len(lemmas) == 1 else None,
                                         "lemma_candidates": lemmas, "span": lexical_span},
                    "lexical_part": {"surface": lexical, "lemma": lemmas[0] if len(lemmas) == 1 else None,
                                     "form": "FINITE" if finite_rows else "BASE_FORM",
                                     "span": lexical_span,
                                     "morphological_analyses": [row.to_dict() for row in lexical_rows]},
                    "aspect": "SIMPLE", "tense": tense_candidates[0] if len(tense_candidates) == 1 else "AMBIGUOUS"}
                active_predicate_i = candidate_i
                if len(tense_candidates) > 1:
                    chain["tense_candidates"] = tense_candidates
                    alternatives.append({"kind": "TENSE_AMBIGUITY", "span": lexical_span,
                        "token_ref": f"t{candidate_i + 1}", "selected": None,
                        "candidates": tense_candidates, "verified_fact": False})
                agreements.append({"kind": "SUBJECT_VERB", "subject": subject,
                    "expected_person": expected[0], "expected_number": expected[1],
                    "observed_verb": lexical, "status": status,
                    "evidence": "english_corpus_finite_or_base_form_and_closed_subject_agreement",
                    "verified_fact": False})

    if chain is not None and isinstance(chain.get("lexical_part"), dict):
        lexical_slot = chain["lexical_part"]
        candidates = lexical_slot.get("lemma_candidates")
        if candidates is None:
            fv = chain.get("finite_verb") or {}
            if fv.get("lemma_candidates") and fv.get("span") == lexical_slot.get("span"):
                candidates = list(fv["lemma_candidates"])
            elif lexical_slot.get("lemma"):
                candidates = [lexical_slot["lemma"]]
            else:
                candidates = []
        candidates = sorted({c for c in candidates if c})
        lexical_slot["lemma_candidates"] = candidates
        lexical_slot["lemma_selection_status"] = (
            "UNADJUDICATED" if len(candidates) > 1 else
            "ATTESTED_SINGLE" if candidates == [lexical_slot.get("lemma")] and lexical_slot.get("lemma") is not None else
            "NOT_ESTABLISHED"
        )
        if lexical_slot["lemma_selection_status"] == "UNADJUDICATED":
            lexical_slot["lemma"] = None
        lexical_slot["lemma_provenance"] = "source_bound_verb_analyses_and_native_form"

    if (chain is not None and active_predicate_i is None
            and chain.get("voice") not in {"PASSIVE", "AMBIGUOUS", "COPULAR"}):
        lexical_span = chain.get("lexical_part", {}).get("span")
        if lexical_span:
            active_predicate_i = next((i for i, match in enumerate(matches)
                                       if [match.start(), match.end()] == lexical_span), None)

    if chain is not None and active_predicate_i is not None:
        verb_lemmas = set(chain.get("finite_verb", {}).get("lemma_candidates", ()))
        object_extent = extend_nominal(nominal_extent(active_predicate_i + 1, allow_ambiguous_number=True))
        tail = words[active_predicate_i + 1:]
        while tail and tail[-1] in punctuation:
            tail.pop()
        if object_extent is not None and is_adverbial_run(tail, "en", fronted_adverb(words, "en")):
            object_extent = None
        if object_extent is None and verb_lemmas in ({"show"}, {"offer"}):
            first_name = source_bound_unattested_name_extent(active_predicate_i + 1)
            second_extent = nominal_extent(first_name["end_i"]) if first_name else None
            if first_name is not None and second_extent is not None:
                object_extent = first_name
        temporal_adjuncts = [
            {"text": words[i], "span": [matches[i].start(), matches[i].end()],
             "source_rule": "english_closed_class_temporal_adverb", "verified_fact": False}
            for i in range(active_predicate_i + 1, len(words)) if words[i] in _TIME_ADVERBIALS]
        if object_extent is not None and object_extent["head"] in _TIME_ADVERBIALS:
            object_extent = None
        if verb_lemmas == {"show"} and words[active_predicate_i + 1:active_predicate_i + 2] == ["up"]:
            object_extent = None
        recipient_extent = None
        recipient_function = None
        recipient_marker_i = None
        def trailing(end_i):
            cursor = end_i
            while cursor < len(words):
                if words[cursor] in punctuation or words[cursor] in _TIME_ADVERBIALS or words[cursor].isdigit():
                    cursor += 1
                    continue
                if words[cursor] not in _PREPOSITIONS or cursor + 1 >= len(words):
                    return False
                if (words[cursor] == "to" and any(
                        row.pos.lower() == "verb" and row.mood == "infinitive"
                        for row in rows_by_word.get(words[cursor + 1], ()))):
                    return False
                extent = extend_nominal(nominal_extent(cursor + 1, allow_ambiguous_number=True))
                if extent is None:
                    return False
                cursor = extent["end_i"]
            return True
        if (object_extent is not None and trailing(object_extent["end_i"])
                and not (verb_lemmas in ({"give"}, {"show"}, {"offer"})
                         and words[object_extent["end_i"]:object_extent["end_i"] + 1] == ["to"])):
            pass
        elif object_extent is not None and verb_lemmas in ({"give"}, {"show"}, {"offer"}):
            next_i = object_extent["end_i"]
            if next_i < len(words) and words[next_i] == "to":
                recipient_extent = extend_nominal(nominal_extent(next_i + 1, allow_ambiguous_number=True))
                if recipient_extent is None and verb_lemmas in ({"show"}, {"offer"}):
                    recipient_extent = source_bound_unattested_name_extent(next_i + 1)
                if recipient_extent is not None and trailing(recipient_extent["end_i"]):
                    recipient_function = "RECIPIENT"
                    recipient_marker_i = next_i
                else:
                    object_extent = None
            else:
                second_object = nominal_extent(next_i, allow_ambiguous_number=True)
                if second_object is not None and trailing(second_object["end_i"]):
                    recipient_extent = object_extent
                    object_extent = second_object
                    recipient_function = "INDIRECT_OBJECT"
                else:
                    object_extent = None
        else:
            object_extent = None

        if object_extent is not None:
            chain["voice"] = "ACTIVE"
            chain["patient"] = nominal_descriptor(object_extent)
            chain["direct_object"] = nominal_descriptor(object_extent)
            chain["transferred_object"] = nominal_descriptor(object_extent) if verb_lemmas == {"give"} else None
            chain["agent"] = subject_descriptor
        if recipient_extent is not None and recipient_function:
            chain["recipient"] = nominal_descriptor(recipient_extent)
            chain["recipient_function"] = recipient_function
            chain["recipient_role_selected"] = False
            chain["recipient_semantic_resolution"] = False
            if recipient_marker_i is not None:
                chain["recipient_marker_span"] = [matches[recipient_marker_i].start(),
                                                   matches[recipient_marker_i].end()]
        if temporal_adjuncts:
            chain["temporal_adjuncts"] = temporal_adjuncts
    unresolved = []
    if nominal_subject and nominal_subject.get("source_name_candidate"):
        unresolved.append({"kind": "UNATTESTED_NOMINAL_IDENTITY",
            "grammatical_role": "SUBJECT", "source_span": nominal_subject["span"],
            "semantic_resolution": False, "verified_fact": False})
    if chain is not None and active_predicate_i is not None:
        if verb_lemmas == {"show"} and words[active_predicate_i + 1:active_predicate_i + 2] == ["up"]:
            unresolved.append({"kind": "SHOW_PARTICLE_OR_COMPLEMENT_UNRESOLVED",
                "source_span": [matches[active_predicate_i + 1].start(), matches[active_predicate_i + 1].end()],
                "semantic_resolution": False, "verified_fact": False})
        if (verb_lemmas == {"offer"} and words[active_predicate_i + 1:active_predicate_i + 2] == ["to"]
                and active_predicate_i + 2 < len(words)
                and any(row.pos.lower() == "verb" and row.mood == "infinitive"
                        for row in rows_by_word.get(words[active_predicate_i + 2], ()))):
            unresolved.append({"kind": "INFINITIVE_COMPLEMENT_UNRESOLVED",
                "source_span": [matches[active_predicate_i + 1].start(), matches[active_predicate_i + 2].end()],
                "semantic_resolution": False, "verified_fact": False})
        if chain.get("recipient") and chain["recipient"].get("source_name_candidate"):
            unresolved.append({"kind": "UNATTESTED_NOMINAL_IDENTITY",
                "grammatical_role": "RECIPIENT", "source_span": chain["recipient"]["span"],
                "semantic_resolution": False, "verified_fact": False})
        tail = words[active_predicate_i + 1:]
        while tail and tail[-1] in punctuation:
            tail.pop()
        if (tail and tail[0] not in _PREPOSITIONS and tail[0] not in _TIME_ADVERBIALS
                and chain.get("patient") is None
                and not (verb_lemmas == {"show"} and tail[0] == "up")):
            unresolved.append({"kind": "NOMINAL_ARGUMENT_UNRESOLVED",
                               "source_span": [matches[active_predicate_i + 1].start(),
                                               matches[-1].end()]})

    if chain is not None:
        unselected_token_refs = {row.get("token_ref") for row in alternatives
                                 if row.get("selected") is None and row.get("token_ref")}
        chain.setdefault("voice", "ACTIVE")
        chain.setdefault("agent", None)
        chain.setdefault("patient", None)
        chain.update(language="en", subject=subject, grammatical_subject=subject_descriptor, negative=negative,
            agreement=subject_agreement if chain.get("finite_auxiliary") else
                      next((row["status"] for row in agreements if row["kind"] == "SUBJECT_VERB"), "UNKNOWN"),
            source_text=raw, verified_fact=False, authority="KX108_ONLY", selected_referent=None)
        if chain.get("finite_auxiliary"):
            aux_surface = chain["finite_auxiliary"]["surface"]
            aux_span = chain["finite_auxiliary"]["span"]
            for token in tokens:
                if token["span"] == aux_span:
                    token["selected_nature"] = "AUXILIARY"
                    token["functions"].append("FINITE_AUXILIARY")
        for adjunct in chain.get("temporal_adjuncts", ()):
            for token in tokens:
                if token["span"] == adjunct["span"]:
                    token["selected_nature"] = "ADVERB"
                    token["functions"].append("TEMPORAL_ADJUNCT")
        if chain.get("finite_verb"):
            finite_span = chain["finite_verb"]["span"]
            for token in tokens:
                if token["span"] == finite_span:
                    token["selected_nature"] = "VERB"
                    token["functions"].append("FINITE_PREDICATE")
        if chain.get("middle_auxiliary"):
            for token in tokens:
                if token["normalized"] == chain["middle_auxiliary"]["surface"]:
                    token["selected_nature"] = "AUXILIARY"
                    token["functions"].append("AUXILIARY_PARTICIPLE")
        for token in tokens:
            if chain.get("lexical_part", {}).get("span") == token["span"] or (
                    chain.get("lexical_part", {}).get("span") is None
                    and token["normalized"] == chain["lexical_part"]["surface"]):
                if token["id"] in unselected_token_refs:
                    token["selected_nature"] = "UNKNOWN"
                    continue
                part_form = chain["lexical_part"]["form"]
                if part_form not in {"adjective"}:
                    token["selected_nature"] = "VERB"
                    token["functions"].append("LEXICAL_PARTICIPLE" if "participle" in part_form
                                               else "LEXICAL_PREDICATE")
            if token["normalized"] in _NEGATORS:
                token["functions"].append("NEGATION")
    if chain is None:
        status = "PARTIAL"
        groups = [{"id": "g1", "kind": "UTTERANCE", "span": [0, len(raw)],
                   "raw": raw, "function": "UTTERANCE", "status": "GROUNDED_IN_SOURCE"}]
        dependencies = []
        unresolved = [{"kind": "VERBAL_CHAIN_UNRESOLVED", "source_span": [0, len(raw)]}]
    else:
        status = "PARTIAL" if unresolved else "STRUCTURALLY_ANALYZED"
        start = (matches[leading_aux_i].start() if leading_aux_i is not None else
                 matches[nominal_subject["start_i"]].start() if nominal_subject else matches[subj_i].start())
        end = len(raw.rstrip(".!?;:"))
        groups = [{"id": "g1", "kind": "UTTERANCE", "span": [0, len(raw)], "raw": raw,
                   "function": "UTTERANCE", "status": "GROUNDED_IN_SOURCE"},
                  {"id": "g2", "kind": "CLAUSE", "span": [start, end], "raw": raw[start:end],
                   "function": "CLAUSE", "parent": "g1", "status": status},
                  {"id": "g3", "kind": "VERBAL_CHAIN", "span": [start, end], "raw": raw[start:end],
                   "function": "VERBAL_CHAIN", "parent": "g2", "status": status,
                   "verbal_chain": chain}]
        if nominal_subject:
            subject_group = {"id": "g4", "kind": "NP", "span": subject_descriptor["span"],
                "raw": subject_descriptor["text"], "head": subject_descriptor["head"],
                "head_token_ref": subject_descriptor["head_token_ref"],
                "function": "GRAMMATICAL_SUBJECT", "parent": "g2", "children": [],
                "predicate_ref": None,
                "status": "SOURCE_BOUND_UNATTESTED" if subject_descriptor.get("source_name_candidate") else "SOURCE_BOUND",
                "lexical_status": subject_descriptor.get("lexical_status", "ATTESTED"),
                "entity_identity": subject_descriptor.get("entity_identity", "NOT_RESOLVED"),
                "verified_fact": False}
            groups.append(subject_group)
            dependencies = [{"relation": "SUBJECT", "head": "g3", "dependent": subject_group["id"],
                             "source_rule": "english_written_nominal_subject"}]
            head_index = nominal_subject["head_i"]
            if not nominal_subject.get("source_name_candidate"):
                tokens[head_index]["selected_nature"] = "NOUN"
                tokens[head_index]["functions"].append("NOMINAL_HEAD")
            else:
                tokens[head_index]["functions"].append("UNATTESTED_NOMINAL_HEAD_CANDIDATE")
            if nominal_subject["start_i"] != head_index:
                det_token = tokens[nominal_subject["start_i"]]
                det_token["selected_nature"] = "DETERMINER"
                det_token["functions"].append("NOMINAL_DETERMINER")
        else:
            dependencies = [{"relation": "SUBJECT", "head": "g3", "dependent": f"t{subj_i + 1}",
                             "source_rule": "english_written_subject_pronoun"}]
            subject_group = None
        lexical_part = chain.get("predicative_attribute") or chain.get("lexical_part") or {}
        if lexical_part.get("form") == "adjective" and lexical_part.get("span"):
            attribute_span = list(lexical_part["span"])
            attribute_group = {"id": "g" + str(len(groups) + 1), "kind": "ADJP",
                "span": attribute_span, "raw": raw[attribute_span[0]:attribute_span[1]],
                "head": lexical_part.get("lemma"), "head_token_ref": next((t["id"] for t in tokens
                    if t.get("span") == attribute_span), None),
                "function": "PREDICATIVE_COMPLEMENT", "parent": "g2", "children": [],
                "predicate_ref": None, "status": "SOURCE_BOUND", "verified_fact": False}
            groups.append(attribute_group)
            dependencies.append({"relation": "PREDICATIVE_COMPLEMENT", "head": "g3",
                "dependent": attribute_group["id"],
                "source_rule": "english_copular_adjective_predicative_complement"})
            if attribute_group["head_token_ref"]:
                token = next(t for t in tokens if t["id"] == attribute_group["head_token_ref"])
                token["functions"].append("PREDICATIVE_COMPLEMENT")
        role_groups = {}
        if chain.get("voice") == "PASSIVE" and chain.get("patient"):
            role_groups["patient"] = subject_group["id"] if subject_group else f"t{subj_i + 1}"
            dependencies.append({"relation": "PATIENT", "head": "g3", "dependent": role_groups["patient"],
                                 "source_rule": "english_be_past_participle_passive"})
        if chain.get("voice") == "ACTIVE" and chain.get("agent") and chain.get("patient"):
            role_groups["agent"] = subject_group["id"] if subject_group else f"t{subj_i + 1}"
            dependencies.append({"relation": "AGENT", "head": "g3", "dependent": role_groups["agent"],
                                 "source_rule": "english_active_subject_agent"})
        if chain.get("agent") and chain.get("voice") == "PASSIVE":
            agent_desc = chain["agent"]
            agent_group = {"id": "g" + str(len(groups) + 1), "kind": "NP", "span": agent_desc["span"],
                "raw": agent_desc["text"], "head": agent_desc["head"],
                "head_token_ref": agent_desc["head_token_ref"], "function": "AGENT", "parent": "g2",
                "children": [], "predicate_ref": None, "status": "SOURCE_BOUND", "verified_fact": False}
            groups.append(agent_group)
            dependencies.append({"relation": "AGENT", "head": "g3", "dependent": agent_group["id"],
                                 "source_rule": "english_by_phrase_agent"})
            agent_index = int(agent_desc["head_token_ref"][1:]) - 1
            tokens[agent_index]["selected_nature"] = "NOUN"
            tokens[agent_index]["functions"].append("NOMINAL_HEAD")
            by_span = chain.get("by_token_span")
            if by_span:
                by_token = next((token for token in tokens if token["span"] == by_span), None)
                if by_token:
                    by_token["selected_nature"] = "PREPOSITION"
                    by_token["functions"].append("AGENT_MARKER")
        if chain.get("voice") == "ACTIVE" and chain.get("patient"):
            patient_desc = chain["patient"]
            patient_group = {"id": "g" + str(len(groups) + 1), "kind": "NP", "span": patient_desc["span"],
                "raw": patient_desc["text"], "head": patient_desc["head"],
                "head_token_ref": patient_desc["head_token_ref"], "function": "DIRECT_OBJECT", "parent": "g2",
                "children": [], "predicate_ref": None, "status": "SOURCE_BOUND", "verified_fact": False}
            groups.append(patient_group)
            dependencies.append({"relation": "DIRECT_OBJECT", "head": "g3", "dependent": patient_group["id"],
                                 "source_rule": "english_active_object_np"})
            dependencies.append({"relation": "PATIENT", "head": "g3", "dependent": patient_group["id"],
                                 "source_rule": "english_active_direct_object_patient"})
            object_index = int(patient_desc["head_token_ref"][1:]) - 1
            tokens[object_index]["selected_nature"] = "NOUN"
            tokens[object_index]["functions"].append("NOMINAL_HEAD")
        if chain.get("recipient"):
            recipient_desc = chain["recipient"]
            recipient_group_id = "g" + str(len(groups) + 1)
            groups.append({"id": recipient_group_id, "kind": "NP", "span": recipient_desc["span"],
                "raw": recipient_desc["text"], "head": recipient_desc["head"],
                "head_token_ref": recipient_desc["head_token_ref"],
                "function": chain["recipient_function"], "parent": "g2", "children": [],
                "predicate_ref": None,
                "status": "SOURCE_BOUND_UNATTESTED" if recipient_desc.get("source_name_candidate") else "SOURCE_BOUND",
                "lexical_status": recipient_desc.get("lexical_status", "ATTESTED"),
                "entity_identity": recipient_desc.get("entity_identity", "NOT_RESOLVED"),
                "role_selected": False, "verified_fact": False})
            if verb_lemmas in ({"show"}, {"offer"}):
                source_rule = ("english_show_offer_double_object_recipient"
                               if chain["recipient_function"] == "INDIRECT_OBJECT"
                               else "english_show_offer_to_recipient")
            else:
                source_rule = ("english_give_double_object_recipient"
                               if chain["recipient_function"] == "INDIRECT_OBJECT"
                               else "english_give_to_recipient")
            dependencies.append({"relation": chain["recipient_function"], "head": "g3",
                "dependent": recipient_group_id, "source_rule": source_rule})
            recipient_index = int(recipient_desc["head_token_ref"][1:]) - 1
            if not recipient_desc.get("source_name_candidate"):
                tokens[recipient_index]["selected_nature"] = "NOUN"
                tokens[recipient_index]["functions"].append("NOMINAL_HEAD")
            else:
                tokens[recipient_index]["functions"].append("UNATTESTED_NOMINAL_HEAD_CANDIDATE")
            marker_span = chain.get("recipient_marker_span")
            if marker_span:
                marker = next((token for token in tokens if token["span"] == marker_span), None)
                if marker:
                    marker["selected_nature"] = "PREPOSITION"
                    marker["functions"].append("RECIPIENT_MARKER")
        prepositional_phrases = []
        if active_predicate_i is not None:
            excluded_markers = {tuple(span) for span in (
                chain.get("by_token_span"), chain.get("recipient_marker_span")) if span}
            cursor = active_predicate_i + 1
            while cursor < len(words):
                marker_span = tuple(tokens[cursor]["span"])
                if words[cursor] in _PREPOSITIONS and marker_span not in excluded_markers:
                    if (words[cursor] == "to" and cursor + 1 < len(words) and any(
                            row.pos.lower() == "verb" and row.mood == "infinitive"
                            for row in rows_by_word.get(words[cursor + 1], ()))):
                        cursor += 1
                        continue
                    extent = extend_nominal(nominal_extent(cursor + 1, allow_ambiguous_number=True))
                    if extent is None:
                        extent = source_bound_unattested_name_extent(cursor + 1)
                    if extent is not None:
                        prepositional_phrases.append({
                            "marker_i": cursor, "extent": extent,
                            "span": [matches[cursor].start(), matches[extent["end_i"] - 1].end()]})
                        cursor = extent["end_i"]
                        continue
                cursor += 1
        for phrase in prepositional_phrases:
            extent = phrase["extent"]
            group_id = "g" + str(len(groups) + 1)
            groups.append({"id": group_id, "kind": "PP", "span": phrase["span"],
                "raw": raw[slice(*phrase["span"])], "head": words[phrase["marker_i"]],
                "head_token_ref": f"t{phrase['marker_i'] + 1}", "function": "OBLIQUE",
                "parent": "g2", "children": [], "predicate_ref": None,
                "status": "SOURCE_BOUND_UNATTESTED" if extent.get("source_name_candidate") else "SOURCE_BOUND",
                "lexical_status": extent.get("lexical_status", "ATTESTED"),
                "entity_identity": extent.get("entity_identity", "NOT_RESOLVED"),
                "verified_fact": False})
            dependencies.append({"relation": "OBLIQUE", "head": "g3", "dependent": group_id,
                "source_rule": "english_written_preposition_nominal_phrase"})
            child_id = f"g{len(groups)+1}"
            groups[-1]["children"].append(child_id)
            groups.append({"id": child_id, "kind": "NP", "span": extent["span"],
                           "raw": extent["text"], "head": extent["head"],
                           "head_token_ref": extent["head_token_ref"], "parent": group_id,
                           "function": "OBLIQUE_COMPLEMENT", "children": [],
                           "status": "SOURCE_BOUND_UNATTESTED" if extent.get("source_name_candidate") else "SOURCE_BOUND",
                           "verified_fact": False})
            dependencies.append({"relation": "OBLIQUE_COMPLEMENT", "head": group_id,
                                 "dependent": child_id, "source_clause_ref": "g2",
                                 "governor_span": list(phrase["span"]),
                                 "dependent_span": list(extent["span"]),
                                 "source_rule": "english_written_preposition_nominal_phrase",
                                 "semantic_resolution": False, "verified_fact": False})
            marker = tokens[phrase["marker_i"]]
            marker["selected_nature"] = "PREPOSITION"
            marker["functions"].append("PREPOSITIONAL_MARKER")
            head_token = tokens[extent["head_i"]]
            if extent.get("source_name_candidate"):
                head_token["functions"].append("UNATTESTED_NOMINAL_HEAD_CANDIDATE")
                unresolved.append({"kind": "UNATTESTED_NOMINAL_IDENTITY",
                    "grammatical_role": "OBLIQUE_OBJECT", "source_span": extent["span"],
                    "semantic_resolution": False, "verified_fact": False})
            else:
                head_token["selected_nature"] = "NOUN"
                head_token["functions"].append("NOMINAL_HEAD")
            if extent["start_i"] != extent["head_i"]:
                determiner = tokens[extent["start_i"]]
                determiner["selected_nature"] = "DETERMINER"
                determiner["functions"].append("NOMINAL_DETERMINER")
    if chain:
        for agreement in agreements:
            agreement["predicate_ref"] = "g3"

    def project_nominal_tail(noun):
        tail = nominal_tails.get(tuple(noun["span"]))
        if tail is None:
            return
        marker, extent = tail
        end = extent["span"][1]
        pp_id = f"g{len(groups)+1}"
        child_id = f"g{len(groups)+2}"
        pp_span = [matches[marker].start(), end]
        child = {"id": child_id, "kind": "NP", "span": extent["span"], "raw": extent["text"],
                 "head": extent["head"], "head_token_ref": extent["head_token_ref"],
                 "function": "NOMINAL_COMPLEMENT_HEAD", "parent": pp_id, "children": [],
                 "status": "SOURCE_BOUND", "verified_fact": False}
        groups.extend([{"id": pp_id, "kind": "PP", "span": pp_span, "raw": raw[slice(*pp_span)],
                        "head": "of", "head_token_ref": tokens[marker]["id"],
                        "function": "NOMINAL_COMPLEMENT", "parent": noun["id"], "children": [child_id],
                        "status": "SYNTACTIC_CANDIDATE", "semantic_resolution": False,
                        "verified_fact": False}, child])
        noun.setdefault("children", []).append(pp_id)
        dependencies.append({"relation": "NOMINAL_COMPLEMENT", "head": noun["id"],
                             "dependent": child_id, "source_rule": "english_written_of_nominal",
                             "semantic_resolution": False})
        project_nominal_tail(child)

    for noun in list(groups):
        if noun["kind"] == "NP":
            project_nominal_tail(noun)
    return UtteranceFrame(raw=raw, normalized=" ".join(words),
        missing=tuple(item["kind"] for item in unresolved),
        structural_analysis={"schema": "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1",
            "original": raw, "language": "en", "status": status, "tokens": tokens,
            "groups": groups, "dependencies": dependencies, "agreements": agreements,
            "unresolved": unresolved, "verbal_chain": chain, "alternatives": alternatives,
            "surface_act": "interrogative" if raw.rstrip().endswith("?") else "declarative",
            "provenance": {"language_selection": "explicit_caller_argument",
                "source_sha256": digest, "corpus_identity": identity,
                "analysis_sources": "english_only_corpus_rows_and_closed_auxiliary_paradigm"},
            "rule_definitions": [{"id": "english_show_offer_ditransitive_frames",
                "input": "corpus-attested finite lemma show or offer with source-bound noun phrase pattern",
                "output": "theme as DIRECT_OBJECT; recipient as INDIRECT_OBJECT in double-object pattern or RECIPIENT after to",
                "conditions": "allowlist show/offer only; source spans retained; no corpus valency claim; proper-name candidates remain lexically unattested and identity-unverified; no semantic selection or authority",
                "authority_created": False, "semantic_truth_created": False},
                {"id": "english_written_preposition_nominal_phrase",
                "input": "an overt preposition followed by a corpus-supported nominal phrase",
                "output": "source-bound generic OBLIQUE PP, without a verb-valency or semantic-role claim",
                "conditions": "syntactic marker and NP only; infinitival to-complements and already typed by/recipient markers are excluded",
                "authority_created": False, "semantic_truth_created": False}],
            "authority": "KX108_ONLY", "verified_fact": False,
            "boundary": {"readonly": True, "decision_authority": "KX108_ONLY",
                "memory_write": False, "emits_act": False}})


def _parse_bounded_subject_relative(raw: str) -> UtteranceFrame | None:
    """Recognize a bounded subject relative with its own independently parsed predication."""
    source = list(_TOKEN.finditer(raw))
    if not source or source[0][0].casefold() not in _DETERMINERS:
        return None
    if not re.search(r"\b(that|which|who)\b", raw, re.I):
        return None
    auxiliaries = set(_BE) | set(_HAVE) | {"had"} | set(_CONTRACTIONS)
    layouts = []

    def only_chain(frame):
        analysis = frame.structural_analysis or {}
        chains = [g for g in analysis.get("groups", []) if g["kind"] == "VERBAL_CHAIN"]
        return (analysis, chains[0]["verbal_chain"]) if len(chains) == 1 else (analysis, {})

    for index, marker in enumerate(source[:-2]):
        if marker[0].casefold() not in {"that", "which", "who"} or index < 2:
            continue
        first = source[index+1]
        first_word = first[0].casefold()
        if first_word not in auxiliaries and not any(
                row.pos == "verb" and row.mood == "indicative" for row in _lookup(first_word, "en")):
            continue
        prefix = raw[:marker.start()]
        if any(t[0] in {".", ",", ";", "!", "?"} for t in source[:index]):
            continue
        for cut in source[index+2:]:
            if not cut[0][0].isalpha() or not any(
                    row.pos == "verb" and row.mood == "indicative" for row in _lookup(cut[0].casefold(), "en")):
                continue
            relative_text = prefix + " " * (first.start()-len(prefix)) + raw[first.start():cut.start()]
            relative, rel_chain = only_chain(_parse_english_single(relative_text))
            subject = rel_chain.get("grammatical_subject") or {}
            if subject.get("span") != [source[0].start(), source[index-1].end()]:
                continue
            passive = rel_chain.get("voice") == "PASSIVE"
            if not passive and (rel_chain.get("voice") != "ACTIVE" or rel_chain.get("finite_auxiliary")):
                continue
            finite = rel_chain.get("finite_auxiliary" if passive else "finite_verb") or {}
            if finite.get("span") != [first.start(), first.end()]:
                continue
            if passive:
                participle = rel_chain.get("lexical_part") or {}
                agent = rel_chain.get("agent") or {}
                end = (agent.get("span") or participle.get("span") or [0, 0])[1]
            else:
                # Require independent coverage of all material inside the relative.
                # The chain's enclosing span alone does not attest an attachment.
                end = first.end()
                complements = sorted((g["span"] for g in relative["groups"]
                                      if g["function"] in {"DIRECT_OBJECT", "OBLIQUE"}),
                                     key=lambda span: span[0])
                for start, stop in complements:
                    if start < end or raw[end:start].strip():
                        break
                    end = stop
            if not end or raw[end:cut.start()].strip():
                continue
            matrix_text = prefix + " " * (cut.start()-len(prefix)) + raw[cut.start():]
            matrix, main_chain = only_chain(_parse_english_single(matrix_text))
            main_head = main_chain.get("finite_auxiliary") or main_chain.get("finite_verb") or {}
            if main_head.get("span", [None])[0] != cut.start():
                continue
            if (main_chain.get("grammatical_subject") or {}).get("span") != subject["span"]:
                continue
            layouts.append((marker, first, end, relative, matrix))
    if len(layouts) != 1:
        return None

    marker, first, end, relative, matrix = layouts[0]
    subject_group = next(g for g in relative["groups"] if g["function"] == "GRAMMATICAL_SUBJECT")
    node_index = {g["id"]: g for g in relative["groups"]}
    token_index = {t["id"]: t for t in relative["tokens"]}
    stacks = [subject_group["id"]]
    choices = [subject_group]
    while stacks:
        parent = stacks.pop()
        for edge in relative["dependencies"]:
            if edge["relation"] == "NOMINAL_COMPLEMENT" and edge["head"] == parent:
                child = node_index[edge["dependent"]]
                stacks.append(child["id"])
                choices.append(child)
    chain = relative["verbal_chain"]
    finite = (chain.get("finite_auxiliary") or {}).get("surface", "")
    finite = _CONTRACTIONS.get(finite, (None, finite, False))[1]
    observed = (_BE.get(finite) or _HAVE.get(finite) or set())
    finite_numbers = {n for person, n in observed if person == "3"}
    if not chain.get("finite_auxiliary") and chain.get("tense") == "PRESENT":
        lexical = (chain.get("finite_verb") or {}).get("surface", "")
        finite_numbers = {row.number for row in _lookup(lexical.casefold(), "en")
                          if row.pos == "verb" and row.mood == "indicative" and row.tense == "present"
                          and row.person == "3" and row.number in {"sg","pl"}}
    passive = chain.get("voice") == "PASSIVE"
    admissible = []
    for node in choices:
        noun_numbers = {r.get("number") for r in token_index.get(node.get("head_token_ref"), {}).get("nature_analyses", [])
                        if r.get("pos") == "noun" and r.get("number") in {"sg", "pl"}}
        if not finite_numbers or not noun_numbers or finite_numbers & noun_numbers:
            admissible.append(node)
    if not admissible:
        return None
    unresolved_antecedent = len(admissible) != 1
    # All probes used aligned whitespace, so the surviving token spans
    # already index the original source. Remap identities, not positions.
    global_tokens = {(token.start(), token.end()): f"t{i}" for i, token in enumerate(source, 1)}
    groups = [{"id": "g1", "kind": "UTTERANCE", "span": [0, len(raw)], "raw": raw,
               "function": "UTTERANCE", "status": "GROUNDED_IN_SOURCE"}]
    tokens = {}
    dependencies, agreements, alternatives, unresolved = [], [], [], []
    antecedent = None
    clause_refs = {}
    chains = []

    def remap(value, refs):
        if isinstance(value, dict):
            return {key: remap(item, refs) for key, item in value.items()}
        if isinstance(value, list):
            return [remap(item, refs) for item in value]
        return refs.get(value, value) if isinstance(value, str) else value

    relative_nominal_nodes = {subject_group["id"]}
    changed = True
    while changed:
        expanded = relative_nominal_nodes | {g["id"] for g in relative["groups"]
                                             if g.get("parent") in relative_nominal_nodes}
        changed = expanded != relative_nominal_nodes
        relative_nominal_nodes = expanded

    for kind, view in [("MATRIX_CLAUSE", matrix), ("RELATIVE_CLAUSE", relative)]:
        refs = {"g1": "g1"}
        for token in view["tokens"]:
            span = tuple(token["span"])
            refs[token["id"]] = global_tokens[span]
            tokens.setdefault(span, {**token, "id": global_tokens[span]})
        for group in view["groups"]:
            if group["kind"] == "UTTERANCE":
                continue
            if kind == "RELATIVE_CLAUSE" and group["id"] in relative_nominal_nodes:
                same = next(g for g in groups if g["kind"] == group["kind"]
                            and g["function"] == group["function"] and g["span"] == group["span"])
                refs[group["id"]] = same["id"]
                continue
            ref = f"g{len(groups)+1}"
            refs[group["id"]] = ref
            copied = remap(group, refs)
            copied["id"] = ref
            if group["function"] == "GRAMMATICAL_SUBJECT":
                antecedent = copied
            if group["kind"] == "CLAUSE":
                copied["function"] = kind
                clause_refs[kind] = ref
                if kind == "RELATIVE_CLAUSE":
                    copied.update(parent=clause_refs["MATRIX_CLAUSE"], span=[marker.start(), end])
                else:
                    antecedent_end = matrix["verbal_chain"]["grammatical_subject"]["span"][1]
                    matrix_start = end + len(raw[end:]) - len(raw[end:].lstrip())
                    copied["local_spans"] = [[group["span"][0], antecedent_end], [matrix_start, group["span"][1]]]
            if group["kind"] == "VERBAL_CHAIN":
                if kind == "RELATIVE_CLAUSE":
                    copied["span"] = [first.start(), end]
                copied["verbal_chain"]["source_text"] = raw[slice(*copied["span"])]
                chains.append(copied["verbal_chain"])
            if copied.get("span"):
                copied["raw"] = raw[slice(*copied["span"])]
            groups.append(copied)
        local_edges = view.get("dependencies", [])
        local_agreement = view.get("agreements", [])
        if kind == "RELATIVE_CLAUSE":
            local_edges = [edge for edge in local_edges if edge["head"] not in relative_nominal_nodes]
            if unresolved_antecedent or admissible[0]["id"] != subject_group["id"]:
                chosen_ref = (global_tokens[(marker.start(),marker.end())] if unresolved_antecedent
                              else refs[admissible[0]["id"]])
                chosen_span = ([marker.start(),marker.end()] if unresolved_antecedent else admissible[0]["span"])
                relative_subject = {"span": chosen_span, "text": raw[slice(*chosen_span)]}
                chains[-1]["grammatical_subject"] = relative_subject
                subject_roles = ("SUBJECT", "PATIENT") if passive else ("SUBJECT",)
                if passive:
                    chains[-1]["patient"] = relative_subject
                else:
                    # Active PATIENT belongs to the written object, even
                    # when the subject's antecedent stays unselected.
                    chains[-1]["agent"] = None
                    local_edges = [edge for edge in local_edges if edge["relation"] != "AGENT"]
                local_edges = [edge for edge in local_edges if edge["relation"] not in subject_roles]
                dependencies.extend({"head": refs["g3"], "dependent": chosen_ref, "relation": role,
                                     "source_rule": "english_bounded_subject_relative"}
                                    for role in subject_roles)
                local_agreement = []
        dependencies.extend(remap(local_edges, refs))
        agreements.extend(remap(local_agreement, refs))
        alternatives.extend(remap(view.get("alternatives", []), refs))
        unresolved.extend(remap(view.get("unresolved", []), refs))
    marker_span = (marker.start(), marker.end())
    marker_ref = global_tokens[marker_span]
    tokens[marker_span] = dict(id=marker_ref, raw=marker[0], normalized=marker[0].casefold(),
                               span=list(marker_span), nature_candidates=["PRONOUN"],
                               selected_nature="PRONOUN", functions=["RELATIVE_MARKER"],
                               lexical_status="CLOSED_CLASS", nature_analyses=[])
    rel_clause = clause_refs["RELATIVE_CLAUSE"]
    structural_relations = []
    if unresolved_antecedent:
        alternatives.append({"kind": "RELATIVE_ANTECEDENT_AMBIGUITY", "selected": None,
                             "candidate_spans": [node["span"] for node in admissible],
                             "relative_clause_ref": rel_clause, "relative_marker_ref": marker_ref,
                             "source_rule": "english_bounded_subject_relative",
                             "semantic_resolution": False, "verified_fact": False})
    else:
        target = refs[admissible[0]["id"]]
        dependencies.append({"head": target, "dependent": rel_clause, "relation": "RELATIVE_MODIFIER",
                             "source_rule": "english_bounded_subject_relative"})
        structural_relations.append({"kind": "RELATIVE_MODIFIES_NOMINAL", "source": rel_clause,
                    "antecedent_group_ref": target, "antecedent_span": admissible[0]["span"],
                    "relative_marker_ref": marker_ref, "semantic_resolution": False,
                    "source_rule": "english_bounded_subject_relative"})
    for edge in dependencies:
        head = next((g for g in groups if g["id"] == edge["head"]), None)
        if head and head["kind"] == "VERBAL_CHAIN":
            edge["source_clause_ref"] = head["parent"]
    status = "STRUCTURALLY_ANALYZED" if all(a["status"] == "STRUCTURALLY_ANALYZED"
                                            for a in (matrix, relative)) else "PARTIAL"
    analysis = {**matrix, "original": raw, "status": status, "tokens": [tokens[k] for k in sorted(tokens)],
                "groups": groups, "dependencies": dependencies, "agreements": agreements,
                "alternatives": alternatives, "unresolved": unresolved,
                "verbal_chain": chains[0], "verbal_chains": chains, "structural_clause_relations": structural_relations,
                "provenance": {**matrix["provenance"], "source_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                               "clause_segmentation": "bounded_subject_relative"}}
    return UtteranceFrame(raw=raw, normalized=" ".join(t["normalized"] for t in analysis["tokens"]),
                          missing=tuple(item["kind"] for item in unresolved), structural_analysis=analysis)




def _f10_x68_original_parse_english_utterance(raw: str) -> UtteranceFrame:
    """Project local nominal modifiers after clause and relative assembly."""
    frame = _parse_english_structure(raw)
    analysis = frame.structural_analysis or {}
    analysis = {**analysis, "antecedent_candidates": antecedent_candidates(raw, analysis),
                "alternatives": anchor_voice_alternatives(raw, analysis)}
    frame = replace(frame, structural_analysis=analysis)
    tokens = analysis.get("tokens", ())
    groups = analysis.get("groups", ())
    by_token = {token["id"]: token for token in tokens}
    by_group = {group["id"]: group for group in groups}
    candidates, determiners = {}, {}
    for noun in groups:
        head = by_token.get(noun.get("head_token_ref"))
        if noun.get("kind") != "NP" or head is None:
            continue
        start, end = noun["span"]
        head_start, head_end = head["span"]
        if not start <= head_start < head_end <= end:
            continue
        prefix = [token for token in tokens if start <= token["span"][0]
                  and token["span"][1] <= head_start]
        owner = noun
        while owner and owner.get("kind") != "CLAUSE":
            owner = by_group.get(owner.get("parent"))
        if owner is None:
            continue
        if prefix and prefix[0]["selected_nature"] == "DETERMINER" and prefix[0]["span"][0] == start:
            determiners.setdefault(prefix[0]["id"], []).append((noun, owner))
            prefix = prefix[1:]
        if not prefix or any(token["selected_nature"] != "ADJECTIVE" for token in prefix):
            continue
        for token in prefix:
            candidates.setdefault(token["id"], []).append((noun, owner))

    new_groups, new_edges = [], []
    children = {}
    rule = "english_written_prenominal_adjective"
    for token_ref, owners in candidates.items():
        if len(owners) != 1:
            continue
        noun, clause = owners[0]
        token = by_token[token_ref]
        group_id = f"g{len(groups) + len(new_groups) + 1}"
        new_groups.append({"id": group_id, "kind": "ADJP", "function": "MODIFIER",
                           "span": list(token["span"]), "raw": token["raw"],
                           "head": token["normalized"], "head_token_ref": token_ref,
                           "parent": noun["id"], "children": [],
                           "source_rule": rule, "status": "SOURCE_BOUND",
                           "verified_fact": False})
        new_edges.append({"relation": "MODIFIER", "head": noun["id"], "dependent": group_id,
                          "governor_span": list(noun["span"]), "dependent_span": list(token["span"]),
                          "source_clause_ref": clause["id"], "source_rule": rule,
                          "semantic_resolution": False, "verified_fact": False})
        children.setdefault(noun["id"], []).append(group_id)
    determiner_rule = "english_written_nominal_determiner"
    for token_ref, owners in determiners.items():
        if len(owners) != 1:
            continue
        noun, clause = owners[0]
        new_edges.append({"relation": "DETERMINER", "head": noun["id"], "dependent": token_ref,
                          "governor_span": list(noun["span"]), "dependent_span": list(by_token[token_ref]["span"]),
                          "source_clause_ref": clause["id"], "source_rule": determiner_rule,
                          "semantic_resolution": False, "verified_fact": False})
    if not new_edges:
        return frame

    related_groups = [dict(group, children=[*group.get("children", ()), *children[group["id"]]])
                      if group["id"] in children else group for group in groups]
    rule_definition = {"id": rule,
        "input": "existing source-bound NP head and contiguous selected adjectival prefix",
        "output": "prenominal ADJP with a local MODIFIER dependency",
        "conditions": "one eligible nominal governor; competing lexical readings remain available",
        "authority_created": False, "semantic_truth_created": False}
    return replace(frame, structural_analysis={**analysis, "groups": related_groups + new_groups,
                   "dependencies": [*analysis.get("dependencies", ()), *new_edges],
                   "rule_definitions": [*analysis.get("rule_definitions", ()), rule_definition, {
                       "id": determiner_rule, "input": "source-bound NP and its overt initial determiner",
                       "output": "NP-to-determiner dependency", "conditions": "unique nominal governor",
                       "authority_created": False, "semantic_truth_created": False}]})


def _parse_english_structure(raw: str) -> UtteranceFrame:
    """Parse bounded top-level English clauses and merge source-bound outputs.

    This wrapper splits only when each side independently yields an overt
    subject-to-predicate dependency. It does not infer omitted subjects or
    semantic relations across clauses.
    """
    if not isinstance(raw, str) or not raw:
        return _parse_english_single(raw)

    parts = None
    unpunctuated_marker = None
    subordinate = re.match(r"\s*(when|because|although|if|while|after|before)\b", raw, re.I)
    if subordinate:
        comma = raw.find(",", subordinate.end())
        if comma >= 0:
            left_start = subordinate.end()
            while left_start < comma and raw[left_start].isspace():
                left_start += 1
            right_start = comma + 1
            while right_start < len(raw) and raw[right_start].isspace():
                right_start += 1
            if left_start < comma and right_start < len(raw):
                parts = [(left_start, comma, "SUBORDINATE"), (right_start, len(raw), "MATRIX")]
    if parts is None:
        # A comma followed by an overt subordinator can introduce a postposed
        # clause. Keep this structural split symmetric with the fronted form;
        # require both sides to contain independently evidenced clauses.
        for match in re.finditer(r",\s*(when|because|although|if|while|after|before)\b", raw, re.I):
            left_start, left_end = 0, match.start()
            right_start = match.end()
            while left_start < left_end and raw[left_start].isspace():
                left_start += 1
            while left_end > left_start and raw[left_end - 1].isspace():
                left_end -= 1
            while right_start < len(raw) and raw[right_start].isspace():
                right_start += 1
            if left_start >= left_end or right_start >= len(raw):
                continue
            left_probe = _parse_english_structure(raw[left_start:left_end])
            right_probe = _parse_english_structure(raw[right_start:])
            if (_has_overt_subject_clause(left_probe) and _has_overt_subject_clause(right_probe)):
                parts = [(left_start, left_end, "MATRIX"), (right_start, len(raw), "SUBORDINATE")]
                break
    if parts is None and not any(quote in raw for quote in '"????'):
        # Start at the right edge. Recursion then preserves an earlier
        # subordinate boundary without deciding where this later one attaches.
        markers = list(re.finditer(r"\b(when|because|although|if|while|after|before)\b", raw, re.I))
        for marker in reversed(markers):
            left_start = len(raw) - len(raw.lstrip())
            left_end = len(raw[:marker.start()].rstrip())
            right_start = marker.end()
            while right_start < len(raw) and raw[right_start].isspace():
                right_start += 1
            if left_start >= left_end or right_start >= len(raw):
                continue
            left_probe = _parse_english_structure(raw[left_start:left_end])
            right_probe = _parse_english_structure(raw[right_start:])
            if _has_overt_subject_clause(left_probe) and _has_overt_subject_clause(right_probe):
                unpunctuated_marker = list(marker.span())
                parts = [(left_start, left_end, "MATRIX"), (right_start, len(raw), "SUBORDINATE")]
                break
    if parts is None:
        for match in re.finditer(r"\b(and|but)\b", raw, re.I):
            left_end, right_start = match.start(), match.end()
            while left_end and raw[left_end - 1].isspace():
                left_end -= 1
            while right_start < len(raw) and raw[right_start].isspace():
                right_start += 1
            left_start = 0
            while left_start < left_end and raw[left_start].isspace():
                left_start += 1
            if left_start >= left_end or right_start >= len(raw):
                continue
            # Probe each side through the same bounded recursive segmenter.
            # A side may itself contain several coordinated clauses; testing
            # it as one single-clause parse rejects valid deep compositions
            # and causes the outer parse to fall back to one oversized VP.
            left_probe = _parse_english_structure(raw[left_start:left_end])
            right_probe = _parse_english_structure(raw[right_start:])
            if (_has_overt_subject_clause(left_probe) and _has_overt_subject_clause(right_probe)):
                parts = [(left_start, left_end, "COORDINATE"), (right_start, len(raw), "COORDINATE")]
                break
    if not parts:
        relative = _parse_bounded_subject_relative(raw)
        return relative if relative is not None else _parse_english_single(raw)

    parsed = []
    for start, end, kind in parts:
        while start < end and raw[start].isspace():
            start += 1
        while end > start and raw[end - 1].isspace():
            end -= 1
        # Parse the right-hand segment through this bounded wrapper as well.
        # This permits an independently evidenced clause chain to be split
        # recursively instead of collapsing every suffix after the first
        # coordinator into one oversized clause.
        frame = _parse_english_structure(raw[start:end])
        if not _has_overt_subject_clause(frame):
            return _parse_english_single(raw)
        parsed.append((start, end, kind, frame))

    global_matches = list(_TOKEN.finditer("".join("'" if c in "’‘`´" else c.lower() for c in raw)))
    global_span_to_ref = {(m.start(), m.end()): f"t{i}" for i, m in enumerate(global_matches, 1)}
    tokens_by_span = {}
    groups = [{"id": "g1", "kind": "UTTERANCE", "span": [0, len(raw)], "raw": raw,
               "function": "UTTERANCE", "status": "GROUNDED_IN_SOURCE"}]
    dependencies = []
    agreements = []
    unresolved = []
    alternatives = []
    chains = []
    structural_relations = []
    statuses = []

    def shift_nested(value, offset, ref_map):
        if isinstance(value, (list, tuple)):
            return [shift_nested(item, offset, ref_map) for item in value]
        if isinstance(value, dict):
            output = {}
            for key, item in value.items():
                if key in {"local_spans", "candidate_spans"}:
                    output[key] = [[a + offset, b + offset] for a, b in item]
                    continue
                if key == "span" or key.endswith("_span") or key == "source_span":
                    if isinstance(item, (list, tuple)) and len(item) == 2 and all(isinstance(x, int) for x in item):
                        output[key] = [item[0] + offset, item[1] + offset]
                        continue
                if key == "host_domains":
                    output[key] = [[ref_map.get(ref, ref) for ref in domain] for domain in item]
                    continue
                if key in {"candidate_host_refs", "candidate_dependent_refs", "host_clause_refs", "children"}:
                    output[key] = [ref_map.get(ref, ref) for ref in item]
                    continue
                if (key.endswith("_ref") or key in {"source", "head", "dependent"}) and isinstance(item, str) and item in ref_map:
                    output[key] = ref_map[item]
                else:
                    output[key] = shift_nested(item, offset, ref_map)
            return output
        return value

    for start, end, kind, frame in parsed:
        analysis = frame.structural_analysis or {}
        local_token_spans = {}
        ref_map = {}
        for token in analysis.get("tokens", ()):
            old_span = tuple(token.get("span", ()))
            shifted = (old_span[0] + start, old_span[1] + start)
            local_token_spans[token.get("id")] = shifted
            ref_map[token.get("id")] = global_span_to_ref.get(shifted, token.get("id"))
            copied = dict(token)
            copied["span"] = list(shifted)
            copied["id"] = ref_map[token.get("id")]
            tokens_by_span[shifted] = copied
        clause_count = sum(g.get("kind") == "CLAUSE" for g in analysis.get("groups", ()))
        local_group_map = {g.get("id"): f"g{len(groups) + i}"
                           for i, g in enumerate((g for g in analysis.get("groups", ())
                                                  if g.get("kind") != "UTTERANCE"), 1)}
        endpoint_map = {**local_group_map, **ref_map}
        # The clause group itself becomes the source-bound local clause.
        for group in analysis.get("groups", ()):
            if group.get("kind") == "UTTERANCE":
                continue
            copied = shift_nested(group, start, endpoint_map)
            old_id = group.get("id")
            copied["id"] = local_group_map[old_id]
            parent = group.get("parent")
            copied["parent"] = local_group_map.get(parent, "g1")
            if group.get("kind") == "CLAUSE" and clause_count == 1:
                copied["function"] = "SUBORDINATE_CLAUSE" if kind == "SUBORDINATE" else (
                    "COORDINATED_CLAUSE" if kind == "COORDINATE" else "MATRIX_CLAUSE")
            span = copied.get("span")
            if span:
                copied["raw"] = raw[span[0]:span[1]]
            groups.append(copied)
            if group.get("kind") == "VERBAL_CHAIN":
                chains.append(copied.get("verbal_chain", {}))
        dependencies.extend(shift_nested(analysis.get("dependencies", ()), start, endpoint_map))
        agreements.extend(shift_nested(analysis.get("agreements", ()), start, endpoint_map))
        unresolved.extend(shift_nested(analysis.get("unresolved", ()), start, endpoint_map))
        # Regenerate packed groupings only after the final clause references
        # and connector offsets are available.
        alternatives.extend(shift_nested([a for a in analysis.get("alternatives", ())
                                         if a.get("kind") != "ORDERED_COORDINATION_GROUPINGS"], start, endpoint_map))
        structural_relations.extend(shift_nested(analysis.get("structural_clause_relations", ()), start, endpoint_map))
        statuses.append(analysis.get("status", "PARTIAL"))

    # Include conjunctions, subordinators and punctuation omitted by the clause
    # parses as source tokens, without assigning them a grammatical role.
    for i, match in enumerate(global_matches, 1):
        span = (match.start(), match.end())
        if span not in tokens_by_span:
            surface = raw[span[0]:span[1]]
            normalized = match.group()
            connector_nature = ("SUBORDINATOR" if normalized in {"when", "because", "although", "if", "while", "after", "before"}
                                else "COORDINATOR" if normalized in {"and", "but"} else "UNKNOWN")
            connector_functions = ["CLAUSE_CONNECTIVE"] if connector_nature != "UNKNOWN" else []
            tokens_by_span[span] = {"id": f"t{i}", "raw": surface, "normalized": normalized,
                "span": list(span), "nature_candidates": [connector_nature], "selected_nature": connector_nature,
                "functions": connector_functions, "lexical_status": "CLOSED_CLASS" if connector_nature != "UNKNOWN" else "UNRESOLVED", "nature_analyses": [],
                "morphological_alternatives": []}
    tokens = [tokens_by_span[span] for span in sorted(tokens_by_span)]
    for i, token in enumerate(tokens, 1):
        token["id"] = f"t{i}"
    # Rebuild all token references against the final source-order token IDs.
    # IDs already match source order for all parsed tokens; the only gaps are
    # separators and punctuation, so dependency endpoints remain stable.
    clauses = sorted((g for g in groups if g.get("kind") == "CLAUSE" and g.get("parent") == "g1"),
                     key=lambda g: tuple(g.get("span", (0, 0))))
    clause_link = []
    leading_subordinator = re.match(
        r"\s*(when|because|although|if|while|after|before)\b", raw, re.I)
    if unpunctuated_marker is not None:
        marker_start, marker_end = unpunctuated_marker
        hosts = [g for g in clauses if g["span"][1] <= marker_start]
        dependents = [g for g in clauses if g["span"][0] >= marker_end]
        # A clause-final object can itself be a nominal attachment site.
        group_index = {g["id"]:g for g in groups}
        left_end = parts[0][1]
        nominal_hosts = [
            d["dependent"] for d in dependencies
            if d["relation"] in {"DIRECT_OBJECT", "OBLIQUE_COMPLEMENT"}
            and (node := group_index.get(d["dependent"]))
            and node["kind"] == "NP" and node["span"][1] == left_end
        ]
        source_rule = "overt_postposed_subordinator_and_two_subject_predicate_domains"
        if len(hosts) == len(dependents) == 1 and not nominal_hosts:
            host, dependent = hosts[0], dependents[0]
            clause_link.append({"relation": "SUBORDINATION", "head": host["id"],
                "dependent": dependent["id"], "source_rule": source_rule,
                "marker_span": unpunctuated_marker, "governor_span": list(host["span"]),
                "dependent_span": list(dependent["span"]), "source_clause_ref": dependent["id"],
                "temporal_or_causal_relation_selected": False})
        else:
            alternatives.append({"kind": "POSTPOSED_SUBORDINATE_ATTACHMENT",
                "candidate_host_refs": [g["id"] for g in hosts] + nominal_hosts,
                "candidate_dependent_refs": [g["id"] for g in dependents],
                "marker_span": unpunctuated_marker, "selected": None,
                "source_rule": source_rule, "semantic_resolution": False,
                "verified_fact": False})
    for i, (left, right) in enumerate(zip(clauses, clauses[1:])):
        left_span, right_span = left.get("span", (0, 0)), right.get("span", (0, 0))
        gap = raw[left_span[1]:right_span[0]].casefold()
        if i == 0 and leading_subordinator and "," in gap:
            left["function"] = "SUBORDINATE_CLAUSE"
            right["function"] = "MATRIX_CLAUSE"
            clause_link.append({"relation": "SUBORDINATION", "head": right["id"],
                "dependent": left["id"], "source_rule": "fronted_subordinator_and_comma",
                "temporal_or_causal_relation_selected": False})
        elif re.match(r",\s*(when|because|although|if|while|after|before)\b", gap, re.I):
            left["function"] = "MATRIX_CLAUSE"
            right["function"] = "SUBORDINATE_CLAUSE"
            clause_link.append({"relation": "SUBORDINATION", "head": left["id"],
                "dependent": right["id"], "source_rule": "postposed_subordinator_and_comma",
                "temporal_or_causal_relation_selected": False})
        elif re.search(r"\b(and|but)\b", gap):
            if left.get("function") == "CLAUSE":
                left["function"] = "COORDINATED_CLAUSE"
            if right.get("function") == "CLAUSE":
                right["function"] = "COORDINATED_CLAUSE"
            clause_link.append({"relation": "COORDINATION", "head": left["id"],
                "dependent": right["id"], "source_rule": "overt_and_or_but_clause_boundary",
                "conjunct_semantics_selected": False})
    if leading_subordinator and leading_subordinator.group(1).casefold() == "when" and len(clauses)>2:
        front, matrix, *following = clauses
        relation = next((d for d in clause_link if d.get("source_rule") == "fronted_subordinator_and_comma"
                         and d["dependent"] == front["id"] and d["head"] == matrix["id"]), None)
        by_pair = {(d["head"], d["dependent"]) for d in clause_link if d["relation"] == "COORDINATION"}
        hosts = [matrix["id"]]
        for candidate in following:
            if (hosts[-1], candidate["id"]) not in by_pair:
                break
            hosts.append(candidate["id"])
        if relation is not None and len(hosts)>1:
            clause_link.remove(relation)
            alternatives.append({"kind":"PREPOSED_TEMPORAL_SCOPE","subordinate_clause_ref":front["id"],
                                 "host_clause_refs":hosts,"host_domains":temporal_host_domains(hosts),
                                 "connector_span":list(leading_subordinator.span(1)),"selected":None,
                                 "source_rule":"fronted_subordinator_and_coordinated_matrix",
                                 "semantic_resolution":False,"verified_fact":False})
    existing_links = {(d.get("relation"), d.get("head"), d.get("dependent"))
                      for d in dependencies
                      if d.get("relation") in {"COORDINATION", "SUBORDINATION"}}
    dependencies.extend(d for d in clause_link
                        if (d["relation"], d["head"], d["dependent"]) not in existing_links)
    alternatives.extend(coordination_groupings(raw, groups, dependencies))
    first_chain = chains[0] if chains else None
    identity = next((a.get("provenance", {}).get("corpus_identity") for _, _, _, f in parsed
                     if (a := (f.structural_analysis or {}))), {})
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    status = "STRUCTURALLY_ANALYZED" if all(s == "STRUCTURALLY_ANALYZED" for s in statuses) else "PARTIAL"
    rule_definitions = [rule for _, _, _, frame in parsed
                        for rule in (frame.structural_analysis or {}).get("rule_definitions", ())]
    analysis = {"schema": "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1", "original": raw, "language": "en",
        "status": status, "tokens": tokens, "groups": groups, "dependencies": dependencies,
        "agreements": agreements, "unresolved": unresolved, "alternatives": alternatives,
        "structural_clause_relations": structural_relations,
        "verbal_chain": first_chain, "verbal_chains": chains,
        "surface_act": "interrogative" if raw.rstrip().endswith("?") else "declarative",
        "provenance": {"language_selection": "explicit_caller_argument", "source_sha256": digest,
                       "corpus_identity": identity, "analysis_sources": "english_only_corpus_rows_and_closed_auxiliary_paradigm",
                       "clause_segmentation": "bounded_overt_subject_predicate_segments"},
        "authority": "KX108_ONLY", "verified_fact": False,
        "rule_definitions": rule_definitions,
        "boundary": {"readonly": True, "decision_authority": "KX108_ONLY", "memory_write": False, "emits_act": False}}
    return UtteranceFrame(raw=raw, normalized=" ".join(t["normalized"] for t in tokens),
        missing=tuple(item["kind"] for item in unresolved), structural_analysis=analysis)


def _has_overt_subject_clause(frame: UtteranceFrame) -> bool:
    analysis = frame.structural_analysis or {}
    return bool(any(dep.get("relation") == "SUBJECT" for dep in analysis.get("dependencies", ()))
                and any(group.get("kind") == "VERBAL_CHAIN" for group in analysis.get("groups", ())))


def parse_english_utterance(raw: str) -> UtteranceFrame:
    frame = _f10_x68_original_parse_english_utterance(raw)
    from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific.x66_x68_producer_projection import enrich_native_frame
    return enrich_native_frame(raw, frame)
