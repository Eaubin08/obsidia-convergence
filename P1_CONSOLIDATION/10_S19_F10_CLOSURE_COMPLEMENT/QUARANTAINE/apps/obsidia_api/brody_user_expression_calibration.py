"""Consultative supplied-session evidence, not a user profiler or memory writer.

Structured declarations are caller-provided data, not authenticated human
approvals. No ledger, private session, remote service or persistent profile is
read. Existing lexical/SENS mechanisms keep their distinct responsibilities.
"""
from __future__ import annotations

try:
    from brody.cognition.unknown_qualifier import qualify_unknowns  # type: ignore[import]
except ImportError:
    def qualify_unknowns(**kwargs): return {"unresolved_unknowns": kwargs.get("lexical_unknowns", [])}  # SOURCE_DEFINITION_MISSING

import copy,json
from dataclasses import asdict

SCHEMA='BRODY_USER_EXPRESSION_CALIBRATION_V1'
CONTEXT_SCHEMA='BRODY_SUPPLIED_EXPRESSION_CONTEXT_V1'
FACETS={'FORM_EQUIVALENCE':{'ORTHOGRAPHY','ABBREVIATION','REGISTER','RECURRENT_FORMULATION'},
        'MEANING_DECLARATION':{'SEMANTIC_SCOPE'},'LEXICAL_PREFERENCE':{'LEXICAL_CHOICE'}}
EVENT_FIELDS={'id','emitter_id','session_id','scope_id','kind','facet','operation','supersedes',
              'source_role','source_ref','source_text','surface','surface_span','value','value_span'}


def _bounded(value,limit=128):return type(value) is str and 0<len(value)<=limit


def _span(text,span,value):
    return (type(span) is list and len(span)==2 and all(type(x) is int for x in span)
            and 0<=span[0]<span[1]<=len(text) and text[span[0]:span[1]]==value)


def _comparison_key(value):
    from brody.linguistic.lexical_calibrator import _normalize
    return _normalize(value)


def _matches(original,tokens,surface,*,exact=False):
    import unicodedata
    # Accent folding is a comparison aid, never a semantic mention binding.
    def form(value):
        return unicodedata.normalize('NFC',value) if exact else _comparison_key(value)
    key=form(surface);found=[]
    if form(original)==key:return [[0,len(original)]]
    for i,t in enumerate(tokens):
        for end in tokens[i:i+8]:
            if end.end<t.start:continue
            if form(original[t.start:end.end])==key:
                span=[t.start,end.end]
                if span not in found:found.append(span)
    return found


def _anchors(frame,surface,*,tokens):
    key=_comparison_key(surface);out=[];matches=_matches(frame.raw,tokens,surface,exact=True)
    def add(unit,kind,structural):
        for exact in matches:
            if structural[0]<=exact[0]<exact[1]<=structural[1]:
                candidate={'unit_id':unit.id,'kind':kind,'span':list(exact),
                           'structural_span':list(structural),'role':unit.role}
                if candidate not in out:out.append(candidate)
    for u in frame.units:
        if _comparison_key(u.lemma)==key:add(u,'PREDICATE',u.span)
        for a in u.objects:
            if a.span and key in {_comparison_key(a.text),_comparison_key(a.head)}:
                add(u,'ARGUMENT',a.span)
    return out


def _qualify_meaning_label(value):
    """Lexical qualification only; never verify the declared meaning or a fact."""
    from app.semantic.lattice.french_grammar import parse_utterance
    # A declared label is data, not a paragraph that True Voice may adopt.
    if len(value.splitlines())!=1 or any(c in value for c in '«»<>.?!;:'):
        return {'status':'HOLD','reason':'CONTEXT_VALUE_NOT_A_BOUNDED_LABEL',
                'semantic_resolution':False,'verified_fact':False}
    label_frame=parse_utterance(value)
    if label_frame.contradictions or any(u.verb_form!='INFINITIVE' for u in label_frame.units):
        return {'status':'HOLD','reason':'ASSERTIVE_CONTEXT_VALUE_NOT_A_LABEL',
                'semantic_resolution':False,'verified_fact':False}
    from brody.linguistic.lexical_calibrator import calibrate_lexical_knownness
    from apps.obsidia_api.brody_semantic_query_router import build_semantic_query
    lexical=calibrate_lexical_knownness(value,language='fr');semantic=build_semantic_query(value)
    q=qualify_unknowns(user_message=value,language='fr',lexical_unknowns=lexical.get('unknowns',[]),
        semantic_query_snapshot=semantic,known_concept_ids=lexical.get('known_concept_ids',[]),
        entities=semantic.get('entities',[]),retrieval_targets=[],conceptual_unknowns=[],factual_unknowns=[])
    ok=(lexical.get('status')=='CALIBRATED' and q.get('schema')=='BRODY_UNKNOWN_QUALIFICATION_V1'
        and q.get('lexical_corpus_status')=='READY' and q.get('readonly') is True
        and q.get('decision_authority')=='KX108_ONLY' and q.get('unresolved_unknowns')==[]
        and all(q.get(k) is False for k in ['memory_write','canonical_write','allowed_to_act',
            'allowed_to_decide','emits_act','emits_verdict','kernel_mutation','x108_mutation']))
    return {'status':'LEXICAL_LABEL_QUALIFIED' if ok else 'HOLD','semantic_resolution':False,
            'verified_fact':False,'lexical':lexical,'qualification':q}


