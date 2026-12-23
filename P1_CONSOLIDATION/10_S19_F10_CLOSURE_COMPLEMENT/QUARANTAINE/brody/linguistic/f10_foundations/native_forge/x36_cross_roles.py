from collections import defaultdict
COMPLEMENTS={"fr":{"OBJECT":"la porte","PP":"près de la porte"},
             "en":{"OBJECT":"the door","PP":"near the door"}}

def expected_row(row, ref):
    text,language=row["text"],row["language"]
    clauses=[]
    for feat,bound in zip(row["oracle"]["features"],ref["clause_content_spans"],strict=True):
        a,b=bound
        kind=feat["complement"]
        complement=None
        if kind in {"OBJECT","PP"}:
            term=COMPLEMENTS[language][kind]
            after=feat["head_span"][1]
            start=text.index(term,after,b)
            assert text.find(term,start+1,b)<0
            complement=[start,start+len(term)]
        elif kind=="PREDICATIVE":
            start=text.rindex(" ",a,b)+1
            assert start>=feat["head_span"][1]
            complement=[start,b]
        requested_aspect=feat["aspect"]
        realized_aspect=requested_aspect
        if kind=="PREDICATIVE":
            # The independent realizer's predicative branch uses present
            # BE regardless of the sampled aspect in the child AST.
            start, stop=feat["head_span"]
            assert text[start:stop].casefold() in ({"est","sont"} if language=="fr" else {"is","are"})
            realized_aspect="SIMPLE"
        clauses.append({"domain":[a,b],"subject":feat["subject_span"],"head":feat["head_span"],
                        "complement_kind":kind,"complement":complement,"aspect":realized_aspect,
                        "requested_aspect":requested_aspect,"voice":feat["voice"]})
    return {"clauses":clauses}

def local_checks(ref,a,scorer,lang):
    tokens={t["id"]:t for t in a.get("tokens",[])}
    groups={g["id"]:g for g in a.get("groups",[])}
    heads=defaultdict(list)
    for g in groups.values():
        if g.get("verbal_chain"):
            head=scorer._predicate_head(g,tokens)
            if head:
                heads[head].append(g)
    target=set()
    subject_matches=scorer._typed_subject_relations(a)
    ob_roles={
      "DIRECT_OBJECT":"OBJECT","OBLIQUE":"PP","OBLIQUE_COMPLEMENT":"PP",
      "PREDICATIVE_COMPLEMENT":"PREDICATIVE","SUBJECT_ATTRIBUTE":"PREDICATIVE",
      "ATTRIBUTE":"PREDICATIVE","SUBJECT_COMPLEMENT":"PREDICATIVE"}
    attachment_ok=True
    aspect_ok=True
    subject_ok=True
    for gold in ref["clauses"]:
        h=tuple(gold["head"])
        target.add((tuple(gold["subject"]),h))
        options=heads[h]
        if len(options)!=1:
            attachment_ok=aspect_ok=False
            continue
        node=options[0]
        chain=node["verbal_chain"]
        observed=set()
        for edge in a.get("dependencies",[]):
            if edge["head"]!=node["id"] or edge["relation"] not in ob_roles:
                continue
            dep=groups.get(edge["dependent"])
            if not dep:
                continue
            kind=ob_roles[edge["relation"]]
            # For a passive the overt agent/candidate is scored by its own
            # oracle. Other local obliques are not an asserted active PP.
            if gold["voice"]=="PASSIVE" and dep.get("head")=="par":
                continue
            span=dep["span"]
            if kind=="PREDICATIVE":
                span=tokens.get(dep.get("head_token_ref"),{}).get("span",span)
            observed.add((kind,tuple(span)))
        expected_complements=({(gold["complement_kind"],tuple(gold["complement"]))}
                              if gold["complement"] else set())
        attachment_ok=attachment_ok and observed==expected_complements
        actual=chain.get("aspect") or chain.get("tense_aspect")
        if lang=="en" and actual in {"SIMPLE","COPULAR","SIMPLE_PASSIVE"}:
            actual=chain.get("tense")
        allowed={
            "SIMPLE":{"PRESENT"},
            "PAST":{"COMPOUND_PAST","PAST"} if lang=="fr" else {"PAST"},
            "PERFECT":{"COMPOUND_PAST"} if lang=="fr" else {"PERFECT"},
            "PROGRESSIVE":{"PROGRESSIVE"},
        }
        aspect_ok=aspect_ok and actual in allowed.get(gold["aspect"],set())
    subject_ok=subject_matches==target
    return subject_ok,attachment_ok,aspect_ok
