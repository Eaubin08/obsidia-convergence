"""P6: evidence-bearing expressive observations, never semantic authority.

No phonetic lexicon, semantic type ontology or idiom classifier is invented.
All offsets refer to the original native expression (Python character offsets).
"""
from collections import defaultdict
from copy import deepcopy
import re

from brody.linguistic.communication import digest
from brody.linguistic.meaning_modifiers import project_meaning_modifiers
from brody.linguistic.lexical_corpus import get_senses_and_synonyms
from brody.linguistic.verse_evidence import (
    apply_freedict_word_evidence, apply_french_versification_evidence,
    apply_phonetic_evidence, check_sound_constraint)


SEMANTIC_GAPS = (
    'METAPHOR', 'PERSONIFICATION', 'HYPERBOLE', 'LITOTES', 'EUPHEMISM',
    'OXYMORON', 'PARADOX', 'METONYMY', 'SYNECDOCHE',
)


def _lexical_forms(token):
    return sorted({token['normalized']} | {
        a['lemma'] for a in token['nature_analyses'] if a.get('lemma')})


def analyze_verse_form(text, *, phonetic_evidence=None, freedict_word_evidence=None):
    """Textual lines are candidate verses; graphies never become sounds."""
    lines = []
    offset = 0
    for part in text.splitlines(keepends=True):
        raw = part.rstrip('\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029')
        words = list(re.finditer(r"[^\W\d_]+(?:['’][^\W\d_]+)*", raw))
        lines.append(dict(line_ref='line:' + str(len(lines) + 1), raw=raw,
            span=[offset, offset + len(raw)], blank=not raw.strip(),
            words=[dict(raw=m.group(), span=[offset+m.start(), offset+m.end()]) for m in words],
            orthographic_ending=words[-1].group().casefold() if words else None,
            phonetic_syllables=None, orthographic_syllables=None,
            metric_counts=[], pronunciations=[], status='UNRESOLVED',
            uncertainty=['NO_PHONETIC_OR_SYLLABIFICATION_RESOURCE',
                'E_CADUC_ELISION_DIAERESIS_SYNAERESIS_NOT_RESOLVED']))
        offset += len(part)
    by_text = defaultdict(list)
    for line in lines:
        if not line['blank']:
            by_text[line['raw']].append(line['line_ref'])
    result = dict(lines=lines, verse_boundaries='TEXTUAL_LINES_ONLY',
        repeated_lines=[dict(text=k, line_refs=v, interpretation='REFRAIN_CANDIDATE')
                        for k, v in by_text.items() if len(v) > 1],
        rhyme_scheme=None, rhymes=[], alliterations=[], assonances=[],
        phonetic_status='UNRESOLVED', meter_status='UNRESOLVED',
        uncertainty=['ORTHOGRAPHIC_ENDINGS_DO_NOT_ESTABLISH_RHYME',
                     'NO_RHYTHMIC_OR_SYNTACTIC_PARALLELISM_INFERRED'])
    result = apply_phonetic_evidence(result, text, phonetic_evidence)
    return apply_freedict_word_evidence(result, freedict_word_evidence)


def _lexical_usage_notes(frame, tokens):
    """Expose dictionary labels without classifying the utterance by its lemma."""
    notes = {}
    for token in tokens:
        if token['selected_nature'] == 'PUNCTUATION':
            continue
        for lemma in _lexical_forms(token):
            for sense in get_senses_and_synonyms(lemma):
                if sense.source_id != 'xmlittre_fr':
                    continue
                markers = list(re.finditer(r'\bFig\.|\bFigurément\b|\bLocution\b', sense.definition))
                if not markers:
                    continue
                key = (sense.source_id, sense.sense_id, sense.lemma)
                if key not in notes:
                    notes[key] = dict(lexical_evidence=sense.to_dict(), token_refs=[],
                        markers=[dict(raw=m.group(), definition_span=[m.start(), m.end()]) for m in markers],
                        status='DOCUMENTED_LEXICAL_USAGE_NOT_TEXT_CLASSIFICATION',
                        uncertainties=['FLATTENED_SENSE_MAY_MIX_LITERAL_AND_FIGURATIVE_USAGES',
                            'INGESTION_LIMIT_FIRST_FOUR_SENSES_AND_400_CHARACTERS',
                            'SOURCE_NOTE_DOES_NOT_SELECT_INPUT_INTERPRETATION'])
                if token['id'] not in notes[key]['token_refs']:
                    notes[key]['token_refs'].append(token['id'])
    return list(notes.values())