def calibrate_user_expression(original, *, emitter_id=None,session_id=None,scope_id=None,session_context=None):
    from app.semantic.lattice.french_grammar import parse_utterance,_tokenize
    from app.semantic.lattice.review_join_v1 import contextualize_review
    from app.harness.state_explicit.sens_adapter import contextual_sens_entry
    from brody.linguistic.lexical_calibrator import calibrate_lexical_with_corpus
    from brody.cognition.trees.shazam_cognitif import shazam_cognitif
    from apps.obsidia_api.brody_editorial_composition import digest,source_ref
    from apps.obsidia_api.brody_operational_proposition_adapter import _canonical_json_value
    out={'schema':SCHEMA,'status':'HOLD','reason':None,'original_expression':original if type(original) is str else None,
        'speaker':{'emitter_id':emitter_id,'identity_status':'DECLARED_NOT_AUTHENTICATED' if emitter_id else 'UNKNOWN'},
        'conversation_context':{'session_id':session_id,'scope_id':scope_id,'source':'EXPLICIT_INPUT_ONLY'},
        'normalization_candidates':[],'evidence':[],'linguistic_observations':[],
        'interpretations':[],'contextual_interpretation_candidates':[],'lexical_preferences':[],'uncertainties':[],'uncertainty_probability':None,
        'style_adaptation':{'status':'NOT_APPLIED','content_mutation_allowed':False},
        'shazam':{'status':'NOT_INVOKED_WITHOUT_ACTIVATION_VECTOR','context_signal_only':True,
            'used_for_preference_selection':False,'user_identity_verified':False,'source':source_ref(shazam_cognitif)},
        'boundary':{'readonly':True,'decision_authority':'KX108_ONLY','memory_write':False,
            'canonical_write':False,'memory_status':'MEMORY_WRITE_HOLD','allowed_to_act':False,
            'allowed_to_decide':False,'verified_fact':False,'human_review_required':True,'publication_permitted':False}}
    def hold(reason):out['reason']=reason;return out
    if not _bounded(original,16000):return hold('INVALID_ORIGINAL_EXPRESSION')
    if any(v is not None and not _bounded(v) for v in [emitter_id,session_id,scope_id]):return hold('CURRENT_SCOPE_INVALID')
    frame=parse_utterance(original);tokens,_,_=_tokenize(original)
    out['comparison_key']=_comparison_key(original)
    out['source_analysis']=json.loads(json.dumps(asdict(frame),allow_nan=False))
    out['normalization_candidates'].append({'kind':'PARSER_COMPARISON_FORM','proposed_form':frame.normalized,
        'applied_to_source':False,'semantic_selection':False,'semantic_equivalence':'NOT_ESTABLISHED',
        'provenance':source_ref(parse_utterance)})
    candidates,readings=_oral_interpretation_candidates(original,frame,tokens)
    out['normalization_candidates'].extend(candidates)
    out['contextual_interpretation_candidates']=readings
    lexical=calibrate_lexical_with_corpus(original,language='fr');out['lexical_snapshot']=lexical
    if lexical.get('status')!='CALIBRATED' or lexical.get('corpus_status')!='READY':
        return hold('LEXICAL_CALIBRATION_UNAVAILABLE')
    events=[]
    if session_context is not None:
        if not _canonical_json_value(session_context) or type(session_context) is not dict:
            return hold('SESSION_CONTEXT_INVALID')
        out['supplied_context']=copy.deepcopy(session_context)
        if set(session_context)!={'schema','events','readonly','memory_write','canonical_write','decision_authority'}:
            return hold('SESSION_CONTEXT_INVALID')
        if session_context['memory_write'] is not False or session_context['canonical_write'] is not False:
            return hold('MEMORY_WRITE_HOLD')
        if (session_context['schema']!=CONTEXT_SCHEMA or session_context['readonly'] is not True
                or session_context['decision_authority']!='KX108_ONLY' or type(session_context['events']) is not list
                or len(session_context['events'])>32):return hold('SESSION_CONTEXT_INVALID')
        if len(json.dumps(session_context,ensure_ascii=False))>262144:return hold('SESSION_CONTEXT_TOO_LARGE')
        events=copy.deepcopy(session_context['events'])
    previous={};source_contents={};superseded=set();proof_bindings={}
    for e in events:
        if type(e) is not dict or set(e)!=EVENT_FIELDS:return hold('EVENT_SCHEMA_INVALID')
        if (not all(_bounded(e[k]) for k in ['id','emitter_id','session_id','scope_id','kind','facet','operation','source_role'])
                or not _bounded(e['source_ref'],512) or not _bounded(e['source_text'],4096)
                or not _bounded(e['surface'],512) or not _bounded(e['value'],512)
                or e['kind'] not in FACETS or e['facet'] not in FACETS[e['kind']]
                or e['source_role'] not in {'user','assistant'} or e['operation'] not in {'DECLARE','CORRECT'}
                or type(e['supersedes']) is not list or len(e['supersedes'])>32
                or not all(_bounded(x) for x in e['supersedes']) or len(set(e['supersedes']))!=len(e['supersedes'])):
            return hold('EVENT_SCHEMA_INVALID')
        if e['id'] in previous:return hold('DUPLICATE_EVENT_ID')
        if not _span(e['source_text'],e['surface_span'],e['surface']) or not _span(e['source_text'],e['value_span'],e['value']):
            return hold('EVIDENCE_SPAN_MISMATCH')
        if e['source_ref'] in source_contents and source_contents[e['source_ref']]!=digest(e['source_text']):
            return hold('SOURCE_REF_CONTENT_MISMATCH')
        source_contents[e['source_ref']]=digest(e['source_text'])
        proof_key=_observation_key(e)
        annotation={k:copy.deepcopy(e[k]) for k in ['kind','facet','operation','supersedes']}
        if proof_key in proof_bindings and proof_bindings[proof_key]!=annotation:
            return hold('REPLAYED_SOURCE_ANNOTATION_CONFLICT')
        proof_bindings[proof_key]=annotation
        if (e['operation']=='CORRECT')!=bool(e['supersedes']):return hold('CORRECTION_REFERENCE_INVALID')
        for ref in e['supersedes']:
            old=previous.get(ref)
            if (old is None or any(old[k]!=e[k] for k in ['emitter_id','session_id','scope_id','kind','facet','source_role'])
                    or _comparison_key(old['surface'])!=_comparison_key(e['surface'])):
                return hold('CORRECTION_REFERENCE_INVALID')
            superseded.add(ref)
        previous[e['id']]=e
    seen=set();active=[]
    for e in events:
        spans=_matches(original,tokens,e['surface'],exact=e['kind'] in {'MEANING_DECLARATION','LEXICAL_PREFERENCE'})
        evidence={'event':copy.deepcopy(e),'target_spans':spans,'status':None,
                  'trust':'CALLER_SUPPLIED_DECLARATION_NOT_AUTHENTICATED'}
        out['evidence'].append(evidence)
        identity=_observation_key(e)
        if e['source_role']!='user':evidence['status']='NON_USER_DECLARATION'
        elif (None in [emitter_id,session_id,scope_id] or
             (e['emitter_id'],e['session_id'],e['scope_id'])!=(emitter_id,session_id,scope_id)):
            evidence['status']='OUT_OF_CURRENT_SCOPE'
        elif e['id'] in superseded:evidence['status']='SUPERSEDED_BY_SUPPLIED_CORRECTION'
        elif not spans:evidence['status']='OUT_OF_EXPRESSION'
        elif identity in seen:evidence['status']='REPLAYED_SOURCE_OBSERVATION'
        else:
            seen.add(identity);evidence['status']='ACTIVE_SUPPLIED_EVIDENCE';active.append(e)
    groups={}
    for e in active:
        if e['kind']=='FORM_EQUIVALENCE':
            out['normalization_candidates'].append({'kind':'USER_SURFACE_PROPOSAL','surface':e['surface'],
                'proposed_form':e['value'],'target_spans':_matches(original,tokens,e['surface']),
                'applied_to_source':False,'semantic_selection':False,'semantic_equivalence':'NOT_ESTABLISHED',
                'evidence_refs':[e['id']],'source_ref':e['source_ref']})
            key=(e['facet'],_comparison_key(e['surface']));groups.setdefault(key,[]).append(e)
        elif e['kind']=='LEXICAL_PREFERENCE':
            out['lexical_preferences'].append({'value':e['value'],'surface':e['surface'],
                'status':'DECLARED_NOT_APPLIED','evidence_refs':[e['id']],'verified_fact':False})
    for (facet,key),samples in groups.items():
        values={}
        for e in samples:values.setdefault(e['value'],[]).append(e)
        alternatives=[{'value':v,'evidence_refs':[e['id'] for e in es],'source_refs':sorted({e['source_ref'] for e in es})} for v,es in values.items()]
        state='CONFLICTING_LOCAL_SAMPLES' if len(values)>1 else ('CONSISTENT_LOCAL_SAMPLES' if len(samples)>=2 else 'SINGLE_LOCAL_SAMPLE')
        out['linguistic_observations'].append({'facet':facet,'surface_comparison_key':key,
            'alternatives':alternatives,'sample_count':len(samples),'consistency':state,
            'scope':'SUPPLIED_SESSION_ONLY','facet_source':'DECLARED_NOT_CLASSIFIED',
            'profile_established':False,'verified_fact':False})
        if len(values)>1:out['uncertainties'].append('CONFLICTING_FORM_HINTS')
    declared={}
    for e in active:
        if e['kind']!='MEANING_DECLARATION':continue
        anchors=_anchors(frame,e['surface'],tokens=tokens);key=(e['surface'],e['value'],json.dumps(anchors,sort_keys=True))
        if key in declared:
            declared[key]['evidence_refs'].append(e['id']);declared[key]['source_refs'].append(e['source_ref'])
            if e['operation']=='CORRECT':declared[key]['selection_hint']='USER_DECLARED_CORRECTION'
            continue
        qualified=_qualify_meaning_label(e['value'])
        if qualified['status']!='LEXICAL_LABEL_QUALIFIED':
            out['unqualified_context_value']={'event_ref':e['id'],'qualification':qualified}
            return hold('CONTEXTUAL_LABEL_UNQUALIFIED')
        unique=len(anchors)==1
        meaning={'term':original[anchors[0]['span'][0]:anchors[0]['span'][1]] if unique else e['surface'],
            'meaning':e['value'],'status':'DECLARED_MEANING_NOT_VERIFIED','renderable':unique,
            'target_refs':anchors,'evidence_refs':[e['id']],'source_refs':[e['source_ref']],
            'selection_hint':'USER_DECLARED_CORRECTION' if e['operation']=='CORRECT' else 'USER_DECLARED_INTERPRETATION',
            'verified_fact':False,'semantic_resolution':False,'qualification':qualified}
        declared[key]=meaning
        if not unique:out['uncertainties'].append('MEANING_TARGET_UNRESOLVED')
    out['interpretations']=list(declared.values())
    if len({p['meaning'] for p in out['interpretations']})>1:out['uncertainties'].append('MULTIPLE_DECLARED_MEANINGS')
    if not out['interpretations']:
        out['interpretations']=[{'term':u.surface,'meaning':None,'status':'SOURCE_MEANING_OPEN',
            'target_refs':[{'unit_id':u.id,'span':list(u.span)}],'evidence_refs':[],
            'verified_fact':False,'semantic_resolution':False,'renderable':False}
            for u in frame.units if u.role=='PURPOSE' and u.polarity=='positive']
        out['uncertainties'].append('USER_PREFERENCE_UNKNOWN')
    out['uncertainties'].append('SUPPLIED_DECLARATIONS_NOT_FACTUAL_OR_SEMANTIC_PROOF')
    context=None
    if session_context is not None or emitter_id is not None:
        context=copy.deepcopy(contextualize_review(frame).to_dict()['snapshot']['context'])
        context['source_ref']='supplied-expression-context:'+digest({'context':session_context,
            'emitter':emitter_id,'session':session_id,'scope':scope_id})
        context['participants']['emitter']=emitter_id
    out['sens_context']=context
    out['sens_snapshot']=contextual_sens_entry(frame,context=context).to_dict()
    if out['sens_snapshot']['status']!='OPEN':return hold('SENS_CONTEXT_UNAVAILABLE')
    out['provenance']={'source':source_ref(calibrate_user_expression),'original_sha256':digest(original),
        'context_sha256':digest(session_context),'session_order':'SUPPLIED_ARRAY_ORDER_NOT_PHYSICAL_CHRONOLOGY',
        'identity_scope':'CONTENT_BINDING_NOT_AUTHENTICATION','history_source':'NO_LEDGER_READ'}
    out.update(status='CONSULTATIVE_CALIBRATION_AVAILABLE',reason=None)
    return out


