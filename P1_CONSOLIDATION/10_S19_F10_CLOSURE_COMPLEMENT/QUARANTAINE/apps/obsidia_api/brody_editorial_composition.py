"""Brody native editorial connector. Consultative proposals, never a fact writer.

No network, persistence, model provider, publication or decision authority.
The bounded operation vocabulary below is new composition policy, NOT retrieved
knowledge. Relations are realized by the existing grammar and True Voice.
"""
from __future__ import annotations

import hashlib
import inspect
import json
from dataclasses import asdict
from pathlib import Path

SCHEMA = 'BRODY_NATIVE_EDITORIAL_V1'
SCHEMA_V2 = 'BRODY_NATIVE_EDITORIAL_V2'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()


def source_ref(function):
    path = Path(inspect.getsourcefile(function)).resolve()
    return {'function': function.__name__, 'path': str(path),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def _operations(interpretation, *, version='V1'):
    """Reusable advisory acts, not sentences or factual assertions.

    Budget constraints change selection; goal changes eligibility. There is no
    completed post, Qwen text or user-supplied paragraph in this vocabulary.
    """
    if version == 'V2':
        return _v2_operations(interpretation, _operations(interpretation))
    if not interpretation['supported']:
        return []
    if interpretation.get('topic_kind') == 'SEMANTIC_RELATIONS':
        return _semantic_operations(interpretation)
    scope = interpretation['subject']
    low = interpretation['constraints']['low_budget']
    # Input order intentionally differs from editorial order.
    specs = [
        ('review', 'development', 'L’équipe', 'relire',
         'le brouillon avant tout usage', 70),
        ('verify', 'development', 'L’équipe', 'vérifier',
         'chaque information avant tout usage', 65),
        ('expand', 'development', 'L’équipe', 'multiplier',
         'les outils dès le premier essai', 0 if low else 30),
        ('evaluate', 'conclusion', 'L’équipe', 'comparer',
         'le temps passé avec et sans assistance avant de poursuivre', 80),
        ('trial', 'example', 'Un premier essai avec l’IA', 'porter',
         'sur un brouillon de réponse à une demande récurrente, sans données privées', 85),
        ('bound', 'introduction', 'Une petite entreprise', 'commencer',
         'par une seule tâche répétitive, avec un budget plafonné' if low else
         'par une seule tâche répétitive et un objectif limité', 90),
        ('choose', 'development', 'L’équipe', 'choisir',
         'une tâche chronophage et un résultat facile à relire', 75),
    ]
    origin = source_ref(_operations)
    return [dict(id=key, origin={'kind': 'BRODY_ADVISORY_OPERATOR', **origin},
                 relevance=score, scope=scope, factual_status='PROPOSED_ACTION',
                 epistemic_status='HYPOTHETICAL_NOT_VERIFIED', role=role,
                 relation=dict(subject=subj, verb_lemma=verb, obj=obj,
                               mood='conditional'), evidence_refs=[])
            for key, role, subj, verb, obj, score in specs]


def _select_and_plan(candidates, constraints, *, version='V1'):
    """Select purpose-relevant actions then order by rhetorical function."""
    if candidates and all(p.get('factual_status')=='OBSERVED_DEPENDENCY' for p in candidates):
        return _select_internal_observation_plan(candidates)
    if version == 'V2':
        return _v2_select_and_plan(candidates, constraints)
    eligible = [p for p in candidates if p['relevance'] >= 60 and
                p['origin']['kind'] == 'BRODY_ADVISORY_OPERATOR' and
                p['factual_status'] == 'PROPOSED_ACTION']
    selected = sorted(eligible, key=lambda p: (-p['relevance'], p['id']))
    plan = []
    for role in ('introduction', 'development', 'example', 'conclusion'):
        ids = [p['id'] for p in selected if p['role'] == role]
        if not ids:
            if role == 'example' and selected and all(
                    p.get('semantic_source',{}).get('function') in {'_semantic_operations','_operational_operations'} for p in selected):
                continue
            return selected, []
        plan.append({'role': role, 'proposition_ids': ids,
                     'basis': 'ROLE_AND_BRIEF_RELEVANCE'})
    return selected, plan


def _v2_operations(interpretation, base):
    """Re-express existing advisory relations; never ingest prose or facts.

    The extra opening relation is a QUESTION about the brief's actual goal.
    Advice is imperative, an illustration remains conditional. No new
    descriptive assertion is licensed by a stylistic choice.
    """
    import copy
    if not interpretation['supported']:
        return []
    reader = {'responsables de petites entreprises':'votre équipe'}.get(
        (interpretation.get('audience') or {}).get('label'))
    generic = interpretation.get('topic_kind') == 'SEMANTIC_RELATIONS'
    if reader is None and not generic:
        return []
    if generic and not base:
        return []
    if generic:
        # Preserve the source agent: a possessive is not licensed to become
        # second-person merely because the reader belongs to an audience.
        reader = base[0]['relation']['subject']
        # This is an indefinite source NP, now inside an interrogative clause.
        if reader.startswith(('Une ', 'Un ')):
            reader=reader[0].lower()+reader[1:]
    elif reader is None:
        reader = 'un premier essai'
    roles = {'bound':'main_idea', 'choose':'explanation', 'review':'explanation',
             'verify':'explanation', 'expand':'explanation', 'trial':'example',
             'evaluate':'conclusion'}
    origin = {'kind':'BRODY_ADVISORY_OPERATOR', **source_ref(_v2_operations)}
    result = []
    operational=any('operational_proposition' in p for p in base)
    for source in base:
        if operational and source['id']=='bound':
            continue  # The question already preserves the source goal.
        p = copy.deepcopy(source)
        p.update(role=roles.get(p['id'], 'explanation'), origin=dict(origin), editorial_version='V2',
                 factual_status='NON_ASSERTIVE',
                 derived_from={'operation_id':source['id'], 'component':source['semantic_source'] if operational else source_ref(_operations),
                               'subject_unit_ids':interpretation['subject']['unit_ids']})
        if operational and source.get('operational_proposition',{}).get('rank')==0:
            p.update(id='bound',role='main_idea',operational_mapping={'source_operation_id':source['id'],
                'step_id':source['operational_proposition']['step_id'],'reason':'FIRST_OPERATIONAL_ACTION_AS_MAIN_IDEA'})
        p['operation_family'] = ('QUALITY_CONTROL' if p['id'] in {'review','verify'}
                                 else p['id'].upper())
        if p['id'] == 'trial':
            p.update(speech_act='ILLUSTRATION', epistemic_status='HYPOTHETICAL_NOT_VERIFIED')
        else:
            p.update(speech_act='ADVICE', epistemic_status='ADVISORY_NOT_ESTABLISHED')
            if not generic:
                p['relation'].update(subject='', mood='imperative', person='2', number='pl')
            else:
                p['realization_profile']='SOURCE_THIRD_PERSON'
        if p['id'] == 'evaluate':
            p['relation']['obj'] = source['relation']['obj'].removesuffix(' avant de poursuivre')
        if p['operation_family'] == 'QUALITY_CONTROL' and p['relation']['obj'].endswith(' avant tout usage'):
            p['relation']['obj'] = p['relation']['obj'].removesuffix(' avant tout usage')
            p['scope_modifier'] = 'BEFORE_USE'
        result.append(p)
    subject = interpretation['subject']
    goal = subject['goal']
    budget = ' sans gros budget' if interpretation['constraints']['low_budget'] else ''
    result.append(dict(id='reader_need', role='problem', relevance=95,
        origin=dict(origin), editorial_version='V2', factual_status='NON_ASSERTIVE',
        epistemic_status='QUESTION_NOT_ASSERTED', speech_act='QUESTION',
        scope=copy.deepcopy(subject), evidence_refs=[], operation_family='READER_NEED',
        derived_from={'brief_fields':['subject.goal','subject.object','audience','constraints.low_budget'],
                      'subject_unit_ids':subject['unit_ids']},
        relation=dict(subject=reader, verb_lemma='pouvoir',
                      obj=(next(p for p in base if p['id']=='bound')['relation']['verb_lemma']+' '+
                           next(p for p in base if p['id']=='bound')['relation']['obj']
                           if generic else goal+' avec l’'+subject['object']+budget), mood='interrogative')))
    return result


def _v2_select_and_plan(candidates, constraints):
    """Rhetorical dependencies from eligible propositions, no paragraph quota.

    An example is optional; it cannot be filled with invented source material.
    The conclusion evaluates the goal, never promises an outcome.
    """
    acts = {'problem':'QUESTION', 'main_idea':'ADVICE', 'explanation':'ADVICE',
            'example':'ILLUSTRATION', 'conclusion':'ADVICE'}
    eligible = [p for p in candidates if p.get('relevance',0) >= 60
        and p.get('origin',{}).get('kind') == 'BRODY_ADVISORY_OPERATOR'
        and p.get('editorial_version') == 'V2' and p.get('factual_status') == 'NON_ASSERTIVE'
        and p.get('speech_act') == acts.get(p.get('role'))]
    selected = sorted(eligible, key=lambda p:(-p['relevance'],p['id']))
    by_role = {role:[p['id'] for p in selected if p['role']==role] for role in acts}
    if any(not by_role[r] for r in ('problem','main_idea','explanation','conclusion')):
        return selected, []
    links = {'problem':'READER_GOAL_QUESTION', 'main_idea':'PROPOSES_APPROACH',
             'explanation':'ELABORATES', 'example':'ILLUSTRATES',
             'conclusion':'EVALUATES_BEFORE_CONTINUATION'}
    plan=[]
    previous=[]
    for role in acts:
        ids=by_role[role]
        if not ids:
            continue
        plan.append({'role':role, 'proposition_ids':ids, 'depends_on':list(previous),
                     'relation_to_previous':links[role],
                     'basis':'BRIEF_GOAL_AND_SELECTED_NATIVE_OPERATIONS',
                     'editorial_version':'V2'})
        previous.extend(ids)
    return selected, plan


def compose_native_editorial(brief, *, context_propositions=(), gate_snapshot=None, pre_reasoning_snapshot=None, version='V1',
                             internal_observation=None, internal_observation_reference=None,
                             operational_brief=None, require_operational=False):
    """Pure composition port; called by the public responder under readonly guards.

    An external claim's self-declared VERIFIED status is insufficient. No
    documentary authority port is fabricated: external facts remain excluded.
    All unresolved symbols and original C273/C274 snapshots are retained.
    """
    from app.semantic.lattice.french_grammar import parse_utterance, project_editorial_brief
    from app.integration.cognition_shadow_v0 import run_cognition_shadow
    from apps.obsidia_api.brody_rights_authority_matrix import classify_request_authority
    from apps.obsidia_api.brody_pre_reasoning_adapter import build_brody_pre_reasoning_snapshot
    from apps.obsidia_api.brody_true_voice_adapter import (
        extract_candidate_claims, synthesize_brody_native_claims,
        realize_brody_editorial_plan,
    )
    from scripts.obsidia_gateway_route_decision_v0 import build_route_decision
    from brody.cognition.pre_response_calibrator import calibrate_pre_response
    try:
        from brody.reverse_os.audience_projection import project_audience  # type: ignore[import]
    except ImportError:
        def project_audience(*a, **kw): return {}  # SOURCE_DEFINITION_MISSING
    try:
        from brody.reverse_os.format_projection import project_format  # type: ignore[import]
    except ImportError:
        def project_format(*a, **kw): return {}  # SOURCE_DEFINITION_MISSING

    if version not in {'V1', 'V2'}:
        raise ValueError('UNSUPPORTED_EDITORIAL_VERSION')
    if type(require_operational) is not bool:
        raise ValueError('INVALID_OPERATIONAL_REQUIREMENT')
    frame = parse_utterance(brief)
    interpretation = project_editorial_brief(frame)
    authority = classify_request_authority(user_message=brief, context_packet={}, ir_candidate={})
    route = build_route_decision(raw=brief)
    import copy
    pre = (copy.deepcopy(pre_reasoning_snapshot) if pre_reasoning_snapshot is not None else
           build_brody_pre_reasoning_snapshot(user_message=brief, language='fr', authority_snapshot=authority))
    shadow = run_cognition_shadow(text=brief)
    external = list(context_propositions)
    claims = []
    for index, item in enumerate(external):
        # Claims are inspected as evidence, never used as sentence material.
        claims.extend(extract_candidate_claims(str(item.get('text', '')),
                                              provider=str(item.get('origin', 'UNVERIFIED'))))
    context_diagnostic = synthesize_brody_native_claims(claims, user_message=brief, language='fr')
    candidates = (_operations(interpretation) if version=='V1' else
                  _operations(interpretation, version='V2'))
    operational_requested=require_operational or operational_brief is not None
    operational_qualification=None
    if operational_requested:
        from apps.obsidia_api.brody_operational_proposition_adapter import qualify_operational_brief
        if require_operational and operational_brief is None:
            from apps.obsidia_api.brody_operational_proposition_adapter import derive_contextual_operational_plan
            operational_qualification=derive_contextual_operational_plan(brief,interpretation,frame=frame)
            candidates=operational_qualification['native_propositions']
        else:
            operational_qualification=qualify_operational_brief(brief,interpretation,operational_brief)
            candidates=_operational_operations(interpretation,operational_qualification)
        if version=='V2':candidates=_v2_operations(interpretation,candidates)
    internal_requested=internal_observation is not None or internal_observation_reference is not None
    internal_verification=None
    if internal_requested:
        from apps.obsidia_api.brody_internal_observation_adapter import verify_internal_observation
        internal_verification=verify_internal_observation(internal_observation,internal_observation_reference,brief=brief)
        subject=interpretation.get('subject') or {}
        bound_subject=(interpretation.get('supported') is True and subject.get('actor')=='seuil'
                       and subject.get('predicate')=='modifier'
                       and any(a.get('head')=='résultat' for r in subject.get('relations',[]) for a in r['objects']))
        if not bound_subject and internal_verification['status']=='VERIFIED_INTERNAL_OBSERVATION':
            internal_verification={'status':'HOLD','reason':'OBSERVATION_SUBJECT_SCOPE_MISMATCH','validated_causal_proof':False}
        candidates=(_internal_observation_operations(internal_verification)
                    if internal_verification['status']=='VERIFIED_INTERNAL_OBSERVATION' else [])
    selected, plan = (_select_and_plan(candidates, interpretation['constraints']) if version=='V1' else
                      _select_and_plan(candidates, interpretation['constraints'], version='V2'))
    result = dict(schema=SCHEMA if version=='V1' else SCHEMA_V2, status='HOLD', editorial_intent=interpretation['editorial_intent'],
        subject=interpretation['subject'], audience=interpretation['audience'], platform=interpretation['platform'],
        constraints=interpretation['constraints'], candidate_propositions=candidates,
        selected_propositions=selected, editorial_plan=plan, draft=None,
        uncertainties=[{'kind': 'UNRESOLVED_SYMBOL', 'symbol': x} for x in pre.get('unknowns', [])],
        evidence_refs=[], provenance={'author': 'BRODY', 'source': source_ref(compose_native_editorial),
            'brief_sha256': digest(brief), 'model_calls': 0,
            'composition_origin': 'NATIVE_RELATION_SELECTION_AND_PLANNING'},
        interpretation=interpretation, grammar=asdict(frame), pre_reasoning=pre,
        b6_snapshot=shadow.get('context_packet', {}), router=route,
        excluded_context=[{'index': i, 'reason': 'NO_INDEPENDENT_DOCUMENTARY_QUALIFICATION',
                           'input_sha256': digest(p)} for i, p in enumerate(external)],
        limitations=['NO_DOCUMENTARY_CORROBORATION', 'BOUNDED_IA_TIME_SAVING_TOPIC',
                     'AUDIENCE_CONTEXTUALLY_INFERRED'],
        readonly=True, advisory_only=True, decision_authority='KX108_ONLY',
        memory_write=False, memory_status='MEMORY_WRITE_HOLD', emits_act=False,
        hold_reasons=[])
    if interpretation.get('topic_kind')=='SEMANTIC_RELATIONS':
        result['explanatory_context']=_explanatory_context(frame)
        result['limitations']=['NO_DOCUMENTARY_CORROBORATION','BOUNDED_NATIVE_ADVISORY_OPERATIONS',
                                'SOURCE_PERSPECTIVE_PRESERVED','NO_GENERAL_CAUSAL_EVIDENCE_PORT']
        if not any(p.get('role')=='example' for p in selected):
            result['limitations'].append('EXAMPLE_CONTENT_UNAVAILABLE')
        for r in interpretation['subject'].get('relations',[]) if interpretation.get('subject') else []:
            for a in r['objects']:
                if a['text'].split() and a['text'].split()[0].casefold() in {'son','sa','ses','leur','leurs'}:
                    result['uncertainties'].append({'kind':'POSSESSOR_UNRESOLVED','unit_id':r['unit_id'],
                        'source_span':a.get('source_span'),'resolution':'SOURCE_PERSPECTIVE_PRESERVED'})
        result['uncertainties'].extend({'kind':'EDITORIAL_CONTEXT_UNKNOWN','code':x}
            for x in interpretation.get('unknowns',[]) if x=='AUDIENCE_NOT_SPECIFIED')
    if operational_requested:
        result.update(operational_brief=copy.deepcopy(operational_brief),
                      operational_qualification=operational_qualification,require_operational=require_operational)
        if operational_brief is None:
            result['contextual_operational_plan']=copy.deepcopy(operational_qualification['planning'])
            result['limitations'].extend(['DERIVED_EXPLORATORY_PROCESS_PLAN_ONLY',
                'NO_OBSERVED_BUSINESS_RESULT','NO_EXECUTION_ORDER','GOAL_SUCCESS_NOT_ESTABLISHED'])
            result['uncertainties'].extend({'kind':'OPERATIONAL_PLANNING_UNKNOWN','code':x}
                for x in operational_qualification['planning']['uncertainties'])
        else:
            result['limitations'].extend(['EXPLICIT_OPERATIONAL_BRIEF_REQUIRED','NO_OBSERVED_BUSINESS_RESULT',
                                         'NO_AUTONOMOUS_TASK_DECOMPOSITION'])
        if operational_qualification['status']!='HYPOTHETICAL_PLAN_ADMITTED':
            result['hold_reasons'].append(operational_qualification['reason'])
        elif not candidates:
            result['hold_reasons'].append('OPERATIONAL_CONTENT_UNAVAILABLE')
        else:
            result['operational_dependencies']=copy.deepcopy(operational_qualification['dependencies'])
        if internal_requested:result['hold_reasons'].append('MIXED_OBSERVATION_AND_OPERATIONAL_ROUTES')
    if internal_requested:
        import copy
        result['internal_observation']=copy.deepcopy(internal_observation)
        result['internal_observation_verification']=internal_verification
        if internal_verification['status']!='VERIFIED_INTERNAL_OBSERVATION':
            result['hold_reasons'].append('INTERNAL_OBSERVATION_REFUSED')
        else:
            result['evidence_refs']=['internal-observation-sha256:'+internal_verification['observation_ref']]
    # Both canonical router and any upstream refusal must permit consultation.
    if route.get('gate_verdict') != 'ALLOW' or route.get('fail_closed_hold') is not False:
        result['hold_reasons'].append('CANONICAL_ROUTER_REFUSAL')
    if gate_snapshot is not None and (gate_snapshot.get('gate_verdict') != 'ALLOW' or
                                      gate_snapshot.get('decision_authority') != 'KX108_ONLY' or
                                      gate_snapshot.get('fail_closed_hold') is not False):
        result['hold_reasons'].append('UPSTREAM_REFUSAL_OR_AUTHORITY_UNKNOWN')
    if authority.get('request_type') != 'PURE_RESPONSE':
        result['hold_reasons'].append('NON_CONSULTATIVE_REQUEST')
    if not interpretation['supported']:
        result['hold_reasons'].append('BRIEF_AMBIGUOUS_OR_UNSUPPORTED')
    if (pre.get('schema') != 'BRODY_PRE_REASONING_SNAPSHOT_V1' or
            pre.get('readonly') is not True or pre.get('decision_authority') != 'KX108_ONLY'):
        result['hold_reasons'].append('PRE_REASONING_BOUNDARY_INVALID')
    import re,unicodedata
    def folded(text):
        return ''.join(c for c in unicodedata.normalize('NFKD',text.lower()) if not unicodedata.combining(c))
    dependency_text=' '.join(a.text for u in frame.units if u.lemma in {'utiliser','gagner'} for a in u.objects)
    if interpretation.get('topic_kind')=='SEMANTIC_RELATIONS':
        semantic_relations=interpretation['subject']['relations'] if interpretation.get('subject') else []
        dependency_text=' '.join(a['text'] for r in semantic_relations for a in r['objects'])
        dependency_text+=' '+' '.join(r['subject'] or '' for r in semantic_relations)
    for marker in frame.missing:
        span=re.match(r'unanalyzed_predicative_content:(\d+)-(\d+)',marker)
        if span:
            dependency_text+=' '+brief[int(span[1]):int(span[2])]
            result['hold_reasons'].append('UNANALYZED_ESSENTIAL_CONTENT')
            result['uncertainties'].append({'kind':'IR_UNANALYZED_CONTENT','source':marker})
    dependency_text+=' '+' '.join(r['value'] for r in editorial_dependency_footprint(result))
    essential=[x for x in pre.get('unknowns',[]) if re.search(r'(?<![\w])'+re.escape(folded(x))+r'(?![\w])',folded(dependency_text))]
    result['essential_unresolved_symbols']=essential
    if essential:
        result['hold_reasons'].append('ESSENTIAL_UNRESOLVED_DEPENDENCY')
    if pre['reasoning_directive'].get('contradictions') or frame.contradictions:
        result['hold_reasons'].append('PRE_REASONING_CONTRADICTIONS')
    if context_diagnostic['has_contradictions']:
        result['hold_reasons'].append('CONTRADICTORY_CONTEXT')
    if not selected or not plan:
        result['hold_reasons'].append('NO_JUSTIFIED_PLAN')
        if interpretation.get('topic_kind')=='SEMANTIC_RELATIONS':
            result['hold_reasons'].append('NO_NATIVE_OPERATIONS_FOR_SUBJECT')
            if interpretation['constraints'].get('requires_explanation'):
                result['hold_reasons'].append('CAUSAL_EXPLANATION_UNAVAILABLE')
    if pre.get('pre_reasoning_calibration', {}).get('lexical_source_status') != 'CALIBRATED':
        result['hold_reasons'].append('LEXICAL_SOURCE_UNAVAILABLE')
    result['projections'] = {
        'audience': project_audience('editorial', brief, preferred_audience='general').to_dict(),
        'format': project_format('editorial', 'general').to_dict(),
        'basis': 'STYLE_ONLY_NOT_SUBJECT_INTERPRETATION'}
    if result['hold_reasons']:
        return result
    if internal_requested:
        rendered=realize_brody_editorial_plan(selected,plan,version=version,observation_verification=internal_verification)
    else:
        rendered = (realize_brody_editorial_plan(selected, plan) if version=='V1' else
                    realize_brody_editorial_plan(selected, plan, version='V2'))
    result['realization'] = rendered
    if rendered['status'] != 'REALIZED':
        result['hold_reasons'].append('NATIVE_REALIZATION_INCOMPLETE')
        return result
    # Realized conditions/limits complete the structural footprint. This does
    # not resolve any target; it prevents a new native phrase using one.
    essential=[x for x in pre.get('unknowns',[]) if any(
        _dependency_occurrences(row['value'],x) for row in editorial_dependency_footprint(result))]
    result['essential_unresolved_symbols']=essential
    if essential:
        result['hold_reasons'].append('ESSENTIAL_UNRESOLVED_DEPENDENCY')
        return result
    calibrated = calibrate_pre_response(candidate_response=rendered['text'],
        reasoning_directive=pre['reasoning_directive'],
        pre_reasoning_calibration=pre['pre_reasoning_calibration'], language='fr')
    result['c275'] = calibrated
    if calibrated['calibration_required']:
        result['hold_reasons'].append('C275_REQUIRES_CALIBRATION')
        return result
    # No unknown is deleted/resolved here. The draft contains hypothetical
    # actions only and makes no assertion about unknown labels such as Ardennes.
    result['draft'] = {'text': rendered['text'], 'author': 'BRODY',
        'status': 'CONSULTATIVE_DRAFT', 'factual_claims': [],
        'proposition_ids': rendered['proposition_ids'], 'sha256': digest(rendered['text'])}
    if internal_requested:
        result['draft']['kind']='INTERNAL_OBSERVATION_EXPLANATION'
        result.update(human_review_required=True,publication_permitted=False)
        result['provenance']['observation_ref']=internal_verification['observation_ref']
    result['status'] = 'DRAFT_AVAILABLE'
    result['provenance']['components'] = [source_ref(f) for f in (
        parse_utterance, project_editorial_brief, _operations, _select_and_plan,
        realize_brody_editorial_plan, calibrate_pre_response)]
    if interpretation.get('topic_kind')=='SEMANTIC_RELATIONS':
        result['provenance']['components'].extend(source_ref(f) for f in (_semantic_operations,))
    if operational_requested:
        from apps.obsidia_api.brody_operational_proposition_adapter import qualify_operational_brief
        if operational_brief is None:
            from apps.obsidia_api.brody_operational_proposition_adapter import derive_contextual_operational_plan
            result['provenance']['components'].append(source_ref(derive_contextual_operational_plan))
        else:
            result['provenance']['components'].extend(source_ref(f) for f in (_operational_operations,qualify_operational_brief))
    if internal_requested:
        result['provenance']['components'].extend(source_ref(f) for f in (_internal_observation_operations,_select_internal_observation_plan))
    if version=='V2':
        result.update(editorial_version='V2', human_review_required=True, publication_permitted=False)
        result['provenance']['components'].extend(source_ref(f) for f in (_v2_operations, _v2_select_and_plan))
    return result


def validate_native_editorial_artifact(result, *, brief, pre_reasoning_snapshot=None, internal_observation_reference=None, require_operational=False):
    """Recompute the offline capability from its brief and compare lineage.

    Recomputing also checks unchanged code hashes, gate decisions, relation
    realization and C275. It does not authenticate arbitrary supplied facts or
    create a sovereign receipt. No publication is authorized by this function.
    """
    if type(require_operational) is not bool:
        return False
    if require_operational and (not isinstance(result,dict) or result.get('require_operational') is not True
            or not isinstance(result.get('operational_qualification'),dict)
            or result['operational_qualification'].get('status')!='HYPOTHETICAL_PLAN_ADMITTED'):
        return False
    if not isinstance(result, dict) or result.get('schema') not in {SCHEMA, SCHEMA_V2}:
        return False
    if result.get('excluded_context'):
        # The external claims were excluded; validate lineage without trusting
        # them. A contradiction HOLD never has a draft to validate.
        pass
    version = 'V2' if result['schema']==SCHEMA_V2 else 'V1'
    fresh = compose_native_editorial(brief, pre_reasoning_snapshot=pre_reasoning_snapshot, version=version,
        **({'operational_brief':result.get('operational_brief'),'require_operational':result.get('require_operational')}
           if 'operational_qualification' in result else {}),
        **({'internal_observation':result['internal_observation'],
            'internal_observation_reference':internal_observation_reference} if 'internal_observation' in result else {}))
    if fresh['status'] != 'DRAFT_AVAILABLE' or result.get('status') != 'DRAFT_AVAILABLE':
        return False
    required = ('editorial_intent', 'subject', 'audience', 'platform', 'constraints',
                'candidate_propositions', 'selected_propositions', 'editorial_plan', 'pre_reasoning', 'c275',
                'uncertainties', 'evidence_refs', 'draft', 'provenance', 'realization',
                'readonly', 'advisory_only', 'decision_authority', 'memory_write',
                'memory_status', 'emits_act', 'hold_reasons', 'essential_unresolved_symbols')
    if 'operational_qualification' in fresh:
        required+=('operational_brief','operational_qualification','operational_dependencies','require_operational','limitations')
    if 'contextual_operational_plan' in fresh:
        required+=('contextual_operational_plan',)
    if 'internal_observation' in fresh:
        required += ('internal_observation','internal_observation_verification','human_review_required','publication_permitted')
    if fresh.get('interpretation',{}).get('topic_kind')=='SEMANTIC_RELATIONS':
        required += ('explanatory_context',)
    if version=='V2':
        required += ('editorial_version','human_review_required','publication_permitted')
    return all(digest(result.get(k)) == digest(fresh.get(k)) for k in required)


def recognize_native_editorial_request(brief):
    """Recognize requested TEXT production, never memory/action writing.

    Uses existing IR objects and canonical request authority. Incomplete text
    briefs may be recognized, but only composition can admit a full plan.
    """
    from app.semantic.lattice.french_grammar import parse_utterance,project_editorial_brief
    from apps.obsidia_api.brody_rights_authority_matrix import classify_request_authority
    frame=parse_utterance(brief)
    projected=project_editorial_brief(frame)
    if projected.get('editorial_intent')!='consultative_draft':
        return None
    authority=classify_request_authority(user_message=brief,context_packet={},ir_candidate={})
    if authority.get('request_type')!='PURE_RESPONSE':
        return None
    text_objects={'publication','brouillon','article','texte','post'}
    explicit=projected.get('platform') is not None or any(
        text_objects.intersection(a.head.split()) for u in frame.units if u.predicate=='WRITE' for a in u.objects)
    return projected if explicit else None


def _semantic_operations(interpretation):
    """Select advisory operators by IR links; never import definitions or prose.

    Only operational briefs with an understood task and a goal/requirement have
    coverage here. Expository subject matter needs qualified content, not filler.
    """
    if not interpretation['supported']:
        return []
    if interpretation['constraints'].get('requires_explanation'):
        # Advisory actions do not supply the missing causal explanation.
        return []
    subject=interpretation['subject'];relations=subject.get('relations',[])
    if any(r.get('source_class') is not None or r.get('epistemic') in {'REPORTED','BELIEVED','QUOTED'} for r in relations):
        return []
    if any(r['polarity']=='negative' and r['unit_id'] not in interpretation['constraints']['negative_relation_ids'] for r in relations):
        return []
    task=next((r for r in relations if r['lemma'] in {'utiliser','construire'}
               and r['polarity']=='positive' and r['objects']),None)
    if task is None or task['unit_id']!=subject.get('main_unit_id'):
        return []
    goal=next((r for r in relations if r['unit_id']!=task['unit_id'] and r['polarity']=='positive'
               and r['objects'] and ((task['lemma']=='utiliser' and r.get('role')=='PURPOSE' and (r.get('purpose_host')==task['unit_id'] or r['embedded_under']==task['embedded_under']) and r['subject'] in {None,task['subject']})
                                     or (task['lemma']=='construire' and r['lemma']=='demander' and r['subject'] in {a['head'] for a in task['objects']}))),None)
    if goal is None:
        return []
    def arguments(r):
        args=[]
        for a in r['objects']:
            value=a['text']
            if a.get('reference')=='RESOLVED_INTRA':
                antecedents=[obj for rel in relations if rel['unit_id']==a.get('antecedent_unit')
                    for obj in rel['objects'] if obj['head']==a.get('antecedent')]
                if len(antecedents)==1:value=antecedents[0]['text']
            args.append(value)
        return ', '.join(args[:-1])+' et '+args[-1] if len(args)>1 else ''.join(args)
    task_expr=task['lemma']+' '+arguments(task)
    goal_expr=goal['lemma']+' '+arguments(goal)
    actor='Une '+task['subject'] if task['subject'] and 'entreprise' in task['subject'] else 'La démarche'
    intro_obj=(arguments(task)+' pour '+goal_expr) if task['lemma']=='utiliser' else ('à '+task_expr)
    intro_verb=task['lemma'] if task['lemma']=='utiliser' else 'viser'
    specs=[('bound','introduction',actor,intro_verb,intro_obj,[task['unit_id'],goal['unit_id']]),
           ('choose','development',actor,'examiner',arguments(goal),[goal['unit_id']]),
           ('verify','development',actor,'vérifier','les limites de cet essai',[task['unit_id']]),
           # An object/goal alone does not justify an operational example.
           # Keep the limitation rather than relabel the same content.
           ('evaluate','conclusion',actor,'comparer','les résultats de cet essai avec l’objectif retenu',[task['unit_id'],goal['unit_id']])]
    result=[]
    origin={'kind':'BRODY_ADVISORY_OPERATOR',**source_ref(_operations)}
    for key,role,subj,verb,obj,ids in specs:
        result.append(dict(id=key,role=role,relevance=80,origin=dict(origin),scope=subject,
            factual_status='PROPOSED_ACTION',epistemic_status='HYPOTHETICAL_NOT_VERIFIED',
            relation=dict(subject=subj,verb_lemma=verb,obj=obj,mood='conditional'),evidence_refs=[],
            derived_from={'subject_unit_ids':ids,'kind':'BRIEF_RELATIONS_AND_ADVISORY_CONTROL'},
            semantic_source=source_ref(_semantic_operations)))
    for constraint in relations:
        if constraint['polarity']!='negative' or not constraint['objects']:
            continue
        result.append(dict(id='constraint_'+constraint['unit_id'],role='development',relevance=90,
            origin=dict(origin),scope=subject,factual_status='PROPOSED_ACTION',
            epistemic_status='HYPOTHETICAL_NOT_VERIFIED',
            relation=dict(subject=actor,verb_lemma='viser',obj='à ne pas '+constraint['lemma']+' '+arguments(constraint),
                          mood='conditional'),evidence_refs=[],
            derived_from={'subject_unit_ids':[constraint['unit_id']],'kind':'EXPLICIT_NEGATIVE_CONSTRAINT'},
            semantic_source=source_ref(_semantic_operations)))
    return result


def _explanatory_context(frame):
    """Reuse typed IR flows; a linguistic cause is not a verified cause.

    No current documentary port qualifies general causal truth. In particular,
    lexical B8 attestations cannot be repurposed as causal evidence.
    """
    from app.semantic.lattice.language_flow_projection import project_causal_flows
    flows=[f.to_dict() for f in project_causal_flows(frame)]
    return {'status':('CONTRADICTORY' if frame.contradictions else
                      'LINGUISTIC_RELATIONS_UNQUALIFIED' if flows else 'NO_CAUSAL_RELATION'),
            'relations':flows,'causal_relations_grounded':False,
            'qualification_status':'NO_GENERAL_CAUSAL_EVIDENCE_PORT',
            'source':source_ref(project_causal_flows),'decision_authority':'KX108_ONLY',
            'memory_write':False}


def _internal_observation_operations(verified):
    """Native relation selection from verified observation fields, no prose input."""
    if verified.get('status')!='VERIFIED_INTERNAL_OBSERVATION' or verified.get('validated_causal_proof') is not False:
        return []
    specs=[('conditions','observation_conditions','Les données','avoir',
            'un âge de '+str(verified['age_seconds'])+' secondes','pl',['age_seconds','clock']),
           ('initial','observation_comparison','Le composant avec un seuil de '+str(verified['thresholds'][0])+' secondes',
            'retourner',verified['software_results'][0],'sg',['thresholds.0','software_results.0']),
           ('modified','observation_comparison','Le composant avec un seuil de '+str(verified['thresholds'][1])+' secondes',
            'retourner',verified['software_results'][1],'sg',['thresholds.1','software_results.1']),
           ('limit','observation_scope','Cette observation','porter',
            'uniquement sur ces deux exécutions de la version vérifiée','sg',['relation.scope','provenance.source'])]
    return [dict(id=key,role=role,relevance=100,
        origin={'kind':'BRODY_INTERNAL_OBSERVATION',**source_ref(_internal_observation_operations)},
        scope=verified['relation']['scope'],factual_status='OBSERVED_DEPENDENCY',
        epistemic_status='LOCAL_SOFTWARE_OBSERVATION_NOT_WORLD_PROOF',
        observation_ref=verified['observation_ref'],evidence_refs=[verified['observation_ref']],
        derived_from={'fields':fields,'provenance':verified['provenance']},
        relation=dict(subject=subject,verb_lemma=verb,obj=obj,mood='indicative',person='3',number=number))
        for key,role,subject,verb,obj,number,fields in specs]


def _select_internal_observation_plan(candidates):
    roles=('observation_conditions','observation_comparison','observation_scope')
    if [p['id'] for p in candidates]!=['conditions','initial','modified','limit']:
        return [],[]
    plan=[{'role':role,'proposition_ids':[p['id'] for p in candidates if p['role']==role],
           'basis':'VERIFIED_TWO_RUN_OBSERVATION_ONLY'} for role in roles]
    return list(candidates),plan


def _operational_operations(interpretation, qualification):
    """Map an admitted explicit hypothetical chain into the EXISTING plan port.

    Content is neither inferred from a topic keyword nor factual knowledge.
    The adapter, native selector and realizer retain their respective roles.
    """
    import copy
    if qualification.get('status')!='HYPOTHETICAL_PLAN_ADMITTED':return []
    base=_semantic_operations(interpretation)
    bound=next((p for p in base if p['id']=='bound'),None)
    if bound is None:return []
    bound=copy.deepcopy(bound)
    source=source_ref(_operational_operations)
    bound['semantic_source']=source
    bound['relevance']=99
    bound['operational_basis']='BRIEF_GOAL_NOT_FACTUAL_ASSERTION'
    result=[bound]
    criterion=qualification['criterion']['object']
    for p in qualification['propositions']:
        obj=p['object']
        if p['stage']=='ACTION' and p['rank']>0:obj+=' sans données privées'
        if p['stage']=='VERIFICATION':obj+=' avant toute utilisation'
        if p['stage']=='DECISION':
            obj+=' avec le critère proposé pour poursuivre l’essai en cas de conformité ou le modifier dans le cas contraire'
        result.append(dict(id='evaluate' if p['stage']=='DECISION' else 'op_'+p['step_id'],
            role='conclusion' if p['stage']=='DECISION' else 'development',
            relevance=95-p['rank'],origin={'kind':'BRODY_ADVISORY_OPERATOR',**source},
            scope=copy.deepcopy(interpretation['subject']),factual_status='PROPOSED_ACTION',
            epistemic_status='HYPOTHETICAL_NOT_VERIFIED',evidence_refs=[],
            relation=dict(subject=p['actor'],verb_lemma=p['action'],obj=obj,mood='conditional'),
            semantic_source=source,operational_proposition=copy.deepcopy(p),
            derived_from={'subject_unit_ids':list(interpretation['subject']['unit_ids']),
                          'kind':'EXPLICIT_HYPOTHETICAL_OPERATIONAL_BRIEF',
                          'step_sha256':p['provenance']['step_sha256'],
                          'constraint_fields':['constraints','decision_rule'],
                          'realization_policy':source}))
    return result


def _dependency_fold(text):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if not unicodedata.combining(c))


