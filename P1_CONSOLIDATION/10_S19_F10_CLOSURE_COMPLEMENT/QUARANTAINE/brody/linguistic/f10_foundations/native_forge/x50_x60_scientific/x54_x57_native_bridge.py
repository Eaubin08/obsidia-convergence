from pathlib import Path
import hashlib
from .. import construction
from ..x46_x48_scientific.scientific_bridge import _jsonable
from .x54_trace import shape
from .x57_diagnostics import matching_chain, candidate_lemmas, passive_candidate_checks

def _parse(text, language):
    if language not in {'fr', 'en'} or not isinstance(text, str) or (not 1 <= len(text) <= 65536):
        raise ValueError('SOURCE_INVALID')
    from brody.linguistic import french_grammar, english_grammar
    root = next((p for p in Path(__file__).resolve().parents if (p / 'brody/learning/native_grammar_construction.py').is_file()))
    origins = {}
    for mod in (french_grammar, english_grammar):
        expected = root / 'brody/linguistic' / (mod.__name__.rsplit('.', 1)[-1] + '.py')
        actual = Path(mod.__file__).resolve()
        if actual != expected.resolve():
            raise ValueError('X56_IMPORT_ORIGIN_MISMATCH')
        origins[mod.__name__] = hashlib.sha256(actual.read_bytes()).hexdigest()
    return (french_grammar.parse_utterance(text, language=language), origins)

def x54_segmentation_trace(text, language):
    frame, origins = _parse(text, language)
    return construction._envelope('X54_SEGMENTATION_TRACE', _jsonable({'shape': shape(frame), 'producer_sha256': origins, 'global_certification': 'HOLD', 'semantic_resolution': False, 'causal_equivalence_verified': False}))

def x57_passive_diagnostics(text, language, feature):
    if not isinstance(feature, dict):
        raise TypeError('FEATURE_REQUIRED')
    frame, origins = _parse(text, language)
    analysis = frame.structural_analysis or {}
    chain = matching_chain(analysis, feature)
    return construction._envelope('X57_PASSIVE_DIAGNOSTICS', _jsonable({'chain_found': bool(chain), 'candidate_lemmas': sorted(candidate_lemmas(chain)), 'passive': passive_candidate_checks(analysis, chain, feature), 'producer_sha256': origins, 'oracle_provenance': 'CALLER_SUPPLIED', 'selected': None, 'global_certification': 'HOLD'}))
