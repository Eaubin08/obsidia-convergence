"""Conditional French verse-meter and rhyme candidates built on P6-E/F/G.

This module does not infer pronunciation from spelling. It accepts explicit
P1-token to FreeDict-lemma bindings, revalidates each P6-G object from its
P6-F provenance, and keeps classical-rule results conditional on the pinned
edition's unverified notation. Contemporary performance is not modeled.
"""
from copy import deepcopy
from itertools import product
import re

from brody.linguistic.communication import digest
from brody.linguistic.freedict_phonetics import (
    IPA_VOWEL_SYMBOLS, PINNED_SHA256, SOURCE_ID, SOURCE_URL,
    decode_freedict_pronunciation,
)
from brody.linguistic.phonetic_prosody import (
    SCHEMA as G_SCHEMA, analyze_freedict_final_sounds,
    analyze_freedict_syllabification,
)


METER_SCHEMA = 'BRODY_P6_H1_FRENCH_METER_V1'
RHYME_SCHEMA = 'BRODY_P6_H2_FRENCH_RHYME_V1'
SCHEMA = 'BRODY_P6_H_FRENCH_VERSIFICATION_V1'
MAX_ALTERNATIVES = 256
MAX_STANZA_LINES = 12
CONVENTIONS = {'CLASSICAL_FRENCH', 'CONTEMPORARY_FRENCH'}
METRIC_SOURCE = (
    'Université de Genève, FRAMO, Versification, I.2.2-I.2.3: décompte, '
    'e caduc, hiatus et synérèse/diérèse')
METRIC_SOURCE_URL = (
    'https://www.unige.ch/lettres/framo/enseignements/methodes/versification/vrintegr.html')
RHYME_SOURCE = (
    'Université de Genève, FRAMO, Versification, III.2.1.1: forme et qualité des rimes')
RHYME_SOURCE_URL = (
    'https://www.unige.ch/lettres/framo/enseignements/methodes/versification/vr032110.html')
PHONOLOGICAL_RIME_SOURCE = (
    'Plénat (1991), Remarques sur la structure de la rime en français standard')
PHONOLOGICAL_RIME_SOURCE_URL = (
    'https://www.persee.fr/doc/linx_0246-8743_1991_hos_3_1_1178')


def _require(condition, code='P6_H_INVALID_EVIDENCE'):
    if not condition:
        raise ValueError(code)


def _lines(text):
    rows = []
    offset = 0
    for part in text.splitlines(keepends=True):
        raw = part.rstrip('\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029')
        rows.append(dict(line_ref=f'line:{len(rows) + 1}', raw=raw,
                         span=[offset, offset + len(raw)], blank=not raw.strip()))
        offset += len(part)
    if not rows and text == '':
        return []
    return rows


def _p1_words(frame):
    _require(isinstance(getattr(frame, 'raw', None), str) and
             isinstance(getattr(frame, 'structural_analysis', None), dict),
             'P6_H_P1_FRAME_REQUIRED')
    rows = []
    for token in frame.structural_analysis.get('tokens', []):
        if token.get('selected_nature') == 'PUNCTUATION':
            continue
        span = token.get('span')
        _require(isinstance(span, list) and len(span) == 2 and
                 all(type(i) is int for i in span) and 0 <= span[0] < span[1] <= len(frame.raw),
                 'P6_H_P1_TOKEN_SPAN_INVALID')
        _require(frame.raw[slice(*span)] == token.get('raw'), 'P6_H_P1_TOKEN_SPAN_MISMATCH')
        rows.append(dict(token_ref=token.get('id'), surface=token['raw'], span=list(span)))
    _require(all(isinstance(row['token_ref'], str) and row['token_ref'] for row in rows),
             'P6_H_P1_TOKEN_REF_INVALID')
    return rows


def _line_for_span(lines, span):
    matches = [line for line in lines if not line['blank'] and
               line['span'][0] <= span[0] and span[1] <= line['span'][1]]
    _require(len(matches) == 1, 'P6_H_TOKEN_LINE_BINDING_INVALID')
    return matches[0]


