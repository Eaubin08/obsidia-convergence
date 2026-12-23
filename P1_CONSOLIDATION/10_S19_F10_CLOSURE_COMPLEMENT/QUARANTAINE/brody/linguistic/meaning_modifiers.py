"""P5 descriptive operators over native P1/P4/P3 structures, never authorization.

Missing grammar or governance is visible; no reinterpretation of unsupported
passives, concessives or a clause endpoint selected incorrectly by the parser.
"""
from copy import deepcopy
from dataclasses import asdict
from brody.linguistic.primitives import UtteranceFrame, request_content_positive
from brody.linguistic.structural_deciphering import decipher_frame, decipher_dialogue, _check_boundary
from brody.linguistic.communication import project_communication, digest
from brody.linguistic.french_grammar import _WH_WORDS, _RELATIVE_PRONOUNS


def project_meaning_modifiers(frame, *, communication=None, deciphering=None, dialogue=None, turn_ref=None):
    """Consume native frames. Outputs describe language, not truth or a system act."""
    if not isinstance(frame,UtteranceFrame):raise TypeError('P5_NATIVE_FRAME_REQUIRED')
    p3=project_communication(frame) if communication is None else communication
    p4=decipher_frame(frame,communication=p3) if deciphering is None else deciphering
    _check_boundary(p3.get('boundary'));_check_boundary(p4.get('boundary'))
    sa=frame.structural_analysis
    _check_boundary(frame.boundary);_check_boundary(sa.get('boundary'))
    if (p4.get('schema')!='BRODY_STRUCTURAL_DECIPHERING_V0'
        or p4.get('provenance',{}).get('p1_structure_sha256')!=digest(sa)
        or p4.get('provenance',{}).get('p3_structure_sha256')!=digest(p3)
        or p3.get('provenance',{}).get('raw_sha256')!=digest(frame.raw)):
        raise ValueError('P5_NATIVE_SOURCE_MISMATCH')
    boundary=deepcopy(p4['boundary']);boundary['permission_granted']=False
    result=dict(schema='BRODY_LANGUAGE_MEANING_MODIFIERS_V0',original_expression=frame.raw,
        native_surface_act=frame.surface_act,contents=[],operators=[],inferred_answers=[],
        native_operator_bindings=deepcopy(sa.get('meaning_operator_bindings',[])),
        native_property_bindings=deepcopy(sa.get('meaning_property_bindings',[])),
        native_relation_bindings=deepcopy(sa.get('meaning_relation_bindings',[])),
        native_relations=[asdict(r) for r in frame.relations],
        native_closure=frame.closure,native_closure_blockers=list(frame.closure_blockers),
        native_constraints=list(frame.constraints),native_contradictions=list(frame.contradictions),
        uncertainties=[dict(source='P1',marker=a) for a in frame.ambiguities+frame.missing],
        p4_constraints=deepcopy(p4['constraints']),p4_eliminated_candidates=deepcopy(p4['eliminated_candidates']),
        p4_ambiguities=deepcopy(p4['ambiguities']),dialogue_context=None,boundary=boundary,
        provenance=dict(p1_source_sha256=sa['provenance']['source_sha256'],
            p1_structure_sha256=digest(sa),p3_structure_sha256=digest(p3),p4_structure_sha256=digest(p4),persistence='NONE'))
    units={u.id:u for u in frame.units};groups=sa['groups'];tokens=sa['tokens']
    memberships={u:[c['id'] for c in p3['contexts'] if u in c['unit_refs']] for u in units}
    bindings={b['unit_ref']:b for b in result['native_operator_bindings']}
    def scope(ids,kind='PREDICATION'):
        refs=[x for x in ids if x in units]
        return dict(kind=kind,unit_refs=refs,group_refs=[g['id'] for g in groups if g['kind']=='VP' and g.get('predicate_ref') in refs],
            enunciation_refs=sorted({s for ref in refs for s in memberships[ref]}),
            status='NATIVE_BOUND' if len(refs)==len(ids) and refs and all(len(memberships[x])==1 for x in refs) else 'OPEN',
            interpretation='NATIVE_GRAPH_ONLY_NOT_FACTUAL')
    def add(kind,relation,ids,source_rule,**extra):
        item=dict(id='operator:'+str(len(result['operators'])+1),kind=kind,expressed_relation=relation,
            scope=scope(ids),source_rule=source_rule,alternatives=[],uncertainty=[],
            validated_causal_proof=False,verified_fact=False,semantic_resolution=False,
            provenance=dict(native_unit_refs=list(ids),p1_structure_sha256=digest(sa)))
        item.update(extra);result['operators'].append(item);return item
    def clause_tokens(unit):
        clauses=[g for g in groups if g['kind']=='CLAUSE' and g['span'][0]<=unit.span[0] and unit.span[1]<=g['span'][1]]
        if not clauses:return []
        width=min(g['span'][1]-g['span'][0] for g in clauses)
        smallest=[g for g in clauses if g['span'][1]-g['span'][0]==width]
        if len(smallest)!=1:return []
        owner=smallest[0];refs=set(owner['token_refs'])
        nested=[g for g in groups if g['kind']=='CLAUSE' and g['id']!=owner['id'] and owner['span'][0]<=g['span'][0] and g['span'][1]<=owner['span'][1]]
        return [t for t in tokens if t['id'] in refs and not any(g['span'][0]<=t['span'][0] and t['span'][1]<=g['span'][1] for g in nested)]
    for u in frame.units:
        questioned=u.pragmatic in {'ASKED','INDIRECT_REQUEST'} or any(b['content_ref']==u.id and b.get('interrogated') for b in result['native_property_bindings'])
        conditional=any(r.kind=='CONDITIONS' and u.id in frame.relation_members(r.source)+frame.relation_members(r.target) for r in frame.relations)
        assertion=('INTERROGATED' if questioned else 'CONDITIONAL_CONTENT_NOT_ESTABLISHED' if conditional or u.pragmatic=='HYPOTHETICAL' else
            'PROSPECTIVE_PURPOSE' if u.role=='PURPOSE' else 'EMBEDDED_NOT_VERIFIED' if u.embedded_under else
            'INJUNCTIVE_NOT_OBSERVED' if u.verb_form=='IMPERATIVE' or u.pragmatic in {'REQUESTED','FORBIDDEN'} else 'SOURCE_ASSERTION_NOT_VERIFIED')
        lexical=[t for t in tokens if t['span'][0]<u.span[1] and u.span[0]<t['span'][1]]
        morphology=[dict(token_ref=t['id'],readings=deepcopy([a for a in t['nature_analyses'] if a['pos']=='verb' and a['lemma']==u.lemma])) for t in lexical]
        moods=sorted({r['mood'] for t in morphology for r in t['readings'] if r.get('mood')})
        result['contents'].append(dict(unit_ref=u.id,native=asdict(u),enunciation_refs=deepcopy(memberships[u.id]),
            assertion_status=assertion,world_fact_established=False,system_order=False,
            native_requested_content_positive=request_content_positive(frame,u),
            morphology=dict(verb_form=u.verb_form,native_tense_aspect=u.tense_aspect,mood_candidates=moods,
                selected_mood=moods[0] if len(moods)==1 else None,source_readings=morphology),
            native_realized_marker=u.realized,actually_observed=False))
        if questioned:
            q=add('QUESTION','CONTENT_QUERIED',[u.id],'P1.pragmatic',question_targets=[])
            q['alternatives']=['QUESTION','POSSIBLE_REQUEST'] if u.pragmatic=='INDIRECT_REQUEST' else ['QUESTION']
            for t in clause_tokens(u):
                native_functions=[g['function'] for g in groups if g.get('predicate_ref')==u.id and t['id'] in g['token_refs'] and g['function'] in {'SUBJECT','DIRECT_OBJECT'}]
                if t['normalized'] in _WH_WORDS or (t['normalized'] in _RELATIVE_PRONOUNS and native_functions):
                    q['question_targets'].append(dict(token_ref=t['id'],function=native_functions[0] if len(set(native_functions))==1 else 'UNRESOLVED_WH_FUNCTION',native_functions=deepcopy(native_functions)))
        relation=None;alternatives=[]
        if u.pragmatic=='NOT_REQUIRED':relation='ABSENCE_OF_OBLIGATION'
        elif u.pragmatic=='FORBIDDEN' and not questioned:relation='PROHIBITION'
        elif u.modality=='OBLIGATION':relation='OBLIGATION'
        elif u.modality=='ABILITY_OR_PERMISSION':
            negation_scope=bindings.get(u.id,{}).get('negation_scope','UNKNOWN')
            if u.polarity=='positive' or negation_scope=='CONTENT':
                relation='ABILITY_OR_PERMISSION';alternatives=['ABILITY','PERMISSION']
            elif negation_scope=='MODAL_OPERATOR':
                relation='NEGATED_ABILITY_OR_PERMISSION';alternatives=['INABILITY','ABSENCE_OF_PERMISSION']
            else:
                relation='MODAL_NEGATION_SCOPE_UNRESOLVED'
                alternatives=['NEGATED_MODAL_OVER_CONTENT','POSITIVE_MODAL_OVER_NEGATED_CONTENT']
        elif u.modality in {'DESIRE','KNOW_HOW'}:relation=u.modality
        elif u.role=='PERMISSION_QUERY':relation='PERMISSION_CONTEXT';alternatives=['PERMISSION_QUESTION_OR_DECLARATION_NOT_AUTHORIZATION']
        precise_property=any(b['content_ref']==u.id for b in result['native_property_bindings'])
        if relation and not (precise_property and (u.pragmatic=='NOT_REQUIRED' or u.modality=='OBLIGATION')):add('MODALITY',relation,[u.id],'P1.modality/pragmatic/role',alternatives=alternatives)
        if u.ne_expletive:add('EXPLETIVE_NE','NON_NEGATING_EXPLETIVE',[u.id],'P1.ne_expletive')
        elif u.restriction:add('RESTRICTION',u.restriction,[u.id],'P1.restriction')
        elif u.polarity=='negative':
            b=bindings.get(u.id)
            kind=b['negation_scope'] if b else ('PREDICATION' if u.negation_confirmed else 'UNKNOWN')
            n=add('NEGATION','NEGATED_LINGUISTIC_CONTENT',[u.id],b['source_rule'] if b else 'P1.polarity/negator',
                scope=scope([u.id],kind),operator_binding=deepcopy(b))
            if kind=='UNKNOWN':n['alternatives']=['MODAL_OPERATOR','CONTENT','COMBINED_OR_UNRESOLVED']
        if u.verb_form=='IMPERATIVE':add('INJUNCTION','LINGUISTIC_INJUNCTION',[u.id],'P1.verb_form')
        for ambiguity in frame.ambiguities:
            if ambiguity=='deontic_scope_open:'+u.id:
                add('MODALITY','DEONTIC_ALTERNATIVES',[u.id],'P1.deontic_scope_open',alternatives=['ABSENCE_OF_OBLIGATION','NO_RIGHT_READING'])
    for binding in result['native_property_bindings']:
        relation=(binding['kind'] if binding['polarity']=='positive' else
                  'ABSENCE_OF_'+binding['kind'] if binding['polarity']=='negative' else 'MODAL_PROPERTY_POLARITY_OPEN')
        op=add('MODALITY',relation,[binding['content_ref']],binding['source_rule'],native_construction=deepcopy(binding),
            alternatives=deepcopy(binding['alternatives']))
        op['scope']['kind']='MODAL_PROPERTY_CONTENT'
        op['assertion_status']='INTERROGATED' if binding.get('interrogated') else 'CONSTRUCTION_READING_NOT_FACTUAL'
        if binding['polarity']=='UNKNOWN':op['scope']['status']='OPEN'
    for binding in result['native_relation_bindings']:
        ids=list(dict.fromkeys(binding['source_refs']+binding['target_refs']))
        op=add('CLAUSE_RELATION',binding['kind'],ids,binding['source_rule'],native_construction=deepcopy(binding),
            alternatives=deepcopy(binding['alternatives']),source_refs=deepcopy(binding['source_refs']),target_refs=deepcopy(binding['target_refs']))
        if binding['status']!='NATIVE_BOUND' or len(op['scope']['enunciation_refs'])!=1:
            op['scope']['status']='OPEN'
            op['uncertainty'].append('CONNECTIVE_ATTACHMENT_OR_ENUNCIATION_SCOPE_OPEN')
    for r in frame.relations:
        ids=list(dict.fromkeys(frame.relation_members(r.source)+frame.relation_members(r.target)))
        target=units.get(r.target);source=units.get(r.source)
        if r.kind=='CONDITIONS':kind,relation='CONDITION','CONDITIONAL_DEPENDENCY'
        elif r.kind=='CAUSES':
            kind='CLAUSE_RELATION';relation='EXPRESSED_CONSEQUENCE' if r.evidence in {'donc','alors'} else 'EXPRESSED_CAUSE' if r.evidence in {'car','because'} else 'NATIVE_CAUSAL_RELATION_UNCLASSIFIED'
        elif r.kind=='CONTRASTS':kind,relation='CLAUSE_RELATION','OPPOSITION'
        elif r.kind=='PRECEDES':kind,relation='CLAUSE_RELATION','TEMPORAL_PRECEDENCE'
        elif r.kind in {'TEMPORAL_ANCHOR','OVERLAPS'}:kind,relation='CLAUSE_RELATION',r.kind
        elif r.kind=='EMBEDS':kind,relation='CLAUSE_RELATION','PURPOSE' if target and target.role=='PURPOSE' else 'COMPLEMENTATION'
        elif r.kind=='WANTS':kind,relation='CLAUSE_RELATION','NATIVE_REQUIREMENT' if source and source.predicate=='NEED' else 'DESIRE_CONTENT'
        else:kind,relation='CLAUSE_RELATION','NATIVE_'+r.kind
        add(kind,relation,ids,'P1.relations',source_ref=r.source,target_ref=r.target,native_relation=asdict(r))
    for b in frame.operator_scopes:
        add('SHARED_OPERATOR',b.kind,list(frame.relation_members(b.scope)),'P1.operator_scopes',native_operator_scope=asdict(b),scope=scope(list(frame.relation_members(b.scope)),'COORDINATION'))
    for d in sa['dependencies']:
        if d['relation']=='CONSTITUENT_NEGATION':
            o=add('CONSTITUENT_NEGATION','NEGATED_CONSTITUENT',[],'P1.dependencies',native_dependency=deepcopy(d))
            o['scope']=dict(kind='CONSTITUENT',unit_refs=[],group_refs=[d['head']],enunciation_refs=[],status='NATIVE_BOUND',interpretation='CONSTITUENT_ONLY_NOT_EVENT_NEGATION')
    for t in tokens:
        if t['raw']=='!':
            add('EXCLAMATION_MARKER','EXCLAMATIVE_OR_EMPHATIC_SURFACE',[],'P1.punctuation',token_ref=t['id'],
                alternatives=['EXCLAMATION','EMPHASIS'],scope=dict(kind='OPEN_CLAUSE_OR_UTTERANCE',unit_refs=[],group_refs=[g['id'] for g in groups if g['kind']=='CLAUSE'],enunciation_refs=[],status='OPEN'))
    if dialogue is not None:
        turns=[t for t in dialogue.get('turns',[]) if t.get('turn_ref')==turn_ref]
        if len(turns)!=1 or turns[0].get('raw_sha256')!=digest(frame.raw):raise ValueError('P5_DIALOGUE_TURN_MISMATCH')
        result['dialogue_context']=decipher_dialogue(dialogue)
    result['status']='PARTIAL' if result['uncertainties'] or frame.closure_blockers or p4['status']=='PARTIAL' or any(o['scope']['status']!='NATIVE_BOUND' for o in result['operators']) else 'NATIVE_MODIFIERS_PROJECTED'
    return result
