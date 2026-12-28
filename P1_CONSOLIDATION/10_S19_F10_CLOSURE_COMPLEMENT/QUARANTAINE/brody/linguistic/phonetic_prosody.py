"""P6-G candidate syllable structure and terminal-sound analysis.

Consumes only P6-F decoded records. It preserves the source's conditional
notation status and never promotes candidate sound structure to meter or
poetic rhyme.
"""
from copy import deepcopy
from itertools import product

from brody.linguistic.freedict_phonetics import (
    IPA_SYMBOL_DESCRIPTIONS, IPA_VOWEL_SYMBOLS, PINNED_SHA256, SOURCE_ID,
    SOURCE_URL, decode_freedict_pronunciation,
)


SCHEMA = 'BRODY_P6_G_PHONETIC_PROSODY_V1'
F_SCHEMA = 'BRODY_P6_F_IPA_DECODING_V1'
GLIDE_SYMBOLS = frozenset(('j', 'ɥ', 'w'))
MAX_LINES = 12
MAX_VARIANT_COMBINATIONS = 256
FRENCH_SYLLABIFICATION_SOURCE = (
    'Fagyal, Kibbee & Jenkins (2006), French: A Linguistic Introduction, §2.4.1.2')
FRENCH_SYLLABIFICATION_SOURCE_URL = (
    'https://ndl.ethernet.edu.et/bitstream/123456789/8091/1/152.pdf.pdf')


def _base(decoded):
    return dict(schema=SCHEMA, raw_pronunciation=decoded.get('raw_pronunciation'),
        notation_status=deepcopy(decoded.get('documented_notation')),
        decoded_symbols=deepcopy(decoded.get('decoded_phonemes', [])),
        stress_markers=deepcopy(decoded.get('stress_markers', [])),
        source_id=decoded.get('provenance', {}).get('source_id'),
        entry_ref=decoded.get('provenance', {}).get('entry_ref'),
        variant_ref=decoded.get('provenance', {}).get('variant_ref'),
        provenance=deepcopy(decoded.get('provenance')),
        unresolved_segments=deepcopy(decoded.get('unresolved_symbols', [])),
        confidence_status='CONDITIONAL_ON_P6F_SOURCE_NOTATION_AND_DECODING')


def _input_ready(decoded):
    if not isinstance(decoded, dict) or decoded.get('schema') != F_SCHEMA:
        raise ValueError('P6_G_INVALID_P6F_INPUT')
    provenance = decoded.get('provenance')
    if (not isinstance(provenance, dict) or provenance.get('source_id') != SOURCE_ID or
            provenance.get('source_sha256') != PINNED_SHA256 or
            provenance.get('source_url') != SOURCE_URL or
            provenance.get('language') != 'fr' or
            provenance.get('source_version') != '0.4.1' or
            not isinstance(provenance.get('entry_ref'), str) or
            not isinstance(provenance.get('variant_ref'), str)):
        raise ValueError('P6_G_PROVENANCE_INVALID')
    record = dict(lemma=provenance.get('lemma'), language=provenance.get('language'),
        notation=provenance.get('notation'), source_id=provenance.get('source_id'),
        source_version=provenance.get('source_version'), source_date=provenance.get('source_date'),
        source_sha256=provenance.get('source_sha256'), source_url=provenance.get('source_url'),
        license=provenance.get('license'), entry_ref=provenance.get('entry_ref'),
        form_ref=provenance.get('form_ref'), variant_ref=provenance.get('variant_ref'),
        sense_refs=provenance.get('sense_refs'), raw_pronunciation=decoded.get('raw_pronunciation'),
        pronunciation=decoded.get('normalized_pronunciation'),
        verification_status='SOURCE_SHA256_VERIFIED_NOTATION_UNVALIDATED')
    try:
        expected = decode_freedict_pronunciation(record)
    except (TypeError, ValueError) as exc:
        raise ValueError('P6_G_P6F_RECORD_INVALID') from exc
    for key in ('status', 'documented_notation', 'decoded_phonemes', 'stress_markers',
                'unresolved_symbols', 'provenance', 'raw_pronunciation'):
        if decoded.get(key) != expected.get(key):
            raise ValueError('P6_G_P6F_DECODING_MISMATCH')
    return (expected.get('status') == 'DECODED_CANDIDATE' and
            bool(expected.get('decoded_phonemes')) and not expected.get('unresolved_symbols'))


