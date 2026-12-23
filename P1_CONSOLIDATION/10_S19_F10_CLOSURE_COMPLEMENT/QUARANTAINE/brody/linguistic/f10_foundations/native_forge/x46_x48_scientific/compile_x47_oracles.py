from __future__ import annotations
import csv, hashlib, json, re, sqlite3
from collections import Counter
from pathlib import Path
NOUNS = {'en': 'the door', 'fr': 'la porte'}
TOKEN = re.compile("[^\\W\\d_]+(?:['’][^\\W\\d_]+)?", re.UNICODE)

def token_spans(text, start=0):
    return [(start + m.start(), start + m.end(), m.group()) for m in TOKEN.finditer(text)]

def tree_clauses(tree):
    out = []

    def visit(node):
        for c in node.get('clauses', []):
            if isinstance(c, dict) and 'subject' in c and ('predicate' in c):
                out.append(c)
            if isinstance(c, dict) and c.get('clauses'):
                visit(c)
    visit(tree)
    return out

def forms(surface, lang, pos):
    key = (surface.casefold(), lang, pos)
    if key not in cache:
        cache[key] = conn.execute('select lemma,number,gender,source_id,morpho_tag from inflections where lower(surface_form)=lower(?) and lang=? and pos=?', (surface, lang, pos)).fetchall()
        if not cache[key] and pos == 'adj':
            cache[key] = conn.execute("select lemma,'','',source_id,features from lemmas where lower(lemma)=lower(?) and lang=? and pos=?", (surface, lang, pos)).fetchall()
    return cache[key]

def determiner_target(lang, det_class, num, gender):
    if lang == 'en':
        return 'the' if det_class == 'DEFINITE' else 'this' if num == 'sg' else 'these'
    if det_class == 'DEFINITE':
        return 'les' if num == 'pl' else 'la' if gender == 'fem' else 'le'
    return 'ces' if num == 'pl' else 'cette' if gender == 'fem' else 'ce'

