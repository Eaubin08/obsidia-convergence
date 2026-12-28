from __future__ import annotations
import hashlib, json, sys, time
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
# Native package imports.
from brody.linguistic.french_grammar import parse_utterance

REL_KIND={"when":"SUBORDINATION","while":"SUBORDINATION","because":"SUBORDINATION","although":"SUBORDINATION","if":"SUBORDINATION",
          "quand":"TEMPORAL_ANCHOR","lorsque":"TEMPORAL_ANCHOR","pendant que":"OVERLAPS","parce que":"CAUSES","si":"CONDITIONS"}

def digest(text): return hashlib.sha256(text.encode('utf-8')).hexdigest()
def span(v): return tuple(v or ())
def chain_head(g):
    c=g.get('verbal_chain') or {}
    lp=c.get('lexical_part') or {}
    if str(c.get('voice','')).upper()=='COPULAR' or lp.get('form') in {'adjective','copula'}:
        x=(c.get('finite_auxiliary') or {}).get('span')
        if x:return span(x)
    for k in ('lexical_part','finite_verb','finite_auxiliary'):
        x=(c.get(k) or {}).get('span')
        if x:return span(x)
    return None

def clause_role_group(groups, role):
    wanted='MATRIX_CLAUSE' if role=='matrix' else 'SUBORDINATE_CLAUSE'
    g=next((x for x in groups if x.get('kind')=='CLAUSE' and x.get('function')==wanted),None)
    if g:return g
    return None

def pred_group(lang, groups, feature):
    target=span(feature['head_span'])
    if lang=='en':
        matches=[g for g in groups if g.get('kind')=='VERBAL_CHAIN' and chain_head(g)==target]
    else:
        matches=[g for g in groups if g.get('kind') in {'VP','VERBAL_CHAIN'} and span(g.get('span'))==target]
    return matches[0] if len(matches)==1 else None

def dependent_span(analysis, dep):
    ids={x.get('id'):x for x in analysis.get('groups',[])+analysis.get('tokens',[]) if x.get('id')}
    return span(ids.get(dep.get('dependent'),{}).get('span'))

def unit_for_head(frame, feature):
    h=span(feature['head_span'])
    return next((u for u in frame.units if span(u.span)==h),None)