def _classify(segment):
    symbol = segment.get('symbol')
    if symbol not in IPA_SYMBOL_DESCRIPTIONS:
        return 'UNRESOLVED'
    if symbol in IPA_VOWEL_SYMBOLS:
        return 'VOWEL_CANDIDATE'
    if symbol in GLIDE_SYMBOLS:
        return 'GLIDE_CANDIDATE'
    return 'CONSONANT_CANDIDATE'


def _sig(segment):
    return dict(symbol=segment['symbol'], modifiers=list(segment.get('modifiers', [])))


def _segment_rows(decoded):
    rows = []
    for i, segment in enumerate(decoded['decoded_phonemes']):
        kind = _classify(segment)
        if kind == 'UNRESOLVED':
            return None, [dict(segment_index=i, symbol=segment.get('symbol'),
                reason='SYMBOL_NOT_IN_P6F_DOCUMENTED_REGISTRY')]
        rows.append(dict(segment_index=i, raw_index=segment.get('raw_index'),
            symbol=segment['symbol'], modifiers=list(segment.get('modifiers', [])),
            kind=kind, source_codepoint=segment.get('source_codepoint')))
    return rows, []


def analyze_freedict_syllabification(decoded):
    """Return vowel/nucleus and boundary candidates without forcing a parse."""
    if decoded is None:
        return dict(schema=SCHEMA, status='SYLLABIFICATION_UNRESOLVED',
            reason='PRONUNCIATION_MISSING', raw_pronunciation=None, provenance=None,
            vowel_segment_count=None, nucleus_grouping_count_range=None,
            syllable_count_model_candidates=None, phonetic_syllable_count_candidates=None,
            metric_syllable_count=None,
            syllables=None, syllabification_alternatives=[], unresolved_segments=[],
            confidence_status='UNRESOLVED')
    ready = _input_ready(decoded)
    result = _base(decoded)
    result.update(vowel_segment_count=0, vowel_nucleus_candidates=[],
        nucleus_grouping_count_range=None, syllable_count_model_candidates=None,
        phonetic_syllable_count_candidates=None,
        metric_syllable_count=None, syllables=None, syllabification_alternatives=[],
        status='SYLLABIFICATION_UNRESOLVED')
    if not ready:
        result['reason'] = 'P6F_DECODING_NOT_COMPLETE'
        return result
    rows, unresolved = _segment_rows(decoded)
    result['classified_segments'] = rows or []
    if unresolved:
        result['unresolved_segments'] = unresolved
        result['reason'] = 'UNCLASSIFIED_SEGMENT'
        return result

    vowel_indices = [row['segment_index'] for row in rows if row['kind'] == 'VOWEL_CANDIDATE']
    result['vowel_segment_count'] = len(vowel_indices)
    if not vowel_indices:
        result['reason'] = 'NO_DOCUMENTED_VOWEL_SEGMENT'
        return result
    result['vowel_nucleus_candidates'] = [dict(segment_index=i, symbol=rows[i]['symbol'],
        modifiers=list(rows[i]['modifiers']), status='CANDIDATE_NOT_SYLLABLE_COUNT')
        for i in vowel_indices]

    runs = []
    for index in vowel_indices:
        if not runs or index != runs[-1][-1] + 1:
            runs.append([index])
        else:
            runs[-1].append(index)
    minimum_nuclei = len(runs)
    maximum_nuclei = len(vowel_indices)
    result['nucleus_grouping_count_range'] = [minimum_nuclei, maximum_nuclei]
    for run in runs:
        if len(run) > 1:
            for left, right in zip(run, run[1:]):
                result['syllabification_alternatives'].append(dict(
                    kind='ADJACENT_VOWELS', segment_indices=[left, right],
                    choices=['SHARED_NUCLEUS_CANDIDATE', 'SEPARATE_NUCLEI_CANDIDATE'],
                    reason='NO_DIALECT_OR_HIATUS_RULE_SELECTS_DIPHTHONG_VS_HIATUS'))

    intervals = []
    for left, right in zip(vowel_indices, vowel_indices[1:]):
        between = list(range(left + 1, right))
        if not between:
            continue
        kinds = [rows[i]['kind'] for i in between]
        if len(between) == 1 and kinds[0] == 'CONSONANT_CANDIDATE':
            intervals.append(dict(kind='SINGLE_INTERVOCALIC_CONSONANT',
                left_vowel_index=left, right_vowel_index=right,
                segment_indices=between, choices=[dict(coda_indices=[], onset_indices=between,
                    boundary_before_segment=between[0], basis='FRENCH_FORWARD_SYLLABIFICATION_CANDIDATE')],
                rule_source=FRENCH_SYLLABIFICATION_SOURCE,
                rule_source_url=FRENCH_SYLLABIFICATION_SOURCE_URL))
        else:
            choices = []
            if all(kind in ('CONSONANT_CANDIDATE', 'GLIDE_CANDIDATE') for kind in kinds):
                for coda_count in range(len(between) + 1):
                    choices.append(dict(coda_indices=between[:coda_count],
                        onset_indices=between[coda_count:],
                        boundary_before_segment=(between[coda_count] if coda_count < len(between) else None),
                        coda_count=coda_count))
                if 'GLIDE_CANDIDATE' in kinds:
                    choices.append(dict(kind='GLIDE_NUCLEUS_AFFILIATION',
                        glide_indices=[i for i in between if rows[i]['kind'] == 'GLIDE_CANDIDATE'],
                        alternatives=['PRECEDING_OR_FOLLOWING_NUCLEUS_CANDIDATE',
                                      'NONNUCLEAR_ONSET_OR_CODA_CANDIDATE']))
            intervals.append(dict(kind=('GLIDE_CONTEXT' if 'GLIDE_CANDIDATE' in kinds else
                                        'INTERVOCALIC_CONSONANT_CLUSTER'),
                left_vowel_index=left, right_vowel_index=right,
                segment_indices=between, choices=choices,
                reason='CLUSTER_LEGALITY_OR_GLIDE_ROLE_NOT_ESTABLISHED'))
            result['syllabification_alternatives'].append(intervals[-1])
    result['intervocalic_boundary_candidates'] = intervals

    leading = list(range(0, vowel_indices[0]))
    trailing = list(range(vowel_indices[-1] + 1, len(rows)))
    edge_uncertainties = []
    leading_glides = [i for i in leading if rows[i]['kind'] == 'GLIDE_CANDIDATE']
    trailing_glides = [i for i in trailing if rows[i]['kind'] == 'GLIDE_CANDIDATE']
    if len(leading) > 1:
        edge_uncertainties.append(dict(kind='INITIAL_CLUSTER', segment_indices=leading,
            reason='ONSET_PHONOTACTIC_LEGALITY_NOT_CHECKED'))
    if len(trailing) > 1:
        edge_uncertainties.append(dict(kind='FINAL_CLUSTER', segment_indices=trailing,
            reason='CODA_PHONOTACTIC_LEGALITY_NOT_CHECKED'))
    if leading_glides:
        edge_uncertainties.append(dict(kind='INITIAL_GLIDE_ROLE', segment_indices=leading_glides,
            choices=['ONSET_CANDIDATE', 'BRANCHING_NUCLEUS_CANDIDATE'],
            reason='LEADING_GLIDE_NUCLEUS_AFFILIATION_NOT_SELECTED'))
    if trailing_glides:
        edge_uncertainties.append(dict(kind='FINAL_GLIDE_ROLE', segment_indices=trailing_glides,
            choices=['CODA_CANDIDATE', 'BRANCHING_NUCLEUS_CANDIDATE'],
            reason='TRAILING_GLIDE_NUCLEUS_AFFILIATION_NOT_SELECTED'))
    result['edge_cluster_uncertainties'] = edge_uncertainties
    result['syllable_count_model_candidates'] = list(range(minimum_nuclei, maximum_nuclei + 1))
    result['phonetic_syllable_count_candidates'] = None
    result['uncertainty'] = [
        'P6F_HISTORICAL_NOTATION_CONFORMANCE_UNVERIFIED',
        'PHONETIC_SYLLABLE_CANDIDATES_ARE_NOT_METRIC_SYLLABLES',
        'NO_WORD_BOUNDARY_RESYLLABIFICATION_OR_LIAISON_INFERRED',
    ]
    if any(row['symbol'] == 'ə' for row in rows):
        result['uncertainty'].append('SCHWA_PRESENT_IN_SOURCE_CANDIDATE; METRIC_REALIZATION_NOT_SELECTED')

    has_alternatives = bool(result['syllabification_alternatives'] or edge_uncertainties)
    result['status'] = ('SYLLABIFICATION_ALTERNATIVES' if has_alternatives else
                        'SYLLABIFICATION_SUPPORTED')
    if not has_alternatives:
        result['phonetic_syllable_count_candidates'] = [len(vowel_indices)]
        syllables = []
        for number, nucleus_index in enumerate(vowel_indices):
            onset = leading if number == 0 else intervals[number - 1]['choices'][0]['onset_indices']
            coda = trailing if number == len(vowel_indices) - 1 else []
            syllables.append(dict(onset=[_sig(decoded['decoded_phonemes'][i]) for i in onset],
                nucleus=[_sig(decoded['decoded_phonemes'][nucleus_index])],
                coda=[_sig(decoded['decoded_phonemes'][i]) for i in coda],
                segment_indices=dict(onset=onset, nucleus=[nucleus_index], coda=coda)))
        result['syllables'] = syllables
    return result