def validate_user_expression_calibration(original, packet, **context_args):
    from apps.obsidia_api.brody_operational_proposition_adapter import _canonical_json_value
    from apps.obsidia_api.brody_editorial_composition import digest
    if type(packet) is not dict or not _canonical_json_value(packet):return False
    try:
        fresh=calibrate_user_expression(original,**context_args)
        return fresh['status']=='CONSULTATIVE_CALIBRATION_AVAILABLE' and digest(packet)==digest(fresh)
    except (ValueError,TypeError,KeyError,OverflowError):return False



def _observation_key(event):
    from apps.obsidia_api.brody_editorial_composition import digest
    return digest({k:event[k] for k in ['emitter_id','session_id','scope_id','source_role',
        'source_text','surface_span','value_span']})


# Session projection is deliberately pure: callers own the bounded turn array.
# This is not a ledger, a persistent profile or an inter-turn truth resolver.
def calibrate_session_expressions(turns, *, emitter_id=None, session_id=None, scope_id=None, closed=False, communication_contexts=None):
    from apps.obsidia_api.brody_editorial_composition import digest,source_ref
    from apps.obsidia_api.brody_operational_proposition_adapter import _canonical_json_value
    from apps.obsidia_api.brody_editorial_composition import _canonical_consultative_exploration_guard
    import unicodedata
    out={'schema':'BRODY_SESSION_CALIBRATION_V0','status':'HOLD','reason':None,
         'turns':[],'original_expressions':[],'declarations':[],'provisional_preferences':[],
         'interpretation_revisions':[],'versions':[],'pending_dependencies':[],'conflicts':[],
         'session_linguistic_observations':[],
         'uncertainties':[],'selected_preference':None,'selected_criterion':None,
         'multiturn_understanding':'HOLD','operational_plan_status':'HOLD',
         'durable_profile_established':False,'memory_status':'MEMORY_WRITE_HOLD',
         'decision_authority':'KX108_ONLY','readonly':True,'advisory_only':True,
         'memory_write':False,'canonical_write':False,'execution_authorized':False,
         'human_review_required':True,'publication_permitted':False,
         'identity_status':'CALLER_DECLARED_NOT_AUTHENTICATED',
         'style_adaptation':{'register':'NOT_APPLIED','detail':'NOT_APPLIED',
             'structure':'SOURCE_ORDER_ONLY','vocabulary':'NOT_APPLIED','rhythm':'NOT_APPLIED'}}
    def fail(reason):out['reason']=reason;return out
    if not all(_bounded(x) for x in [emitter_id,session_id,scope_id]) or type(closed) is not bool:
        return fail('CURRENT_SESSION_SCOPE_REQUIRED')
    if (type(turns) is not list or not 1<=len(turns)<=32 or not _canonical_json_value(turns)
            or len(json.dumps(turns,ensure_ascii=False))>262144):return fail('SESSION_TURNS_INVALID')
    expected={'id','text','emitter_id','session_id','scope_id','perspective_id','role','source_ref','declarations'}
    seen_ids=set();source_texts={};seen_observations=set();supplied=[]
    eligible=[];annotation_views={}
    for t in copy.deepcopy(turns):
        if (type(t) is not dict or set(t)!=expected or not _bounded(t.get('text'),16000)
                or not all(_bounded(t[k]) for k in ['id','emitter_id','session_id','scope_id','role'])
                or not _bounded(t['source_ref'],512) or t['role'] not in {'user','assistant','system'}
                or (t['perspective_id'] is not None and not _bounded(t['perspective_id']))
                or type(t['declarations']) is not list or len(t['declarations'])>32):return fail('TURN_SCHEMA_INVALID')
        if t['id'] in seen_ids:return fail('DUPLICATE_TURN_ID')
        seen_ids.add(t['id'])
        if t['source_ref'] in source_texts and source_texts[t['source_ref']]!=digest(t['text']):return fail('TURN_SOURCE_REF_MISMATCH')
        source_texts[t['source_ref']]=digest(t['text'])
        current=(t['emitter_id'],t['session_id'],t['scope_id'])==(emitter_id,session_id,scope_id)
        use='CURRENT_USER_TURN' if current and t['role']=='user' else ('NON_USER_TURN' if current else 'OUT_OF_CURRENT_SCOPE')
        row={**t,'use_status':use,'raw_sha256':digest(t['text']),'candidates':[]}
        out['turns'].append(row);out['original_expressions'].append(t['text'])
        if use!='CURRENT_USER_TURN':
            if t['declarations']:return fail('DECLARATION_FROM_FOREIGN_OR_NON_USER_TURN')
            continue
        eligible.append(row)
        c=calibrate_user_expression(t['text'],emitter_id=emitter_id,session_id=session_id,scope_id=scope_id)
        row['calibration']=c;row['analysis']=c.get('source_analysis',{})
        if c['status']!='CONSULTATIVE_CALIBRATION_AVAILABLE':return fail('TURN_CALIBRATION_UNAVAILABLE')
        guard=_canonical_consultative_exploration_guard(t['text'])
        row['cognitive_guard']=guard;pre=guard['pre_reasoning']
        row['pre_reasoning']=pre
        if c['status']!='CONSULTATIVE_CALIBRATION_AVAILABLE':return fail('TURN_CALIBRATION_UNAVAILABLE')
        frame=row['analysis'];directive=pre.get('reasoning_directive',{})
        from app.semantic.lattice.french_grammar import parse_utterance
        native_frame=parse_utterance(t['text'])
        from app.harness.state_explicit.sens_adapter import contextual_sens_entry
        session_context=copy.deepcopy(c['sens_context'])
        session_context['perspective_id']=t['perspective_id']
        session_context['source_ref']='session-turn-context:'+digest(t)
        row['session_sens_context']=session_context
        row['session_sens_snapshot']=contextual_sens_entry(native_frame,context=session_context).to_dict()
        row['semantic_closure']=native_frame.closure
        row['closure_blockers']=list(native_frame.closure_blockers)
        conditional=any(r.get('kind')=='CONDITIONS' for r in frame.get('relations',[]))
        gaps=list(dict.fromkeys(frame.get('missing',[])+frame.get('ambiguities',[])+row['closure_blockers']))
        if not native_frame.closure and not gaps:gaps.append('NO_RESOLVED_SENS_RELATION')
        if conditional:gaps.append('CONDITIONAL_SCOPE_REQUIRES_EXPLICIT_QUALIFICATION')
        if any(u.get('subject') in {'il','elle','ils','elles','on'} and u.get('subject_ref') is None for u in frame.get('units',[])):
            gaps.append('UNBOUND_PRONOMINAL_SUBJECT_CONTEXT')
        if frame.get('contradictions'):out['conflicts'].append({'turn_ref':t['id'],'kind':'SENS_CONTRADICTION','items':frame['contradictions']})
        if gaps:out['pending_dependencies'].append({'turn_ref':t['id'],'kind':'SENS_CONTENT_INCOMPLETE','items':copy.deepcopy(gaps)})
        if directive.get('resolution_required') is not False:
            out['pending_dependencies'].append({'turn_ref':t['id'],'kind':'PRE_REASONING_REQUIRES_RESOLUTION','targets':pre.get('unknowns',[])})
        route=guard['router']
        # CLARIFY permits no response/action here. It does not erase an explicit
        # declaration in a prior turn; the current request must still pass the
        # canonical ALLOW guard in the composer. HOLD/BLOCK remain blockers.
        clarify_signal=(route.get('router_status')=='ROUTER_OK' and route.get('gate_verdict')=='CLARIFY'
                        and route.get('fail_closed_hold') is False and route.get('decision_authority')=='KX108_ONLY')
        blocking=[x for x in guard['hold_reasons'] if not (x=='CANONICAL_ROUTER_REFUSAL' and clarify_signal)]
        row['declaration_only_signal']=clarify_signal
        if blocking and directive.get('resolution_required') is False:
            out['pending_dependencies'].append({'turn_ref':t['id'],'kind':'CANONICAL_GUARD_REFUSAL','reasons':blocking})
        clean=(not blocking and not gaps and not frame.get('contradictions') and directive.get('reasoning_mode')=='NORMAL_REASONING'
               and directive.get('contradictions')==[] and directive.get('risk_flags')==[])
        # A quote/hypothesis/past declaration is not a current preference.
        direct=not any(ch in t['text'] for ch in '«»“”"\n')
        units=frame.get('units',[])
        def declaration(u,value,span,kind,polarity):
            p={'id':t['id']+':'+u['id'],'kind':kind,'value':value,'span':list(span),
               'source_turn':t['id'],'source_ref':t['source_ref'],'raw_sha256':digest(t['text']),
               'unit_ref':u['id'],'perspective_id':t['perspective_id'],'polarity':polarity,
               'status':'PROVISIONAL_SESSION_DECLARATION','verified_fact':False,'semantic_resolution':False,
               'basis':'EXPLICIT_FIRST_PERSON_SENS_RELATION','source_relation':copy.deepcopy(u)}
            raw_key=digest({k:p[k] for k in ['kind','value','perspective_id','polarity','raw_sha256']})
            if raw_key not in seen_observations:seen_observations.add(raw_key);out['declarations'].append(p)
        for u in units:
            speaker=(u.get('subject')=='je' and u.get('action_agent')=='SPEAKER' and u.get('embedded_under') is None
                     and u.get('verb_form')=='FINITE' and u.get('tense_aspect')=='PRESENT' and u.get('modality') is None)
            if u.get('verb_form')=='IMPERATIVE' and u.get('role')=='REQUEST':
                row['candidates'].append({'kind':'EXPRESSED_REQUEST_NOT_AUTHORIZATION','unit_ref':u['id'],'source_relation':copy.deepcopy(u)})
                if u.get('predicate') not in {'WRITE','EXPLAIN'}:out['uncertainties'].append('GOAL_MEANING_OPEN')
            if not speaker:continue
            if u.get('lemma')=='préférer':
                for obj in u.get('objects',[]):
                    span=obj.get('span');pol=u.get('polarity')
                    if not span:continue
                    if clean and direct and pol in {'positive','negative'} and u.get('pragmatic')=='ASSERTED':
                        declaration(u,t['text'][span[0]:span[1]],span,'DECLARED_PREFERENCE',pol)
                    else:row['candidates'].append({'kind':'PREFERENCE_EXTRACTION_UNCONFIRMED','unit_ref':u['id'],'span':span})
            elif u.get('predicate')=='WANT' and u.get('polarity')=='positive' and u.get('pragmatic')=='ASSERTED':
                children=[v for v in units if v.get('embedded_under')==u['id']]
                for v in children:
                    spans=[v['span']]+[o['span'] for o in v.get('objects',[]) if o.get('span')]
                    span=[min(s[0] for s in spans),max(s[1] for s in spans)]
                    if clean and direct and v.get('polarity')=='positive':
                        declaration(v,t['text'][span[0]:span[1]],span,'DECLARED_DESIRE','positive')
                    else:row['candidates'].append({'kind':'DESIRE_CONTENT_INCOMPLETE','unit_ref':v['id'],'span':span,
                                                  'original_text_retained':True})
            elif u.get('predicate')=='SPEAK' and u.get('polarity')=='negative':
                row['candidates'].append({'kind':'REJECTED_READING_UNRESOLVED','unit_ref':u['id'],
                    'correction_target':None,'source_relation':copy.deepcopy(u)})
        for e in t['declarations']:
            if (type(e) is not dict or set(e)!=EVENT_FIELDS or not _bounded(e.get('id'))
                    or type(e.get('supersedes')) is not list or not all(_bounded(ref) for ref in e['supersedes'])
                    or e.get('source_text')!=t['text'] or any(e.get(k)!=t[k] for k in ['emitter_id','session_id','scope_id'])
                    or e.get('source_role')!='user'):return fail('DECLARATION_NOT_BOUND_TO_RAW_TURN')
            for ref in e.get('supersedes',[]):
                if ref in annotation_views and annotation_views[ref]!=t['perspective_id']:
                    return fail('CORRECTION_PERSPECTIVE_MISMATCH')
            annotation_views[e.get('id')]=t['perspective_id']
            supplied.append(e)
        if supplied:
            sc=calibrate_user_expression(t['text'],emitter_id=emitter_id,session_id=session_id,scope_id=scope_id,
                session_context={'schema':CONTEXT_SCHEMA,'events':supplied,'readonly':True,'memory_write':False,
                                 'canonical_write':False,'decision_authority':'KX108_ONLY'})
            out['supplied_calibration']=sc
            if sc['status']!='CONSULTATIVE_CALIBRATION_AVAILABLE':return fail('SUPPLIED_SESSION_CALIBRATION_REFUSED')
        # Each prefix snapshot retains the state before any later input.
        out['versions'].append({'turn_ref':t['id'],'original_sha256':digest(t['text']),
            'declaration_refs':[p['id'] for p in out['declarations']],
            'supplied_event_refs':[e['id'] for e in supplied],
            'pending_dependency_count':len(out['pending_dependencies'])})
    out['dialogue_structure']=_organize_session_dialogue(out['turns'],closed=closed, communication_contexts=communication_contexts)
    if not eligible:return fail('NO_CURRENT_USER_TURN')
    out['interpretation_revisions']=[{'event_ref':e['id'],'supersedes':list(e['supersedes']),
        'basis':'EXPLICIT_SUPPLIED_ANNOTATION_NOT_RAW_INFERENCE'} for e in supplied if e['operation']=='CORRECT']
    current_view=eligible[-1]['perspective_id']
    candidates=[p for p in out['declarations'] if p['kind']=='DECLARED_PREFERENCE' and p['perspective_id']==current_view]
    for p in candidates:
        opposite=[q for q in candidates if q['polarity']!=p['polarity'] and
                  unicodedata.normalize('NFC',q['value']).casefold()==unicodedata.normalize('NFC',p['value']).casefold()]
        if opposite:out['conflicts'].append({'kind':'CONFLICTING_DECLARATIONS_NOT_A_CORRECTION','refs':[p['id']]+[q['id'] for q in opposite]})
        elif p['polarity']=='positive':out['provisional_preferences'].append(copy.deepcopy(p))
    observations={}
    for t in eligible:
        key=t['calibration']['comparison_key']
        observations.setdefault(key,[]).append(t)
    for key,samples in observations.items():
        if len(samples)<2:continue
        out['session_linguistic_observations'].append({'comparison_key':key,
            'source_refs':[t['source_ref'] for t in samples],'turn_refs':[t['id'] for t in samples],
            'distinct_raw_samples':len({t['raw_sha256'] for t in samples}),
            'semantic_equivalence':'NOT_ESTABLISHED','profile_established':False,
            'scope':'SUPPLIED_SESSION_COMPARISON_ONLY'})
    if closed:out['provisional_preferences']=[]
    out['status']='SESSION_CLOSED' if closed else ('SESSION_CALIBRATION_PARTIAL' if out['pending_dependencies'] or out['conflicts'] else 'SESSION_CALIBRATION_AVAILABLE')
    out['multiturn_understanding']='HOLD' if out['status']!='SESSION_CALIBRATION_AVAILABLE' else 'CONSULTATIVE_DECLARATIONS_ONLY'
    out['provenance']={'source':source_ref(calibrate_session_expressions),'turns_sha256':digest(turns),
        'order':'SUPPLIED_ARRAY_ORDER_NOT_PHYSICAL_CHRONOLOGY','persistence':'NONE','history_source':'SUPPLIED_TURNS_NO_LEDGER',
        'raw_extraction':'EXISTING_SENS_RELATIONS_ONLY','supplied_annotation_count':len(supplied)}
    return out