def _dependency_occurrences(text, target):
    """Return original offsets, including when source accents are decomposed."""
    import re
    folded=[];offsets=[]
    for index,char in enumerate(text):
        for unit in _dependency_fold(char):folded.append(unit);offsets.append(index)
    needle=_dependency_fold(target)
    if not needle:return []
    return [(offsets[m.start()],offsets[m.end()-1]+1) for m in re.finditer(
        r'(?<!\w)'+re.escape(needle)+r'(?!\w)',''.join(folded))]


def editorial_dependency_footprint(result, *, include_source_context=False):
    """Semantic and realized content only; never flatten audit unknown lists.

    All string leaves of the actual subject, selected relations, operational
    content, constraints and realization are conservative dependencies. Source
    hashes, diagnostic alternatives and provenance labels are not assertions.
    """
    rows=[]
    def collect(value,path,owner):
        if isinstance(value,str):
            rows.append({'path':path,'value':value,'used_by':owner})
        elif isinstance(value,dict):
            for key,item in value.items():collect(item,path+'.'+str(key),owner)
        elif isinstance(value,(list,tuple)):
            for i,item in enumerate(value):collect(item,path+'['+str(i)+']',owner)
    # Scope descriptors retain the source context; only IR relations actually
    # linked by selected propositions are consumed semantic dependencies.
    # In particular, the bounded IA baseline does not use every source actor
    # qualifier in its generic native actor. Keep it as context, not an assertion.
    subject=result.get('subject') or {}
    consumed={uid for p in result.get('selected_propositions',[])
        for uid in p.get('derived_from',{}).get('subject_unit_ids',[])}
    for i,relation in enumerate(subject.get('relations',[])):
        if relation.get('unit_id') in consumed:
            collect(relation,'subject.relations['+str(i)+']','SELECTED_IR_RELATION')
    if include_source_context:
        collect(subject,'source_context.subject','SOURCE_CONTEXT_NOT_ASSERTION')
    collect(result.get('constraints'),'constraints','BRIEF_CONSTRAINTS')
    for p in result.get('selected_propositions',[]):
        owner=p.get('id','UNIDENTIFIED_PROPOSITION')
        collect(p.get('relation'),'selected.'+owner+'.relation',owner)
        if isinstance(p.get('operational_proposition'),dict):
            op=p['operational_proposition']
            for key in ('actor','action','object','constraints','observation_criterion','verification'):
                collect(op.get(key),'selected.'+owner+'.operational.'+key,owner)
        for key in ('conditions','limits','cause','consequence','modality','polarity'):
            collect(p.get(key),'selected.'+owner+'.'+key,owner)
    collect((result.get('draft') or {}).get('text'),'draft.text','REALIZED_DRAFT')
    for key in ('text','sentences','realizations'):
        collect(result.get('realization',{}).get(key),'realization.'+key,'NATIVE_REALIZATION')
    return rows