def analyze_freedict_final_sounds(decoded):
    """Expose terminal segments and vowel-to-end tails as conditional candidates."""
    ready = _input_ready(decoded) if decoded is not None else False
    if decoded is None:
        return dict(schema=SCHEMA, status='UNRESOLVED', reason='PRONUNCIATION_MISSING',
            raw_pronunciation=None, provenance=None, terminal_segment=None,
            final_vocalic_segment=None, final_nucleus_candidate=None,
            final_nucleus_candidates=[], final_vowel_to_end_sequence=None,
            rhyme_status='RHYME_UNRESOLVED', poetic_rhyme_established=False,
            confidence_status='UNRESOLVED')
    result = _base(decoded)
    result.update(status='UNRESOLVED', terminal_segment=None,
        final_vocalic_segment=None, final_nucleus_candidate=None,
        final_nucleus_candidates=[], final_vowel_to_end_sequence=None,
        final_sequence_from_final_nucleus=None, rhyme_status='RHYME_UNRESOLVED',
        poetic_rhyme_established=False)
    if not ready:
        result['reason'] = 'P6F_DECODING_NOT_COMPLETE'
        return result
    rows, unresolved = _segment_rows(decoded)
    if unresolved:
        result['unresolved_segments'] = unresolved
        result['reason'] = 'UNCLASSIFIED_SEGMENT'
        return result
    segments = decoded['decoded_phonemes']
    result['terminal_segment'] = _sig(segments[-1])
    vowel_indices = [row['segment_index'] for row in rows if row['kind'] == 'VOWEL_CANDIDATE']
    if not vowel_indices:
        result['reason'] = 'NO_DOCUMENTED_VOWEL_SEGMENT'
        return result
    last_vowel = vowel_indices[-1]
    result['final_vocalic_segment'] = dict(segment_index=last_vowel,
        **_sig(segments[last_vowel]))
    run_start = last_vowel
    while run_start > 0 and rows[run_start - 1]['kind'] == 'VOWEL_CANDIDATE':
        run_start -= 1
    final_vowel_run = list(range(run_start, last_vowel + 1))
    preceding_glide_run = ([last_vowel - 1] if last_vowel > 0 and
        rows[last_vowel - 1]['kind'] == 'GLIDE_CANDIDATE' else [])
    trailing = list(range(last_vowel + 1, len(rows)))
    trailing_glide_run = []
    for i in trailing:
        if rows[i]['kind'] != 'GLIDE_CANDIDATE':
            break
        trailing_glide_run.append(i)
    if len(final_vowel_run) == 1 and not trailing_glide_run and not preceding_glide_run:
        nucleus = dict(segment_indices=final_vowel_run,
            segments=[_sig(segments[i]) for i in final_vowel_run],
            status='UNIQUE_VOWEL_SPAN_CANDIDATE')
        result['final_nucleus_candidate'] = nucleus
        result['final_nucleus_candidates'] = [nucleus]
        result['final_sequence_from_final_nucleus'] = [
            _sig(segments[i]) for i in range(last_vowel, len(segments))]
    else:
        # Every suffix of an adjacent-vowel run and adjacent glide affiliation
        # remains a candidate; no dialect or poetic convention is selected.
        result['final_nucleus_candidates'] = []
        for start in range(run_start, last_vowel + 1):
            base_indices = list(range(start, last_vowel + 1))
            options = [(base_indices, 'HYPOTHETICAL_VOWEL_GROUPING')]
            use_preceding_glide = bool(preceding_glide_run and start == run_start)
            if use_preceding_glide:
                options.append((preceding_glide_run + base_indices,
                    'HYPOTHETICAL_PRECEDING_GLIDE_AFFILIATION'))
            if trailing_glide_run:
                options += [(indices + trailing_glide_run, 'HYPOTHETICAL_TRAILING_GLIDE_AFFILIATION')
                            for indices, _ in list(options)]
            result['final_nucleus_candidates'].extend(dict(
                segment_indices=indices,
                segments=[_sig(segments[i]) for i in indices], status=label)
                for indices, label in options)
        result['reason'] = ('FINAL_NUCLEUS_OR_GLIDE_AFFILIATION_AMBIGUOUS'
                            if trailing_glide_run else 'FINAL_NUCLEUS_SPAN_AMBIGUOUS')
    result['final_vowel_to_end_sequence'] = [
        _sig(segments[i]) for i in range(last_vowel, len(segments))]
    result.update(status='FINAL_SOUND_CANDIDATES',
        rhyme_candidate_status=('FINAL_NUCLEUS_TAIL_CANDIDATE'
            if result['final_nucleus_candidate'] is not None else 'UNRESOLVED'))
    result['uncertainty'] = [
        'FINAL_VOWEL_TO_END_IS_NOT_AUTOMATICALLY_A_PHONOLOGICAL_RIME',
        'STRESS_IS_NOT_INFERRED_FROM_WORD_ISOLATE_DATA',
        'POETIC_RHYME_CONVENTION_NOT_APPLIED',
        'P6F_HISTORICAL_NOTATION_CONFORMANCE_UNVERIFIED',
    ]
    return result


