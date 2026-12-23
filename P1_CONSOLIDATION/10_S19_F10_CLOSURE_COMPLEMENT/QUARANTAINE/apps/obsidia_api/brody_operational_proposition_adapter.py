"""Read-only qualification of an EXPLICIT hypothetical operational brief.

Not an autonomous decomposer, fact verifier, causal engine or action executor.
An explicit proposal supplies content; the existing IR/qualifier bounds it.
"""
from dataclasses import asdict
import copy,re,unicodedata


def qualify_operational_brief(brief, interpretation, packet):
    from apps.obsidia_api.brody_editorial_composition import digest,source_ref
    from app.semantic.lattice.french_grammar import parse_utterance
    from app.semantic.lattice.primitives import LatticeRelation,RelationKind
    from brody.linguistic.lexical_calibrator import calibrate_lexical_knownness
    from apps.obsidia_api.brody_semantic_query_router import build_semantic_query
    from app.semantic.lattice.native_realization import realize_semantic_relation
    failure={'status':'HOLD','propositions':[],'verified_fact':False,
             'validated_causal_proof':False,'reason':'OPERATIONAL_CONTENT_UNAVAILABLE'}
    def hold(reason,**diagnostics):return {**failure,'reason':reason,**({'diagnostics':diagnostics} if diagnostics else {})}
    if packet is None:return failure
    if not isinstance(packet,dict):return hold('OPERATIONAL_SCHEMA_INVALID')
    expected={'schema','origin','brief_sha256','subject_sha256','epistemic_status','verified_fact',
              'validated_causal_proof','constraints','criterion','steps','decision_rule'}
    if set(packet) not in (expected,expected|{'interpretive_contexts'}):return hold('OPERATIONAL_SCHEMA_INVALID')
    if (packet['schema']!='BRODY_OPERATIONAL_BRIEF_V1' or packet['origin']!='EXPLICIT_OPERATIONAL_BRIEF'
            or packet['epistemic_status']!='HYPOTHETICAL_NOT_VERIFIED' or packet['verified_fact'] is not False
            or packet['validated_causal_proof'] is not False):return hold('OPERATIONAL_EPISTEMIC_REFUSAL')
    subject=interpretation.get('subject') or {}
    if (interpretation.get('supported') is not True or interpretation.get('topic_kind')!='SEMANTIC_RELATIONS'
            or packet['brief_sha256']!=digest(brief) or packet['subject_sha256']!=digest(subject)):
        return hold('OPERATIONAL_SCOPE_MISMATCH')
    if (not isinstance(packet['constraints'],list) or not all(isinstance(x,str) for x in packet['constraints'])
            or len(packet['constraints'])!=2 or set(packet['constraints'])!={'HUMAN_REVIEW_BEFORE_USE','NO_PRIVATE_DATA'}):
        return hold('OPERATIONAL_CONSTRAINTS_INSUFFICIENT')
    criterion=packet['criterion']
    if (not isinstance(criterion,dict) or set(criterion)!={'object','status','observed_value','expected_value'}
            or criterion['status']!='PROPOSED_OBSERVATION' or criterion['observed_value'] is not None
            or criterion['expected_value']!='CONFORME' or not isinstance(criterion['object'],str)
            or not 3<=len(criterion['object'])<=180):return hold('OPERATIONAL_CRITERION_INVALID')
    steps=packet['steps']
    if not isinstance(steps,list) or not 4<=len(steps)<=10:return hold('OPERATIONAL_STEPS_INSUFFICIENT')
    if packet['decision_rule']!='CONTINUE_IF_CONFORMANT_ELSE_REVISE':return hold('OPERATIONAL_DECISION_UNSUPPORTED')
    by_id={}
    for step in steps:
        if not isinstance(step,dict) or set(step)!={'id','stage','action','object','depends_on'}:
            return hold('OPERATIONAL_STEP_INVALID')
        if (not isinstance(step['id'],str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,30}',step['id'])
                or step['id'] in by_id or not isinstance(step['action'],str)
                or not 1<=len(step['action'])<=30 or not isinstance(step['object'],str) or not 1<=len(step['object'])<=180
                or not isinstance(step['depends_on'],list) or not all(isinstance(x,str) for x in step['depends_on'])
                or len(step['depends_on'])!=len(set(step['depends_on']))):return hold('OPERATIONAL_STEP_INVALID')
        if not isinstance(step['stage'],str) or step['stage'] not in {'ACTION','VERIFICATION','OBSERVATION','DECISION'}:return hold('OPERATIONAL_STAGE_UNKNOWN')
        if re.search(r'[0-9%]',step['object']):return hold('OPERATIONAL_UNSUPPORTED_FACTUAL_CONTENT')
        by_id[step['id']]=step
    contexts=packet.get('interpretive_contexts',{})
    if (not isinstance(contexts,dict) or not set(contexts)<=set(by_id)
            or not all(isinstance(c,dict) for c in contexts.values())):
        return hold('OPERATIONAL_CONTEXT_INVALID')
    ordered=[];todo=dict(by_id)
    while todo:
        available=[s for s in todo.values() if all(d in {x['id'] for x in ordered} for d in s['depends_on'])]
        # A single explicit chain: no arbitrary id ordering of unrelated steps.
        if len(available)!=1:return hold('OPERATIONAL_DEPENDENCY_INVALID')
        step=available[0];ordered.append(step);del todo[step['id']]
    stages=[s['stage'] for s in ordered]
    if (stages[0]!='ACTION' or stages[-3:]!=['VERIFICATION','OBSERVATION','DECISION']
            or any(s!='ACTION' for s in stages[:-3])):return hold('OPERATIONAL_ORDER_INVALID')
    if any(s['depends_on']!=[ordered[i-1]['id']] for i,s in enumerate(ordered) if i):
        return hold('OPERATIONAL_DEPENDENCY_INVALID')
    if (ordered[-3]['action']!='relire' or ordered[-2]['action']!='vérifier'
            or ordered[-1]['action']!='comparer' or ordered[-2]['object']!=criterion['object']
            or ordered[-1]['object']!=criterion['object']):return hold('OPERATIONAL_CHECK_NOT_BOUND')
    actor=subject.get('actor')
    if not isinstance(actor,str) or not actor:return hold('OPERATIONAL_ACTOR_UNRESOLVED')
    # Use the source agent; do not resolve a possessive by changing to 'vous'.
    actor='Une '+actor if 'entreprise' in actor.split() else actor[0].upper()+actor[1:]
    def folded(x):return ''.join(c for c in unicodedata.normalize('NFKD',x.casefold()) if not unicodedata.combining(c))
    def content_heads(frame):
        return {folded(w) for u in frame.units for a in u.objects for w in a.head.split() if len(w)>1}
    anchor={folded(w) for rel in subject.get('relations',[]) for a in rel['objects'] for w in a['head'].split() if len(w)>1}
    propositions=[];qualifications=[];relations=[];past_words=set()
    for rank,step in enumerate(ordered):
        raw=realize_semantic_relation(actor,step['action'],step['object'],mood='conditional')
        if raw.get('has_linguistic_limitations') or not raw.get('text'):return hold('OPERATIONAL_REALIZATION_UNAVAILABLE')
        frame=parse_utterance(raw['text'])
        if (len(frame.units)!=1 or frame.units[0].lemma!=step['action'] or frame.contradictions or frame.missing
                or not frame.units[0].objects or frame.units[0].polarity!='positive'):
            return hold('OPERATIONAL_RELATION_UNRESOLVED',step_id=step['id'],missing=list(frame.missing),
                        predicates=[{'lemma':u.lemma,'polarity':u.polarity} for u in frame.units],contradictions=list(frame.contradictions))
        # A represented complement is not necessarily resolved. Use the
        # canonical grammar blockers, not disappearance of a missing marker.
        contextual_entry=None
        if step['id'] in contexts:
            from app.harness.state_explicit.sens_adapter import contextual_sens_entry
            contextual_entry=contextual_sens_entry(frame,context=contexts[step['id']],
                state_id='operational:'+step['id']+':contextual').to_dict()
            if contextual_entry['status']!='OPEN':
                return hold('OPERATIONAL_CONTEXT_INVALID',step_id=step['id'])
            if not contextual_entry['payload']['snapshot']['local_meaning_closed']:
                return hold('OPERATIONAL_MEANING_UNRESOLVED',step_id=step['id'],
                    closure_blockers=list(frame.closure_blockers),missing=list(frame.missing),
                    contextual_view=contextual_entry)
        elif frame.closure_blockers:
            return hold('OPERATIONAL_MEANING_UNRESOLVED',step_id=step['id'],
                        closure_blockers=list(frame.closure_blockers),missing=list(frame.missing))
        words=content_heads(frame)
        if contextual_entry is not None:
            # Only bound, locally selected arguments contribute structural
            # relevance. This adds no world fact or lexical knownness.
            for selected in contextual_entry['payload']['snapshot']['local_selections']:
                arg=selected['argument']
                if isinstance(arg,dict):
                    words.update(folded(w) for w in arg.get('head','').split() if len(w)>1)
        if not words.intersection(anchor|past_words):return hold('OPERATIONAL_OBJECT_OUT_OF_SCOPE',step_id=step['id'])
        # Content qualification, NOT a second request/authority decision.
        # Main compose retains the original full pre-reasoning snapshot/gates.
        lexical=calibrate_lexical_knownness(raw['text'],language='fr')
        semantic=build_semantic_query(raw['text'])
        if not isinstance(lexical,dict) or not isinstance(semantic,dict):return hold('OPERATIONAL_QUALIFICATION_UNAVAILABLE')
        qualification=qualify_unknowns(user_message=raw['text'],language='fr',
            lexical_unknowns=lexical.get('unknowns',[]),semantic_query_snapshot=semantic,
            known_concept_ids=lexical.get('known_concept_ids',[]),
            entities=semantic.get('entities',[]),retrieval_targets=[],conceptual_unknowns=[],factual_unknowns=[])
        if not isinstance(qualification,dict):return hold('OPERATIONAL_QUALIFICATION_UNAVAILABLE')
        if (lexical.get('status')!='CALIBRATED' or qualification.get('schema')!='BRODY_UNKNOWN_QUALIFICATION_V1'
                or qualification.get('readonly') is not True or qualification.get('decision_authority')!='KX108_ONLY'
                or qualification.get('allowed_to_decide') is not False or qualification.get('allowed_to_act') is not False
                or qualification.get('memory_write') is not False or qualification.get('canonical_write') is not False
                or qualification.get('lexical_corpus_status')!='READY'):
            return hold('OPERATIONAL_QUALIFICATION_UNAVAILABLE')
        unknowns=qualification.get('unresolved_unknowns')
        if not isinstance(unknowns,list) or not all(isinstance(x,str) for x in unknowns):return hold('OPERATIONAL_QUALIFICATION_UNAVAILABLE')
        if any(re.search(r'(?<!\w)'+re.escape(folded(x))+r'(?!\w)',folded(raw['text'])) for x in unknowns):
            return hold('ESSENTIAL_UNRESOLVED_OPERATIONAL_CONTENT')
        qualifications.append({'step_id':step['id'],'lexical':lexical,'content_qualification':qualification,
            **({'contextual_interpretation':contextual_entry} if contextual_entry is not None else {})})
        past_words.update(words)
        for dependency in step['depends_on']:
            relations.append(asdict(LatticeRelation(kind=RelationKind.PRECEDES.value,source=dependency,
                target=step['id'],evidence='EXPLICIT_OPERATIONAL_BRIEF_DEPENDENCY')))
        propositions.append({'step_id':step['id'],'stage':step['stage'],'rank':rank,'actor':actor,
            'action':step['action'],'object':step['object'],'constraints':list(packet['constraints']),
            'observation_criterion':copy.deepcopy(criterion),
            'verification':{'status':'PROPOSED_HUMAN_CHECK','performed':False,'criterion_ref':digest(criterion)},
            'epistemic_status':'HYPOTHETICAL_NOT_VERIFIED','verified_fact':False,'validated_causal_proof':False,
            'provenance':{'kind':'EXPLICIT_OPERATIONAL_BRIEF','packet_sha256':digest(packet),
                'step_sha256':digest(step),'grammar':source_ref(parse_utterance),'predicate_unit':asdict(frame.units[0]),
                **({'contextual_revision':contextual_entry['payload']['snapshot']['revision_id'],
                    'contextual_scope':'HYPOTHETICAL_SITUATION_NOT_WORLD_TRUTH',
                    'original_closure_blockers':list(frame.closure_blockers)} if contextual_entry is not None else {})}})
    return {'status':'HYPOTHETICAL_PLAN_ADMITTED','reason':None,'propositions':propositions,
        'criterion':copy.deepcopy(criterion),'dependencies':relations,'qualifications':qualifications,
        'verified_fact':False,'validated_causal_proof':False,'observations_performed':False,
        'decision_rule':packet['decision_rule'],'scope_status':'STRUCTURAL_ANCHOR_NOT_FACTUAL_VALIDATION',
        'source':source_ref(qualify_operational_brief),'memory_status':'MEMORY_WRITE_HOLD'}