def project_expressive_structures(frame, *, dialogue=None, turn_ref=None, phonetic_evidence=None,
                                 include_stored_lexicon=False, lexical_language='fr',
                                 french_versification_evidence=None):
    """Consume P1–P5; leave literal candidates and scope untouched.

    Multiword lookup covers contiguous native word sequences of 2–8 tokens.
    Attestation alone proves neither idiomaticity nor a figurative reading.
    """
    p5 = project_meaning_modifiers(frame, dialogue=dialogue, turn_ref=turn_ref)
    sa = frame.structural_analysis
    tokens = sa['tokens']
    groups = sa['groups']
    if type(include_stored_lexicon) is not bool:
        raise ValueError('P6_INVALID_LEXICAL_RECOVERY_OPTION')
    verse = analyze_verse_form(frame.raw, phonetic_evidence=phonetic_evidence)
    if french_versification_evidence is not None:
        verse = apply_french_versification_evidence(verse, frame.raw,
            french_versification_evidence, frame=frame)
    result = dict(schema='BRODY_LANGUAGE_EXPRESSIVE_STRUCTURES_V0',
        original_expression=frame.raw, native_meaning=p5,
        literal_readings=[dict(status='LITERAL_CANDIDATE', contents=deepcopy(p5['contents']),
            operators=deepcopy(p5['operators']), verified_fact=False)],
        devices=[], expressions=[], repetitions=[],
        verse=verse,
        boundary=deepcopy(p5['boundary']),
        provenance=dict(p1_structure_sha256=digest(sa), p5_sha256=digest(p5), persistence='NONE'),
        coverage=dict(comparison='SURFACE_CANDIDATE_ONLY', opposition='ATTESTED_LEXICAL_RELATION_ONLY',
            token_repetition='NATIVE_TOKENS_ONLY_NOT_RAW_TEXT_COUNT',
            multiword='EXACT_CONTIGUOUS_2_TO_8_NATIVE_TOKENS',
            unsupported_semantic_families=list(SEMANTIC_GAPS)),
        uncertainties=['NO_FIGURATIVE_INTERPRETATION_SELECTED',
                       'NO_SEMANTIC_TYPE_OR_PART_WHOLE_ONTOLOGY'])
    result['lexical_usage_notes'] = _lexical_usage_notes(frame, tokens)
    if include_stored_lexicon:
        from brody.linguistic.corpus_recovery import recover_stored_lexicon
        forms = sorted({form for token in tokens if token['selected_nature'] != 'PUNCTUATION'
                        for form in _lexical_forms(token)})
        result['stored_lexical_recovery'] = recover_stored_lexicon(forms, language=lexical_language)
        result['lexical_evidence_categories'] = dict(
            attested_relations='ATTESTED_LEXICAL_RELATION_WITHIN_PINNED_STORED_LISTS',
            figurative_notes='FIGURATIVE_USAGE_EVIDENCE_NOT_INPUT_CLASSIFICATION',
            contextual_interpretation='UNRESOLVED')
    # Very narrow documentary match: the complete expression must equal the
    # phrase before a comma immediately after a plain Fig. label. No inflection
    # expansion, fuzzy matching or extraction from unlabeled dictionary prose.
    result['documented_usage_candidates'] = []
    for note in result['lexical_usage_notes']:
        definition = note['lexical_evidence']['definition']
        for match in re.finditer(r'\bFig\.\s+([^,.;!?]+),', definition):
            source_phrase = match.group(1)
            phrase = source_phrase.strip()
            start = match.start(1) + len(source_phrase) - len(source_phrase.lstrip())
            end = match.end(1) - (len(source_phrase) - len(source_phrase.rstrip()))
            expression = re.fullmatch(r'\s*(' + re.escape(phrase) + r')[.!?]?\s*', frame.raw, re.I)
            if expression:
                result['documented_usage_candidates'].append(dict(
                    status='DOCUMENTED_FIGURATIVE_USAGE_CANDIDATE',
                    interpretation='SOURCE_DOCUMENTED_USAGE_ONLY',
                    expression_span=list(expression.span(1)),
                    definition_span=[start, end],
                    lexical_evidence=deepcopy(note['lexical_evidence']),
                    alternatives=['LITERAL_CANDIDATE', 'FIGURATIVE_CANDIDATE'],
                    uncertainties=list(note['uncertainties']), verified_fact=False))

    def evidence(ts):
        return dict(token_refs=[t['id'] for t in ts], spans=[t['span'][:] for t in ts],
                    p1_structure_sha256=digest(sa))

    # A postposed comme + nominal segment is only a comparative surface candidate.
    # Clause-initial causal comme, finite subordinate clauses and punctuation stop it.
    for i, marker in enumerate(tokens):
        if marker['normalized'] != 'comme' or i == 0:
            continue
        right = []
        for t in tokens[i+1:]:
            if t['selected_nature'] == 'PUNCTUATION':
                break
            right.append(t)
        if not right or not any(t['selected_nature'] == 'NOUN' for t in right):
            continue
        if any(t['selected_nature'] == 'VERB' for t in right):
            continue
        units = [u for u in frame.units if u.span[0] < marker['span'][0]]
        if not units:
            continue
        nearest = max(u.span[0] for u in units)
        owners = [u for u in units if u.span[0] == nearest]
        if len(owners) != 1:
            continue
        owner = owners[0]
        subjects = [g for g in groups if g['function'] == 'SUBJECT'
                    and g.get('predicate_ref') == owner.id]
        if len(subjects) != 1 or subjects[0]['span'][1] > marker['span'][0]:
            continue
        # Do not connect across an intervening sentence, line, or clause boundary.
        between = frame.raw[subjects[0]['span'][0]:right[-1]['span'][1]]
        if re.search(r'[.!?;\n\r,]', between):
            continue
        endpoints = [g['id'] for g in groups
            if g.get('predicate_ref') == owner.id
            and g['function'] in {'SUBJECT', 'DIRECT_OBJECT', 'INDIRECT_OBJECT'}
            and g['span'][1] <= marker['span'][0]]
        result['devices'].append(dict(kind='COMPARISON', status='UNRESOLVED',
            compared_group_candidates=endpoints, attachment_status='UNRESOLVED',
            marker=evidence([marker]),
            comparator=dict(text=frame.raw[right[0]['span'][0]:right[-1]['span'][1]],
                            **evidence(right)),
            expressed_predicate_ref=owner.id, common_property=None,
            source_rule='POSTPOSED_COMME_NOMINAL_SURFACE',
            alternatives=['LITERAL_COMPARISON', 'FIGURATIVE_CANDIDATE', 'ROLE_OR_MANNER'],
            uncertainty=['COMPARATIVE_ATTACHMENT_AND_SHARED_PROPERTY_UNRESOLVED'],
            verified_fact=False))

    # Relations are returned with their source sense, never guessed from spelling.
    words = [t for t in tokens if t['selected_nature'] != 'PUNCTUATION']
    for i, left in enumerate(words):
        for form in _lexical_forms(left):
            for sense in get_senses_and_synonyms(form):
                if not sense.source_id or not sense.antonyms:
                    continue
                for right in words[i+1:]:
                    matches = sorted(set(sense.antonyms) & set(_lexical_forms(right)))
                    if matches:
                        result['devices'].append(dict(kind='LEXICAL_OPPOSITION',
                            status='SUPPORTED_INTERPRETATION',
                            interpretation='LEXICAL_RELATION_ONLY', **evidence([left, right]),
                            source_rule='CORPUS_EXPLICIT_ANTONYM', matches=matches,
                            lexical_evidence=sense.to_dict(),
                            alternatives=['LITERAL_CANDIDATE', 'EXPRESSIVE_OPPOSITION_CANDIDATE'],
                            uncertainty=['RHETORICAL_FUNCTION_AND_SENSE_SELECTION_UNRESOLVED'],
                            verified_fact=False))

    # Never skip punctuation or change word forms to force an idiomatic match.
    for i in range(len(tokens)):
        for width in range(2, min(8, len(tokens)-i)+1):
            seq = tokens[i:i+width]
            if any(t['selected_nature'] == 'PUNCTUATION' for t in seq):
                break
            raw = frame.raw[seq[0]['span'][0]:seq[-1]['span'][1]]
            key = ' '.join(t['normalized'] for t in seq)
            if ' '.join(raw.casefold().split()) != key:
                continue
            senses = [s.to_dict() for s in get_senses_and_synonyms(key) if s.source_id]
            if senses:
                result['expressions'].append(dict(text=raw, **evidence(seq),
                    status='LEXICAL_MULTIWORD_ATTESTED', lexical_evidence=senses,
                    alternatives=['LITERAL_CANDIDATE', 'IDIOMATICITY_UNRESOLVED'],
                    uncertainty=['SENSE_DEFINITIONS_PRESERVED_NOT_AUTOMATICALLY_SELECTED']))
    occurrences = defaultdict(list)
    for t in words:
        occurrences[t['normalized']].append(t)
    result['repetitions'] = [dict(form=k, **evidence(ts), kind='TOKEN_REPETITION',
        status='SUPPORTED_INTERPRETATION', interpretation='TEXTUAL_REPETITION_ONLY')
        for k, ts in occurrences.items() if len(ts) > 1]
    return result