def _match(left, right, matched_label):
    if left is None or right is None:
        return 'UNRESOLVED'
    return matched_label if left == right else 'NO_MATCH'


def compare_freedict_final_sounds(left, right):
    """Compare exact candidate symbols; never certify rhyme or meter."""
    if (not isinstance(left, dict) or not isinstance(right, dict) or
            left.get('schema') != SCHEMA or right.get('schema') != SCHEMA):
        raise ValueError('P6_G_COMPARISON_INPUT_INVALID')
    terminal = _match(left.get('terminal_segment'), right.get('terminal_segment'),
                      'TERMINAL_SEGMENT_MATCH')
    final_nucleus = _match(
        left.get('final_nucleus_candidate', {}).get('segments')
            if left.get('final_nucleus_candidate') else None,
        right.get('final_nucleus_candidate', {}).get('segments')
            if right.get('final_nucleus_candidate') else None,
        'FINAL_NUCLEUS_MATCH')
    final_sequence = _match(left.get('final_vowel_to_end_sequence'),
                            right.get('final_vowel_to_end_sequence'),
                            'FINAL_SEQUENCE_MATCH')
    return dict(schema=SCHEMA, status='CANDIDATE_SOUND_COMPARISON',
        terminal_segment_match=terminal, final_nucleus_match=final_nucleus,
        final_sequence_match=final_sequence,
        comparison_basis='EXACT_IPA_SYMBOL_AND_MODIFIER_SEQUENCE',
        source_refs=[left.get('provenance'), right.get('provenance')],
        rhyme_status='RHYME_UNRESOLVED', poetic_rhyme_established=False,
        metric_status='METRIC_UNRESOLVED',
        uncertainty=['SYMBOL_MATCH_IS_NOT_POETIC_RHYME',
                     'FRENCH_RHYME_RULES_AND_STRESS_NOT_APPLIED'])


