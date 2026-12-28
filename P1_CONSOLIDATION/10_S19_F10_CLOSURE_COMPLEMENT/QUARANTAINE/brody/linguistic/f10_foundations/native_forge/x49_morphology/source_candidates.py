
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata

from pathlib import Path
from types import FunctionType

EXPECTED_CORPUS_SHA = (
    "a9583d24334169b518521394efb72f1524267b5b4a79c17fb27ce67cd38e04dd"
)


def sha_bytes(data: bytes)->str:return hashlib.sha256(data).hexdigest()


def j(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))


def span(raw):
    try:
        v=json.loads(raw) if isinstance(raw,str) else raw
        return tuple(v) if isinstance(v,(list,tuple)) and len(v)==2 else None
    except Exception:return None


def check_source_text(text: str, expected_sha: str):
    if '\ufffd' in text:return False,'REPLACEMENT_CHARACTER'
    try:encoded=text.encode('utf-8');roundtrip=encoded.decode('utf-8')
    except UnicodeError:return False,'UTF8_ROUNDTRIP_FAILURE'
    if roundtrip!=text:return False,'UTF8_ROUNDTRIP_MISMATCH'
    if sha_bytes(encoded)!=expected_sha:return False,'ORACLE_TEXT_SHA_MISMATCH'
    if unicodedata.normalize('NFC',text)!=text:return False,'SOURCE_NOT_NFC'
    if re.search(r'(?<=\w)\?(?=\w)',text):return False,'QUESTION_MARK_INSIDE_WORD'
    return True,'OK'


def lex_rows(surface: str,lang: str):
    key=(surface,lang)
    if key in cache:return cache[key]
    rows=conn.execute('SELECT surface_form,lemma,lang,pos,mood,tense,person,number,gender,morpho_tag,source_id FROM inflections WHERE surface_form=? AND lang=? ORDER BY pos,lemma,source_id',(surface,lang)).fetchall()
    if not rows and surface!=surface.casefold():
        rows=conn.execute('SELECT surface_form,lemma,lang,pos,mood,tense,person,number,gender,morpho_tag,source_id FROM inflections WHERE surface_form=? AND lang=? ORDER BY pos,lemma,source_id',(surface.casefold(),lang)).fetchall()
    cache[key]=[dict(r) for r in rows]
    return cache[key]


def ana_sig(a):
    return tuple(str(a.get(k) or '') for k in ('lemma','lang','pos','mood','tense','person','number','gender','morpho_tag','source_id'))


def db_sig(a):return tuple(str(a.get(k) or '') for k in ('lemma','lang','pos','mood','tense','person','number','gender','morpho_tag','source_id'))


def token_by_span(tokens,sp):
    hits=[t for t in tokens if tuple(t.get('span',()))==sp]
    return hits[0] if len(hits)==1 else None


def make_candidates(role,sp,text,lang,tokens):
    if not sp or not (0<=sp[0]<sp[1]<=len(text)):return [],{'surface':'','token_count':0,'p1_categories':[],'p1_selected':'','lexicon_rows':[],'reason':'INVALID_SPAN'}
    surface=text[sp[0]:sp[1]]
    token=token_by_span(tokens,sp)
    if token is None:return [],{'surface':surface,'token_count':0,'p1_categories':[],'p1_selected':'','lexicon_rows':[],'reason':'TOKEN_SPAN_NOT_UNIQUE'}
    analyses=token.get('nature_analyses',[]); p1map={ana_sig(a) for a in analyses}
    cats=[str(x).upper() for x in token.get('nature_candidates',[])]
    contextual_det=('DETERMINER' in cats or str(token.get('selected_nature','')).upper()=='DETERMINER')
    candidates=[]; all_db=lex_rows(surface,lang)
    for row in all_db:
        pos=str(row.get('pos','')).casefold()
        if role=='noun' and pos not in {'noun','proper_noun','propn'}:continue
        if role.startswith('adjective') and pos not in {'adj','adjective'}:continue
        if role=='verb' and pos not in {'verb','v'}:continue
        if role=='determiner':
            if pos in {'det','determiner','article'}:pass
            elif pos=='other' and contextual_det:pass
            else:continue
        matched=ana_sig(row) in p1map
        if not matched:continue
        basis='LEXICON_DB_AND_P1_ANALYSIS'
        if role=='determiner' and pos=='other':basis='LEXICON_OTHER_FEATURES_CONTEXTUALIZED_BY_P1_DETERMINER_CANDIDATE'
        sig={k:row.get(k,'') for k in ('lemma','lang','pos','mood','tense','person','number','gender','morpho_tag','source_id')}
        cid=sha_bytes(j({'role':role,'span':sp,'surface':surface,**sig}).encode('utf-8'))[:20]
        candidates.append({'candidate_id':cid,'role':role,**sig,'surface_form':row['surface_form'],
                           'span':list(sp),'evidence_basis':basis,'p1_verified_fact':False,'lexicon_sha256':EXPECTED_CORPUS_SHA})
    candidates.sort(key=lambda c:(c['source_id'],c['pos'],c['lemma'],c['morpho_tag'],c['candidate_id']))
    raw=[{k:r.get(k,'') for k in ('lemma','pos','number','gender','person','morpho_tag','source_id')} for r in all_db]
    return candidates,{'surface':surface,'token_count':1,'p1_categories':cats,'p1_selected':token.get('selected_nature',''),
                       'p1_analyses':[dict(a) for a in analyses],'lexicon_rows':raw,
                       'p1_db_matched_candidate_count':len(candidates),'reason':'' if candidates else 'NO_ROLE_COMPATIBLE_P1_AND_LEXICON_ANALYSIS'}


def frame_indices(frame):
    a=frame.structural_analysis or {}
    return a,{g['id']:g for g in a.get('groups',[])},a.get('tokens',[])


def source_clause_context(groups,np_span,predicate_span):
    matches=[]
    for g in groups.values():
        sp=g.get('span')
        if g.get('kind')=='CLAUSE' and isinstance(sp,list) and len(sp)==2 and predicate_span and sp[0]<=np_span[0]<np_span[1]<=sp[1] and sp[0]<=predicate_span[0]<predicate_span[1]<=sp[1]:
            matches.append(g)
    return min(matches,key=lambda g:g['span'][1]-g['span'][0]) if matches else None


def bind_lexical_candidates(connection, corpus_sha256):

    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("X49_SQLITE_CONNECTION_REQUIRED")

    if corpus_sha256 != EXPECTED_CORPUS_SHA:
        raise ValueError("X49_CORPUS_PIN_MISMATCH")

    connection.row_factory = sqlite3.Row

    namespace = dict(globals())

    namespace.update({
        "conn": connection,
        "cache": {},
        "EXPECTED_CORPUS_SHA": corpus_sha256,
    })

    functions = {
        name: fn
        for name, fn in globals().items()
        if isinstance(fn, FunctionType)
        and fn.__module__ == __name__
        and name != "bind_lexical_candidates"
    }

    for name, fn in functions.items():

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
        for name in functions
    }