def _record_from_g(g):
    _require(isinstance(g, dict) and g.get('schema') == G_SCHEMA,
             'P6_H_P6G_SCHEMA_INVALID')
    p = g.get('provenance')
    _require(isinstance(p, dict) and p.get('source_id') == SOURCE_ID and
             p.get('source_sha256') == PINNED_SHA256 and p.get('source_url') == SOURCE_URL and
             p.get('language') == 'fr' and p.get('source_version') == '0.4.1' and
             isinstance(p.get('lemma'), str) and isinstance(p.get('entry_ref'), str) and
             isinstance(p.get('variant_ref'), str), 'P6_H_P6G_PROVENANCE_INVALID')
    return dict(lemma=p.get('lemma'), language=p.get('language'), notation=p.get('notation'),
        source_id=p.get('source_id'), source_version=p.get('source_version'),
        source_date=p.get('source_date'), source_sha256=p.get('source_sha256'),
        source_url=p.get('source_url'), license=p.get('license'), entry_ref=p.get('entry_ref'),
        form_ref=p.get('form_ref'), variant_ref=p.get('variant_ref'), sense_refs=p.get('sense_refs'),
        raw_pronunciation=g.get('raw_pronunciation'), pronunciation=g.get('raw_pronunciation'),
        verification_status='SOURCE_SHA256_VERIFIED_NOTATION_UNVALIDATED')


def _validate_g(g, kind):
    record = _record_from_g(g)
    decoded = decode_freedict_pronunciation(record)
    expected = (analyze_freedict_syllabification(decoded) if kind == 'syllables'
                else analyze_freedict_final_sounds(decoded))
    _require(g == expected, 'P6_H_P6G_PAYLOAD_MISMATCH')
    return decoded


def build_freedict_word_binding(token_ref, lemma, decoded, *, lexical_grounding_evidence=None):
    """Bind one P1 token to a manual or P6-I grounded pronunciation candidate.

    Without grounding evidence, the token-to-lemma association is caller declared.
    Automatic evidence remains a candidate and each source variant stays separate.
    """
    _require(isinstance(token_ref, str) and token_ref and isinstance(lemma, str) and lemma)
    _require(isinstance(decoded, dict) and
             decoded.get('schema') == 'BRODY_P6_F_IPA_DECODING_V1',
             'P6_H_P6F_INPUT_REQUIRED')
    provenance = decoded.get('provenance')
    _require(isinstance(provenance, dict) and provenance.get('lemma') == lemma,
             'P6_H_MANUAL_LEMMA_BINDING_MISMATCH')
    syllables = analyze_freedict_syllabification(decoded)
    finals = analyze_freedict_final_sounds(decoded)
    _validate_g(syllables, 'syllables')
    _validate_g(finals, 'finals')
    binding_status = 'MANUALLY_DECLARED_TOKEN_TO_LEMMA'
    if lexical_grounding_evidence is not None:
        evidence = lexical_grounding_evidence
        methods = evidence.get('match_methods') if isinstance(evidence, dict) else None
        _require(isinstance(evidence, dict) and
                 evidence.get('schema') == 'BRODY_P6_I_TOKEN_ENTRY_BINDING_V1' and
                 evidence.get('token_ref') == token_ref and
                 evidence.get('lemma_candidate') == lemma and
                 evidence.get('source_id') == provenance.get('source_id') and
                 evidence.get('source_sha256') == provenance.get('source_sha256') and
                 evidence.get('entry_ref') == provenance.get('entry_ref') and
                 evidence.get('form_ref') == provenance.get('form_ref') and
                 evidence.get('variant_ref') == provenance.get('variant_ref') and
                 evidence.get('match_method') in {'EXACT_SURFACE_MATCH',
                     'NORMALIZED_FORM_CANDIDATE', 'MORPHOLOGICAL_ALTERNATIVE'} and
                 isinstance(methods, list) and evidence.get('match_method') in methods and
                 'VERIFIED_LEMMA_MATCH' not in methods,
                 'P6_H_AUTOMATIC_GROUNDING_EVIDENCE_INVALID')
        binding_status = 'AUTOMATIC_P6_I_CANDIDATE'
    result = dict(token_ref=token_ref, surface=None, lemma=lemma,
        binding_status=binding_status,
        syllabification=syllables, final_sounds=finals,
        source_id=provenance.get('source_id'), entry_ref=provenance.get('entry_ref'),
        variant_ref=provenance.get('variant_ref'), provenance=deepcopy(provenance))
    if lexical_grounding_evidence is not None:
        result['lexical_grounding_evidence'] = deepcopy(lexical_grounding_evidence)
    return result