def map_editorial_resolution_dependencies(result, *, brief, pre_reasoning_snapshot,
                                         internal_observation_reference=None):
    """Readonly assertion-dependency mapping, NEVER a C273 resolution receipt.

    Only a fully revalidated native artifact may use this narrow interface.
    A symbol not used is still unresolved. Unknown unclassified source uses
    fail closed; no generic proper-name exemption exists.
    """
    out={'schema':'BRODY_EDITORIAL_DEPENDENCY_MAPPING_V1','targets':[],
         'resolved_targets':[],'can_expose_nondependent_draft':False,
         'required_unresolved_dependencies':[],'refusal_reasons':[],
         'readonly':True,'decision_authority':'KX108_ONLY','allowed_to_decide':False,
         'allowed_to_act':False,'memory_write':False,'verified_fact':False}
    if not isinstance(result,dict) or not isinstance(pre_reasoning_snapshot,dict) or not isinstance(brief,str):
        out['refusal_reasons']=['DEPENDENCY_INPUT_INVALID'];return out
    if any(not isinstance(result.get(k),list) or not all(isinstance(p,dict) for p in result[k])
           for k in ('selected_propositions','candidate_propositions')):
        out['refusal_reasons']=['DEPENDENCY_SURFACE_INVALID'];return out
    pre=pre_reasoning_snapshot;directive=pre.get('reasoning_directive',{})
    targets=directive.get('resolution_targets') if isinstance(directive,dict) else None
    if (not isinstance(targets,list) or len(targets)>128 or not all(isinstance(t,str) and 0<len(t)<=128 for t in targets)):
        out['refusal_reasons']=['TARGET_CONTRACT_INVALID'];return out
    from app.semantic.lattice.french_grammar import parse_utterance,project_editorial_brief
    frame=parse_utterance(brief);projection=project_editorial_brief(frame)
    footprint=editorial_dependency_footprint(result)
    source_context=[r for r in editorial_dependency_footprint(result,include_source_context=True)
        if r['used_by']=='SOURCE_CONTEXT_NOT_ASSERTION']
    subject_units=set((projection.get('subject') or {}).get('unit_ids',[]))
    request_units=[u for u in frame.units if u.role=='REQUEST' and u.pragmatic=='REQUESTED'
        and u.predicate_class=='text_production' and u.id not in subject_units and u.polarity=='positive']
    qualification=pre.get('unknown_qualification',{})
    divergences=pre.get('pre_reasoning_calibration',{}).get('divergences',[])
    for index,target in enumerate(targets):
        # Link a request inflection to its existing SENS lemma: a different
        # inflection in selected content is still the SAME required lexeme.
        # No stemming rule or corpus mutation is introduced here.
        request_lemmas={_dependency_fold(u.lemma) for u in request_units
            if isinstance(u.lemma,str) and u.lemma and _dependency_occurrences(u.surface,target)}
        matches=[r for r in footprint if _dependency_occurrences(r['value'],target)
            or (r['path'].rsplit('.',1)[-1] in {'verb_lemma','action','predicate','lemma'}
                and _dependency_fold(r['value']) in request_lemmas)]
        alternatives=[p.get('id') for p in result.get('candidate_propositions',[])
            if p.get('id') not in {s.get('id') for s in result.get('selected_propositions',[])}
            and any(_dependency_occurrences(str(value),target) for value in p.get('relation',{}).values())]
        row={'target':target,'canonical_status':'UNRESOLVED',
             'target_ref':'reasoning_directive.resolution_targets['+str(index)+']',
             'origins':[d for d in divergences if isinstance(d,dict) and d.get('token')==target],
             'used_by':sorted({m['used_by'] for m in matches}),
             'dependency_paths':[m['path'] for m in matches],
             'candidate_references':alternatives,
             'context_references':[r['path'] for r in source_context if _dependency_occurrences(r['value'],target)],
             'source_occurrences':_dependency_occurrences(brief,target),
             'status':'UNMAPPED_UNRESOLVED','framing_evidence':[]}
        if matches:
            row['status']='REQUIRED_UNRESOLVED'
            out['required_unresolved_dependencies'].append(target)
        elif alternatives:row['status']='ALTERNATIVE_NOT_SELECTED'
        else:
            import re
            # Multiword or non-alignable symbols do not acquire an exemption.
            if re.fullmatch(r'\w+',target) and row['source_occurrences'] and len(request_lemmas)<=1:
                for start,end in row['source_occurrences']:
                    evidence=None
                    for unit in request_units:
                        if unit.span and unit.span[0]<=start and end<=unit.span[1] and _dependency_fold(unit.surface)==_dependency_fold(target):
                            evidence={'kind':'REQUEST_FRAMING_UNUSED','unit_id':unit.id,'span':list(unit.span)};break
                        if (projection.get('platform')=='linkedin' and result.get('platform')=='linkedin'
                                and _dependency_fold(target)=='linkedin'):
                            for arg in unit.objects:
                                if arg.span and arg.span[0]<=start and end<=arg.span[1]:
                                    evidence={'kind':'PLATFORM_FRAMING_UNUSED','unit_id':unit.id,'span':list(arg.span)};break
                    if evidence is None:break
                    row['framing_evidence'].append(evidence)
                if len(row['framing_evidence'])==len(row['source_occurrences']):
                    kinds={e['kind'] for e in row['framing_evidence']}
                    if len(kinds)==1:row['status']=next(iter(kinds))
        out['targets'].append(row)
    if any(r['status'] not in {'REQUEST_FRAMING_UNUSED','PLATFORM_FRAMING_UNUSED'} for r in out['targets']):
        out['refusal_reasons'].append('UNRESOLVED_CONTENT_OR_UNMAPPED_DEPENDENCY')
    if (pre.get('schema')!='BRODY_PRE_REASONING_SNAPSHOT_V1' or pre.get('readonly') is not True
            or pre.get('decision_authority')!='KX108_ONLY' or pre.get('user_message')!=brief
            or pre.get('unknowns')!=targets or result.get('pre_reasoning')!=pre):
        out['refusal_reasons'].append('PRE_REASONING_BINDING_INVALID')
    if not isinstance(qualification,dict) or any(qualification.get(k)!=[] for k in ('conceptual_unknowns','factual_unknowns')):
        out['refusal_reasons'].append('CONCEPTUAL_OR_FACTUAL_DEBT_OR_UNAVAILABLE_QUALIFICATION')
    if (directive.get('schema')!='BRODY_REASONING_DIRECTIVE_V1'
            or directive.get('assertion_policy')!=('DO_NOT_ASSERT_UNRESOLVED_SYMBOL_AS_KNOWN' if targets else 'NORMAL_ASSERTION_WITH_EVIDENCE')
            or any(pre.get(k) is not False for k in ('memory_write','canonical_write','emits_act','allowed_to_act','allowed_to_decide'))
            or not isinstance(qualification,dict)
            or qualification.get('decision_authority')!='KX108_ONLY' or qualification.get('readonly') is not True):
        out['refusal_reasons'].append('NONCANONICAL_ASSERTION_OR_AUTHORITY_BOUNDARY')
    if any(directive.get(k)!=[] for k in ('contradictions','risk_flags')):
        out['refusal_reasons'].append('CONTRADICTION_OR_RISK_OR_MISSING_DIAGNOSTIC')
    c275=result.get('c275')
    if (not isinstance(c275,dict) or c275.get('schema')!='BRODY_PRE_RESPONSE_CALIBRATION_V1'
            or c275.get('calibration_required') is not False
            or c275.get('response_readiness') not in {'READY','READY_WITH_UNCERTAINTY'}
            or any(c275.get(k)!=[] for k in ('unresolved_mentions','contradictions','risk_flags','calibration_flags'))
            or c275.get('unresolved_symbols')!=targets):
        out['refusal_reasons'].append('C275_NOT_EXPLICITLY_READY')
    try:
        valid=validate_native_editorial_artifact(result,brief=brief,pre_reasoning_snapshot=pre,
            internal_observation_reference=internal_observation_reference,
            require_operational=result.get('require_operational',False))
    except (ValueError,TypeError,KeyError,AttributeError):valid=False
    if not valid:out['refusal_reasons'].append('NATIVE_LINEAGE_INVALID')
    out['provenance']={'source':source_ref(map_editorial_resolution_dependencies),
        'pre_reasoning_sha256':digest(pre),'selected_sha256':digest(result.get('selected_propositions')),
        'footprint_sha256':digest(footprint),'scope':'THIS_ARTIFACT_ONLY_NOT_SYMBOL_RESOLUTION'}
    out['can_expose_nondependent_draft']=not out['refusal_reasons']
    return out



