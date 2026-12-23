from __future__ import annotations
from typing import Any, Dict, List

def build_wave_cases(phase: str, wave_idx: int) -> List[Dict[str, Any]]:
    """Generate distinct progressive cases for Phase A (stabilization/FR/negative) or Phase B (HARD)."""
    en_s = [('guard', 'calm'), ('neighbor', 'old'), ('dog', 'small'), ('judge', 'wise')]
    en_p = [('guards', 'calm'), ('neighbors', 'old'), ('dogs', 'small'), ('judges', 'wise')]
    en_o = ['the door', 'the letter', 'the book', 'the window']
    cases: List[Dict[str, Any]] = []
    idx = 0

    def add(fam: str, lang: str, st: str, depth: int, prof: str, topo: str, surf: str, es: int, eo: int, ea: int) -> None:
        nonlocal idx
        idx += 1
        cases.append({'case_id': f'X105-{phase}-W{wave_idx:03d}-{idx:03d}', 'wave': f'{phase}_W{wave_idx:03d}', 'f10_family': fam, 'language': lang, 'expected_status': st, 'depth': depth, 'base_profile': prof, 'topology_tag': topo, 'surface': surf, 'expected_subject': es, 'expected_object': eo, 'expected_agent': ea})
    if phase == 'PHASE_A_STABILIZATION':
        for k in range(3):
            n_e, a_e = en_s[(k + wave_idx) % 4]
            n_p, a_p = en_p[(k + wave_idx) % 4]
            o_e = en_o[(k + wave_idx) % 4]
            add('active_passive', 'en', 'VALID', 1, 'x89_no_obj_ambig', 'PASSIVE_PAREN', f'This {a_e} {n_e} was seen by the sheep ({30000 + wave_idx * 10 + k}).', 1, 0, 1)
            add('conjugation', 'en', 'VALID', 1, 'x89_no_digit', 'SUBJ_DIGIT', f'This {a_e} sheep read {o_e} ({31000 + wave_idx * 10 + k}).', 1, 1, 1)
            add('grammar_correction', 'en', 'VALID', 3, 'x89_no_obj_ambig', 'REL_PLUS_PASSIVE', f'The {a_p} {n_p} that open {o_e} arrive and the {a_e} {n_e} was seen by the sheep.', 3, 1, 2)
            add('agreement', 'en', 'INVALID', 2, 'x89', 'NEG_AGREEMENT', f'The {a_p} {n_p} in the garden opens {o_e}.', 0, 0, 0)
            add('pronouns_coreference', 'fr', 'VALID', 3, 'x89', 'FR_NESTED_REL', 'Le juge que le voisin qui regarde le livre observe ferme la porte.', 3, 3, 0)
            add('grammatical_ambiguity', 'en', 'AMBIGUOUS', 2, 'x89', 'AMBIGUOUS_PP', f'The {n_e} watches the {en_s[(k + 1) % 4][0]} with the glass.', 1, 1, 1)
    else:
        d = [2, 4, 6, 8, 10, 12, 14][(wave_idx - 1) % 7]
        for k in range(3):
            n_e, a_e = en_s[(k + wave_idx) % 4]
            n_p, a_p = en_p[(k + wave_idx) % 4]
            o_e = en_o[(k + wave_idx) % 4]
            add('coordination_subordination', 'en', 'VALID', d, 'x89', f'HARD_COORD_D{d}', ' and '.join([f'the {a_e} {n_p} open {o_e}'] * d).capitalize() + '.', d, d, d)
            add('grammar_correction', 'en', 'VALID', 3, 'x89_no_obj_ambig', 'HARD_CROSSED', f'The {a_p} {n_p} that open {o_e} arrive and the {a_e} {n_e} was watched by the sheep.', 3, 1, 2)
            add('agreement', 'en', 'INVALID', 2, 'x89', 'HARD_INVALID_AGR', f'The {a_p} {n_p} that open {o_e} barks.', 0, 0, 0)
            add('morphology', 'en', 'INSUFFICIENT_EVIDENCE', 1, 'x89', 'HARD_INSUFF', 'The blargen opens the door.', 0, 0, 0)
            add('grammatical_ambiguity', 'fr', 'AMBIGUOUS', 2, 'x89', 'HARD_AMBIG_FR', 'Le garde observe le voisin avec la clé.', 1, 1, 0)
            add('pronouns_coreference', 'fr', 'VALID', 3, 'x89', 'HARD_FR_NESTED', 'Le juge que le voisin qui regarde le livre observe ferme la porte.', 3, 3, 0)
    return cases