def _bindings(frame, word_bindings):
    words = _p1_words(frame)
    by_ref = {word['token_ref']: word for word in words}
    _require(isinstance(word_bindings, list), 'P6_H_WORD_BINDINGS_INVALID')
    grouped = {ref: [] for ref in by_ref}
    seen = set()
    for binding in word_bindings:
        _require(isinstance(binding, dict) and binding.get('binding_status') in {
                 'MANUALLY_DECLARED_TOKEN_TO_LEMMA', 'AUTOMATIC_P6_I_CANDIDATE'},
                 'P6_H_BINDING_MUST_BE_DECLARED')
        ref = binding.get('token_ref')
        _require(ref in by_ref, 'P6_H_TOKEN_REF_UNKNOWN')
        word = by_ref[ref]
        _require(frame.raw[slice(*word['span'])] == word['surface'], 'P6_H_TOKEN_SPAN_MISMATCH')
        p = binding.get('provenance')
        _require(isinstance(p, dict) and binding.get('lemma') == p.get('lemma') and
                 binding.get('source_id') == SOURCE_ID and p.get('source_id') == SOURCE_ID and
                 binding.get('entry_ref') == p.get('entry_ref') and
                 binding.get('variant_ref') == p.get('variant_ref'),
                 'P6_H_BINDING_PROVENANCE_MISMATCH')
        _require(frame.raw[slice(*word['span'])] == binding.get('surface') or
                 binding.get('surface') is None, 'P6_H_BOUND_SURFACE_MISMATCH')
        if binding['binding_status'] == 'AUTOMATIC_P6_I_CANDIDATE':
            evidence = binding.get('lexical_grounding_evidence')
            p1_token = next(token for token in frame.structural_analysis['tokens']
                            if token.get('id') == ref)
            lemma_folded = str(binding.get('lemma', '')).casefold()
            method_facts = set()
            if p1_token.get('raw', '').casefold() == lemma_folded:
                method_facts.add('EXACT_SURFACE_MATCH')
            if p1_token.get('normalized', '').casefold() == lemma_folded:
                method_facts.add('NORMALIZED_FORM_CANDIDATE')
            morphology_lemmas = {row.get('lemma', '').casefold()
                for row in p1_token.get('nature_analyses', []) +
                p1_token.get('morphological_alternatives', [])
                if isinstance(row, dict) and isinstance(row.get('lemma'), str)}
            if lemma_folded in morphology_lemmas:
                method_facts.add('MORPHOLOGICAL_ALTERNATIVE')
            preferred_method = ('EXACT_SURFACE_MATCH' if 'EXACT_SURFACE_MATCH' in method_facts else
                'MORPHOLOGICAL_ALTERNATIVE' if 'MORPHOLOGICAL_ALTERNATIVE' in method_facts else
                'NORMALIZED_FORM_CANDIDATE' if 'NORMALIZED_FORM_CANDIDATE' in method_facts else None)
            methods = evidence.get('match_methods') if isinstance(evidence, dict) else None
            _require(isinstance(evidence, dict) and
                     evidence.get('schema') == 'BRODY_P6_I_TOKEN_ENTRY_BINDING_V1' and
                     evidence.get('token_ref') == ref and
                     evidence.get('text_span') == word['span'] and
                     evidence.get('surface_form') == word['surface'] and
                     evidence.get('lemma_candidate') == binding.get('lemma') and
                     evidence.get('source_id') == SOURCE_ID and
                     evidence.get('source_sha256') == PINNED_SHA256 and
                     evidence.get('source_version') == p.get('source_version') and
                     evidence.get('entry_ref') == binding.get('entry_ref') and
                     evidence.get('form_ref') == p.get('form_ref') and
                     evidence.get('variant_ref') == binding.get('variant_ref') and
                     evidence.get('p1_structure_sha256') == digest(frame.structural_analysis) and
                     isinstance(methods, list) and methods and
                     all(method in {'EXACT_SURFACE_MATCH', 'NORMALIZED_FORM_CANDIDATE',
                                    'MORPHOLOGICAL_ALTERNATIVE'}
                         for method in methods) and
                     set(methods).issubset(method_facts) and
                     evidence.get('match_method') == preferred_method and
                     evidence.get('match_method') in methods,
                     'P6_H_AUTOMATIC_GROUNDING_EVIDENCE_INVALID')
        _validate_g(binding.get('syllabification'), 'syllables')
        _validate_g(binding.get('final_sounds'), 'finals')
        _require(binding['syllabification']['provenance'] == p and
                 binding['final_sounds']['provenance'] == p,
                 'P6_H_P6G_SOURCE_MISMATCH')
        variant = p.get('variant_ref')
        _require((ref, variant) not in seen, 'P6_H_DUPLICATE_VARIANT_BINDING')
        seen.add((ref, variant))
        row = deepcopy(binding)
        row['surface'] = word['surface']
        row['span'] = list(word['span'])
        row['line_ref'] = _line_for_span(_lines(frame.raw), word['span'])['line_ref']
        grouped[ref].append(row)
    return words, grouped


