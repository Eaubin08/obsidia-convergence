def projected(analysis, text, r):
    groups={g["id"]:g for g in analysis["groups"]}
    tokens={t["id"]:t for t in analysis["tokens"]}
    nodes={**groups,**tokens}
    deps=analysis["dependencies"]

    def span(ref):
        return nodes.get(ref,{}).get("span",[])

    def anchor(ref):
        g=groups.get(ref,{})
        chain=g.get("verbal_chain") or {}
        order=("finite_auxiliary","finite_verb","lexical_part") if chain.get("voice")=="COPULAR" else (
            "lexical_part","finite_verb","finite_auxiliary")
        for component in order:
            value=chain.get(component)
            if value and value.get("span"):
                return value["span"]
        return span(g.get("head_token_ref")) or g.get("span",[])

    errors=[]
    if "roles" in r:
        expected={("DIRECT_OBJECT",tuple(n["governor"]),tuple(n["span"])) for n in r["roles"]}
        actual=[(d["relation"],tuple(anchor(d["head"])),tuple(span(d["dependent"]))) for d in deps
                if d["relation"] in {"DIRECT_OBJECT","INDIRECT_OBJECT","RECIPIENT","THEME","TRANSFERRED_THEME"}]
        witnessed=expected.intersection(actual)
        if len(actual)!=len(expected) or set(actual)!=expected:
            errors.append("ARGUMENT_EDGE_OR_GOVERNOR")
        for d in deps:
            if d["relation"] in {"DIRECT_OBJECT","INDIRECT_OBJECT","RECIPIENT","THEME","TRANSFERRED_THEME"}:
                child=nodes.get(d["dependent"],{})
                if not d.get("source_rule") or not child.get("span") or child.get("raw")!=text[slice(*child["span"])]:
                    errors.append("ARGUMENT_PROVENANCE")
        return errors,len(witnessed)

    expected=r["nominals"]
    normalized={"GRAMMATICAL_SUBJECT":"SUBJECT","NOMINAL_COMPLEMENT_HEAD":"OBLIQUE_COMPLEMENT"}
    actual=[g for g in groups.values() if g["kind"]=="NP"]
    # Aliases are accepted only when both the head and the realized role coincide.
    actual_keys={(tuple(g["span"]),normalized.get(g["function"],g["function"])) for g in actual}
    expected_keys={(tuple(n["span"]),n["role"]) for n in expected}
    if actual_keys!=expected_keys:
        errors.append("NP_INVENTORY")
    witnessed=0
    for n in expected:
        matches=[g for g in actual if g["span"]==n["span"] and normalized.get(g["function"],g["function"])==n["role"]]
        if not matches:
            continue
        witnessed+=1
        for g in matches:
            if span(g.get("head_token_ref"))!=n["head"] or g.get("raw")!=text[slice(*n["span"])]:
                errors.append("NP_HEAD_OR_SURFACE")
            edges=[d for d in deps if d.get("head")==g["id"]]
            modifiers=sorted(span(d.get("dependent")) for d in edges if d["relation"]=="MODIFIER")
            if modifiers!=n["modifiers"] or [span(d.get("dependent")) for d in edges if d["relation"]=="DETERMINER"]!=[n["determiner"]]:
                errors.append("NP_INTERNAL_EDGES")
            if any(not d.get("source_rule") for d in edges if d["relation"] in {"MODIFIER","DETERMINER"}):
                errors.append("NP_PROVENANCE")
            if any(groups.get(c,{}).get("parent")!=g["id"] for c in g.get("children",[])):
                errors.append("NP_CHILD_LINK")
        governing=[d for d in deps if d["relation"]==n["role"] and d.get("dependent") in {g["id"] for g in matches}]
        if not governing or not any(anchor(d["head"])==n["governor"] or
                                   (n["role"]=="OBLIQUE_COMPLEMENT" and span(d["head"])==n["governor"])
                                   for d in governing):
            errors.append("NP_EXTERNAL_GOVERNOR")
    for g in groups.values():
        if g["kind"]=="PP" and any(groups.get(c,{}).get("parent")!=g["id"] for c in g.get("children",[])):
            errors.append("PP_CHILD_LINK")
    return errors,witnessed