def derive_contextual_operational_plan(brief, interpretation, *, frame=None, state_entries=None):
    """Assemble existing native proposals from real SENS/B6, no plan fixture.

    This bounded seam proposes a PROCESS constraint review when SENS supplies
    a checking goal and an unambiguous intra-utterance object binding. It does
    not invent a goal-success metric, task decomposition or execution order.
    """
    from app.semantic.lattice.french_grammar import parse_utterance,project_editorial_brief
    from app.harness.state_explicit.sens_adapter import sens_state_entries,contextual_sens_entry
    from apps.obsidia_api.brody_editorial_composition import (
        digest,source_ref,_semantic_operations,_select_and_plan)
    from app.semantic.lattice.native_realization import realize_semantic_relation
    from brody.linguistic.lexical_calibrator import calibrate_lexical_knownness
    from apps.obsidia_api.brody_semantic_query_router import build_semantic_query
    plan={'schema':'BRODY_CONTEXTUAL_OPERATIONAL_PLAN_V1','origin':'NATIVE_SENS_B6_OPERATORS',
        'intent':None,'situation':None,'actions':[],'constraints':[],'criteria':[],
        'presentation_order':[],'ordering_status':'EDITORIAL_PRESENTATION_ONLY',
        'missing_information':[],'uncertainties':[],'goal_success_verified':False,
        'criterion_policy':{'observation_required_before_proposal':False,
                            'result_requires_observation_and_verification':True,
                            'scope':'SOURCE_BOUND_HYPOTHETICAL_PROCESS_CHECK'},
        'goal_success_criterion_status':'NOT_ESTABLISHED','execution_authorized':False,
        'execution_order':[],'observations_performed':False,'readonly':True,
        'decision_authority':'KX108_ONLY','memory_write':False,'memory_status':'MEMORY_WRITE_HOLD',
        'human_review_required':True,'publication_permitted':False}
    q={'status':'HOLD','reason':'OPERATIONAL_CONTENT_UNAVAILABLE','schema':'BRODY_DERIVED_OPERATIONAL_QUALIFICATION_V1',
       'planning':plan,'propositions':[],'native_propositions':[],'dependencies':[],
       'qualifications':[],'verified_fact':False,'validated_causal_proof':False,
       'observations_performed':False,'memory_status':'MEMORY_WRITE_HOLD'}
    def hold(reason):
        plan['missing_information'].append(reason);return q
    actual=parse_utterance(brief);projected=project_editorial_brief(actual)
    if (frame is not None and asdict(frame)!=asdict(actual)) or interpretation!=projected:
        return hold('SENS_PROJECTION_BINDING_INVALID')
    entries=[e.to_dict() for e in sens_state_entries(brief)]
    if state_entries is not None and state_entries!=entries:return hold('B6_BINDING_INVALID')
    if len(entries)!=1 or entries[0]['state_type']!='SENS_FRAME' or entries[0]['status']=='ERROR':
        return hold('B6_FRAME_UNAVAILABLE')
    contextual=contextual_sens_entry(actual).to_dict()
    if contextual['status']!='OPEN':return hold('B6_CONTEXTUAL_VIEW_UNAVAILABLE')
    plan.update(intent=projected['editorial_intent'],situation=copy.deepcopy(projected.get('subject')),
        source_context=copy.deepcopy(contextual['payload']),state_entries=entries,
        provenance={'source':source_ref(derive_contextual_operational_plan),
                    'frame_sha256':digest(asdict(actual)),'b6_sha256':digest(entries),
                    'brief_sha256':digest(brief),'operator':source_ref(_semantic_operations),
                    'selector':source_ref(_select_and_plan)})
    plan['uncertainties']=[*actual.closure_blockers,*projected.get('unknowns',[]),
                         'GOAL_SUCCESS_CRITERION_NOT_ESTABLISHED']
    from app.semantic.lattice.semantic_closure import semantic_closure
    closure=semantic_closure(actual)
    if actual.closure_blockers or not closure.closed:
        plan['missing_information'].append('SOURCE_MEANING_UNRESOLVED')
        plan['source_closure_reasons']=list(closure.reasons)
    if actual.contradictions or actual.missing:return hold('SOURCE_CONTRADICTION_OR_UNANALYZED_CONTENT')
    if projected.get('supported') is not True or projected.get('topic_kind')!='SEMANTIC_RELATIONS':
        return hold('UNSUPPORTED_OPERATIONAL_INTENTION')
    subject=projected.get('subject') or {}
    if not subject.get('actor'):return hold('ACTOR_UNSPECIFIED')
    candidates=_semantic_operations(projected)
    selected,presentation=_select_and_plan(candidates,projected['constraints'])
    plan['presentation_order']=copy.deepcopy(presentation)
    relations=subject.get('relations',[])
    negatives=[r for r in relations if r['polarity']=='negative']
    plan['constraints']=[{'kind':'SOURCE_NEGATIVE_CONSTRAINT','relation':copy.deepcopy(r),
                          'source_ref':'SENS:'+r['unit_id'],'authorized':False} for r in negatives]
    plan['constraints'].append({'kind':'GOVERNANCE','code':'HUMAN_REVIEW_REQUIRED','authorized':False})
    goal_ids=[r['unit_id'] for r in relations if r['polarity']=='positive' and r.get('role')=='PURPOSE']
    consumed={uid for p in selected for uid in p.get('derived_from',{}).get('subject_unit_ids',[])}
    actual_goals=[uid for uid in goal_ids if uid in consumed]
    if len(goal_ids)!=1 or len(actual_goals)!=1:plan['missing_information'].append('GOAL_SELECTION_UNRESOLVED')
    def actor_words(value):
        words=value.casefold().split()
        return words[1:] if words and words[0] in {'une','un','le','la','les'} else words
    if any(actor_words(p['relation']['subject'])!=actor_words(subject['actor']) for p in selected):
        plan['missing_information'].append('UNBOUND_NATIVE_ACTION_ACTOR')
    for p in selected:
        if p['id'].startswith('constraint_'):continue
        plan['actions'].append({'id':p['id'],'actor':p['relation']['subject'],
            'action':p['relation']['verb_lemma'],'object':p['relation']['obj'],
            'goal_refs':list(actual_goals),'source_unit_refs':list(p['derived_from']['subject_unit_ids']),
            'constraints':[c['source_ref'] for c in plan['constraints'] if 'source_ref' in c],
            'epistemic_status':'HYPOTHETICAL_NOT_VERIFIED','verified_fact':False,
            'provenance':copy.deepcopy(p['derived_from'])})
    if not selected or not presentation:return hold('NATIVE_ACTION_SELECTION_UNAVAILABLE')
    if actual.unresolved_references:return hold('SOURCE_REFERENT_UNRESOLVED')
    if any(o.role=='UNRESOLVED' and o.unit in subject['unit_ids'] for o in actual.oblique_arguments):
        return hold('CONTEXTUAL_ROLE_UNRESOLVED')
    # Reuse the inspection class already supplied by SENS. The proposed check
    # concerns only an explicit constraint on that object's SAME referent.
    plan['criteria'],goals=_source_observable_constraints(relations,actual_goals,negatives)
    plan['criterion_diagnostics']={'proposed_criteria':len(plan['criteria']),
        'inspection_goal_refs':[r['unit_id'] for r in goals],
        'source_goal_predicates':[r['predicate'] for r in relations if r['unit_id'] in actual_goals],
        'required_preexisting_observations':0,'observations_performed':False}
    plan['evaluation_criteria']=construct_observable_criteria(brief)
    if not plan['criteria']:return hold('MISSING_OBSERVABLE_CRITERION')
    if plan['missing_information']:return q
    for p in selected:
        rel=p['relation'];render=realize_semantic_relation(rel['subject'],rel['verb_lemma'],rel['obj'],mood=rel['mood'])
        if not render.get('text') or render.get('has_linguistic_limitations'):
            return hold('NATIVE_ACTION_REALIZATION_UNAVAILABLE')
        lexical=calibrate_lexical_knownness(render['text'],language='fr')
        semantic=build_semantic_query(render['text'])
        if not isinstance(lexical,dict) or not isinstance(semantic,dict):return hold('ACTION_QUALIFICATION_UNAVAILABLE')
        qualified=qualify_unknowns(user_message=render['text'],language='fr',
            lexical_unknowns=lexical.get('unknowns',[]),semantic_query_snapshot=semantic,
            known_concept_ids=lexical.get('known_concept_ids',[]),entities=semantic.get('entities',[]),
            retrieval_targets=[],conceptual_unknowns=[],factual_unknowns=[])
        if not isinstance(qualified,dict):return hold('ACTION_QUALIFICATION_UNAVAILABLE')
        q['qualifications'].append({'proposition_id':p['id'],'lexical':lexical,'content_qualification':qualified})
        if (lexical.get('status')!='CALIBRATED' or qualified.get('schema')!='BRODY_UNKNOWN_QUALIFICATION_V1'
                or qualified.get('lexical_corpus_status')!='READY' or qualified.get('readonly') is not True
                or qualified.get('decision_authority')!='KX108_ONLY' or qualified.get('memory_write') is not False
                or qualified.get('canonical_write') is not False
                or any(qualified.get(k) is not False for k in ('allowed_to_act','allowed_to_decide','emits_act','emits_verdict','kernel_mutation','x108_mutation'))):return hold('ACTION_QUALIFICATION_UNAVAILABLE')
        if qualified.get('unresolved_unknowns')!=[]:return hold('UNRESOLVED_REQUIRED_ACTION_CONTENT')
    q.update(status='HYPOTHETICAL_PLAN_ADMITTED',reason=None,
        native_propositions=copy.deepcopy(selected),propositions=copy.deepcopy(plan['actions']),
        source=source_ref(derive_contextual_operational_plan))
    plan['admission_scope']='EXPLORATORY_PROCESS_CONSTRAINT_PLAN_ONLY'
    return q