def compose_native_observable_exploration(brief, *, version='V1', context=None, gate_snapshot=None):
    """Explicit offline consultative port. Existing editorial defaults unchanged.

    The base composer must pass every existing guard; its prose is not reused.
    The resulting exploration is deliberately not an editorial POST artifact.
    """
    from apps.obsidia_api.brody_operational_proposition_adapter import explore_observable_dimensions,derive_contextual_operational_plan
    from apps.obsidia_api.brody_true_voice_adapter import realize_observable_exploration
    from app.semantic.lattice.french_grammar import parse_utterance,project_editorial_brief
    exploration=explore_observable_dimensions(brief,context=context,gate_snapshot=gate_snapshot)
    out={'schema':'BRODY_NATIVE_OBSERVABLE_EXPLORATION_V1','version':version,'status':'HOLD',
         'text':'','sentences':[],'author':'BRODY','model_calls':0,'exploration':exploration,
         'human_review_required':True,'publication_permitted':False,'readonly':True,
         'decision_authority':'KX108_ONLY','memory_write':False,'memory_status':'MEMORY_WRITE_HOLD',
         'execution_authorized':False,'hold_reasons':[]}
    if version not in {'V1','V2'}:
        out['hold_reasons'].append('UNSUPPORTED_EXPLORATORY_VERSION');return out
    if exploration['status']!='EXPLORATORY_AXES_AVAILABLE':
        out['hold_reasons'].append(exploration['reason']);return out
    raw_question=exploration.get('source_scope')=='PURE_CONSULTATIVE_QUESTION'
    if raw_question:
        guard=_canonical_consultative_exploration_guard(brief,gate_snapshot=gate_snapshot)
        out['base_guard']=guard
        if guard['hold_reasons']:
            out['hold_reasons'].extend(guard['hold_reasons']);return out
        pre=guard['pre_reasoning']
    else:
        base=compose_native_editorial(brief,version=version,gate_snapshot=gate_snapshot)
        pre=base['pre_reasoning']
        out['base_guard']={'status':base['status'],'hold_reasons':base['hold_reasons'],
        # Native Reverse OS tuples cross the explicit JSON boundary as arrays.
        # No incoming packet is normalized by the strict validator.
        'pre_reasoning':json.loads(json.dumps(base['pre_reasoning'],allow_nan=False)),
        'essential_unresolved_symbols':base['essential_unresolved_symbols'],
        'router':{k:base['router'].get(k) for k in ['router_status','gate_verdict','fail_closed_hold','decision_authority','route_decision_hash']}}
    frame=parse_utterance(brief)
    qualification=derive_contextual_operational_plan(brief,project_editorial_brief(frame),frame=frame)
    out['operational_plan_status']=qualification['status']
    out['operational_plan']=qualification['planning']
    if not raw_question and base['status']!='DRAFT_AVAILABLE':
        out['hold_reasons'].extend(['EDITORIAL_GUARDS_HOLD',*base['hold_reasons']]);return out
    native=realize_observable_exploration(brief,exploration,version=version,context=context,gate_snapshot=gate_snapshot)
    if native['status']!='CONSULTATIVE_EXPLORATION_REALIZED':
        out['hold_reasons'].append(native['reason']);return out
    from brody.cognition.pre_response_calibrator import calibrate_pre_response
    c275=calibrate_pre_response(candidate_response=native['text'],reasoning_directive=pre['reasoning_directive'],
        pre_reasoning_calibration=pre['pre_reasoning_calibration'],language='fr')
    out['c275']=c275
    if (c275.get('status')!='C275_PRE_RESPONSE_CALIBRATION_PASS'
            or c275.get('calibration_required') is not False):
        out['hold_reasons'].append('C275_REQUIRES_CALIBRATION');return out
    out.update(status='CONSULTATIVE_EXPLORATION_AVAILABLE',text=native['text'],sentences=native['sentences'],
        provenance={'source':source_ref(compose_native_observable_exploration),
            'brief_sha256':digest(brief),'exploration_sha256':digest(exploration),
            'components':[source_ref(f) for f in [explore_observable_dimensions,realize_observable_exploration]],
            'purpose':'SOURCE_QUESTIONS_NOT_AN_OPERATIONAL_PLAN_OR_MEASUREMENT'})
    return out