def score_case(row):
    frame=parse_utterance(row['text'],language=row['language'])
    a=frame.structural_analysis or {}; groups=a.get('groups',[]); deps=a.get('dependencies',[])
    feats=row['oracle']['clauses']; lang=row['language']; dimensions={}; per_clause=[]
    clauses=[g for g in groups if g.get('kind')=='CLAUSE']
    dimensions['clause_count']=len(clauses)==len(feats)
    for f in feats:
        pg=pred_group(lang,groups,f)
        head_ok=pg is not None
        if lang=='en' and pg is not None:
            chain=pg.get('verbal_chain') or {}
            subj=chain.get('grammatical_subject') or {}
            subject_ok=span(subj.get('span'))==span(f['subject_span'])
        else:
            subject_ok=False
            if pg:
                for d in deps:
                    if d.get('relation')!='SUBJECT' or d.get('head')!=pg.get('id'):continue
                    if dependent_span(a,d)==span(f['subject_span']):subject_ok=True
        unit=unit_for_head(frame,f)
        if lang=='en' and pg:
            chain=pg.get('verbal_chain') or {}
            neg_ok=chain.get('negative') is not None and bool(chain.get('negative'))==bool(f['negated'])
            actual_aspect=str(chain.get('aspect') or chain.get('tense_aspect') or '').upper()
            aspect_ok=actual_aspect in ({'SIMPLE','PRESENT','PAST','SIMPLE_PAST','SIMPLE_PRESENT'} if f['aspect']=='SIMPLE' else
                      {'PAST','SIMPLE_PAST','COMPOUND_PAST','PAST_PERFECT'} if f['aspect']=='PAST' else {f['aspect']})
            voice_ok=str(chain.get('voice') or '').upper()==f['voice']
            actual_lemma=(chain.get('lexical_part') or {}).get('lemma') or (chain.get('finite_auxiliary') or {}).get('lemma')
            lemma_ok=str(actual_lemma or '').casefold()==str(f['lemma']).casefold()
        elif unit:
            neg_ok=(unit.polarity=='negative')==bool(f['negated'])
            actual_aspect=str(unit.tense_aspect or '').upper()
            aspect_ok=(actual_aspect in {'PRESENT','SIMPLE','SIMPLE_PRESENT','SIMPLE_PAST','PAST','COMPOUND_PAST'} if f['aspect']=='SIMPLE' else
                       actual_aspect in {'PAST','SIMPLE_PAST','COMPOUND_PAST','PAST_PERFECT'} if f['aspect']=='PAST' else actual_aspect==f['aspect'])
            voice_ok=None
            lemma_ok=str(unit.lemma or '').casefold()==str(f['lemma']).casefold()
        else:
            neg_ok=aspect_ok=lemma_ok=False; voice_ok=None
        comp_ok=None
        if f['complement']!='NONE' and f.get('complement_span'):
            expected=span(f['complement_span'])
            allowed={'OBJECT':{'DIRECT_OBJECT'},'PP':{'OBLIQUE','OBLIQUE_COMPLEMENT'},'PREDICATIVE':{'PREDICATIVE_COMPLEMENT','ATTRIBUTE','SUBJECT_COMPLEMENT','SUBJECT_ATTRIBUTE'}}[f['complement']]
            candidates=[g for g in groups if g.get('function') in allowed and span(g.get('span'))==expected]
            comp_ok=False
            if pg:
                comp_ok=any(d.get('head')==pg.get('id') and d.get('dependent')==g.get('id')
                            and d.get('relation') in allowed for g in candidates for d in deps)
        if f['role']=='matrix': matrix_group=clause_role_group(groups,'matrix')
        else: subordinate_group=clause_role_group(groups,'subordinate')
        per_clause.append({"role":f['role'],"head_span":list(f['head_span']),"head":head_ok,"subject":subject_ok,
            "negation":neg_ok,"aspect":aspect_ok,"voice":voice_ok,"lemma":lemma_ok,"complement":comp_ok,
            "predicate_group":pg.get('id') if pg else None,"subject_span_expected":f['subject_span']})
    if lang=='en':
        mg=clause_role_group(groups,'matrix'); sg=clause_role_group(groups,'subordinate')
        links=[d for d in deps if d.get('relation')=='SUBORDINATION' and mg and sg
               and d.get('head')==mg.get('id') and d.get('dependent')==sg.get('id')]
        dimensions['clause_link']=len(links)==1
    else:
        connector=row['tree']['connector']
        expected_kind=REL_KIND[connector]
        matrix=next((f for f in feats if f['role']=='matrix'),None)
        subordinate=next((f for f in feats if f['role']=='subordinate'),None)
        mu=unit_for_head(frame,matrix) if matrix else None
        su=unit_for_head(frame,subordinate) if subordinate else None
        links=[r for r in frame.relations if r.kind==expected_kind and su and mu and r.source==su.id and r.target==mu.id]
        dimensions['clause_link']=len(links)==1
    dimensions['source_preservation']=a.get('original')==row['text'] and (a.get('provenance') or {}).get('source_sha256')==digest(row['text'])
    boundary=a.get('boundary') or {}
    dimensions['authority']=((a.get('authority') or boundary.get('decision_authority'))=='KX108_ONLY'
        and (a.get('verified_fact') if a.get('verified_fact') is not None else boundary.get('verified_fact')) is False
        and boundary.get('memory_write') is False)
    # Per-family checks use only the dimensions licensed by that family's AST contract.
    family_checks={
        'subject_predicate':dimensions['clause_count'] and all(c['head'] and c['subject'] and c['lemma'] for c in per_clause) and dimensions['source_preservation'] and dimensions['authority'],
        'coordination_subordination':dimensions['clause_count'] and dimensions['clause_link'],
    }
    for f,c in zip(feats,per_clause):
        if f['complement']=='PP': family_checks['prepositions_complements']=family_checks.get('prepositions_complements',True) and c['complement'] is True
        elif f['complement']=='OBJECT': family_checks['objects_recipients']=family_checks.get('objects_recipients',True) and c['complement'] is True
        elif f['complement']=='PREDICATIVE': family_checks['subject_predicate']=family_checks['subject_predicate'] and c['complement'] is True
        if f['voice']=='PASSIVE':
            family_checks['active_passive']=family_checks.get('active_passive',True) and c['voice'] is True
        if f['negated']:
            family_checks['negation_interrogation']=family_checks.get('negation_interrogation',True) and c['negation'] is True
        if f['aspect']!='SIMPLE':
            family_checks['tense_aspect']=family_checks.get('tense_aspect',True) and c['aspect'] is True
    applicable=[v for v in dimensions.values() if v is not None]
    if all(applicable) and all(c['head'] and c['subject'] and c['lemma'] for c in per_clause):status='PASS'
    elif any(applicable):status='PARTIAL'
    else:status='FAIL'
    return {"id":row['id'],"pair_id":row['pair_id'],"language":lang,"series":row['series'],"layout":row['tree']['layout'],
      "families":row['families'],"status":status,"dimensions":dimensions,"family_checks":family_checks,
      "clauses":per_clause,"expected_relation":row['oracle']['relation'],"actual_clause_count":len(clauses),
      "predicted_clause_relations":[{"kind":r.kind,"source":r.source,"target":r.target} for r in frame.relations]
        +[{"kind":d.get('relation'),"source":d.get('head'),"target":d.get('dependent')} for d in deps if d.get('relation') in {'SUBORDINATION','COORDINATION'}],
      "authority":a.get('authority') or boundary.get('decision_authority'),"verified_fact":a.get('verified_fact',boundary.get('verified_fact'))}

