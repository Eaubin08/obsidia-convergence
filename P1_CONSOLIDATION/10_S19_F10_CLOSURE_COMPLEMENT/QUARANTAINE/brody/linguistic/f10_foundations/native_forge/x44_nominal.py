"""X44 local nominal contract; historical compiler and scorer."""
import re
from .x36_cross_geometry import expected
from .x36_cross_roles import COMPLEMENTS
PP={"en":("near ","the door"),"fr":("près de ","la porte")}

def cross_reference(row):
    geo = expected(row)
    text = row["text"]
    lang = row["language"]
    clauses = []
    for feat, (a,b) in zip(row["oracle"]["features"],geo["clause_content_spans"],strict=True):
        kind = feat["complement"]
        comp = None
        if kind in {"OBJECT","PP"}:
            term = COMPLEMENTS[lang][kind]
            start = text.index(term,feat["head_span"][1],b)
            assert text.find(term,start+1,b) == -1
            comp = [start,start+len(term)]
        elif kind == "PREDICATIVE":
            comp = [text.rindex(" ",a,b)+1,b]
        clauses.append(dict(head=feat["head_span"], subject=feat["subject_span"],
                            complement_kind=kind, complement=comp, voice=feat["voice"],
                            aspect=feat.get("realized_aspect", "SIMPLE" if kind == "PREDICATIVE" else feat["aspect"])))
    return geo, {"clauses":clauses}

def compile_row(row):
    expected=[]
    if row["family"]=="noun_groups":
        for f in row["oracle"]["features"]:
            if f["noun_kind"]!="NP":
                continue
            start,end=f["subject_span"]
            spans=[(start+m.start(),start+m.end()) for m in re.finditer(r"[^\W\d_]+",row["text"][start:end])]
            if len(spans)<2:
                continue
            expected.append(["DETERMINER",[start,end],spans[0]])
            expected.extend(["MODIFIER",[start,end],s] for s in spans[1:-1])
    elif row["family"].startswith("cross_depth_") and any(f["complement"]=="PP" for f in row["oracle"]["features"]):
        _,local=cross_reference(row)
        marker,np=PP[row["language"]]
        for f in local["clauses"]:
            if f["complement_kind"]!="PP":
                continue
            a,b=f["complement"]
            assert row["text"][a:b].casefold()==marker+np
            nominal=[a+len(marker),b]
            det=np.split()[0]
            expected.append(["OBLIQUE_COMPLEMENT",[a,b],nominal])
            expected.append(["DETERMINER",nominal,[nominal[0],nominal[0]+len(det)]])
    return expected

def evaluate(row,frame):
    nodes={g["id"]:g for g in [*frame.get("groups",[]),*frame.get("tokens",[])]}
    seen=set()
    for e in frame.get("dependencies",[]):
        h,d=nodes.get(e["head"]),nodes.get(e["dependent"])
        if not h or not d or not e.get("source_rule"):
            continue
        if e["relation"]=="OBLIQUE_COMPLEMENT" and (h.get("kind")!="PP" or d.get("kind")!="NP"):
            continue
        seen.add((e["relation"],tuple(h["span"]),tuple(d["span"])))
    gold={(r,tuple(h),tuple(d)) for r,h,d in row["gold"]}
    matched=len(gold & seen)
    return ("PASS" if matched==len(gold) else "PARTIAL" if matched else "FAIL"),matched,len(gold)-matched

def evaluate_nominal_case(row):
    from copy import deepcopy
    from brody.linguistic.french_grammar import parse_utterance
    from . import construction as native
    row=deepcopy(row)
    gold=compile_row(row)
    result={"case_id":row["id"],"source_case_sha256":native._digest(row),"gold":gold,"complete_family_certified":False,"complete_interaction_certified":False}
    if not gold:
        result.update(status="HOLD",reason="LOCAL_NOMINAL_ORACLE_ABSENT")
    else:
        frame=parse_utterance(row["text"],language=row["language"]).structural_analysis or {}
        if frame.get("original") != row["text"]:
            result.update(status="HOLD",reason="SOURCE_DIVERGENCE")
        else:
            status,matched,missing=evaluate({"gold":gold},frame)
            result.update(status=status,matched=matched,missing=missing,extra_edges_exhaustively_checked=False)
    return native._envelope("X44_NOMINAL_LOCAL_EVALUATION",result)
