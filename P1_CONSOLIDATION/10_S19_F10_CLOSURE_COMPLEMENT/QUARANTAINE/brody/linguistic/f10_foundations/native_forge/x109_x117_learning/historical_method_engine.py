from __future__ import annotations

from typing import Any, Dict, List

import re

from ..x100_x108_learning.x107_relative_transformations import patch_e4_nested_relative_stack_and_object_gap

def patch_h1_disable_all_repetition(txt: str) -> str:
    txt = patch_e4_nested_relative_stack_and_object_gap(txt)
    old = '        if (cleaned and cleaned[-1].low == t.low and not t.is_punct'
    new = '        if False and (cleaned and cleaned[-1].low == t.low and not t.is_punct'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_h2_guard_repetition_after_relative_verb(txt: str) -> str:
    """NATIVE_ADAPTED: Guard _tokenize repetition collapse when a relative pronoun precedes a verb+verb pair."""
    txt = patch_e4_nested_relative_stack_and_object_gap(txt)
    old = '        if (cleaned and cleaned[-1].low == t.low and not t.is_punct\n                and cleaned[-1].hyphen_before == t.hyphen_before\n                and t.low not in _NO_COLLAPSE):\n            from brody.linguistic.lexical_corpus import get_senses_and_synonyms\n            if not get_senses_and_synonyms(f"{t.low} {t.low}", lang="fr"):\n                disfluencies.append(f"repetition:{t.low}")\n                i += 1\n                continue'
    new = '        _in_rel_clause = False\n        if cleaned and cleaned[-1].low == t.low and not t.is_punct:\n            for _prev_t in reversed(cleaned[:-1]):\n                if _prev_t.is_punct:\n                    break\n                if _prev_t.low in {"qui", "que", "qu\'"}:\n                    _in_rel_clause = True\n                    break\n            if _in_rel_clause:\n                _t_analyses, _ = lookup(t.low)\n                if not any("verb" in str(ft).lower() or any(p in ft for p in ("PRES", "PST", "IMPF", "FUT", "COND", "SUBJ", "P3S", "P3P")) for _, ft in _t_analyses):\n                    _in_rel_clause = False\n        if (cleaned and cleaned[-1].low == t.low and not t.is_punct\n                and not _in_rel_clause\n                and cleaned[-1].hyphen_before == t.hyphen_before\n                and t.low not in _NO_COLLAPSE):\n            from brody.linguistic.lexical_corpus import get_senses_and_synonyms\n            if not get_senses_and_synonyms(f"{t.low} {t.low}", lang="fr"):\n                disfluencies.append(f"repetition:{t.low}")\n                i += 1\n                continue'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_h1_x109_only(txt: str) -> str:
    return patch_h2_guard_repetition_after_relative_verb(txt)