def validate_native_observable_exploration(brief, packet, *, context=None, gate_snapshot=None):
    from apps.obsidia_api.brody_operational_proposition_adapter import _canonical_json_value
    if type(packet) is not dict or not _canonical_json_value(packet):return False
    try:
        fresh=compose_native_observable_exploration(brief,version=packet.get('version'),context=context,gate_snapshot=gate_snapshot)
        return fresh['status']=='CONSULTATIVE_EXPLORATION_AVAILABLE' and digest(packet)==digest(fresh)
    except (ValueError,TypeError,KeyError,OverflowError):return False



def _canonical_consultative_exploration_guard(brief, *, gate_snapshot=None):
    """Fail-closed consumer of existing authorities for a pure source question.

    This grants no editorial admission and creates no new decision authority.
    Every directive, calibration and uncertainty must remain canonical.
    """
    from scripts.obsidia_gateway_route_decision_v0 import build_route_decision
    from apps.obsidia_api.brody_rights_authority_matrix import classify_request_authority
    from apps.obsidia_api.brody_pre_reasoning_adapter import build_brody_pre_reasoning_snapshot
    authority=classify_request_authority(user_message=brief,context_packet={},ir_candidate={})
    route=build_route_decision(raw=brief)
    pre=build_brody_pre_reasoning_snapshot(user_message=brief,language='fr',authority_snapshot=authority)
    out={'kind':'PURE_CONSULTATIVE_CANONICAL_GUARD','hold_reasons':[],
        'authority':authority,'router':{k:route.get(k) for k in ['router_status','gate_verdict',
            'fail_closed_hold','decision_authority','route_decision_hash']},
        'pre_reasoning':json.loads(json.dumps(pre,allow_nan=False))}
    holds=out['hold_reasons']
    if (route.get('gate_verdict')!='ALLOW' or route.get('fail_closed_hold') is not False
            or route.get('decision_authority')!='KX108_ONLY'):holds.append('CANONICAL_ROUTER_REFUSAL')
    if gate_snapshot is not None and (gate_snapshot.get('gate_verdict')!='ALLOW'
            or gate_snapshot.get('fail_closed_hold') is not False or gate_snapshot.get('decision_authority')!='KX108_ONLY'):
        holds.append('UPSTREAM_REFUSAL_OR_AUTHORITY_UNKNOWN')
    if authority.get('request_type')!='PURE_RESPONSE':holds.append('NON_CONSULTATIVE_REQUEST')
    directive=pre.get('reasoning_directive',{});calibration=pre.get('pre_reasoning_calibration',{})
    false_flags=('allowed_to_decide','allowed_to_act','emits_act','emits_verdict','memory_write',
                 'canonical_write','kernel_mutation','x108_mutation')
    for item,schema,status in [(pre,'BRODY_PRE_REASONING_SNAPSHOT_V1','BRODY_PRE_REASONING_PASS'),
         (directive,'BRODY_REASONING_DIRECTIVE_V1','PRE_REASONING_DIRECTIVE_PASS'),
         (calibration,'BRODY_PRE_REASONING_CALIBRATION_V1','PRE_REASONING_CALIBRATION_PASS')]:
        if (item.get('schema')!=schema or item.get('status')!=status or item.get('readonly') is not True
                or item.get('decision_authority')!='KX108_ONLY' or item.get('advisory_only') is not True
                or item.get('context_signal_only') is not True or any(item.get(f) is not False for f in false_flags)):
            holds.append('PRE_REASONING_BOUNDARY_INVALID')
    if pre.get('unknowns')!=[] or directive.get('unknowns')!=[] or calibration.get('unknowns')!=[]:
        holds.append('PRE_REASONING_UNRESOLVED_DEPENDENCY')
    if (directive.get('reasoning_mode')!='NORMAL_REASONING' or directive.get('resolution_required') is not False
            or directive.get('resolution_targets')!=[] or directive.get('assertion_policy')!='NORMAL_ASSERTION_WITH_EVIDENCE'
            or directive.get('reasoning_readiness')!='CALIBRATED' or calibration.get('reasoning_readiness')!='CALIBRATED'
            or pre.get('reasoning_readiness')!='CALIBRATED' or directive.get('source_status')!='PRE_REASONING_CALIBRATION_PASS'
            or directive.get('source_stage_order')!=['C265','C266','C273','C274']
            or calibration.get('stage_order')!=['C265','C266','C273','C274']
            or calibration.get('lexical_source_status')!='CALIBRATED'):
        holds.append('PRE_REASONING_DIRECTIVE_OR_CALIBRATION_HOLD')
    for item in [directive,calibration]:
        if (item.get('symbolic_alignment')!='ALIGNED' or any(item.get(k)!=[] for k in ['contradictions','risk_flags','divergences'])):
            holds.append('PRE_REASONING_CONTRADICTION_OR_DIVERGENCE')
    return out