def summarize(rows):
    from collections import Counter
    c=Counter(r['status'] for r in rows)
    return {"cases":len(rows),"PASS":c['PASS'],"PARTIAL":c['PARTIAL'],"FAIL":c['FAIL'],"HOLD":c['HOLD'],
      "strict_accuracy":c['PASS']/len(rows) if rows else 0.0,
      "family_pass":{f:sum(bool(r['family_checks'].get(f)) for r in rows if f in r['family_checks']) for f in sorted({f for r in rows for f in r['family_checks']})}}

def main():
    manifest=json.loads((OUT/'generation_manifest.json').read_text(encoding='utf-8'))
    results=[]; started=time.perf_counter()
    for s in (1,2,3):
        for line in (OUT/f'series{s}.jsonl').read_text(encoding='utf-8').splitlines():
            results.append(score_case(json.loads(line)))
    grouped=defaultdict(list)
    for r in results:
        grouped[(r['language'],r['series'])].append(r)
    family=defaultdict(list)
    for r in results:
        for f,v in r['family_checks'].items():family[(f,r['language'],r['series'])].append(v)
    family_summary={f'{f}|{lang}|{s}':{"cases":len(v),"PASS":sum(v),"strict_accuracy":sum(v)/len(v)} for (f,lang,s),v in sorted(family.items())}
    pairs=defaultdict(dict)
    for r in results:pairs[(r['language'],r['series'],r['pair_id'])][r['layout']]=r
    invariance={}
    for lang in ('fr','en'):
        for s in (1,2,3):
            pp=[v for (l,ss,_),v in pairs.items() if l==lang and ss==s]
            ok=0
            for pair in pp:
                if set(pair)=={'FRONTED','POSTPOSED'}:
                    a,b=pair['FRONTED'],pair['POSTPOSED']
                    sa={(tuple(c['subject_span_expected']),tuple(c['head_span'])) for c in a['clauses']}
                    sb={(tuple(c['subject_span_expected']),tuple(c['head_span'])) for c in b['clauses']}
                    # Source spans differ by design; invariant is role-to-lemma/negation, relation kind and authority.
                    def sig(x):return sorted((c['role'],c['head'],c['subject'],c['lemma'],c['negation'],c['aspect']) for c in x['clauses'])
                    same=(sig(a)==sig(b) and a['expected_relation']['kind']==b['expected_relation']['kind']
                          and a['authority']==b['authority']=='KX108_ONLY' and a['verified_fact'] is b['verified_fact'] is False)
                    ok+=bool(same)
            invariance[f'{lang}|{s}']={"pairs":len(pp),"invariants_preserved":ok}
    out={"schema":"F10_X23_EVALUATION_V1","input_bundle_sha256":manifest['bundle_sha256'],
      "evaluator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"parser_sha256":{
        "fr":hashlib.sha256((ROOT/'app/semantic/lattice/french_grammar.py').read_bytes()).hexdigest(),
        "en":hashlib.sha256((ROOT/'app/semantic/lattice/english_grammar.py').read_bytes()).hexdigest()},
      "cases":len(results),"elapsed_seconds":round(time.perf_counter()-started,3),
      "overall":summarize(results),"by_language_series":{f'{l}|{s}':summarize(v) for (l,s),v in sorted(grouped.items())},
      "by_family_language_series":family_summary,"fronting_invariance":invariance,"results":results}
    label=sys.argv[1] if len(sys.argv)>1 else 'run'
    path=OUT/f'{label}_results.json';path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:out[k] for k in ('cases','elapsed_seconds','parser_sha256','overall','by_language_series','fronting_invariance')},ensure_ascii=True))
if __name__=='__main__':main()