def compare_freedict_final_variant_sets(left, right):
    """Keep every pronunciation pairing and withhold summaries on conflicts."""
    if (not isinstance(left, (list, tuple)) or not left or
            not isinstance(right, (list, tuple)) or not right):
        raise ValueError('P6_G_VARIANT_SET_EMPTY')
    if len(left) * len(right) > MAX_VARIANT_COMBINATIONS:
        return dict(schema=SCHEMA, status='UNRESOLVED', comparisons=[],
            reason='VARIANT_COMBINATION_LIMIT_EXCEEDED_WITHOUT_TRUNCATION',
            rhyme_status='RHYME_UNRESOLVED')
    comparisons = [compare_freedict_final_sounds(a, b) for a in left for b in right]
    keys = ('terminal_segment_match', 'final_nucleus_match', 'final_sequence_match')
    if any(all(item[key] == 'UNRESOLVED' for key in keys) for item in comparisons):
        return dict(schema=SCHEMA, status='UNRESOLVED', comparisons=comparisons,
            terminal_segment_match='UNRESOLVED', final_nucleus_match='UNRESOLVED',
            final_sequence_match='UNRESOLVED', rhyme_status='RHYME_UNRESOLVED',
            poetic_rhyme_established=False)
    summaries = {}
    for key in keys:
        values = {item[key] for item in comparisons}
        summaries[key] = next(iter(values)) if len(values) == 1 else 'UNRESOLVED'
    conflict = any(len({item[key] for item in comparisons}) > 1 for key in keys)
    return dict(schema=SCHEMA,
        status='AMBIGUOUS_VARIANTS' if conflict else 'CANDIDATE_SOUND_COMPARISON',
        comparisons=comparisons, **summaries, rhyme_status='RHYME_UNRESOLVED',
        poetic_rhyme_established=False)


