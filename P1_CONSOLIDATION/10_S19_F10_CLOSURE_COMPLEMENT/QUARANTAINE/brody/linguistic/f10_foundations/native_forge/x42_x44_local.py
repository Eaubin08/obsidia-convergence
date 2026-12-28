"""X42 open-role and X44 local nominal contracts, on native X36 constructions."""
from random import Random
from copy import deepcopy
from . import construction as native
from . import x44_nominal as nominal
from . import x36_cross_geometry as geometry
from . import x36_cross_scorer as scorer

def checks(ref, a, scorer):
    nodes={x["id"]:x for x in a.get("groups",[])}
    tokens={x["id"]:x for x in a.get("tokens",[])}
    edges=a.get("dependencies",[])
    if ref["contract"]=="EXPLICIT_NOMINAL_ADJECTIVE_ATTACHMENT":
        actual=set()
        for e in edges:
            h=nodes.get(e["head"],{})
            d=nodes.get(e["dependent"],{})
            head=tokens.get(h.get("head_token_ref"),{})
            if e["relation"]=="MODIFIER" and h.get("kind")=="NP" and d.get("kind")=="ADJP" and head:
                actual.add((*d["span"],*head["span"]))
        return [tuple(w) in actual for w in ref["expected"]]
    result=[]
    for wanted in ref["expected"]:
        heads=[g for g in nodes.values() if g.get("verbal_chain")
               and scorer._predicate_head(g,tokens)==tuple(wanted["head"])]
        chain=(heads[0].get("verbal_chain") if len(heads)==1 else None) or {}
        if ref["language"]=="en":
            result.extend([chain.get("voice")=="PASSIVE",
                           (chain.get("patient") or {}).get("span")==wanted["patient"],
                           (chain.get("agent") or {}).get("span")==wanted["par_object"]])
            continue
        active=[x for x in a.get("alternatives",[]) if x.get("kind")=="PASSIVE_EVENT_OR_RESULT_STATE"
                and x.get("evidence_refs",{}).get("lexical_participle_span")==wanted["head"]
                and x.get("selected") is None]
        first=active[0] if len(active)==1 else {}
        event=next((x for x in first.get("interpretations",[]) if x["kind"]=="PASSIVE_EVENT_CANDIDATE"),{})
        refs=[x.get("complement_group_ref") for k in ("agent_candidates","unresolved_par_complements")
              for x in event.get(k,[])]
        result.extend([bool(first) and chain.get("source_clause_ref")==first.get("source_clause_ref"),
                       (chain.get("patient_candidate") or {}).get("span")==wanted["patient"],
                       any(nodes.get(k,{}).get("span")==wanted["par_object"] for k in refs),
                       bool(heads) and not any(e["relation"]=="AGENT" and e["head"]==heads[0]["id"] for e in edges)])
    return result


def evaluate_local_contracts(*, language, seed, depth=None, count=1):
    from . import generate_x36_suite as engine
    from brody.linguistic.french_grammar import parse_utterance
    def hold(reason):
        return {"schema":"F10_NATIVE_CONSTRUCTION_V1","status":"HOLD","reason":reason,"verified_fact":False,"memory_write":False,"execution_authorized":False,"decision_authority":"KX108_ONLY"}
    if language not in ("fr","en") or type(seed) is not int or type(count) is not int or not 1<=count<=32 or (depth is not None and (type(depth) is not int or depth not in (2,3,4))):
        return hold("INPUT_INVALID")
    rng=Random(seed)
    results=[]
    for i in range(count):
        family="noun_groups" if depth is None else f"cross_depth_{depth}"
        tree,text,oracle=(engine.make_single(family,language,rng) if depth is None else engine.make_cross(depth,language,rng))
        row=dict(id=f"X44-DEV-{language}-{seed}-{depth}-{i}",family=family,language=language,series=1,tree=tree,text=text,oracle=oracle)
        result=dict(case=row,case_sha256=native._digest(row),complete_family_certified=False,complete_interaction_certified=False)
        try:
            gold=nominal.compile_row(deepcopy(row))
            passive=geometry.expected(row)["passive_candidates"] if depth is not None else []
        except (AssertionError,KeyError,ValueError,TypeError,IndexError) as exc:
            result.update(status="HOLD",reason="REFERENCE_UNRESOLVED",detail=str(exc));results.append(result);continue
        result.update(nominal_gold=gold,passive_gold=passive)
        if not gold and not passive:
            result.update(status="HOLD",reason="LOCAL_ORACLE_ABSENT");results.append(result);continue
        a=parse_utterance(text,language=language).structural_analysis or {}
        b=a.get("boundary") or {}
        if a.get("original")!=text or b.get("decision_authority",a.get("authority"))!="KX108_ONLY" or b.get("verified_fact",a.get("verified_fact")) is not False:
            result.update(status="HOLD",reason="SOURCE_OR_BOUNDARY_INVALID");results.append(result);continue
        try:
            if gold:
                status,matched,missing=nominal.evaluate({"gold":gold},a)
                result["nominal"]={"status":status,"matched":matched,"missing":missing,"extra_edges_exhaustively_checked":False}
            if passive:
                values=checks({"contract":"PASSIVE_ARGUMENTS_WITHIN_CLAUSE","language":language,"expected":passive},a,scorer)
                result["open_passive"]={"status":"PASS" if values and all(values) else "PARTIAL" if any(values) else "FAIL","checks":[bool(v) for v in values]}
            result["status"]="LOCAL_EVALUATED"
        except (AssertionError,KeyError,ValueError,TypeError,IndexError) as exc:
            result.update(status="HOLD",reason="PROJECTION_UNRESOLVED",detail=str(exc))
        results.append(result)
    return native._envelope("NATIVE_X42_X44_LOCAL_CONTRACTS",{"cases":results,"complete_family_certified":False,"complete_interaction_certified":False,"historical_exam_equivalence":False})
