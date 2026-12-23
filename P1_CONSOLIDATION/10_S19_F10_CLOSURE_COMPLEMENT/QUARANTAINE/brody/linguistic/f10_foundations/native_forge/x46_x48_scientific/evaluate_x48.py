from __future__ import annotations
import csv, hashlib, json, sys, time
from collections import Counter, defaultdict
from pathlib import Path

def spans(s):
    try:
        return tuple(json.loads(s))
    except:
        return None
from .x48_source_provenance import validate_source_bound_clause, construction_rule_state
from .x48_relation_candidates import predicate_anchor_candidates, passive_patient_candidate

def idx(frame):
    a = frame.structural_analysis or {}
    groups = {g['id']: g for g in a.get('groups', [])}
    tokens = {t['id']: t for t in a.get('tokens', [])}
    return (a, groups, tokens, a.get('dependencies', []))

def node_span(ref, groups, tokens):
    n = groups.get(ref) or tokens.get(ref)
    return tuple(n.get('span', ())) if n and n.get('span') else None

def matching_analyses(token, pos, num='', gender=''):
    out = []
    for a in token.get('nature_analyses', []):
        ap = str(a.get('pos', '')).casefold()
        if ap not in (pos, pos.upper().casefold()):
            continue
        if num and a.get('number') and (a.get('number') != num):
            continue
        if gender and a.get('gender') and (a.get('gender') not in (gender, {'masc': 'masculine', 'fem': 'feminine'}.get(gender, ''))):
            continue
        out.append(a)
    return out