def _count_candidates(g):
    if g.get('status') == 'SYLLABIFICATION_SUPPORTED':
        values = g.get('phonetic_syllable_count_candidates')
    elif g.get('status') == 'SYLLABIFICATION_ALTERNATIVES':
        values = g.get('syllable_count_model_candidates')
    else:
        values = None
    if (not isinstance(values, list) or not values or
            any(type(value) is not int or value < 1 for value in values)):
        return []
    return sorted(set(values))


def _final_schwa(g, surface):
    segments = g.get('classified_segments') or []
    return bool(segments and segments[-1].get('symbol') == 'ə' and
                segments[-1].get('kind') == 'VOWEL_CANDIDATE' and
                surface.casefold().endswith(('e', 'es')))


def _schwa_offsets(word_rows, grouped, index, line_last, binding):
    row = word_rows[index]
    g = binding['syllabification']
    if not _final_schwa(g, row['surface']):
        return [(0, 'NO_FINAL_CADUC_SCHWA_TRANSFORMATION')]
    if line_last:
        return [(-1, 'CLASSICAL_FINAL_CADUC_E_NOT_COUNTED')]
    next_word = word_rows[index + 1]
    next_rows = grouped[next_word['token_ref']]
    if next_word['surface'].casefold().startswith('h'):
        return [(0, 'H_ASPIRE_OR_MUET_UNRESOLVED_KEEP'),
                (-1, 'H_ASPIRE_OR_MUET_UNRESOLVED_ELIDE')]
    initial = []
    for candidate in next_rows:
        segments = candidate['syllabification'].get('classified_segments') or []
        initial.append(segments[0].get('kind') if segments else None)
    if initial and all(kind == 'VOWEL_CANDIDATE' for kind in initial):
        return [(-1, 'CLASSICAL_CADUC_E_ELISION_BEFORE_SOURCE_VOWEL')]
    if initial and all(kind == 'CONSONANT_CANDIDATE' for kind in initial):
        return [(0, 'CADUC_E_BEFORE_CONSONANT_RETAINED')]
    return [(0, 'NEXT_WORD_ONSET_UNRESOLVED_KEEP'),
            (-1, 'NEXT_WORD_ONSET_UNRESOLVED_ELIDE')]