def validate_session_calibration(turns, packet, **scope):
    from apps.obsidia_api.brody_editorial_composition import digest
    from apps.obsidia_api.brody_operational_proposition_adapter import _canonical_json_value
    if type(packet) is not dict or not _canonical_json_value(packet):return False
    try:
        fresh=calibrate_session_expressions(turns,**scope)
        return fresh['status']!='HOLD' and digest(packet)==digest(fresh)
    except (ValueError,TypeError,KeyError,OverflowError):return False


def _oral_interpretation_candidates(original, frame, tokens):
    """Unselected surface hypotheses; never a spelling or meaning decision."""
    from app.semantic.lattice.french_grammar import parse_utterance,_feats
    from app.harness.state_explicit.sens_adapter import contextual_sens_entry
    from apps.obsidia_api.brody_editorial_composition import source_ref,digest
    normalizations=[];interpretations=[]
    for i,t in enumerate(tokens):
        # Only a subject-shaped slot after que and before an attested subjunctive.
        # The possessive reading and the original parse are deliberately retained.
        if not (0<i<len(tokens)-1 and t.low=='sa' and tokens[i-1].low in {'que',"qu'"}
                and 'SUBJ' in _feats(tokens[i+1])):continue
        candidate=original[:t.start]+'ça'+original[t.end:]
        f=parse_utterance(candidate)
        normalizations.append({'kind':'ORTHOGRAPHIC_SUBJECT_CANDIDATE','surface':original[t.start:t.end],
            'source_span':[t.start,t.end],'proposed_form':candidate,'applied_to_source':False,
            'semantic_selection':False,'semantic_equivalence':'NOT_ESTABLISHED',
            'assumption':'DEMONSTRATIVE_SUBJECT_NOT_ESTABLISHED',
            'candidate_frame':json.loads(json.dumps(asdict(f),allow_nan=False)),
            'candidate_sens_snapshot':contextual_sens_entry(f).to_dict(),
            'candidate_constructions':_faire_construction_candidates(candidate,f),
            'provenance':{'source':source_ref(_oral_interpretation_candidates),'original_sha256':digest(original),
                'lexical_verb_surface':tokens[i+1].low,'lexical_features':sorted(_feats(tokens[i+1]))}})
        interpretations.append({'kind':'ORTHOGRAPHIC_OR_POSSESSIVE_READING','source_span':[t.start,t.end],
            'possible_readings':['ORIGINAL_POSSESSIVE_OR_UNRESOLVED','DEMONSTRATIVE_SUBJECT_CANDIDATE'],
            'semantic_selection':False,'verified_fact':False,'uncertainty':'USER_CLARIFICATION_REQUIRED',
            'source':'MORPHOSYNTACTIC_SLOT_NOT_USER_INTENT','normalization_ref':len(normalizations)-1})
    for item in frame.missing:
        if ':unresolved_faire_function_of=' not in item:continue
        bounds=item.split(':')[1];start,end=map(int,bounds.split('-'))
        interpretations.append({'kind':'UNRESOLVED_PREDICATIVE_FUNCTION','source_span':[start,end],
            'surface':original[start:end],'unit_ref':item.rsplit('=',1)[1],
            'possible_readings':['PREDICATIVE_FUNCTION_NOT_SELECTED'],
            'semantic_selection':False,'verified_fact':False,'uncertainty':'CONSTRUCTION_AND_CONTEXT_UNRESOLVED',
            'provenance':{'source':source_ref(parse_utterance),'missing_marker':item}})
    interpretations.extend(_faire_construction_candidates(original,frame))
    return normalizations,interpretations