def eval_np(o, frame, source_text):
    parent = None
    patient_candidate_state = 'UNRESOLVED'
    subject_candidates = []
    # X48_NEGATIVE_STATE_INITIALIZED
    a, groups, tokens, deps = idx(frame)
    want = spans(o['np_span'])
    headspan = spans(o['head_span'])
    detspan = spans(o['determiner_span'])
    predspan = spans(o['expected_predicate_span'])
    mods = [tuple(x) for x in json.loads(o['modifier_spans'])]
    errors = []
    if o['oracle_status'] != 'COMPLETE_BOUNDED_SUBJECT_NP':
        return {'status': 'HOLD', 'errors': o['hold_reasons'], 'matched': 0, 'expected': 1}
    nps = [g for g in groups.values() if g.get('kind') == 'NP' and tuple(g.get('span', ())) == want]
    if not nps:
        errors.append('NP_BOUNDARY_MISSING')
        primary = None
    else:
        aliases = {(g.get('head_token_ref'), g.get('parent')) for g in nps}
        if len(aliases) != 1:
            errors.append('NP_ALIAS_HEAD_OR_PARENT_CONFLICT')
        primary = next((g for g in nps if g.get('function') == 'SUBJECT'), nps[0])
    if primary:
        ht = tokens.get(primary.get('head_token_ref'))
        if not ht or tuple(ht.get('span', ())) != headspan:
            errors.append('NOMINAL_HEAD_SPAN_OR_REFERENCE')
        elif not matching_analyses(ht, 'noun', o['expected_number'], o['expected_gender']):
            errors.append('NOMINAL_HEAD_MORPHOLOGY')
        parent = groups.get(primary.get('parent'))
        clause_end = max(want[1], predspan[1] if predspan else want[1])
        if not parent or parent.get('kind') != 'CLAUSE' or (not (tuple(parent.get('span', ()))[0] <= want[0] and tuple(parent.get('span', ()))[1] >= clause_end)):
            errors.append('CLAUSE_PARENT_OR_BOUNDARY_CONTAINMENT')
        expected = {('DETERMINER', detspan)} | {('MODIFIER', m) for m in mods}
        for alias in nps:
            actual = []
            missing_provenance = []
            for e in deps:
                if e.get('head') != alias['id']:
                    continue
                ds = node_span(e.get('dependent'), groups, tokens)
                if ds and want[0] <= ds[0] and (ds[1] <= want[1]):
                    actual.append((e.get('relation'), ds))
                    if not e.get('source_rule'):
                        missing_provenance.append((e.get('relation'), ds))
            if Counter(actual) != Counter(expected):
                errors.append('INTERNAL_DEPENDENCY_SET_MISMATCH')
            if missing_provenance:
                errors.append('INTERNAL_EDGE_PROVENANCE_MISSING')
        nested = [g for g in groups.values() if g['id'] not in {x['id'] for x in nps} and g.get('kind') in ('NP', 'PP') and (z := tuple(g.get('span', ()))) and (z != want) and (want[0] <= z[0]) and (z[1] <= want[1])]
        if nested:
            errors.append('UNANNOTATED_NESTED_NP_OR_PP')
        npids = {g['id'] for g in nps}
        subject_edges = [e for e in deps if e.get('relation') == 'SUBJECT' and e.get('dependent') in npids]
        subject_candidates = []
        missing_role_prov = []
        for e in subject_edges:
            head_group = groups.get(e.get('head'), {})
            anchors = predicate_anchor_candidates(head_group, scorer._predicate_head, tokens)
            subject_candidates.append({'head': e.get('head'), 'dependent': e.get('dependent'), 'anchors': sorted(anchors)})
            if not e.get('source_rule'):
                missing_role_prov.append('SUBJECT')
        unique_heads = {x['head'] for x in subject_candidates}
        if not subject_candidates or any((predspan not in x['anchors'] for x in subject_candidates)) or len(unique_heads) > 1:
            errors.append('SUBJECT_GOVERNOR_OR_DUPLICATE')
        patient_edges = [e for e in deps if e.get('relation') == 'PATIENT' and e.get('dependent') in npids]
        patients = []
        for e in patient_edges:
            h = scorer._predicate_head(groups.get(e.get('head'), {}), tokens)
            if h:
                patients.append(tuple(h))
            if not e.get('source_rule'):
                missing_role_prov.append('PATIENT')
        passive = json.loads(o['expected_internal_relations']).get('PASSIVE_PATIENT') is not None
        patient_candidate_state = 'NOT_EXPECTED'
        if passive:
            candidate_matches = []
            for cg in groups.values():
                chain = cg.get('verbal_chain') or {}
                ok, state = passive_patient_candidate(chain, tuple(want), npids, parent.get('id') if parent else None)
                if ok:
                    candidate_matches.append({'chain_group': cg.get('id'), 'state': state, 'voice_candidates': chain.get('voice_candidates'), 'source_rule': chain['patient_candidate'].get('source_rule')})
            if set(patients) != {predspan} and (not candidate_matches):
                errors.append('PASSIVE_PATIENT_ROLE')
            patient_candidate_state = 'UNSELECTED_SOURCE_BOUND_CANDIDATE' if candidate_matches else 'DEPENDENCY_SELECTED' if set(patients) == {predspan} else 'UNRESOLVED'
        if not passive and patients:
            errors.append('UNEXPECTED_PATIENT_ROLE')
        if missing_role_prov:
            errors.append('SUBJECT_ROLE_PROVENANCE_MISSING')
        dt = next((t for t in tokens.values() if tuple(t.get('span', ())) == detspan), None)
        if not dt or dt.get('selected_nature') != 'DETERMINER':
            errors.append('DETERMINER_CATEGORY')
        for m in mods:
            tok = next((t for t in tokens.values() if tuple(t.get('span', ())) == m), None)
            if not tok or not matching_analyses(tok, 'adj', o['expected_number'] if o['language'] == 'fr' else '', o['expected_gender'] if o['language'] == 'fr' else ''):
                errors.append('ADJECTIVE_CATEGORY_OR_AGREEMENT')
        clause_state, clause_errors = validate_source_bound_clause(parent, groups, source_text, want, predspan)
        if clause_state != 'SOURCE_BOUND':
            errors.extend(clause_errors)
    else:
        clause_state = 'UNAVAILABLE'
    clause_span = parent.get('span') if primary and parent else None
    clause_raw_match = bool(parent and clause_span and (0 <= clause_span[0] < clause_span[1] <= len(source_text)) and (source_text[clause_span[0]:clause_span[1]] == parent.get('raw')))
    np_refs = [g.get('id') for g in nps]
    subject_edges = [e for e in deps if e.get('relation') == 'SUBJECT' and e.get('dependent') in np_refs]
    subject_provenance = [{'head': e.get('head'), 'dependent': e.get('dependent'), 'source_rule': e.get('source_rule', ''), 'source_span': e.get('source_span')} for e in subject_edges]
    return {'status': 'PASS' if not errors else 'PARTIAL' if len(set(errors)) <= 2 and primary else 'FAIL', 'errors': '|'.join(sorted(set(errors))), 'matched': 1 if not errors else 0, 'expected': 1, 'projection_aliases': len(nps), 'np_group_refs': json.dumps(np_refs), 'subject_edge_provenance': json.dumps(subject_provenance), 'clause_source_binding': clause_state, 'construction_rule_provenance': construction_rule_state(parent if primary else None), 'clause_ref': parent.get('id') if primary and parent else '', 'clause_span': json.dumps(clause_span) if clause_span else '', 'clause_parent_ref': parent.get('parent', '') if primary and parent else '', 'clause_raw_matches_source': str(clause_raw_match).lower(), 'clause_source_rule': parent.get('source_rule', '') if primary and parent else '', 'subject_anchor_candidates': json.dumps(subject_candidates), 'passive_patient_candidate_state': patient_candidate_state}