def _source_observable_constraints(relations, actual_goals, negatives):
    """Existing inspection/reference rule; no goal-to-metric inference."""
    criteria=[]
    goals=[r for r in relations if r['unit_id'] in actual_goals and r.get('role')=='PURPOSE' and r['predicate_class']=='inspection'
           and r['polarity']=='positive' and len(r['objects'])==1]
    for goal in goals:
        obj=goal['objects'][0]
        for constraint in negatives:
            if len(constraint['objects'])!=1:continue
            ref=constraint['objects'][0]
            if (ref.get('reference')!='RESOLVED_INTRA' or ref.get('antecedent_unit')!=goal['unit_id']
                    or ref.get('antecedent')!=obj['head']):continue
            criteria.append({'status':'PROPOSED_OBSERVATION',
                'scope':'CONSTRAINT_COMPLIANCE_ONLY','observed_value':None,'result_verified':False,
                'object_ref':{'unit_id':goal['unit_id'],'source_span':obj['source_span'],'object':obj['text']},
                'constraint_ref':constraint['unit_id'],'expected_constraint':copy.deepcopy(constraint),
                'expected_observation':{'kind':'PROPOSED_CONSTRAINT_REVIEW',
                    'object_unit':goal['unit_id'],'constraint_unit':constraint['unit_id'],
                    'performed':False,'outcome':None},
                'method':'PROPOSED_HUMAN_REVIEW','operator_identity':None,
                'binding':{'kind':'SENS_RESOLVED_INTRA','source_span':ref['source_span'],
                           'antecedent_unit':ref['antecedent_unit'],'antecedent':ref['antecedent']}})
    return criteria,goals