def analyze_freedict_terminal_sequence_scheme(lines):
    """Return terminal-sequence partitions, never a certified poetic rhyme scheme.

    Each line item is an explicit binding: {line_ref, alternatives:[G outputs]}.
    Missing/ambiguous coverage and excessive Cartesian products remain unresolved.
    """
    if not isinstance(lines, (list, tuple)) or not 1 <= len(lines) <= MAX_LINES:
        raise ValueError('P6_G_LINE_SET_INVALID')
    refs = []
    alternatives = []
    combination_count = 1
    for line in lines:
        if (not isinstance(line, dict) or not isinstance(line.get('line_ref'), str) or
                not line['line_ref'] or line['line_ref'] in refs or
                not isinstance(line.get('alternatives'), (list, tuple)) or
                not line['alternatives']):
            raise ValueError('P6_G_LINE_ENDING_BINDING_INVALID')
        refs.append(line['line_ref'])
        values = list(line['alternatives'])
        if len(values) > MAX_VARIANT_COMBINATIONS:
            return dict(schema=SCHEMA, status='UNRESOLVED', line_refs=refs,
                terminal_sequence_patterns=[], rhyme_scheme_established=False,
                line_binding_status='DECLARED_LINE_ENDING_BINDINGS_NOT_TEXT_OR_SPAN_VERIFIED',
                rhyme_status='RHYME_UNRESOLVED',
                reason='VARIANT_COMBINATION_LIMIT_EXCEEDED_WITHOUT_TRUNCATION')
        if any(not isinstance(value, dict) or value.get('schema') != SCHEMA or
               value.get('status') != 'FINAL_SOUND_CANDIDATES' or
               value.get('final_vowel_to_end_sequence') is None for value in values):
            return dict(schema=SCHEMA, status='UNRESOLVED', line_refs=refs,
                terminal_sequence_patterns=[], rhyme_scheme_established=False,
                line_binding_status='DECLARED_LINE_ENDING_BINDINGS_NOT_TEXT_OR_SPAN_VERIFIED',
                rhyme_status='RHYME_UNRESOLVED',
                reason='LINE_ENDING_COVERAGE_OR_DECODING_INCOMPLETE')
        combination_count *= len(values)
        if combination_count > MAX_VARIANT_COMBINATIONS:
            return dict(schema=SCHEMA, status='UNRESOLVED', line_refs=refs,
                terminal_sequence_patterns=[], rhyme_scheme_established=False,
                line_binding_status='DECLARED_LINE_ENDING_BINDINGS_NOT_TEXT_OR_SPAN_VERIFIED',
                rhyme_status='RHYME_UNRESOLVED',
                reason='VARIANT_COMBINATION_LIMIT_EXCEEDED_WITHOUT_TRUNCATION')
        alternatives.append(values)

    patterns = set()
    source_combinations = []
    for chosen in product(*alternatives):
        labels = {}
        pattern = []
        for item in chosen:
            key = tuple((segment['symbol'], tuple(segment['modifiers']))
                        for segment in item['final_vowel_to_end_sequence'])
            if key not in labels:
                labels[key] = len(labels)
            pattern.append(labels[key])
        patterns.add(tuple(pattern))
        source_combinations.append([item.get('provenance') for item in chosen])
    strings = sorted(''.join(chr(ord('A') + label) for label in pattern)
                     for pattern in patterns)
    return dict(schema=SCHEMA,
        status=('TERMINAL_SEQUENCE_SCHEME_CANDIDATE' if len(strings) == 1 else
                'ALTERNATIVE_TERMINAL_SEQUENCE_SCHEMES'),
        line_refs=refs, terminal_sequence_patterns=strings,
        source_combinations=source_combinations,
        line_binding_status='DECLARED_LINE_ENDING_BINDINGS_NOT_TEXT_OR_SPAN_VERIFIED',
        rhyme_scheme_established=False, rhyme_status='RHYME_UNRESOLVED',
        metric_status='METRIC_UNRESOLVED',
        interpretation='EXACT_FINAL_VOWEL_TO_WORD_END_SYMBOL_PARTITION_ONLY',
        uncertainty=['TERMINAL_SEQUENCE_PARTITION_IS_NOT_A_POETIC_RHYME_SCHEME',
                     'NO_FRENCH_RHYME_QUALITY_OR_STRESS_RULE_SELECTED'])