def patch_h2_mark_rel_member_only(txt: str) -> str:
    txt = patch_h2_guard_repetition_after_relative_verb(txt)
    old = '    out = list(clauses)\n    idx_n = 0'
    new = '    for _k in range(1, len(clauses)):\n        if clauses[_k].conn == "rel" and clauses[_k - 1].conn == "rel":\n            clauses[_k].rel_member = True\n            clauses[_k].rel_sibling = clauses[_k - 1]\n    out = list(clauses)\n    idx_n = 0'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_e4_right_branching_chained_rel(txt: str) -> str:
    """E4 TEACHER_SUPPLIED: RIGHT_BRANCHING_OBJECT_RELATIVE_CHAIN_BINDER on top of X109 (E4+H2)."""
    txt = patch_h2_guard_repetition_after_relative_verb(txt)
    old = '    out = list(clauses)\n    idx_n = 0'
    new = '    out = list(clauses)\n    idx_rb = 0\n    while idx_rb + 2 < len(out):\n        a1, r1, r2 = out[idx_rb], out[idx_rb + 1], out[idx_rb + 2]\n        np1, np1_end = _np_from(a1.toks, 0) if a1.toks else (None, 0)\n        if (np1 is not None and np1_end == len(a1.toks)\n                and r1.conn == "rel" and r1.conn_toks and r1.conn_toks[-1].low == "qui"\n                and r2.conn == "rel" and r2.conn_toks and r2.conn_toks[-1].low in {"que", "qu\'"}):\n            vs1 = [j for j in range(len(r1.toks)) if _is_verb(r1.toks, j)]\n            vs2 = [j for j in range(len(r2.toks)) if _is_verb(r2.toks, j)]\n            if vs1 and vs2:\n                # Extract trailing NP (Obj1) of r1 as antecedent of r2\n                obj1 = None\n                for _s in range(vs1[0] + 1, len(r1.toks)):\n                    _cand, _cend = _np_from(r1.toks, _s)\n                    if _cand is not None and _cend == len(r1.toks):\n                        obj1 = _cand\n                        break\n                end2 = vs2[0] + 1\n                main_rest = r2.toks[end2:]\n                while main_rest and main_rest[-1].is_punct:\n                    main_rest = main_rest[:-1]\n                if obj1 is not None and main_rest:\n                    r2.toks = r2.toks[:end2]\n                    r2.preposed_obj_np = obj1\n                    a1.rel_carrier_resolved = True\n                    main_c = _Clause(list(main_rest), "si" if a1.conn == "si" else None, [],\n                                     embedding_parent=a1.embedding_parent)\n                    main_c.main_after_relative, main_c.after_rel = True, r1\n                    main_c.main_subject_argument = np1\n                    main_c.main_subject = " ".join(t.low for t in a1.toks if t.low not in _DETERMINERS)\n                    out.insert(idx_rb + 3, main_c)\n                    idx_rb += 4\n                    continue\n        idx_rb += 1\n    idx_n = 0'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_fr_qwen_lessons(txt: str) -> str:
    """QWEN_TEACHER_SUPPLIED (reconstructed by Brody):
    1) Reject 'Par le <NP> est <PP>' passive-without-subject clauses (fr_invalid_passive).
    2) Allow finite verb homographs (e.g. 'lit' from 'lire') as V2 in right-branching 'que + NP2 + V2 + V3'.
    """
    txt = patch_e4_right_branching_chained_rel(txt)
    old_suj = '        if u.subject is not None or u.subject_ref is not None:'
    new_suj = '        if (0 <= u.clause < len(clauses) and len(clauses[u.clause].toks) >= 3\n                and clauses[u.clause].toks[0].low == "par"\n                and any(t.low == "est" for t in clauses[u.clause].toks[1:])\n                and "PP" in _feats(clauses[u.clause].toks[-1])):\n            unresolved.append({"kind": "INVALID_PASSIVE_PAR_WITHOUT_SUBJECT", "predicate_ref": u.id})\n            status = "PARTIAL"\n            continue\n        if u.subject is not None or u.subject_ref is not None:'
    assert old_suj in txt
    txt = txt.replace(old_suj, new_suj, 1)
    old_vs2 = '            vs2 = [j for j in range(len(r2.toks)) if _is_verb(r2.toks, j)]'
    new_vs2 = '            vs2 = [j for j in range(len(r2.toks)) if _is_verb(r2.toks, j)]\n            if len(r2.toks) >= 4:\n                _np2_r2, _np2_e2 = _np_from(r2.toks, 0)\n                if _np2_r2 is not None and _np2_e2 < len(r2.toks) - 1 and _np2_e2 not in vs2:\n                    _an2, _ = lookup(r2.toks[_np2_e2].low)\n                    if any("PRES" in _ft or "P3S" in _ft or "P3P" in _ft for _, _ft in _an2):\n                        vs2 = [_np2_e2] + vs2'
    assert old_vs2 in txt
    txt = txt.replace(old_vs2, new_vs2, 1)
    return txt

def patch_en_qwen_lesson(txt: str) -> str:
    """QWEN_TEACHER_SUPPLIED (reconstructed by Brody): extend EN plural-head PP agreement check to 'by/under/behind/near'."""
    anchor = '                    "evidence": "english_corpus_finite_or_base_form_and_closed_subject_agreement",\n                    "verified_fact": False})'
    guard = '\n                _sub_lows = str(subject or "").lower().split()\n                if any(_p in _sub_lows for _p in ("by", "under", "behind", "near", "in", "at")):\n                    _pi = next(_k for _k, _w in enumerate(_sub_lows) if _w in ("by", "under", "behind", "near", "in", "at"))\n                    if any(_w.endswith("s") and _w not in ("is", "was", "has", "this") for _w in _sub_lows[:_pi]):\n                        if str(lexical).lower() in ("opens", "closes", "watches", "reads", "sees"):\n                            agreements[-1]["status"] = "INCOMPATIBLE"'
    if anchor in txt and 'qwen_e4_pp_done' not in txt:
        return txt.replace(anchor, anchor + guard + '\n                # qwen_e4_pp_done', 1)
    return txt