def construct_observable_criteria(brief, *, context=None, gate_snapshot=None):
    """Build prospective local checks, never infer business metrics or results.

    Uses the canonical frame, contextual view and the existing native selector.
    A supplied perspective is declarative, not an authenticated human identity.
    Stage transitions need separate sourced selection/observation/verification;
    this constructor performs none of them and cannot admit an execution plan.
    """
    from app.semantic.lattice.french_grammar import parse_utterance,project_editorial_brief
    from app.semantic.lattice.semantic_closure import semantic_closure
    from app.harness.state_explicit.sens_adapter import contextual_sens_entry
    from apps.obsidia_api.brody_editorial_composition import digest,_semantic_operations,_select_and_plan
    out={'schema':'BRODY_PROSPECTIVE_OBSERVABLE_CRITERIA_V1','status':'HOLD','reason':None,
        'stage_contract':{'proposal':'PROPOSED_OBSERVABLE_CRITERION',
            'selection':'SELECTED_EVALUATION_CRITERION','observation':'ACTUAL_OBSERVATION',
            'result':'VERIFIED_RESULT','automatic_transitions':False},
        'criteria':[],'selected_criteria':[],'actual_observations':[],'verified_results':[],
        'perspective':{'id':None,'source_ref':None,'status':'UNSPECIFIED'},
        'missing_information':[],'uncertainties':[],
        'boundary':{'readonly':True,'decision_authority':'KX108_ONLY','memory_write':False,
            'memory_status':'MEMORY_WRITE_HOLD','execution_authorized':False,
            'human_review_required':True,'publication_permitted':False,
            'verified_fact':False,'validated_causal_proof':False}}
    def hold(reason):
        out['reason']=reason;out['missing_information'].append(reason);return out
    if gate_snapshot is not None:
        if (not isinstance(gate_snapshot,dict) or gate_snapshot.get('gate_verdict')!='ALLOW'
                or gate_snapshot.get('decision_authority')!='KX108_ONLY'
                or gate_snapshot.get('fail_closed_hold') is not False):return hold('GOVERNANCE_HOLD')
    if not isinstance(brief,str) or not brief or len(brief)>16000:return hold('INVALID_SOURCE_EXPRESSION')
    frame=parse_utterance(brief);projection=project_editorial_brief(frame)
    entry=contextual_sens_entry(frame,context=context).to_dict()
    if entry['status']!='OPEN':return hold('CONTEXT_BINDING_INVALID')
    snapshot=entry['payload']['snapshot'];c=snapshot['context']
    out['perspective']={'id':c['perspective_id'],'source_ref':c['source_ref'],
        'status':'UNSPECIFIED' if context is None else 'DECLARED_NOT_VERIFIED'}
    # Retain independent contextual readings; this proposal relies only on
    # the exact canonical inspection/reference pair, not global role closure.
    out['context_scope']='PERSPECTIVE_DECLARATION_NOT_GLOBAL_ROLE_RESOLUTION'
    out['source_context']=copy.deepcopy(entry)
    out['source_goals']=[copy.deepcopy(r) for r in (projection.get('subject') or {}).get('relations',[]) if r.get('role')=='PURPOSE']
    out['provenance']={'frame_sha256':digest(asdict(frame)),'context_entry_sha256':digest(entry),
        'brief_sha256':digest(brief),'identity_scope':'CONTENT_IDENTITY_NOT_AUTHENTICATION_OR_PROOF',
        'source':'SENS_INSPECTION_AND_RESOLVED_INTRA_CONSTRAINT'}
    out['uncertainties']=['NO_ACTUAL_OBSERVATION','GOAL_SUCCESS_NOT_VERIFIED']
    if not snapshot['local_meaning_closed']:
        out['uncertainties'].append('CONTEXTUAL_ALTERNATIVES_OPEN')
    if c['perspective_id'] is None:out['uncertainties'].append('PERSPECTIVE_UNSPECIFIED')
    if (frame.closure_blockers or not semantic_closure(frame).closed
            or frame.missing or frame.contradictions or frame.unresolved_references):return hold('SOURCE_MEANING_NOT_ADMISSIBLE')
    if projection.get('supported') is not True:return hold('OPERATIONAL_INTENTION_UNRESOLVED')
    subject=projection.get('subject') or {};relations=subject.get('relations',[])
    if any(o.role=='UNRESOLVED' and o.unit in subject.get('unit_ids',[]) for o in frame.oblique_arguments):
        return hold('CONTEXTUAL_ROLE_UNRESOLVED')
    selected,_=_select_and_plan(_semantic_operations(projection),projection['constraints'])
    used={u for p in selected for u in p.get('derived_from',{}).get('subject_unit_ids',[])}
    goal_ids=[r['unit_id'] for r in relations if r['polarity']=='positive' and r.get('role')=='PURPOSE']
    actual_goals=[g for g in goal_ids if g in used]
    if len(goal_ids)!=1 or len(actual_goals)!=1:return hold('GOAL_SELECTION_UNRESOLVED')
    negatives=[r for r in relations if r['polarity']=='negative']
    criteria,_=_source_observable_constraints(relations,actual_goals,negatives)
    if not criteria:return hold('NO_SOURCE_BOUND_OBSERVABLE_DIMENSION')
    for legacy in criteria:
        identity=digest({'criterion':legacy,'context':out['provenance']})
        out['criteria'].append({'id':'criterion:'+identity[:20],
            'status':'PROPOSED_OBSERVABLE_CRITERION','epistemic_status':'HYPOTHETICAL_NOT_VERIFIED',
            'scope':'LOCAL_CONSTRAINT_ONLY','perspective':copy.deepcopy(out['perspective']),
            'dimension':{'kind':'SOURCE_CONSTRAINT_COMPLIANCE','object_ref':copy.deepcopy(legacy['object_ref'])},
            'expected_constraint':copy.deepcopy(legacy['expected_constraint']),
            'initial_situation':{'status':'PROPOSED_NOT_OBSERVED','value':None,'source_object_ref':copy.deepcopy(legacy['object_ref'])},
            'comparison_situation':{'status':'PROPOSED_NOT_OBSERVED','value':None,'constraint_ref':legacy['constraint_ref']},
            'method':{'kind':'PROPOSED_HUMAN_CONSTRAINT_REVIEW','performed':False,
                'comparison':'CHECK_SOURCE_CONSTRAINT_ON_SAME_REFERENT',
                'constraint_ref':legacy['constraint_ref'],'binding':copy.deepcopy(legacy['binding']),
                'numeric_threshold':None,'observation_period':None},
            'observed_value':None,'result_verified':False,'goal_success_verified':False,
            'provenance':{'source_binding':copy.deepcopy(legacy['binding']),**copy.deepcopy(out['provenance'])}})
    out.update(status='PROPOSALS_AVAILABLE',reason=None)
    return out


