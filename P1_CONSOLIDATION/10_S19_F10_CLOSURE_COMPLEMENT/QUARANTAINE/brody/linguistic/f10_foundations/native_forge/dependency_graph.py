"""X36 reference graph adapter; native P4 observation remains separate."""
from copy import deepcopy
from . import construction as native
from . import explicit_products as products
from . import matrix_interactions as matrices


def dependency_graph(*, families, language, seed, topology='COORD_CHAIN', clause_families=None, observe=False):
    if type(observe) is not bool:
        return products.hold('OBSERVE_FLAG_INVALID')
    envelope=matrices.constrained_cross(families=families,language=language,seed=seed,topology=topology,clause_families=clause_families)
    if envelope.get('status')!='STRUCTURAL_RESULT_AVAILABLE':return envelope
    def checked(e):
        if e.get('status')!='STRUCTURAL_RESULT_AVAILABLE' or e.get('decision_authority')!='KX108_ONLY' or any(e.get(k) is not False for k in ('verified_fact','memory_write','execution_authorized')):
            raise ValueError('ENVELOPE_BOUNDARY_INVALID')
        if native._digest(e['result'])!=e['result_sha256']:raise ValueError('ENVELOPE_HASH_INVALID')
        return e['result']
    try:
        bound=checked(envelope)
        context=checked(bound['matrix_context'])
        result=checked(bound['construction'])
        if result.get('status')!='LOCAL_REFERENCE_AVAILABLE':return products.hold('X36_LOCAL_REFERENCE_UNAVAILABLE')
        row=result['case']; text=row['text']; geometry=result['geometry']; local=result['local_roles']['clauses']
        if native._digest(row)!=result['case_sha256']:raise ValueError('CASE_HASH_INVALID')
        selected=list(families) if clause_families is None else list(clause_families)
        domains=geometry['clause_content_spans']
        if not len(selected)==len(domains)==len(local)==len(row['tree']['clauses']):raise ValueError('CLAUSE_CARDINALITY_INVALID')
        nodes=[]; edges=[]
        def span(s,domain=None):
            if not isinstance(s,(list,tuple)) or len(s)!=2 or any(type(v) is not int for v in s):raise ValueError('SPAN_INVALID')
            a,b=s
            if not 0<=a<b<=len(text) or (domain is not None and not domain[0]<=a<b<=domain[1]):raise ValueError('SPAN_SCOPE_INVALID')
            return [a,b]
        def node(identity,kind,s,**data):
            nodes.append(dict(id=identity,kind=kind,span=s,surface=text[s[0]:s[1]],**data))
        for i,(domain,gold,family) in enumerate(zip(domains,local,selected,strict=True)):
            domain=span(domain)
            if list(gold['domain'])!=domain:raise ValueError('LOCAL_DOMAIN_MISMATCH')
            cid=f'clause:{i}'; sid=f'subject:{i}'; pid=f'predicate:{i}'
            node(cid,'CLAUSE',domain,family=family,aspect=gold['aspect'],requested_aspect=gold['requested_aspect'],voice=gold['voice'],negative=geometry['local_polarity'][i])
            node(sid,'SUBJECT',span(gold['subject'],domain),clause_ref=cid)
            node(pid,'PREDICATE_HEAD',span(gold['head'],domain),clause_ref=cid)
            edges.append(dict(source=sid,target=pid,relation='SUBJECT',basis='X36_LOCAL_ROLE_ORACLE'))
            if gold['complement'] is not None:
                oid=f'complement:{i}'
                node(oid,'COMPLEMENT',span(gold['complement'],domain),clause_ref=cid)
                edges.append(dict(source=oid,target=pid,relation=gold['complement_kind'],basis='X36_LOCAL_ROLE_ORACLE'))
        for kind,a,b in geometry['links']:
            if kind not in ('COORDINATION','SUBORDINATION') or type(a) is not int or type(b) is not int or not 0<=a<len(domains) or not 0<=b<len(domains) or a==b:raise ValueError('GEOMETRY_LINK_INVALID')
            edges.append(dict(source=f'clause:{a}',target=f'clause:{b}',relation=kind,basis='X36_GEOMETRY_ORACLE'))
        ids={n['id'] for n in nodes}
        if len(ids)!=len(nodes) or any(e['source'] not in ids or e['target'] not in ids for e in edges):raise ValueError('GRAPH_REFERENCE_INVALID')
        reference=dict(nodes=nodes,edges=edges,geometry=deepcopy(geometry),local_roles=deepcopy(result['local_roles']),original_oracle=deepcopy(row['oracle']),ast=deepcopy(row['tree']),source_case_sha256=result['case_sha256'],reference_only=True)
        observed=None; observation_status='NOT_REQUESTED'
        if observe:
            from brody.linguistic.french_grammar import parse_utterance
            from brody.linguistic.structural_deciphering import decipher_frame
            from . import x36_cross_geometry as geo, x36_cross_roles as roles, x36_cross_scorer as scorer
            frame=parse_utterance(text,language=language)
            observed=decipher_frame(frame)
            b=observed['boundary']
            if observed['original_expression']!=text or b.get('decision_authority')!='KX108_ONLY' or any(b.get(k) is not False for k in ('memory_write','verified_fact','execution_authorized')):raise ValueError('P4_BOUNDARY_INVALID')
            analysis=frame.structural_analysis
            sub,comp,aspect=roles.local_checks(result['local_roles'],analysis,scorer,language)
            polarity,window,passive=geo.scope_checks(geometry,text,analysis,scorer)
            observation_status='LOCAL_CHECKS_AVAILABLE'
            checks=dict(subjects=sub,complements=comp,aspect=aspect,boundaries=geo.check_boundaries(geometry,text,analysis),hierarchy=window if window is not None else scorer._composition_check(row,analysis),polarity=polarity,passive=passive)
        else:checks=None
        return native._envelope('NATIVE_X36_DEPENDENCY_GRAPH',dict(case=row,reference_graph=reference,reference_graph_sha256=native._digest(reference),observed_native_graph=observed,observation_status=observation_status,local_checks=checks,matrix_context=context,full_interaction_certified=False,current_mastery_certified=False,method_promotion=False))
    except (ValueError,TypeError,KeyError,IndexError,AssertionError) as exc:
        return products.hold('X36_GRAPH_UNRESOLVED:'+str(exc))