def analyze_french_meter(frame, word_bindings, *, convention='CLASSICAL_FRENCH'):
    """Compute conditional metric-count candidates, preserving every branch."""
    _require(convention in CONVENTIONS, 'P6_H_CONVENTION_UNSUPPORTED')
    lines = _lines(frame.raw)
    words, grouped = _bindings(frame, word_bindings)
    words_by_line = {line['line_ref']: [] for line in lines if not line['blank']}
    for word in words:
        line = _line_for_span(lines, word['span'])
        words_by_line[line['line_ref']].append(word)
    result_lines = []
    for line in lines:
        if line['blank']:
            continue
        line_words = sorted(words_by_line[line['line_ref']], key=lambda row: row['span'][0])
        missing = [word['token_ref'] for word in line_words if not grouped[word['token_ref']]]
        uncertainties = ['CONDITIONAL_ON_P6F_HISTORICAL_NOTATION',
                         'LIAISON_AND_ENCHAINEMENT_SOUND_SEQUENCE_NOT_MODELED',
                         'NO_STRESS_OR_CAESURA_EVIDENCE']
        if convention == 'CONTEMPORARY_FRENCH':
            result_lines.append(dict(line_ref=line['line_ref'], span=list(line['span']), raw=line['raw'],
                status='METRIC_UNRESOLVED', count_candidates=[], alternatives=[],
                reason='CONTEMPORARY_SCHWA_REQUIRES_CONTEXTUAL_PRONUNCIATION_EVIDENCE',
                rule_source=METRIC_SOURCE, rule_source_url=METRIC_SOURCE_URL,
                source_refs=[], uncertainty=uncertainties))
            continue
        if missing or not line_words:
            result_lines.append(dict(line_ref=line['line_ref'], span=list(line['span']), raw=line['raw'],
                status='METRIC_UNRESOLVED', count_candidates=[], alternatives=[],
                reason='WORD_PRONUNCIATION_BINDING_MISSING', missing_token_refs=missing,
                rule_source=METRIC_SOURCE, rule_source_url=METRIC_SOURCE_URL,
                source_refs=[], uncertainty=uncertainties + ['PHONETIC_RESOURCE_INCOMPLETE']))
            continue
        word_options = []
        source_refs = []
        orthographic_risk = []
        unresolved_variants = []
        for index, word in enumerate(line_words):
            options = []
            for binding in grouped[word['token_ref']]:
                g = binding['syllabification']
                counts = _count_candidates(g)
                if not counts:
                    unresolved_variants.append(dict(token_ref=word['token_ref'],
                        variant_ref=binding['variant_ref'], reason='SYLLABIFICATION_COUNT_UNRESOLVED'))
                    continue
                source_refs.append(dict(source_id=binding['source_id'], token_ref=binding['token_ref'],
                    lemma=binding['lemma'], entry_ref=binding['entry_ref'],
                    variant_ref=binding['variant_ref'], raw_pronunciation=g.get('raw_pronunciation'),
                    source_sha256=binding['provenance'].get('source_sha256'),
                    source_url=binding['provenance'].get('source_url'),
                    source_version=binding['provenance'].get('source_version'),
                    notation_status=deepcopy(g.get('notation_status')),
                    binding_status=binding['binding_status']))
                for count in counts:
                    for offset, rule in _schwa_offsets(
                            line_words, grouped, index, index == len(line_words) - 1, binding):
                        if count + offset > 0:
                            options.append(dict(count=count + offset, source_count=count,
                                schwa_adjustment=offset, rule=rule,
                                token_ref=word['token_ref'], variant_ref=binding['variant_ref']))
            word_options.append(options)
            # Orthography alone cannot determine whether an internal e is caduc.
            if re.search(r'(?i)(?<![aeiouyàâäéèêëîïôöùûüÿœæ])e(?!$|s$)', word['surface']):
                orthographic_risk.append(word['token_ref'])
        if any(not values for values in word_options):
            status, alternatives, counts = 'METRIC_UNRESOLVED', [], []
            reason = 'P6_G_SYLLABLE_COUNT_UNRESOLVED'
        elif convention != 'CLASSICAL_FRENCH':
            status, alternatives, counts = 'METRIC_UNRESOLVED', [], []
            reason = 'CONVENTION_NOT_IMPLEMENTED'
        else:
            product_size = 1
            for values in word_options:
                product_size *= len(values)
            if product_size > MAX_ALTERNATIVES:
                status, alternatives, counts = 'METRIC_UNRESOLVED', [], []
                reason = 'VARIANT_COMBINATION_LIMIT_EXCEEDED_WITHOUT_TRUNCATION'
            else:
                alternatives = [dict(count=sum(choice['count'] for choice in chosen),
                    word_choices=list(chosen)) for chosen in product(*word_options)]
                counts = sorted({item['count'] for item in alternatives})
                status = 'METRIC_UNRESOLVED' if orthographic_risk else (
                    'METRIC_CANDIDATE' if len(counts) == 1 else 'METRIC_ALTERNATIVES')
                reason = ('INTERNAL_ORTHOGRAPHIC_E_ALIGNMENT_UNRESOLVED' if orthographic_risk else None)
                if unresolved_variants:
                    status = 'METRIC_UNRESOLVED'
                    reason = 'ONE_OR_MORE_PRONUNCIATION_VARIANTS_UNRESOLVED'
        meter_names = {6: 'HEXASYLLABLE_CANDIDATE', 8: 'OCTOSYLLABLE_CANDIDATE',
                       10: 'DECASYLLABLE_CANDIDATE', 12: 'TWELVE_SYLLABLE_LINE_CANDIDATE'}
        candidates = [dict(count=count, label=meter_names.get(count, 'METER_NAME_UNSPECIFIED'))
                      for count in counts]
        if 12 in counts:
            uncertainties.append('ALEXANDRIN_CAESURA_NOT_ESTABLISHED')
        if orthographic_risk:
            uncertainties.append('ORTHOGRAPHIC_INTERNAL_E_TO_SCHWA_ALIGNMENT_UNRESOLVED')
        result_lines.append(dict(line_ref=line['line_ref'], span=list(line['span']), raw=line['raw'],
            status=status, count_candidates=counts, meter_candidates=candidates,
            alternatives=alternatives, reason=reason, convention=convention,
            unresolved_variants=unresolved_variants,
            rule_source=METRIC_SOURCE, rule_source_url=METRIC_SOURCE_URL,
            rules_applied=sorted({choice['rule'] for alt in alternatives
                                  for choice in alt['word_choices']}),
            source_refs=source_refs, uncertainty=uncertainties))
    return dict(schema=METER_SCHEMA, status=('METRIC_UNRESOLVED' if not result_lines else
        'METRIC_UNRESOLVED' if any(line['status'] == 'METRIC_UNRESOLVED' for line in result_lines) else
        'METRIC_CANDIDATE' if all(line['status'] == 'METRIC_CANDIDATE' for line in result_lines) else
        'METRIC_ALTERNATIVES'), text_sha256=digest(frame.raw), convention=convention,
        lines=result_lines, sources=[dict(reference=METRIC_SOURCE, url=METRIC_SOURCE_URL)],
        confidence_status='CONDITIONAL_ON_P6F_NOTATION_AND_DECLARED_TOKEN_BINDINGS')