def compose_user_contextual_exploration(original, *, version='V1', emitter_id=None,session_id=None,scope_id=None,
                                       session_context=None,gate_snapshot=None):
    """Explicit offline seam: unchanged original cognition + declared readings."""
    from apps.obsidia_api.brody_user_expression_calibration import calibrate_user_expression
    from apps.obsidia_api.brody_true_voice_adapter import realize_user_context_questions
    from brody.cognition.pre_response_calibrator import calibrate_pre_response
    args={'emitter_id':emitter_id,'session_id':session_id,'scope_id':scope_id,'session_context':session_context}
    calibration=calibrate_user_expression(original,**args)
    out={'schema':'BRODY_USER_CONTEXTUAL_EXPLORATION_V1','version':version,'status':'HOLD',
        'original_expression':original,'text':'','sentences':[],'contextual_questions':[],
        'calibration':calibration,'hold_reasons':[],'author':'BRODY','model_calls':0,
        'decision_authority':'KX108_ONLY','memory_write':False,'canonical_write':False,'memory_status':'MEMORY_WRITE_HOLD',
        'human_review_required':True,'publication_permitted':False,'readonly':True,'execution_authorized':False}
    if calibration['status']!='CONSULTATIVE_CALIBRATION_AVAILABLE':
        out['hold_reasons'].append(calibration['reason']);return out
    base=compose_native_observable_exploration(original,version=version,context=calibration['sens_context'],gate_snapshot=gate_snapshot)
    out['base_exploration']=base
    if base['status']!='CONSULTATIVE_EXPLORATION_AVAILABLE':
        out['hold_reasons'].extend(base['hold_reasons']);return out
    context=realize_user_context_questions(original,calibration,version=version,**args)
    if context['status']!='CONTEXT_QUESTIONS_REALIZED':out['hold_reasons'].append(context['reason']);return out
    limits={'MISSING_METHOD','NO_OBSERVED_RESULT'}
    sentences=[s for s in base['sentences'] if s['role'] not in limits]+context['sentences']+[s for s in base['sentences'] if s['role'] in limits]
    text='\n\n'.join(s['text'] for s in sentences)
    pre=base['base_guard']['pre_reasoning']
    c275=calibrate_pre_response(candidate_response=text,reasoning_directive=pre['reasoning_directive'],
        pre_reasoning_calibration=pre['pre_reasoning_calibration'],language='fr')
    out['c275']=c275
    if c275.get('status')!='C275_PRE_RESPONSE_CALIBRATION_PASS' or c275.get('calibration_required') is not False:
        out['hold_reasons'].append('CONTEXTUAL_TEXT_REQUIRES_CALIBRATION');return out
    out.update(status='CONTEXTUAL_EXPLORATION_AVAILABLE',text=text,sentences=sentences,
        contextual_questions=context['sentences'],
        provenance={'source':source_ref(compose_user_contextual_exploration),'original_sha256':digest(original),
            'calibration_sha256':digest(calibration),'base_exploration_sha256':digest(base),
            'cognitive_content':'ORIGINAL_SENS_RELATIONS_NOT_REWRITTEN_BY_TRUE_VOICE'})
    return out