def _faire_construction_candidates(original, frame):
    """Inventory grammatical frames, not lexicalized senses or verified acts."""
    from app.semantic.lattice.lexical_corpus import lookup_surface_form
    from app.semantic.lattice.french_grammar import _tokenize,_DETERMINERS,_REFLEXIVE_CLITICS
    from brody.linguistic.lexical_corpus import corpus_identity
    from apps.obsidia_api.brody_editorial_composition import digest,source_ref
    tokens,_,_=_tokenize(original);result=[];units={u.id:u for u in frame.units}
    for u in frame.units:
        if u.lemma!='faire':continue
        obliques=[o for o in frame.oblique_arguments if o.unit==u.id]
        objects=[a for a in u.objects if a.span is not None]
        if not objects:
            shape='OBLIQUE_ONLY' if obliques else 'UNRESOLVED_SEQUENCE'
        else:
            surface=original[objects[0].span[0]:objects[0].span[1]] if objects else ''
            first=surface.split()[0].casefold() if surface.split() else ''
            if first in {'du','des','de',"d'"}:shape='PARTITIVE_NP'
            elif first in _DETERMINERS:shape='DETERMINED_NP'
            else:shape='BARE_NP_WITH_OBLIQUE' if obliques else 'BARE_NP'
        lexical=[]
        for a in objects+[o.argument for o in obliques]:
            if a.span is None:continue
            for word in original[a.span[0]:a.span[1]].split():
                try:rows=lookup_surface_form(word,lang='fr')
                except (OSError,RuntimeError):rows=()
                for row in rows:
                    record=asdict(row)
                    if record not in lexical:lexical.append(record)
        parent=units.get(u.embedded_under)
        start=max([0]+[t.end for t in tokens if t.is_punct and t.end<=u.span[0]])
        prior=[v.span[1] for v in frame.units if v.clause==u.clause and v.span[1]<=u.span[0]]
        start=max([start]+prior)
        reflexives=[{'surface':original[t.start:t.end],'span':[t.start,t.end]} for t in tokens
                    if start<=t.start<u.span[0] and t.low in _REFLEXIVE_CLITICS]
        result.append({'kind':'FAIRE_CONSTRUCTION_CANDIDATE','shape':shape,
            'recognition_status':'SYNTACTIC_FRAME_IDENTIFIED_NOT_SEMANTICALLY_LICENSED',
            'signature':{'unit_ref':u.id,'verb_surface':original[u.span[0]:u.span[1]],'verb_form':u.verb_form,
                'subject':u.subject,'subject_ref':asdict(u.subject_ref) if u.subject_ref else None,
                'object_refs':[asdict(a) for a in objects],'oblique_refs':[asdict(o) for o in obliques],
                'reflexive_cues':reflexives,'clause':u.clause,'polarity':u.polarity,'negator':u.negator,
                'ne_omitted':u.ne_omitted,'embedded_under':u.embedded_under,
                'parent_polarity':parent.polarity if parent else None},
            'possible_readings':(['SUPPORT_OR_PREDICATIVE_FUNCTION','BARE_OBJECT_CONSTRUCTION']
                                  if shape.startswith('BARE') else ['TRANSITIVE_OR_RESULT_READING_NOT_SELECTED']),
            'semantic_license':'NOT_ESTABLISHED','semantic_selection':False,'verified_fact':False,
            'entity_identity_verified':False,'unparsed_dependencies':list(frame.missing),
            'lexical_evidence':lexical,'provenance':{'source':source_ref(_faire_construction_candidates),
                'original_sha256':digest(original),'frame_sha256':digest(json.loads(json.dumps(asdict(frame)))),
                'corpus_identity':corpus_identity(),
                'evidence_scope':'MORPHOLOGY_AND_SYNTAX_NOT_MULTIWORD_SENSE_OR_VALENCY_PROOF'}})
    return json.loads(json.dumps(result,allow_nan=False))