def _unresolved_ending(last, binding, reason):
    p = binding['provenance']
    return dict(status='RHYME_UNRESOLVED', reason=reason,
        token_ref=last['token_ref'], variant_ref=binding['variant_ref'],
        source_id=binding['source_id'], entry_ref=binding['entry_ref'],
        source_sha256=p.get('source_sha256'), source_url=p.get('source_url'),
        source_version=p.get('source_version'),
        binding_status=binding['binding_status'])


def _ending_options(line_words, grouped, convention):
    if not line_words:
        return []
    last = line_words[-1]
    options = []
    for binding in grouped.get(last['token_ref'], []):
        g = binding['final_sounds']
        if g.get('rhyme_candidate_status') != 'FINAL_NUCLEUS_TAIL_CANDIDATE':
            options.append(_unresolved_ending(last, binding, 'FINAL_NUCLEUS_UNRESOLVED'))
            continue
        tail = g.get('final_vowel_to_end_sequence')
        if not isinstance(tail, list) or not tail:
            options.append(_unresolved_ending(last, binding, 'FINAL_SEQUENCE_UNRESOLVED'))
            continue
        feminine = last['surface'].casefold().endswith(('e', 'es'))
        rule = 'FINAL_VOWEL_TO_END_CANDIDATE'
        symbols = g.get('decoded_symbols') or []
        if (convention == 'CLASSICAL_FRENCH' and feminine and tail[-1].get('symbol') == 'ə' and
                symbols and symbols[-1].get('symbol') == 'ə'):
            prior_vowels = [i for i, row in enumerate(symbols[:-1])
                            if row.get('symbol') in IPA_VOWEL_SYMBOLS]
            if not prior_vowels:
                options.append(_unresolved_ending(last, binding, 'FINAL_CADUC_E_HAS_NO_PRECEDING_VOWEL'))
                continue
            start = prior_vowels[-1]
            tail = [dict(symbol=row['symbol'], modifiers=list(row.get('modifiers', [])))
                    for row in symbols[start:-1]]
            rule = 'CLASSICAL_FINAL_CADUC_E_EXCLUDED_FROM_SOUND_TAIL'
        if not tail:
            options.append(_unresolved_ending(last, binding, 'RHYME_TAIL_EMPTY'))
            continue
        gender = 'FEMININE_CANDIDATE' if feminine else 'MASCULINE_CANDIDATE'
        options.append(dict(status='RHYME_CANDIDATE', key=tuple((row['symbol'], tuple(row.get('modifiers', [])))
                                      for row in tail), tail=deepcopy(tail),
            gender=gender, rule=rule, token_ref=last['token_ref'],
            variant_ref=binding['variant_ref'], source_id=binding['source_id'],
            entry_ref=binding['entry_ref'], raw_pronunciation=g.get('raw_pronunciation'),
            source_sha256=binding['provenance'].get('source_sha256'),
            source_url=binding['provenance'].get('source_url'),
            source_version=binding['provenance'].get('source_version'),
            notation_status=deepcopy(g.get('notation_status')),
            binding_status=binding['binding_status']))
    return options


def _pattern(options):
    labels = {}
    result = []
    for option in options:
        class_key = (option['gender'], option['key'])
        if class_key not in labels:
            labels[class_key] = chr(ord('A') + len(labels))
        result.append(labels[class_key])
    return ''.join(result)