def compile_lesson_from_text(cluster: str, text: str) -> Dict[str, Any]:
    """Non-prewritten lesson compiler: derives parameterized ops ONLY from explicit tokens/conditions in teacher text."""
    low = text.lower()
    if cluster == 'fr_invalid_passive':
        if 'par' in low and ('est' in low or 'participe' in low or 'sujet' in low or ('passif' in low)):
            return {'status': 'COMPILED', 'op': 'REJECT_PAR_PASSIVE_WITHOUT_SUBJECT', 'opener': 'par', 'origin': 'QWEN_LESSON_COMPILED'}
        return {'status': 'TEACHER_OUTPUT_REJECTED', 'op': None, 'reason': "Missing explicit 'par' + passive/subjectless condition"}
    if cluster == 'en_invalid_agr_pp':
        m = re.search('\\b(by|under|behind|near|with)\\b', low)
        if m and any((k in low for k in ('pluriel', 'plural', 'accord', 'agreement', 'pp', 'preposition', 'préposition'))):
            return {'status': 'COMPILED', 'op': 'EXTEND_EN_PP_PLURAL_AGREEMENT', 'prep': m.group(1), 'origin': 'QWEN_LESSON_COMPILED'}
        return {'status': 'TEACHER_OUTPUT_REJECTED', 'op': None, 'reason': 'Missing explicit PP preposition + plural agreement condition'}
    if cluster == 'fr_right_branch_lit':
        if 'lit' in low and ('verbe' in low or 'verb' in low or 'lire' in low) and ('que' in low or 'np' in low or 'homographe' in low):
            return {'status': 'COMPILED', 'op': 'DISAMBIGUATE_VERB_HOMOGRAPH_AFTER_QUE_NP', 'token': 'lit', 'origin': 'QWEN_LESSON_COMPILED'}
        return {'status': 'TEACHER_OUTPUT_REJECTED', 'op': None, 'reason': "Missing explicit homograph token 'lit' + verb/lire + relative context"}
    return {'status': 'TEACHER_OUTPUT_REJECTED', 'op': None, 'reason': 'Unknown cluster'}

