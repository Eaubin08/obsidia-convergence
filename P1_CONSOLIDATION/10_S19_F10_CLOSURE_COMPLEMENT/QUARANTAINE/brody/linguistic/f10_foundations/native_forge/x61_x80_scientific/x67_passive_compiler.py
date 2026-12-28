import re
from .x66_scope_contract import written_scope

VOICE_BLOCKS={"INTERROGATIVE_OR_VOICE_REFERENCE_MISSING",
              "PASSIVE_EVENT_RESULT_AND_AGENT_ALTERNATIVES_NOT_ADJUDICATED","UNSUPPORTED_VOICE"}

SCOPE_BLOCKS={"ADVERSATIVE_GROUPING_NOT_ADJUDICATED","TEMPORAL_HOST_ALTERNATIVES_NOT_ADJUDICATED"}

def phrase(text,span,bounds,role,predicate,word,form,number):
    # The generator explicitly supplies the shape, determiner and number.
    spans=[[span[0]+m.start(),span[0]+m.end()] for m in re.finditer(r"\S+",text[slice(*span)])]
    words=[text[slice(*a)].lower() for a in spans]
    size=form["shape"].split("_")[1:] if form["shape"]!="BARE" else []
    surface=word+("s" if number=="pl" else "")
    det=("these" if number=="pl" else "this") if form["determiner"]=="DEMONSTRATIVE" else "the"
    assert words==[det,*[m.lower() for m in size],surface]
    return dict(role=role,span=span,head=spans[-1],determiner=spans[0],modifiers=spans[1:-1],
                governor=predicate,clause=bounds)

def extend(ref,original):
    if ref["language"]!="en" or ref["first_missing_x65"]!="passive":
        return
    blocks=set(ref["blockers"])
    if not blocks<=VOICE_BLOCKS|SCOPE_BLOCKS:
        return
    clauses=[]
    for c,t,f in zip(ref["clauses"],original["tree"]["clauses"],original["oracle"]["features"],strict=True):
        if c["voice"]!="PASSIVE":
            assert c["realized_request"]
            clauses.append(c)
            continue
        assert t["voice"]=="PASSIVE" and t["aspect"]==f["aspect"]=="PAST" and not t["question"] and not f["negated"]
        assert t["complement"]=="NONE" and c["lemma"]=="open"
        assert f["patient_span"]==c["subject"]
        agent=f["agent_span"]
        predicate=c["predicate"]
        assert ref["text"][slice(*predicate)]=="opened"
        aux="was" if c["number"]=="sg" else "were"
        assert ref["text"][c["subject"][1]:predicate[0]]==" "+aux+" "
        assert ref["text"][predicate[1]:agent[0]]==" by "
        assert c["span"]==[c["subject"][0],agent[1]]
        nominals=[
            phrase(ref["text"],c["subject"],c["span"],"SUBJECT",predicate,"letter",
                   dict(shape=t["patient_shape"],determiner=t["patient_determiner"]),c["number"]),
            phrase(ref["text"],agent,c["span"],"AGENT",predicate,"guard",
                   dict(shape=t["agent_shape"],determiner=t["agent_determiner"]),t["agent_number"]),
        ]
        clauses.append({**c,"nominals":nominals,"passive":dict(patient=c["subject"],agent=agent,aux=aux)})
    assert any(c.get("passive") for c in clauses)
    assert all(c["realized_request"] or c.get("passive") for c in clauses)
    if blocks&SCOPE_BLOCKS:
        ref["scope_extension"]=written_scope(ref["text"],ref["geometry"],ref["connectors"],ref["topology"])
        assert ref["scope_extension"]
    ref["clauses"]=clauses
    ref["blockers"]=[]
    ref["x67_extension"]="EN_PAST_AGENTIVE_PASSIVE"