def analyze_french_rhymes(frame, word_bindings, *, convention='CLASSICAL_FRENCH'):
    """Compare classical French rhyme-tail candidates, never spelling endings."""
    _require(convention in CONVENTIONS, 'P6_H_CONVENTION_UNSUPPORTED')
    lines = _lines(frame.raw)
    words, grouped = _bindings(frame, word_bindings)
    by_line = {line['line_ref']: [] for line in lines if not line['blank']}
    for word in words:
        by_line[_line_for_span(lines, word['span'])['line_ref']].append(word)
    endings = []
    for line in lines:
        if line['blank']:
            continue
        line_words = sorted(by_line[line['line_ref']], key=lambda row: row['span'][0])
        options = _ending_options(line_words, grouped, convention)
        has_unresolved = any(item.get('status') == 'RHYME_UNRESOLVED' for item in options)
        endings.append(dict(line_ref=line['line_ref'], span=list(line['span']), raw=line['raw'],
            status='RHYME_UNRESOLVED' if has_unresolved or not options else 'RHYME_CANDIDATE',
            alternatives=options,
            reason='ONE_OR_MORE_FINAL_VARIANTS_UNRESOLVED' if has_unresolved or not options else None))
    stanzas = []
    current = []
    for line in lines:
        if line['blank']:
            if current:
                stanzas.append(current)
                current = []
        else:
            current.append(line['line_ref'])
    if current:
        stanzas.append(current)
    ending_by_ref = {item['line_ref']: item for item in endings}
    stanza_rows = []
    for stanza_index, refs in enumerate(stanzas, 1):
        pairs = []
        for i, left_ref in enumerate(refs):
            for right_ref in refs[i + 1:]:
                left = ending_by_ref[left_ref]['alternatives']
                right = ending_by_ref[right_ref]['alternatives']
                if not left or not right or len(left) * len(right) > MAX_ALTERNATIVES:
                    pairs.append(dict(line_refs=[left_ref, right_ref], status='RHYME_UNRESOLVED',
                        alternatives=[], reason='ENDING_VARIANTS_MISSING_OR_LIMIT_EXCEEDED'))
                    continue
                comparisons = []
                for a in left:
                    for b in right:
                        if (a.get('status') == 'RHYME_UNRESOLVED' or
                                b.get('status') == 'RHYME_UNRESOLVED'):
                            comparisons.append(dict(status='RHYME_UNRESOLVED', quality=None,
                                reason=a.get('reason') or b.get('reason'),
                                left_variant_ref=a.get('variant_ref'),
                                right_variant_ref=b.get('variant_ref'),
                                left_tail=a.get('tail'), right_tail=b.get('tail'),
                                source_refs=[dict(source_id=x['source_id'], entry_ref=x['entry_ref'],
                                    variant_ref=x['variant_ref'], source_sha256=x['source_sha256'],
                                    source_url=x['source_url'], source_version=x['source_version'])
                                    for x in (a, b)]))
                            continue
                        if a['key'] != b['key']:
                            status, quality, shared = 'NO_RHYME_CANDIDATE', 'UNRESOLVED', None
                        elif a['gender'] != b['gender']:
                            status, quality, shared = 'RHYME_GENDER_UNRESOLVED', 'UNRESOLVED', None
                        else:
                            status = 'RHYME_CANDIDATE'
                            shared = len(a['key'])
                            quality = 'RHYME_QUALITY_UNRESOLVED'
                        comparisons.append(dict(status=status, quality=quality,
                            candidate_shared_tail_symbol_count=shared,
                            quality_reason='CONSONNE_D_APPUI_AND_SYLLABIC_RIME_RULES_NOT_MODELED',
                            left_variant_ref=a['variant_ref'], right_variant_ref=b['variant_ref'],
                            left_tail=a['tail'], right_tail=b['tail'],
                            left_gender=a['gender'], right_gender=b['gender'],
                            source_refs=[dict(source_id=x['source_id'], entry_ref=x['entry_ref'],
                                              variant_ref=x['variant_ref'],
                                              source_sha256=x['source_sha256'],
                                              source_url=x['source_url'],
                                              source_version=x['source_version']) for x in (a, b)]))
                states = {item['status'] for item in comparisons}
                pair_status = ('RHYME_UNRESOLVED' if 'RHYME_UNRESOLVED' in states else
                    next(iter(states)) if len(states) == 1 else 'RHYME_ALTERNATIVES')
                pairs.append(dict(line_refs=[left_ref, right_ref], status=pair_status,
                                  alternatives=comparisons,
                                  evidence_level='PHONETIC_CANDIDATE_NOT_POETIC_CERTIFICATION'))
        all_options_per_line = [ending_by_ref[ref]['alternatives'] for ref in refs]
        unresolved_branch = any(any(item.get('status') == 'RHYME_UNRESOLVED'
                                    for item in options) for options in all_options_per_line)
        options_per_line = [[item for item in options if item.get('status') == 'RHYME_CANDIDATE']
                            for options in all_options_per_line]
        product_size = 1
        for options in options_per_line:
            product_size *= len(options)
        if (len(refs) > MAX_STANZA_LINES or not all(options_per_line) or
                product_size > MAX_ALTERNATIVES):
            patterns, scheme_status = [], 'RHYME_SCHEME_UNRESOLVED'
        else:
            patterns = sorted({_pattern(chosen) for chosen in product(*options_per_line)})
            repeated = any(len(set(pattern)) < len(pattern) for pattern in patterns)
            if unresolved_branch or not repeated:
                scheme_status = 'RHYME_SCHEME_UNRESOLVED'
            elif len(patterns) == 1:
                scheme_status = 'RHYME_SCHEME_CANDIDATE'
            else:
                scheme_status = 'RHYME_SCHEME_ALTERNATIVES'
        stanza_rows.append(dict(stanza_ref=f'stanza:{stanza_index}', line_refs=refs,
            status=scheme_status, scheme_candidates=patterns,
            reason=('STANZA_LINE_LIMIT_EXCEEDED_WITHOUT_TRUNCATION'
                    if len(refs) > MAX_STANZA_LINES else
                    'ENDING_VARIANT_UNRESOLVED' if unresolved_branch else None), pairwise=pairs,
            boundary_basis='BLANK_LINE_BOUNDARIES_IN_SOURCE_TEXT',
            rhyme_source=RHYME_SOURCE, rhyme_source_url=RHYME_SOURCE_URL,
            phonological_source=PHONOLOGICAL_RIME_SOURCE,
            phonological_source_url=PHONOLOGICAL_RIME_SOURCE_URL,
            quality_source=RHYME_SOURCE, quality_source_url=RHYME_SOURCE_URL))
    return dict(schema=RHYME_SCHEMA,
        status=('RHYME_UNRESOLVED' if not endings or any(e['status'] == 'RHYME_UNRESOLVED' for e in endings)
                else 'RHYME_CANDIDATE'), text_sha256=digest(frame.raw), convention=convention,
        line_endings=endings, stanzas=stanza_rows,
        sources=[dict(reference=RHYME_SOURCE, url=RHYME_SOURCE_URL),
                 dict(reference=PHONOLOGICAL_RIME_SOURCE, url=PHONOLOGICAL_RIME_SOURCE_URL)],
        confidence_status='CONDITIONAL_ON_P6F_NOTATION_AND_MANUAL_TOKEN_BINDINGS',
        poetic_rhyme_certified=False)


