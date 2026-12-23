def scope_expected(r):
    facts=set()
    extra=r["scope_extension"]
    if c:=extra.get("coordination"):
        members=tuple(c["members"])
        facts.add(("coord_members",members))
        facts.update(("coord_marker",members,i,tuple(span)) for i,span in enumerate(c["markers"]))
        facts.update(("coord_split",members,i,j,k) for i,j,splits in c["chart"] for k in splits)
    if t:=extra.get("temporal"):
        facts.add(("temporal_marker",t["subordinate"],tuple(t["marker"])))
        facts.update(("temporal_host_domain",t["subordinate"],tuple(d)) for d in t["domains"])
    return facts

def scope_actual(r,analysis):
    facts=set()
    extra=r["scope_extension"]
    if not extra:
        return facts
    gold=r["geometry"]["clause_content_spans"]
    ids={}
    for g in analysis.get("groups",[]):
        if g["kind"]!="CLAUSE":
            continue
        left,right=g.get("local_span",g["span"])
        for i,(a,b) in enumerate(gold):
            if b==right and r["geometry"]["connector_spans"][i][0]<=left<=a:
                ids[g["id"]]=i
    if "temporal" in extra:
        for alt in analysis.get("alternatives",[]):
            if alt.get("kind")!="PREPOSED_TEMPORAL_SCOPE":
                continue
            sub=ids.get(alt.get("subordinate_clause_ref"),-1)
            facts.add(("temporal_marker",sub,tuple(alt.get("connector_span",()))))
            if alt.get("selected") is not None or alt.get("semantic_resolution"):
                facts.add(("temporal_committed",sub))
            for domain in alt.get("host_domains",[]):
                facts.add(("temporal_host_domain",sub,tuple(ids.get(v,-1) for v in domain)))
    if "coordination" in extra:
        for alt in analysis.get("alternatives",[]):
            if alt.get("kind")!="ORDERED_COORDINATION_GROUPINGS":
                continue
            members=tuple(ids.get(v,-1) for v in alt.get("clause_refs",[]))
            facts.add(("coord_members",members))
            if alt.get("selected") is not None or alt.get("semantic_resolution"):
                facts.add(("coord_committed",members))
            facts.update(("coord_marker",members,i,tuple(span)) for i,span in enumerate(alt.get("connector_spans",[])))
            facts.update(("coord_split",members,i,j,k) for i,j,splits in alt.get("interval_splits",[]) for k in splits)
    return facts

def passive_expected(r):
    facts=set()
    for c in r["clauses"]:
        if detail:=c.get("passive"):
            p=tuple(c["predicate"])
            facts.add(("passive_voice",p))
            facts.add(("passive_patient",p,tuple(detail["patient"])))
            facts.add(("passive_agent",p,tuple(detail["agent"])))
    return facts

def passive_actual(r,a,observed):
    if not r["x67_extension"]:
        return
    nodes={g["id"]:g for g in a.get("groups",[])}
    for group in nodes.values():
        chain=group.get("verbal_chain") or {}
        if chain.get("voice")!="PASSIVE" or chain.get("selected_referent"):
            continue
        lexical=chain.get("lexical_part") or {}
        p=tuple(lexical.get("span",()))
        if not p or lexical.get("form")!="past_participle":
            continue
        observed.discard(("unsupported_committed_reading",p))
        observed.add(("passive_voice",p))
        if ("aspect",p,"SIMPLE_PASSIVE") in observed:
            observed.remove(("aspect",p,"SIMPLE_PASSIVE"))
            observed.add(("aspect",p,chain.get("tense")))
        for edge in a.get("dependencies",[]):
            if edge["head"]!=group["id"] or edge["relation"] not in {"PATIENT","AGENT"} or not edge.get("source_rule"):
                continue
            span=tuple(nodes.get(edge["dependent"],{}).get("span",()))
            role=edge["relation"].lower()
            descriptor=chain.get(role) or {}
            if span==tuple(descriptor.get("span",())) and span:
                observed.add(("passive_"+role,p,span))