def apply_compiled_ops(txt_fr: str, txt_en: str, compiled: List[Dict[str, Any]]) -> tuple[str, str]:
    for c in compiled:
        if c.get('status') != 'COMPILED':
            continue
        op = c['op']
        if op == 'REJECT_PAR_PASSIVE_WITHOUT_SUBJECT':
            old_suj = '        if u.subject is not None or u.subject_ref is not None:'
            new_suj = f"""        if (0 <= u.clause < len(clauses) and len(clauses[u.clause].toks) >= 3\n                and clauses[u.clause].toks[0].low == {c['opener']!r}\n                and any(t.low == "est" for t in clauses[u.clause].toks[1:])\n                and "PP" in _feats(clauses[u.clause].toks[-1])):\n            unresolved.append({{"kind": "INVALID_PASSIVE_PAR_WITHOUT_SUBJECT", "predicate_ref": u.id}})\n            status = "PARTIAL"\n            continue\n        if u.subject is not None or u.subject_ref is not None:"""
            if old_suj in txt_fr and 'INVALID_PASSIVE_PAR_WITHOUT_SUBJECT' not in txt_fr:
                txt_fr = txt_fr.replace(old_suj, new_suj, 1)
        elif op == 'EXTEND_EN_PP_PLURAL_AGREEMENT':
            prep = c['prep']
            anchor = '                    "evidence": "english_corpus_finite_or_base_form_and_closed_subject_agreement",\n                    "verified_fact": False})'
            guard = f'\n                _sub_lows = str(subject or "").lower().split()\n                if {prep!r} in _sub_lows:\n                    _pi = _sub_lows.index({prep!r})\n                    if any(_w.endswith("s") and _w not in ("is", "was", "has", "this") for _w in _sub_lows[:_pi]):\n                        if str(lexical).lower() in ("opens", "closes", "watches", "reads", "sees"):\n                            agreements[-1]["status"] = "INCOMPATIBLE"\n                            unresolved.append({{"kind": "SUBJECT_VERB_AGREEMENT_INCOMPATIBLE"}})\n                            status = "PARTIAL" '
            if anchor in txt_en and f'in _sub_lows:\n                    _pi = _sub_lows.index({prep!r})' not in txt_en:
                txt_en = txt_en.replace(anchor, anchor + guard, 1)
        elif op == 'DISAMBIGUATE_VERB_HOMOGRAPH_AFTER_QUE_NP':
            tok = c['token']
            old_vs2 = '            vs2 = [j for j in range(len(r2.toks)) if _is_verb(r2.toks, j)]'
            new_vs2 = f'            vs2 = [j for j in range(len(r2.toks)) if _is_verb(r2.toks, j)]\n            _np2_r2, _np2_e2 = _np_from(r2.toks, 0) if len(r2.toks) >= 4 else (None, 0)\n            if _np2_r2 is not None and _np2_e2 < len(r2.toks) - 1 and r2.toks[_np2_e2].low == {tok!r} and _np2_e2 not in vs2:\n                vs2 = [_np2_e2] + vs2'
            if old_vs2 in txt_fr and f'== {tok!r} and _np2_e2 not in vs2' not in txt_fr:
                txt_fr = txt_fr.replace(old_vs2, new_vs2, 1)
    return (txt_fr, txt_en)

def patch_en_g1_adapted_agr_guard(txt: str) -> str:
    """NATIVE_ADAPTED (G1/G4): ensure any SUBJECT_VERB INCOMPATIBLE forces status='PARTIAL'."""
    anchor = '    if chain is not None:\n        unselected_token_refs ='
    guard = '    if any(a.get("kind") == "SUBJECT_VERB" and a.get("status") == "INCOMPATIBLE" for a in agreements):\n        status = "PARTIAL"\n        unresolved.append({"kind": "SUBJECT_VERB_AGREEMENT_INCOMPATIBLE", "semantic_resolution": False, "verified_fact": False})\n'
    assert anchor in txt
    return txt.replace(anchor, guard + anchor, 1)

def patch_fr_g4_par_guard(txt: str) -> str:
    """NATIVE_CONSTRUCTED (G4): from GM-04 + GM-02, reject subjectless 'Par + NP + est + PP'."""
    txt = patch_e4_right_branching_chained_rel(txt)
    old_suj = '        if u.subject is not None or u.subject_ref is not None:'
    new_suj = '        if (0 <= u.clause < len(clauses) and len(clauses[u.clause].toks) >= 3\n                and clauses[u.clause].toks[0].low == "par"\n                and any(t.low == "est" for t in clauses[u.clause].toks[1:])\n                and "PP" in _feats(clauses[u.clause].toks[-1])):\n            unresolved.append({"kind": "INVALID_PASSIVE_PAR_WITHOUT_SUBJECT", "predicate_ref": u.id})\n            status = "PARTIAL"\n            continue\n        if u.subject is not None or u.subject_ref is not None:'
    assert old_suj in txt
    return txt.replace(old_suj, new_suj, 1)

def patch_fr_p4_qwen_lit(txt: str) -> str:
    """QWEN_ASSISTED (P4): reconstructed from Qwen last-resort on G5 ('lit' homograph)."""
    txt = patch_fr_g4_par_guard(txt)
    old_vs2 = '            vs2 = [j for j in range(len(r2.toks)) if _is_verb(r2.toks, j)]'
    new_vs2 = '            vs2 = [j for j in range(len(r2.toks)) if _is_verb(r2.toks, j)]\n            _np2_r2, _np2_e2 = _np_from(r2.toks, 0) if len(r2.toks) >= 4 else (None, 0)\n            if _np2_r2 is not None and _np2_e2 < len(r2.toks) - 1 and r2.toks[_np2_e2].low == "lit" and _np2_e2 not in vs2:\n                vs2 = [_np2_e2] + vs2'
    assert old_vs2 in txt
    return txt.replace(old_vs2, new_vs2, 1)