def validate_observable_criteria(brief, packet, *, context=None, gate_snapshot=None):
    """Exact re-derivation, not trust in caller-supplied hashes or statuses."""
    from apps.obsidia_api.brody_editorial_composition import digest
    if type(packet) is not dict or not _canonical_json_value(packet):return False
    try:
        fresh=construct_observable_criteria(brief,context=context,gate_snapshot=gate_snapshot)
        return fresh['status']=='PROPOSALS_AVAILABLE' and digest(packet)==digest(fresh)
    except (ValueError,TypeError,KeyError,OverflowError):
        return False



def _canonical_json_value(value, depth=0):
    """Shared type-strict JSON guard; False never stands for integer zero."""
    import math
    if depth>64:return False
    if value is None or type(value) in {str,bool,int}:return True
    if type(value) is float:return math.isfinite(value)
    if type(value) is list:return all(_canonical_json_value(x,depth+1) for x in value)
    if type(value) is dict:
        return all(type(k) is str and _canonical_json_value(v,depth+1) for k,v in value.items())
    return False


def explore_observable_dimensions(brief, *, context=None, gate_snapshot=None):
    """Source-grounded QUESTIONS of assessability, never established metrics.

    The purpose/constraint relation justifies examining its object. It does
    not prove observability, improvement, causal relevance or human priority.
    No dictionary maps a business goal to a metric; all objects come from IR.
    """
    from app.semantic.lattice.french_grammar import parse_utterance,project_editorial_brief
    from app.semantic.lattice.occurrence_projection import occurrence_projection
    from apps.obsidia_api.brody_editorial_composition import digest,source_ref
    known=construct_observable_criteria(brief,context=context,gate_snapshot=gate_snapshot)
    out={'schema':'BRODY_EXPLORATORY_OBSERVABLE_DIMENSIONS_V1','status':'HOLD','reason':None,
        'dimensions':[],'proposed_criteria':[],'selected_criteria':[],
        'actual_observations':[],'verified_results':[],
        'stage_contract':{'exploration':'EXPLORATORY_OBSERVABLE_DIMENSION',**known['stage_contract']},
        'perspective':copy.deepcopy(known['perspective']),
        'criterion_assessment':known,'boundary':copy.deepcopy(known['boundary']),
        'uncertainties':['OBSERVABILITY_NOT_ESTABLISHED','NO_MEASUREMENT_METHOD',
                         'NO_ACTUAL_OBSERVATION','NO_FACTUAL_OR_CAUSAL_PROMOTION']}
    if known['perspective']['id'] is None:out['uncertainties'].append('PERSPECTIVE_UNSPECIFIED')
    def hold(reason):out['reason']=reason;return out
    frame=parse_utterance(brief);interpretation=project_editorial_brief(frame)
    out['source_projection']=copy.deepcopy(interpretation)
    pure_question=(known['reason']=='OPERATIONAL_INTENTION_UNRESOLVED'
                   and _pure_consultative_question(frame,interpretation))
    if known['reason']=='OPERATIONAL_INTENTION_UNRESOLVED' and not pure_question:
        return hold('CONSULTATIVE_QUESTION_SCOPE_UNRESOLVED')
    if (known['status']!='PROPOSALS_AVAILABLE' and known['reason']!='NO_SOURCE_BOUND_OBSERVABLE_DIMENSION'
            and not pure_question):return hold(known['reason'])
    out['source_scope']='PURE_CONSULTATIVE_QUESTION' if pure_question else 'EDITORIAL_BRIEF_RELATIONS'
    # Preserve the editorial rejection and the original source projection.
    out['source_projection']=copy.deepcopy(interpretation)
    relations=interpretation['subject']['relations'];occ=occurrence_projection(frame)
    units={u.id:u for u in frame.units}
    goals={r['unit_id'] for r in known['source_goals']}
    negative_ids=set(interpretation['constraints']['negative_relation_ids'])
    if any(r['polarity']=='negative' and r['unit_id'] not in negative_ids for r in relations):
        return hold('EXPLORATORY_CONSTRAINT_SCOPE_UNRESOLVED')
    sources=[r for r in relations if r['unit_id'] in goals or
             (r['polarity']=='negative' and r['unit_id'] in negative_ids)]
    if not sources:return hold('NO_JUSTIFIED_EXPLORATORY_RELATION')
    # Reuse the existing lexical/unknown qualifier, preserving canonical inputs.
    from brody.linguistic.lexical_calibrator import calibrate_lexical_knownness
    from apps.obsidia_api.brody_semantic_query_router import build_semantic_query
    lexical=calibrate_lexical_knownness(brief,language='fr');semantic=build_semantic_query(brief)
    qualification=qualify_unknowns(user_message=brief,language='fr',
        lexical_unknowns=lexical.get('unknowns',[]),semantic_query_snapshot=semantic,
        known_concept_ids=lexical.get('known_concept_ids',[]),entities=semantic.get('entities',[]),
        retrieval_targets=[],conceptual_unknowns=[],factual_unknowns=[])
    out['content_qualification']=qualification
    unresolved=qualification.get('unresolved_unknowns')
    if (lexical.get('status')!='CALIBRATED' or qualification.get('lexical_corpus_status')!='READY'
            or qualification.get('schema')!='BRODY_UNKNOWN_QUALIFICATION_V1'
            or qualification.get('readonly') is not True or qualification.get('memory_write') is not False
            or qualification.get('canonical_write') is not False
            or qualification.get('decision_authority')!='KX108_ONLY'
            or any(qualification.get(k) is not False for k in ('allowed_to_act','allowed_to_decide',
                'emits_act','emits_verdict','kernel_mutation','x108_mutation'))
            or not isinstance(unresolved,list) or not all(isinstance(x,str) for x in unresolved)):
        return hold('EXPLORATORY_CONTENT_QUALIFICATION_UNAVAILABLE')
    # Unknown labels actually used in an axis are required dependencies. Other
    # unknowns remain in the qualification snapshot, never silently resolved.
    content=' '.join([r['lemma']+' '+a['text'] for r in sources for a in r['objects']])
    def fold(value):return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(c))
    if any(re.search(r'(?<!\w)'+re.escape(fold(x))+r'(?!\w)',fold(content)) for x in qualification.get('unresolved_unknowns',[])):
        return hold('UNRESOLVED_REQUIRED_EXPLORATORY_CONTENT')
    for relation in sources:
        if len(relation['objects'])!=1:return hold('EXPLORATORY_OBJECT_BINDING_UNRESOLVED')
        obj=relation['objects'][0]
        if obj.get('reference')=='UNRESOLVED' or not obj.get('source_span'):
            return hold('EXPLORATORY_OBJECT_BINDING_UNRESOLVED')
        obj=copy.deepcopy(obj)
        if obj.get('reference')=='RESOLVED_INTRA':
            antecedents=[a for r in relations if r['unit_id']==obj.get('antecedent_unit')
                         for a in r['objects'] if a['head']==obj.get('antecedent')]
            if len(antecedents)!=1:return hold('EXPLORATORY_OBJECT_BINDING_UNRESOLVED')
            obj['resolved_source_object']=copy.deepcopy(antecedents[0])
        claim,_=occ.claim(units[relation['unit_id']])
        kind='SOURCE_GOAL' if relation['unit_id'] in goals else 'SOURCE_NEGATIVE_CONSTRAINT'
        binding={'frame_sha256':digest(asdict(frame)),'relation':relation,'object':obj,
                 'perspective':known['perspective']}
        out['dimensions'].append({'id':'axis:'+digest(binding)[:20],
            'status':'EXPLORATORY_OBSERVABLE_DIMENSION','epistemic_status':'HYPOTHETICAL_NOT_VERIFIED',
            'observability_status':'NOT_ESTABLISHED','observable_property':None,'method':None,
            'scope':'SOURCE_RELATION_QUESTION_ONLY','source_relation':copy.deepcopy(relation),
            'source_object':obj,'perspective':copy.deepcopy(known['perspective']),
            'justification':{'kind':kind,'basis':'EXPLICIT_BRIEF_RELATION_NOT_WORLD_CAUSALITY',
                             'unit_ref':relation['unit_id']},
            'unknowns':['DEFINE_OBSERVABLE_PROPERTY','DEFINE_METHOD','DEFINE_COMPARISON',
                        'VALIDATE_RELEVANCE_IN_DECLARED_PERSPECTIVE'],
            'provenance':{'operator':source_ref(explore_observable_dimensions),**binding,
                          'occurrence_derivation':claim.to_dict()}})
    if not out['dimensions']:return hold('NO_JUSTIFIED_EXPLORATORY_RELATION')
    out.update(status='EXPLORATORY_AXES_AVAILABLE',reason=None)
    return out