def validate_user_contextual_exploration(original, packet, **context_args):
    from apps.obsidia_api.brody_operational_proposition_adapter import _canonical_json_value
    if type(packet) is not dict or not _canonical_json_value(packet):return False
    try:
        fresh=compose_user_contextual_exploration(original,version=packet.get('version'),**context_args)
        return fresh['status']=='CONTEXTUAL_EXPLORATION_AVAILABLE' and digest(packet)==digest(fresh)
    except (ValueError,TypeError,KeyError,OverflowError):return False


def compose_session_contextual_exploration(turns, *, version='V1', emitter_id=None, session_id=None,
                                          scope_id=None, gate_snapshot=None):
    """Offline opt-in seam; incomplete raw grammar cannot be laundered into a draft."""
    from apps.obsidia_api.brody_user_expression_calibration import calibrate_session_expressions
    from apps.obsidia_api.brody_true_voice_adapter import realize_session_preference_questions
    from brody.cognition.pre_response_calibrator import calibrate_pre_response
    args={'emitter_id':emitter_id,'session_id':session_id,'scope_id':scope_id}
    session=calibrate_session_expressions(turns,**args)
    out={'schema':'BRODY_SESSION_CONSULTATIVE_RESPONSE_V0','status':'HOLD','text':'','sentences':[],
         'hold_reasons':[],'session_calibration':session,'author':'BRODY','model_calls':0,'version':version,
         'decision_authority':'KX108_ONLY','memory_status':'MEMORY_WRITE_HOLD','memory_write':False,
         'canonical_write':False,'human_review_required':True,'publication_permitted':False,'execution_authorized':False}
    if session['status']!='SESSION_CALIBRATION_AVAILABLE':
        out['hold_reasons'].append(session['reason'] or session['status']);return out
    current=[t for t in session['turns'] if t['use_status']=='CURRENT_USER_TURN'][-1]
    base=compose_user_contextual_exploration(current['text'],version=version,gate_snapshot=gate_snapshot,**args)
    out['base_response']=base
    if base['status']!='CONTEXTUAL_EXPLORATION_AVAILABLE':out['hold_reasons'].extend(base['hold_reasons']);return out
    voice=realize_session_preference_questions(turns,session,version=version,**args)
    if voice['status']!='SESSION_PREFERENCE_QUESTIONS_REALIZED':out['hold_reasons'].append(voice['reason']);return out
    # Retain all original limitations and content; prepend attributed context.
    sentences=voice['sentences']+base['sentences']
    text='\n\n'.join(s['text'] for s in sentences)
    pre=base['base_exploration']['base_guard']['pre_reasoning']
    c275=calibrate_pre_response(candidate_response=text,reasoning_directive=pre['reasoning_directive'],
        pre_reasoning_calibration=pre['pre_reasoning_calibration'],language='fr')
    out['c275']=c275
    if c275.get('status')!='C275_PRE_RESPONSE_CALIBRATION_PASS' or c275.get('calibration_required') is not False:
        out['hold_reasons'].append('SESSION_TEXT_REQUIRES_CALIBRATION');return out
    out.update(status='SESSION_CONSULTATIVE_RESPONSE_AVAILABLE',text=text,sentences=sentences,
        provenance={'source':source_ref(compose_session_contextual_exploration),'session_sha256':digest(session),
                    'base_sha256':digest(base),'content_mutation':'NO_REWRITE_OF_BASE_PROPOSITIONS'})
    return out