def _organize_session_dialogue(rows, *, closed=False, communication_contexts=None):
    result=_organize_p2_structure(rows,closed=closed)
    from app.semantic.lattice.communication import organize_communication
    result['communication']=organize_communication(rows,result,contexts=communication_contexts,closed=closed)
    return result


def _organize_p2_structure(rows, *, closed=False):
    """Order existing SENS structures; references and clarification are not truth.

    This session projection consumes structural groups, tokens and predicates.
    It never edits the source frames, resolves C273, persists or authorizes.
    """
    from apps.obsidia_api.brody_editorial_composition import digest
    import unicodedata
    def key(x):return unicodedata.normalize('NFC',str(x)).casefold().strip()
    result={'schema':'BRODY_DIALOGUE_STRUCTURE_V0','turns':[],'mentions':[],
            'reference_candidates':[],'reference_interpretations':[],'relations':[],'versions':[],
            'uncertainties':[],'status':'OPEN','closed':closed,
            'boundary':{'readonly':True,'decision_authority':'KX108_ONLY','memory_write':False,
                        'canonical_write':False,'semantic_resolution':False,'verified_fact':False,
                        'allowed_to_act':False,'allowed_to_decide':False,'human_review_required':True,
                        'publication_permitted':False}}
    by_id={};previous=None;past_units=[]
    for position,row in enumerate(rows):
        if not isinstance(row,dict):continue
        turn_id=row.get('id');raw=row.get('text','')
        if not isinstance(raw,str) or not turn_id:continue
        active=row.get('use_status')=='CURRENT_USER_TURN' and not closed
        frame=row.get('analysis',{}) if active else {}
        direct=not any(c in raw for c in '«»“”"\n')
        scoped_content=any(r.get('kind') in {'CONDITIONS','REPORTS','BELIEVES'} for r in frame.get('relations',[]))
        sa=frame.get('structural_analysis',{})
        tokens=sa.get('tokens',[]);token_map={t.get('id'):t for t in tokens}
        current=[]
        def mention(span,head,function,group_ref=None,token_ref=None,kind='NOMINAL'):
            if (not isinstance(span,(list,tuple)) or len(span)!=2 or not all(type(x) is int for x in span)
                    or not 0<=span[0]<span[1]<=len(raw) or not head):return
            identity=turn_id+':m:'+str(span[0])+':'+str(span[1])+':'+kind
            if identity in by_id:return
            m={'id':identity,'turn_ref':turn_id,'order':position,'span':list(span),'text':raw[span[0]:span[1]],
               'head':key(head),'function':function or 'UNRESOLVED','kind':kind,'group_ref':group_ref,
               'token_ref':token_ref,'perspective_id':row.get('perspective_id'),
               'eligible_for_binding':direct and not scoped_content,
               'emitter_id':row.get('emitter_id'),'session_id':row.get('session_id'),'scope_id':row.get('scope_id'),
               'reference_status':'UNRESOLVED' if kind=='ANAPHOR' else 'SOURCE_MENTION_NOT_ENTITY_VERIFICATION',
               'provenance':{'source_ref':row.get('source_ref'),'raw_sha256':digest(raw),
                             'frame_sha256':digest(frame),'structural_group_ref':group_ref,
                             'basis':'EXISTING_SENS_STRUCTURAL_ANALYSIS'},'verified_fact':False}
            current.append(m);by_id[identity]=m;result['mentions'].append(m)
        # Original bounded nominal groups, not a second tokenizer or phrase parser.
        for g in sa.get('groups',[]):
            if g.get('kind')!='NP':continue
            head_token=token_map.get(g.get('head_token_ref'),{})
            nature=head_token.get('selected_nature')
            if nature=='PRONOUN':continue
            mention(g.get('span'),g.get('head'),g.get('function'),g.get('id'),g.get('head_token_ref'))
        # Pronouns retain unresolved references even if the clause is incomplete.
        # Morphological third-person forms are grammatical cues, never identities.
        for token in tokens:
            token_form=key(token.get('normalized',token.get('raw')))
            if token_form=='il' and any(u.get('subject')=='il' and
                    (u.get('action_agent')=='IMPERSONAL' or u.get('predicate')=='NEED') for u in frame.get('units',[])):
                continue
            if (token.get('selected_nature')=='PRONOUN' and key(token.get('normalized',token.get('raw')))
                    in {'il','elle','ils','elles','le','la','les','lui','leur','ça','cela','ceci','ceux','celles'}):
                mention(token.get('span'),token.get('normalized',token.get('raw')),
                        (token.get('functions') or ['UNRESOLVED'])[0],token_ref=token.get('id'),kind='ANAPHOR')
        # Scope/perspective comparison is exact. Missing perspective is not invented.
        for m in [m for m in current if m['kind']=='ANAPHOR']:
            candidates=[];excluded=[]
            for old in result['mentions']:
                if old['order']>=position or old['kind']!='NOMINAL':continue
                same=(old.get('eligible_for_binding') and m.get('eligible_for_binding') and
                      all(old.get(k)==m.get(k) for k in ['session_id','scope_id','emitter_id','perspective_id']))
                if same:candidates.append(old['id'])
                else:excluded.append({'mention_ref':old['id'],'reason':'SCOPE_OR_PERSPECTIVE_MISMATCH'})
            result['reference_candidates'].append({'anaphor_ref':m['id'],'candidate_refs':candidates,
                'excluded_refs':excluded,'selected_ref':None,'status':'REFERENCE_UNRESOLVED',
                'basis':'PRIOR_STRUCTURAL_MENTIONS_NOT_NEAREST_ANTECEDENT','external_reference_possible':True,
                'source_ref':row.get('source_ref'),'raw_sha256':digest(raw)})
            if not candidates:result['uncertainties'].append({'turn_ref':turn_id,'reason':'NO_ELIGIBLE_STRUCTURAL_ANTECEDENT_SUPPLIED'})
        if active and previous is not None:
            kind='CONTINUES'
            if previous.get('perspective_id')!=row.get('perspective_id'):kind='PERSPECTIVE_CHANGE'
            elif previous.get('analysis',{}).get('surface_act')=='interrogative':kind='QUESTION_RESPONSE_CANDIDATE'
            result['relations'].append({'kind':kind,'source_turn':previous['id'],'target_turn':turn_id,
                'status':'SOURCE_ORDER_NOT_SEMANTIC_IDENTITY','source_ref':row.get('source_ref')})
            old_heads={m['head'] for m in result['mentions'] if m['turn_ref']==previous['id'] and m['kind']=='NOMINAL'}
            new_heads={m['head'] for m in current if m['kind']=='NOMINAL'}
            if old_heads and new_heads and not old_heads.intersection(new_heads):
                result['relations'].append({'kind':'TOPIC_CHANGE_CANDIDATE','source_turn':previous['id'],
                    'target_turn':turn_id,'status':'LEXICAL_DISCONTINUITY_NOT_CONFIRMED_TOPIC_CHANGE'})
            if key(previous.get('text'))==key(raw):
                result['relations'].append({'kind':'REFORMULATION_CANDIDATE','source_turn':previous['id'],
                    'target_turn':turn_id,'status':'REPEATED_SURFACE_NOT_SEMANTIC_EQUIVALENCE'})
        # Explicit contrastive nominal focus: sourced current first-person SPEAK
        # plus prepositional groups. This never rewrites an earlier reference.
        speakers=[u for u in frame.get('units',[]) if u.get('predicate')=='SPEAK' and u.get('subject')=='je'
                  and u.get('polarity')=='positive' and u.get('embedded_under') is None
                  and u.get('verb_form')=='FINITE' and u.get('tense_aspect')=='PRESENT']
        conditional=any(r.get('kind') in {'CONDITIONS','REPORTS','BELIEVES'} for r in frame.get('relations',[]))
        if direct and len(speakers)==1 and len(frame.get('units',[]))==1 and not conditional:
            positive=[];negative=[]
            for m in [x for x in current if x['kind']=='NOMINAL']:
                before=[t for t in tokens if isinstance(t.get('span'),(list,tuple)) and t['span'][1]<=m['span'][0]]
                # A PP marker must be immediately adjacent to the NP (du/des may
                # belong to the NP). P1 supplies the spans; no substring search.
                inside=[t for t in tokens if isinstance(t.get('span'),(list,tuple)) and m['span'][0]<=t['span'][0]<m['span'][1]]
                cue=key(inside[0].get('normalized',inside[0].get('raw'))) if inside else ''
                prev=key(before[-1].get('normalized',before[-1].get('raw'))) if before else ''
                if cue not in {'de',"d'",'du','des'} and prev not in {'de',"d'"}:continue
                since=[t for t in before if t['span'][0]>=speakers[0]['span'][1]]
                # Clause-local pas marks only the contrasted nominal fragment;
                # another written predicate makes its attachment indeterminate.
                last_break=max((i for i,t in enumerate(since) if key(t.get('normalized',t.get('raw'))) in {',',';','.'}),default=-1)
                local=since[last_break+1:]
                rejected=any(key(t.get('normalized',t.get('raw'))) in {'pas','non'} for t in local)
                (negative if rejected else positive).append(m)
            if positive and negative:
                source_refs=[];reject_refs=[]
                for old in result['mentions']:
                    if old['order']>=position or old['kind']!='NOMINAL' or not old.get('eligible_for_binding'):continue
                    if not all(old.get(k)==row.get(k) for k in ['session_id','scope_id','emitter_id','perspective_id']):continue
                    if old['head'] in {m['head'] for m in positive}:source_refs.append(old['id'])
                    if old['head'] in {m['head'] for m in negative}:reject_refs.append(old['id'])
                targets=[r['anaphor_ref'] for r in result['reference_candidates']
                         if by_id[r['anaphor_ref']]['order']<position and set(source_refs).intersection(r['candidate_refs'])]
                target_candidates=set(next((r['candidate_refs'] for r in result['reference_candidates']
                                            if targets and r['anaphor_ref']==targets[0]),[]))
                # Later focus mentions are still retained in the dialogue, but
                # they cannot become extra historical referents of an earlier
                # anaphor. Match the clarification to that reference's original
                # candidate set only, without ranking candidate entities.
                unmatched_focus_refs=[];unmatched_rejected_refs=[]
                if len(targets)==1:
                    unmatched_focus_refs=[ref for ref in source_refs if ref not in target_candidates]
                    unmatched_rejected_refs=[ref for ref in reject_refs if ref not in target_candidates]
                    source_refs=[ref for ref in source_refs if ref in target_candidates]
                    reject_refs=[ref for ref in reject_refs if ref in target_candidates]
                bound=(len(source_refs)==1 and len(targets)==1 and bool(reject_refs)
                       and not set(source_refs).intersection(reject_refs)
                       and bool(set(reject_refs).intersection(target_candidates)))
                result['relations'].append({'kind':'CLARIFICATION','source_turn':turn_id,
                    'focus_mentions':[m['id'] for m in positive],'rejected_mentions':[m['id'] for m in negative],
                    'candidate_selection_refs':source_refs,'excluded_antecedent_refs':reject_refs,
                    'unmatched_focus_refs':unmatched_focus_refs,'unmatched_rejected_refs':unmatched_rejected_refs,
                    'target_reference_refs':targets,'status':'SOURCE_BOUND_CLARIFICATION' if bound else 'TARGET_UNRESOLVED',
                    'source_ref':row.get('source_ref'),'raw_sha256':digest(raw),'semantic_resolution':False,
                    'source_predicate_refs':[u['id'] for u in speakers],'original_reference_unchanged':True})
        # Contrasting written predications are observations about assertions, not
        # a world-state verdict or automatic correction of the earlier sentence.
        for u in frame.get('units',[]):
            if u.get('embedded_under') is not None:continue
            signature=(u.get('predicate'),u.get('subject'),tuple(o.get('head') for o in u.get('objects',[])),
                       u.get('tense_aspect'),u.get('modality'),u.get('pragmatic'))
            for old,old_signature,old_u in past_units:
                if (old['id']!=turn_id and direct and not scoped_content and old_signature==signature and u.get('polarity')!=old_u.get('polarity')
                        and all(row.get(k)==old.get(k) for k in ['emitter_id','session_id','scope_id','perspective_id'])):
                    result['relations'].append({'kind':'CONTRADICTION_CANDIDATE','source_turn':old['id'],
                        'target_turn':turn_id,'unit_refs':[old['id']+':'+old_u['id'],turn_id+':'+u['id']],
                        'status':'CONTRASTING_ASSERTIONS_NOT_WORLD_VERDICT','verified_fact':False})
            if direct and not scoped_content:past_units.append((row,signature,u))
        result['turns'].append({'turn_ref':turn_id,'order':position,'use_status':row.get('use_status'),
            'source_ref':row.get('source_ref'),'raw_sha256':digest(raw),'perspective_id':row.get('perspective_id'),
            'emitter_id':row.get('emitter_id'),'session_id':row.get('session_id'),'scope_id':row.get('scope_id'),
            'mention_refs':[m['id'] for m in current],'frame_sha256':digest(frame) if frame else None,
            'structure_available':bool(sa),
            'original_expression_ref':'turns/'+str(position)+'/text',
            'analysis_ref':'turns/'+str(position)+'/analysis',
            'structural_analysis_ref':'turns/'+str(position)+'/analysis/structural_analysis'})
        # Reinterpretation is an append-only, source-bound session overlay.
        # The earlier frame/reference remains an observation of the earlier turn.
        # Competing clarifications are a conflict, never implicit last-write-wins.
        interpretations=[]
        for reference in result['reference_candidates']:
            anaphor=by_id[reference['anaphor_ref']]
            revisions=[]
            for relation_position,relation in enumerate(result['relations']):
                if (relation.get('kind')!='CLARIFICATION'
                        or relation.get('status')!='SOURCE_BOUND_CLARIFICATION'
                        or anaphor['id'] not in relation.get('target_reference_refs',[])):
                    continue
                selected=relation.get('candidate_selection_refs',[])
                if len(selected)!=1 or selected[0] not in reference['candidate_refs']:continue
                candidate=by_id[selected[0]]
                source_row=next((x for x in rows if x.get('id')==relation.get('source_turn')),None)
                if source_row is None or not all(candidate.get(k)==anaphor.get(k)==source_row.get(k)
                        for k in ['emitter_id','session_id','scope_id','perspective_id']):continue
                revisions.append({'clarification_ref':'relations/'+str(relation_position),
                    'source_turn':relation['source_turn'],'source_ref':relation.get('source_ref'),
                    'raw_sha256':relation.get('raw_sha256'),'selected_ref':selected[0],
                    'excluded_antecedent_refs':list(relation.get('excluded_antecedent_refs',[])),
                    'basis':'SOURCE_BOUND_CLARIFICATION','semantic_resolution':False,'verified_fact':False})
            choices={x['selected_ref'] for x in revisions}
            interpretations.append({'anaphor_ref':anaphor['id'],
                'candidate_refs':list(reference['candidate_refs']),
                'selected_ref':next(iter(choices)) if len(choices)==1 else None,
                'status':('SOURCE_BOUND_REFERENCE_INTERPRETATION' if len(choices)==1 else
                          'CONFLICTING_CLARIFICATIONS' if len(choices)>1 else 'REFERENCE_UNRESOLVED'),
                'source_turn':revisions[-1]['source_turn'] if revisions else None,
                'clarification_refs':[x['clarification_ref'] for x in revisions],
                'revisions':revisions,'scope':'SUPPLIED_SESSION_ONLY',
                'provenance':{'source_ref':reference.get('source_ref'),'raw_sha256':reference.get('raw_sha256'),
                    'frame_sha256':anaphor['provenance']['frame_sha256'],
                    **{k:anaphor.get(k) for k in ['emitter_id','session_id','scope_id','perspective_id']}},
                'original_reference_unchanged':True,'semantic_resolution':False,'verified_fact':False})
        result['reference_interpretations']=interpretations
        result['versions'].append({'through_turn':turn_id,'mention_refs':[m['id'] for m in result['mentions']],
            'relation_count':len(result['relations']),'reference_count':len(result['reference_candidates']),
            'reference_interpretations':copy.deepcopy(interpretations)})
        if active:previous=row
    if closed:result['status']='SESSION_CLOSED'
    elif result['reference_candidates'] or result['uncertainties']:result['status']='PARTIAL'
    else:result['status']='STRUCTURAL_CONTEXT_ONLY'
    result['provenance']={'order':'SUPPLIED_ARRAY_ORDER','persistence':'NONE','source':'EXISTING_SENS_STRUCTURAL_ANALYSIS',
                          'turns_sha256':digest([{k:t.get(k) for k in ['id','text','source_ref','emitter_id',
                                  'session_id','scope_id','perspective_id','role','use_status']} for t in rows])}
    return result
