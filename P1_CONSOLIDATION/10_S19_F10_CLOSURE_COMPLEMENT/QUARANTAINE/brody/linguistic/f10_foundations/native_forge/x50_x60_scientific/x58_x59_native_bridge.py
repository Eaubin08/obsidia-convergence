from pathlib import Path
import hashlib
from .. import construction
from ..x46_x48_scientific.scientific_bridge import _jsonable
from .x54_x57_native_bridge import _parse
from .x58_feature_helpers import chains_by_head, candidate_lemmas
from .x58_contract_adapters import lemma_evidence, time_aspect_evidence
from dataclasses import asdict

def x58_predicate_reconciliation(row):
    if not isinstance(row, dict):
        raise TypeError('ROW_REQUIRED')
    features = row['oracle']['features']
    if not isinstance(features, list) or not 1 <= len(features) <= 256:
        raise ValueError('FEATURE_LIMIT')
    frame, origins = _parse(row['text'], row['language'])
    analysis = frame.structural_analysis or {}
    chains = chains_by_head(analysis)
    results = []
    for feature in features:
        span = tuple(feature['head_span'])
        if len(span) != 2 or any((type(v) is not int for v in span)) or (not 0 <= span[0] < span[1] <= len(row['text'])):
            raise ValueError('INVALID_HEAD_SPAN')
        evidence = []
        for chain in chains.get(span, []):
            lemma = lemma_evidence(language=row['language'], expected=str(feature.get('lemma') or ''), candidates=candidate_lemmas(chain), analysis=analysis, head_span=span)
            evidence.append({'lemma': asdict(lemma), 'time_aspect': time_aspect_evidence(feature, chain)})
        results.append({'head_span': span, 'expected_feature': feature, 'candidates': evidence, 'selected': None})
    return construction._envelope('X58_PREDICATE_RECONCILIATION', _jsonable({'features': results, 'producer_sha256': origins, 'oracle_provenance': 'CALLER_SUPPLIED', 'full_family_certification': 'HOLD', 'historical_status_modified': False}))

def x59_source_bound_advisory(text, language):
    if language not in {'fr', 'en'} or not isinstance(text, str) or (not 1 <= len(text) <= 65536):
        raise ValueError('SOURCE_INVALID')
    from brody.linguistic import french_grammar, english_grammar, lexical_corpus
    root = next((p for p in Path(__file__).resolve().parents if (p / 'brody/learning/native_grammar_construction.py').is_file()))
    origins = {}
    for mod in (french_grammar, english_grammar, lexical_corpus):
        path = Path(mod.__file__).resolve()
        if path != (root / 'brody/linguistic' / (mod.__name__.rsplit('.', 1)[-1] + '.py')).resolve():
            raise ValueError('X56_IMPORT_ORIGIN_MISMATCH')
        origins[mod.__name__] = hashlib.sha256(path.read_bytes()).hexdigest()
    from brody.linguistic.native_grammar_correction import build_grammar_correction_advisory
    result = build_grammar_correction_advisory(text, language=language)
    if result.get('applied') is not False:
        raise ValueError('ADVISORY_AUTHORITY_BOUNDARY')
    for proposal in result.get('proposals', []):
        a, b = proposal['span']
        if not 0 <= a < b <= len(text) or text[a:b] != proposal['original_fragment']:
            raise ValueError('ADVISORY_SOURCE_DIVERGENCE')
        if not proposal.get('analysis_refs') or not proposal.get('rule_provenance'):
            raise ValueError('ADVISORY_PROVENANCE_MISSING')
    return construction._envelope('X59_SOURCE_BOUND_ADVISORY', _jsonable({'advisory': result, 'producer_sha256': origins, 'source_sha256': hashlib.sha256(text.encode()).hexdigest(), 'applied': False, 'global_certification': 'HOLD'}))