def verify_composition(frame, constraints, *, phonetic_evidence=None):
    """Evaluate an existing production, without generating or granting an action.

    Supported: exact nonblank line count and minimum normalized token repetition.
    Token counts concern P1 tokens, which can normalize raw adjacent repetitions.
    Semantic figure, rhyme, metre and preservation constraints stay UNKNOWN.
    """
    projection = project_expressive_structures(frame, phonetic_evidence=phonetic_evidence)
    checks = []
    for constraint in constraints:
        kind = constraint.get('kind')
        verdict = 'UNKNOWN'
        reason = 'UNSUPPORTED_CONSTRAINT_OR_MISSING_EVIDENCE'
        if kind == 'LINE_COUNT':
            count = constraint.get('count')
            if type(count) is not int or count < 0:
                raise ValueError('P6_INVALID_LINE_COUNT')
            actual = sum(not line['blank'] for line in projection['verse']['lines'])
            verdict = 'PASS' if actual == count else 'FAIL'
            reason = dict(nonblank_lines=actual)
        elif kind == 'TOKEN_REPETITION':
            form = constraint.get('form')
            count = constraint.get('count')
            if not isinstance(form, str) or not form or type(count) is not int or count < 1:
                raise ValueError('P6_INVALID_REPETITION')
            actual = sum(t['normalized'] == form.casefold()
                         for t in frame.structural_analysis['tokens']
                         if t['selected_nature'] != 'PUNCTUATION')
            verdict = 'PASS' if actual >= count else 'FAIL'
            reason = dict(token_count=actual)
        elif kind in {'PHONETIC_SYLLABLE_COUNT', 'PHONETIC_TAIL_SCHEME', 'METER', 'RHYME_SCHEME'}:
            verdict, reason = check_sound_constraint(projection['verse'], constraint)
        checks.append(dict(constraint=deepcopy(constraint), verdict=verdict, evidence=reason))
    verdict = ('FAIL' if any(c['verdict'] == 'FAIL' for c in checks) else
               'UNKNOWN' if not checks or any(c['verdict'] == 'UNKNOWN' for c in checks) else 'PASS')
    return dict(schema='BRODY_EXPRESSIVE_CONSTRAINT_CHECK_V0', verdict=verdict,
        checks=checks, source_sha256=digest(frame.raw), boundary=projection['boundary'],
        phonetic_evidence_status=projection['verse']['phonetic_evidence_status'],
        phonetic_conformity_established=False,
        generation_performed=False)
