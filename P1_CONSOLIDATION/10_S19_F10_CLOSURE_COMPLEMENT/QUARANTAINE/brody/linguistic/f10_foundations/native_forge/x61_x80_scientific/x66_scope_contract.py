import re

def written_scope(text,geometry,connectors,topology):
    clauses=geometry["clause_content_spans"]
    if len(clauses)<3 or len(connectors)!=len(clauses)-1:
        raise ValueError("INVALID_ORDER")
    for (a,b),next_clause,separator in zip(clauses,clauses[1:],connectors):
        if text[b:next_clause[0]]!=separator:
            raise ValueError("WRITTEN_JOINER_MISMATCH")
    temporal=topology=="SUBORD_CHAIN"
    first=1 if temporal else 0
    if temporal and (connectors[0]!=", " or text[:clauses[0][0]].casefold() not in {"when ","quand "}):
        raise ValueError("UNSUPPORTED_TEMPORAL_POSITION")
    if not temporal and topology!="COORD_CHAIN":
        raise ValueError("UNSUPPORTED_COORDINATION_TOPOLOGY")
    markers=[]
    for i in range(first,len(connectors)):
        left=clauses[i][1]
        marker=re.fullmatch(r" (and|but|et|mais) ",connectors[i])
        if not marker:
            raise ValueError("UNSUPPORTED_CONNECTOR")
        markers.append([left+marker.start(1),left+marker.end(1)])
    result={}
    members=list(range(first,len(clauses)))
    if len(members)>2:
        chart=[]
        for width in range(2,len(members)+1):
            for begin in range(len(members)-width+1):
                end=begin+width-1
                chart.append([begin,end,[split for split in range(begin,end)]])
        result["coordination"]={"members":members,"markers":markers,"chart":sorted(chart)}
    if temporal:
        mark=[0,clauses[0][0]-1]
        result["temporal"]={"subordinate":0,"marker":mark,
            "domains":[list(range(1,last+1)) for last in members]}
    return result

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