def compile_nominal(row):
    text = row['text']
    feats = row.get('oracle', {}).get('features', [])
    clauses = tree_clauses(row.get('tree', {}))
    out = []
    for ix, feat in enumerate(feats):
        if feat.get('noun_kind') != 'NP' or not feat.get('subject_span'):
            continue
        a, b = feat['subject_span']
        raw = text[a:b]
        status = 'COMPLETE_BOUNDED_SUBJECT_NP'
        reasons = []
        if feat.get('subject_text') != raw:
            status = 'HOLD'
            reasons.append('AST_SUBJECT_TEXT_SPAN_MISMATCH')
        words = token_spans(raw, a)
        if len(words) < 2:
            status = 'HOLD'
            reasons.append('NP_TOO_SHORT_FOR_DET_HEAD_CONTRACT')
        clause = clauses[ix] if ix < len(clauses) else {}
        subj_ast = clause.get('subject', {})
        if not clause:
            status = 'HOLD'
            reasons.append('AST_CLAUSE_ALIGNMENT_MISSING')
        num = feat.get('number')
        lang = row['language']
        noun = words[-1] if words else (a, b, '')
        det = words[0] if words else (a, b, '')
        mods = words[1:-1] if len(words) > 2 else []
        n_analyses = forms(noun[2], lang, 'noun')
        n_match = [x for x in n_analyses if x[1] == num]
        gender = ''
        if lang == 'fr':
            genders = sorted({x[2] for x in n_match if x[2] in ('masc', 'fem')})
            if len(genders) == 1:
                gender = genders[0]
            else:
                status = 'HOLD'
                reasons.append('LEXICON_NOUN_GENDER_NOT_UNIQUE_OR_ABSENT')
        if not n_match:
            status = 'HOLD'
            reasons.append('LEXICON_NOUN_NUMBER_EVIDENCE_MISSING')
        adj_evidence = []
        for m in mods:
            aa = forms(m[2], lang, 'adj')
            if lang == 'fr':
                good = [x for x in aa if x[1] == num and x[2] == gender]
            else:
                good = aa
            adj_evidence.append({'span': [m[0], m[1]], 'surface': m[2], 'matching_analyses': len(good), 'sources': sorted({x[3] for x in good})})
            if not good:
                status = 'HOLD'
                reasons.append('LEXICON_ADJECTIVE_AGREEMENT_EVIDENCE_MISSING')
        det_class = subj_ast.get('determiner')
        target = determiner_target(lang, det_class, num, gender) if det_class in ('DEFINITE', 'DEMONSTRATIVE') and num else ''
        if not target or det[2].casefold() != target.casefold():
            status = 'HOLD'
            reasons.append('AST_DETERMINER_REALIZATION_NOT_PROVEN')
        shape = subj_ast.get('shape', '')
        if shape == 'BARE' and mods:
            status = 'HOLD'
            reasons.append('AST_SHAPE_SURFACE_MISMATCH')
        if shape.startswith('MODIFIED_') and len(shape.split('_')) - 1 != len(mods):
            status = 'HOLD'
            reasons.append('AST_MODIFIER_COUNT_SURFACE_MISMATCH')
        clause_span = None
        for cs in row.get('oracle', {}).get('clause_spans', []):
            if cs.get('subject_span') == [a, b] and cs.get('predicate_head_span') == feat.get('head_span'):
                clause_span = cs
                break
        if clause_span is None:
            status = 'HOLD'
            reasons.append('CLAUSE_ANCHOR_PAIR_MISSING')
        expected = {'NP_GROUP': [a, b], 'NP_HEAD': [noun[0], noun[1]], 'DETERMINER': [det[0], det[1]], 'MODIFIERS': [[m[0], m[1]] for m in mods], 'SUBJECT_GOVERNOR': feat.get('head_span'), 'PASSIVE_PATIENT': feat.get('patient_span') if feat.get('voice') == 'PASSIVE' else None, 'NO_INTERNAL_COMPLEMENT': True}
        out.append({'case_id': row['id'], 'family': row['family'], 'language': lang, 'series': row['series'], 'clause_index': ix, 'source_text_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(), 'np_span': json.dumps([a, b]), 'np_text': raw, 'head_span': json.dumps([noun[0], noun[1]]), 'head_surface': noun[2], 'determiner_span': json.dumps([det[0], det[1]]), 'determiner_surface': det[2], 'modifier_spans': json.dumps([[m[0], m[1]] for m in mods]), 'modifier_surfaces': json.dumps([m[2] for m in mods], ensure_ascii=False), 'expected_number': num, 'expected_gender': gender, 'determiner_class': det_class or '', 'expected_determiner_surface': target, 'expected_predicate_span': json.dumps(feat.get('head_span')), 'clause_anchor': json.dumps(clause_span, ensure_ascii=False), 'expected_internal_relations': json.dumps(expected, ensure_ascii=False), 'forbidden_internal_relations': 'all unlicensed edges whose dependent is contained in NP; PP/nominal-complement edges; duplicate head/determiner/modifier edges', 'lexical_morphology_evidence': json.dumps({'noun_sources': sorted({x[3] for x in n_match}), 'noun_analyses': len(n_match), 'adjectives': adj_evidence}, ensure_ascii=False), 'oracle_status': status, 'hold_reasons': '|'.join(sorted(set(reasons))), 'oracle_provenance': 'X45R independent AST + source spans + immutable lexicon; compiled before parser execution'})
    return out

def compile_arguments(row, dataset):
    text = row['text']
    feats = row.get('oracle', {}).get('features', [])
    clauses = row.get('oracle', {}).get('clause_spans', [])
    out = []
    for ix, feat in enumerate(feats):
        if feat.get('complement') != 'OBJECT' or feat.get('voice') != 'ACTIVE':
            continue
        h = feat.get('head_span')
        limit = clauses[ix + 1]['subject_span'][0] if ix + 1 < len(clauses) else len(text)
        phrase = NOUNS[row['language']]
        matches = list(re.finditer(re.escape(phrase), text[h[1]:limit], re.I)) if h else []
        status = 'COMPLETE_MONOTRANSITIVE_ROLE_CONTRAST'
        reasons = []
        if len(matches) != 1:
            status = 'HOLD'
            reasons.append('OBJECT_SURFACE_NOT_UNIQUE_IN_AST_CLAUSE_WINDOW')
        obj = [h[1] + matches[0].start(), h[1] + matches[0].end()] if len(matches) == 1 else None
        out.append({'case_id': row['id'], 'dataset': dataset, 'family': row['family'], 'language': row['language'], 'series': row['series'], 'clause_index': ix, 'source_text_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(), 'predicate_span': json.dumps(h), 'subject_span': json.dumps(feat.get('subject_span')), 'clause_window': json.dumps([h[1], limit]) if h else '', 'expected_direct_object_span': json.dumps(obj), 'expected_role': 'DIRECT_OBJECT', 'forbidden_roles': 'INDIRECT_OBJECT|RECIPIENT', 'expected_complement_class': 'OBJECT', 'recipient_licensed_by_ast': 'NO', 'oracle_status': status, 'hold_reasons': '|'.join(reasons), 'oracle_provenance': 'source AST complement=OBJECT plus deterministic object realization; no parser output'})
    return out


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


def build_compiler(connection):
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("SQLITE_CONNECTION_REQUIRED")

    return _bind_context(
        conn=connection,
        cache={},
    )
