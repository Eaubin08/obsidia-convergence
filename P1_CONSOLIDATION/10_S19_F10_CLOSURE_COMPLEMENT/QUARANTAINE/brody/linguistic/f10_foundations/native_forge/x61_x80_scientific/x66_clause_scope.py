"""Source-bound alternatives for contiguous coordination and temporal scope."""
import re


def temporal_host_domains(hosts):
    """A fronted adjunct can cover the first matrix clause or a connected prefix."""
    return [hosts[:stop] for stop in range(1,len(hosts)+1)]


def coordination_groupings(text, groups, dependencies):
    """Return a packed ordered forest; a split indexes its written connector."""
    clauses=sorted((g for g in groups if g["kind"]=="CLAUSE"),
                   key=lambda g: tuple(g.get("local_span",g["span"])))
    edges={(d["head"],d["dependent"]):d for d in dependencies
           if d["relation"]=="COORDINATION" and d.get("source_rule")}
    runs=[]
    start=0
    connectors=[]
    for i,(left,right) in enumerate(zip(clauses,clauses[1:])):
        edge=edges.get((left["id"],right["id"]),{})
        anchor=edge.get("connector_span")
        if edge and not anchor:
            a,b=left["span"][1],right["span"][0]
            marker=re.fullmatch(r"\s*(and|but|et|mais)\s*",text[a:b],re.I)
            if marker:
                anchor=[a+marker.start(1),a+marker.end(1)]
        if anchor and text[slice(*anchor)].casefold() in {"and","but","et","mais"}:
            connectors.append(anchor)
            continue
        if len(connectors)>1:
            runs.append((clauses[start:i+1],connectors))
        start=i+1
        connectors=[]
    if len(connectors)>1:
        runs.append((clauses[start:],connectors))

    out=[]
    for members,markers in runs:
        # Intervals encode all continuous bracketings without enumerating
        # truth-conditional, causal, or discourse interpretations.
        out.append({"kind":"ORDERED_COORDINATION_GROUPINGS",
                    "clause_refs":[g["id"] for g in members],"connector_spans":markers,
                    "interval_splits":[[i,j,list(range(i,j))] for i in range(len(members)-1)
                                       for j in range(i+1,len(members))],
                    "selected":None,"source_rule":"grounded_adjacent_coordination_edges",
                    "semantic_resolution":False,"verified_fact":False})
    return out