def validate_exploratory_dimensions(brief, packet, *, context=None, gate_snapshot=None):
    from apps.obsidia_api.brody_editorial_composition import digest
    if type(packet) is not dict or not _canonical_json_value(packet):return False
    try:
        fresh=explore_observable_dimensions(brief,context=context,gate_snapshot=gate_snapshot)
        return fresh['status']=='EXPLORATORY_AXES_AVAILABLE' and digest(packet)==digest(fresh)
    except (ValueError,TypeError,KeyError,OverflowError):return False



def _pure_consultative_question(frame, projection):
    """Recognize an existing SENS question; never synthesize editorial intent."""
    from app.semantic.lattice.semantic_closure import semantic_closure
    from app.semantic.lattice.primitives import source_class
    subject=projection.get('subject') or {}
    main=next((u for u in frame.units if u.id==subject.get('main_unit_id')),None)
    if (main is None or projection.get('editorial_intent') is not None
            or projection.get('topic_kind')!='SEMANTIC_RELATIONS'
            or main.pragmatic!='ASKED' or main.polarity!='positive' or main.embedded_under is not None
            or main.verb_form=='IMPERATIVE' or not main.subject or not main.objects
            or frame.closure_blockers or frame.missing or frame.contradictions or frame.unresolved_references
            or not semantic_closure(frame).closed):return False
    if any(u.predicate=='WRITE' or u.pragmatic in {'REQUESTED','INDIRECT_REQUEST'}
           or source_class(u) is not None for u in frame.units):return False
    goals=[r for r in subject.get('relations',[]) if r['role']=='PURPOSE' and r['polarity']=='positive']
    if not (len(goals)==1 and goals[0]['purpose_host']==main.id and goals[0]['embedded_under']==main.id
            and goals[0]['objects']):return False
    hosts={main.id,goals[0]['unit_id']}
    constraints=set(projection['constraints']['negative_relation_ids'])
    bound={r.target for r in frame.relations if r.kind=='FORBIDS' and r.source in hosts}
    if constraints!=bound:return False
    # No independent assertion, unowned negation or unretained alternative is
    # silently added to the question or dropped from the source trace.
    return {u.id for u in frame.units}==hosts|constraints