def eval_args(expected_rows, frame):
    a, groups, tokens, deps = idx(frame)
    gold = set()
    reasons = []
    for o in expected_rows:
        if o['oracle_status'] != 'COMPLETE_MONOTRANSITIVE_ROLE_CONTRAST':
            reasons.append(o['hold_reasons'])
            continue
        gold.add(('DIRECT_OBJECT', spans(o['predicate_span']), spans(o['expected_direct_object_span'])))
    pred = []
    provenance = []
    for e in deps:
        rel = e.get('relation')
        if rel not in ('DIRECT_OBJECT', 'INDIRECT_OBJECT', 'RECIPIENT'):
            continue
        gov = scorer._predicate_head(groups.get(e.get('head'), {}), tokens)
        dep = node_span(e.get('dependent'), groups, tokens)
        if gov and dep:
            pred.append((rel, tuple(gov), dep))
        if not e.get('source_rule'):
            provenance.append(rel)
    tp = len(set(gold) & set(pred))
    fp = len(set(pred) - gold)
    fn = len(gold - set(pred))
    if provenance:
        reasons.append('ROLE_PROVENANCE_MISSING')
    status = 'HOLD' if reasons else 'PASS' if fp == 0 and fn == 0 else 'PARTIAL' if tp else 'FAIL'
    return {'status': status, 'tp': tp, 'fp': fp, 'fn': fn, 'expected_edges': len(gold), 'predicted_edges': len(pred), 'errors': '|'.join(reasons), 'gold': gold, 'predicted': pred}

def metrics(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None

    def f(b):
        return None if p is None or r is None else (1 + b * b) * p * r / (b * b * p + r) if p or r else 0.0
    return {'tp': tp, 'fp': fp, 'fn': fn, 'precision': p, 'recall': r, 'f0_5': f(0.5), 'f1': f(1), 'f2': f(2), 'f3': f(3)}


def _bind_context(**dependencies):
    from types import FunctionType

    namespace = dict(globals())
    namespace.update(dependencies)

    original_functions = {
        name: value
        for name, value in globals().items()
        if isinstance(value, FunctionType)
        and value.__module__ == __name__
        and name != "_bind_context"
    }

    for name, fn in original_functions.items():
        bound = FunctionType(
            fn.__code__,
            namespace,
            name,
            fn.__defaults__,
            fn.__closure__,
        )

        bound.__kwdefaults__ = fn.__kwdefaults__
        bound.__annotations__ = fn.__annotations__
        namespace[name] = bound

    return {
        name: namespace[name]
        for name in original_functions
    }


def build_evaluator(structural_scorer):
    if not callable(getattr(
        structural_scorer,
        "_predicate_head",
        None
    )):
        raise TypeError("STRUCTURAL_SCORER_REQUIRED")

    return _bind_context(
        scorer=structural_scorer
    )