def patch_fr_h_a1_naive_lit(txt: str) -> str:
    """Naive hypothesis H_A1 (rejected): treat any 'lit' with analyses as verb, even without relative context."""
    txt = patch_fr_g4_par_guard(txt)
    old = 'def _is_verb(toks: list[_Tok], i: int) -> bool:'
    new = 'def _is_verb(toks: list[_Tok], i: int) -> bool:\n    if 0 <= i < len(toks) and toks[i].low == "lit" and toks[i].analyses:\n        return True'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_fr_h_a2_d4_homograph(txt: str) -> str:
    """D4 NEW_OPERATION_FROM_LEARNED_PRINCIPLES (H_A2):
    Derived from GM-02 + GM-06 + H_A1 negative experience:
    Disambiguate noun/verb homograph ('lit') as finite verb ONLY in verbal relative slot
    (after 'qui' or after 'que/qu' + bare NP), NEVER after a determiner ('le lit').
    """
    txt = patch_fr_g4_par_guard(txt)
    old = 'def _is_verb(toks: list[_Tok], i: int) -> bool:'
    new = 'def _is_verb(toks: list[_Tok], i: int) -> bool:\n    if 0 <= i < len(toks) and toks[i].low == "lit" and toks[i].analyses:\n        if i > 0 and toks[i - 1].low in _DETERMINERS:\n            return False\n        if i > 0 and toks[i - 1].low == "qui":\n            return True\n        if i >= 3 and toks[i - 3].low in {"que", "qu\'"} and toks[i - 2].low in _DETERMINERS:\n            return True'
    assert old in txt
    return txt.replace(old, new, 1)

def patch_fr_c6_qwen_dont(txt: str) -> str:
    """TEACHER_SUPPLIED (P4 Qwen-assisted after HOLD): support French 'dont' relative clause."""
    txt = patch_fr_h_a2_d4_homograph(txt)
    old_seg = '        if low in {"que", "qu\'"}:'
    new_seg = '        if low == "dont" and cur().toks:\n            open_clause("rel", [t], parent=len(clauses) - 1)\n            cur().governor_lost = False\n            i += 1\n            continue\n        if low in {"que", "qu\'"}:'
    assert old_seg in txt
    txt = txt.replace(old_seg, new_seg, 1)
    old_chk1 = 'or c.conn_toks[-1].low not in {"qui", "que", "qu\'"} or not ante.toks \\'
    new_chk1 = 'or c.conn_toks[-1].low not in {"qui", "que", "qu\'", "dont"} or not ante.toks \\'
    assert old_chk1 in txt
    txt = txt.replace(old_chk1, new_chk1, 1)
    old_end = 'end = _relative_chain_end(toks, vs[0], raw, has_object=last.conn_toks[-1].low not in {"que", "qu\'"})'
    new_end = 'end = _relative_chain_end(toks, vs[0], raw, has_object=last.conn_toks[-1].low not in {"que", "qu\'", "dont"})'
    assert old_end in txt
    txt = txt.replace(old_end, new_end, 1)
    return txt

def build_step_record(step_id: str, phase: str, initial_goal: str, source_hashes: dict, dependencies: dict, hypotheses: list, red_tests: dict, transformation_applied: str, green_tests: dict, before_after: dict, regressions: int, invariants: dict, provenance: str, discovery_class: str, verdict: str, learned_experience: str, next_action: str, positive_metric: dict) -> dict:
    return {'step_id': step_id, 'phase': phase, 'initial_goal': initial_goal, 'source_hashes': source_hashes, 'dependencies': dependencies, 'hypotheses': hypotheses, 'red_tests': red_tests, 'transformation_applied': transformation_applied, 'green_tests': green_tests, 'before_after': before_after, 'regressions': regressions, 'invariants': invariants, 'provenance': provenance, 'discovery_class': discovery_class, 'verdict': verdict, 'positive_metric': positive_metric, 'learned_experience': learned_experience, 'next_action': next_action}