def build_french_versification_evidence(frame, word_bindings, *, convention='CLASSICAL_FRENCH'):
    """Build the optional P6-H packet consumed by the existing P6 projection."""
    meter = analyze_french_meter(frame, word_bindings, convention=convention)
    rhyme = analyze_french_rhymes(frame, word_bindings, convention=convention)
    metrics = {row['line_ref']: row for row in meter['lines']}
    endings = {row['line_ref']: row for row in rhyme['line_endings']}
    line_rows = []
    for line in _lines(frame.raw):
        if line['blank']:
            continue
        line_rows.append(dict(line_ref=line['line_ref'], span=list(line['span']), raw=line['raw'],
            metric=deepcopy(metrics[line['line_ref']]),
            rhyme_ending=deepcopy(endings[line['line_ref']])))
    return dict(schema=SCHEMA, text_sha256=digest(frame.raw),
        p1_structure_sha256=digest(frame.structural_analysis), convention=convention,
        lines=line_rows, meter=deepcopy(meter), rhyme=deepcopy(rhyme),
        word_bindings=deepcopy(word_bindings),
        binding_policy='EXPLICIT_MANUAL_TOKEN_TO_LEMMA_BINDINGS_ONLY',
        provenance=dict(source_ids=sorted({b['source_id'] for b in word_bindings}),
            source_refs=[dict(source_id=b['source_id'], entry_ref=b['entry_ref'],
                              variant_ref=b['variant_ref'], token_ref=b['token_ref'],
                              lemma=b['lemma'], binding_status=b['binding_status'],
                              source_sha256=b['provenance'].get('source_sha256'),
                              source_url=b['provenance'].get('source_url'),
                              source_version=b['provenance'].get('source_version'))
                         for b in word_bindings]),
        status='CANDIDATE_OR_UNRESOLVED_ONLY',
        uncertainty=['P6F_HISTORICAL_NOTATION_CONFORMANCE_UNVERIFIED',
                     'NO_AUTOMATIC_TEXT_TO_LEMMA_ALIGNMENT',
                     'NO_POETIC_RHYME_OR_METRIC_CERTIFICATION'])
