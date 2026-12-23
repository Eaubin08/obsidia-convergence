"""X36 crossed local contracts; no full interaction certification."""
from random import Random
from copy import deepcopy
from . import construction as native

def crossed_contracts(*, language, depth, seed, count=1, series=1, evaluate=False):
    from . import generate_x36_suite as engine
    from . import x36_cross_geometry as geometry
    from . import x36_cross_roles as roles
    from . import x36_cross_scorer as scorer
    def hold(reason):
        return {"schema":"F10_NATIVE_CONSTRUCTION_V1", "status":"HOLD", "reason":reason,
                "verified_fact":False,"memory_write":False,"execution_authorized":False,"decision_authority":"KX108_ONLY"}
    if language not in ("fr","en") or type(depth) is not int or depth not in (2,3,4):
        return hold("LANGUAGE_OR_DEPTH_INVALID")
    if type(seed) is not int or type(count) is not int or not 1<=count<=100 or type(series) is not int or series not in (1,2,3) or type(evaluate) is not bool:
        return hold("INPUT_INVALID")
    rng=Random(seed)
    results=[]
    seen=set()
    for i in range(count*256):
        if len(results)==count: break
        tree,text,oracle=engine.make_cross(depth,language,rng)
        signature=engine.signature(tree)
        if signature in seen: continue
        seen.add(signature)
        row={"id":f"X36-DEV-{language}-{depth}-{seed}-{series}-{i}","tree":tree,"text":text,"oracle":oracle,"family":f"cross_depth_{depth}","language":language,"series":series}
        result={"case":row,"case_sha256":native._digest(row),"full_interaction_certified":False}
        try:
            ref=geometry.expected(deepcopy(row))
            local=roles.expected_row(deepcopy(row),ref)
        except (AssertionError,ValueError,KeyError,IndexError,TypeError) as exc:
            result.update(status="HOLD",reason="X36_REFERENCE_UNRESOLVED",detail=str(exc))
            results.append(result);continue
        result.update(status="LOCAL_REFERENCE_AVAILABLE",geometry=ref,local_roles=local)
        if evaluate:
            from brody.linguistic.french_grammar import parse_utterance
            analysis=parse_utterance(text,language=language).structural_analysis or {}
            boundary=analysis.get("boundary") or {}
            if analysis.get("original")!=text or boundary.get("decision_authority",analysis.get("authority"))!="KX108_ONLY" or boundary.get("verified_fact",analysis.get("verified_fact")) is not False:
                result.update(status="HOLD",reason="PARSER_SOURCE_OR_BOUNDARY_INVALID")
            else:
                try:
                    sub,comp,aspect=roles.local_checks(local,analysis,scorer,language)
                    bounds=geometry.check_boundaries(ref,text,analysis)
                    polarity,window,passive=geometry.scope_checks(ref,text,analysis,scorer)
                    hierarchy=window if window is not None else scorer._composition_check(row,analysis)
                    result["local_checks"]={"subjects":sub,"complements":comp,"aspect":aspect,"boundaries":bounds,"hierarchy":hierarchy,"local_polarity":polarity,"passive_spans":passive}
                    result["local_subtotal_exact"]=all((sub,comp,aspect,bounds,hierarchy,polarity,passive is not False))
                    result["status"]="LOCAL_EVALUATED"
                except (AssertionError,ValueError,KeyError,IndexError,TypeError) as exc:
                    result.update(status="HOLD",reason="X36_LOCAL_PROJECTION_UNRESOLVED",detail=str(exc))
        results.append(result)
    if len(results)!=count:return hold("UNIQUE_CONSTRUCTION_BUDGET_EXHAUSTED")
    return native._envelope("NATIVE_X36_CROSS_CONTRACTS",{"language":language,"depth":depth,"series":series,"cases":results,"composable_families":list(engine.COMPOSABLE),"full_interaction_certified":False,"historical_exam_equivalence":False})
