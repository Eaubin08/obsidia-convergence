"""Connect explicit discourse evidence to the read-only native grammar graph."""


def resolve_contextual_antecedents(turns, *, current_text, language, scope_id, inventory_complete=False):
    """Resolve within an explicitly scoped inventory of source-anchored entity declarations.

    Turn records contain id, scope_id, text and mentions. A mention supplies
    entity_ref, Unicode span, provenance and, optionally, grammatical traits
    and a closed list of permitted written pronoun forms. This API creates
    a grammatical interpretation only.
    """
    from brody.linguistic.french_grammar import parse_utterance
    turn_ids=set()
    inventory=[]
    rejected=[]
    for turn in turns:
        if turn["scope_id"]!=scope_id:
            continue
        turn_id=turn["id"]
        if turn_id in turn_ids:
            raise ValueError("Duplicate in-scope turn identifier")
        turn_ids.add(turn_id)
        graph=parse_utterance(turn["text"],language=language).structural_analysis
        nodes={g["id"]:g for g in graph["groups"]}
        arguments={}
        for edge in graph["dependencies"]:
            if edge["relation"] in {"SUBJECT","DIRECT_OBJECT"} and edge.get("source_rule"):
                arguments.setdefault(edge["dependent"],[]).append(edge)
        by_span={}
        for node in nodes.values():
            if node["kind"]=="NP" and node["id"] in arguments:
                by_span.setdefault(tuple(node["span"]),[]).append(node)
        for mention in turn.get("mentions",[]):
            proofs=by_span.get(tuple(mention["span"]),[])
            if len(proofs)!=1 or not mention.get("provenance") or not mention.get("entity_ref"):
                rejected.append(dict(turn_id=turn_id,span=mention["span"],reason="NOMINAL_ANCHOR_UNPROVEN"))
                continue
            group=proofs[0]
            governor_edges=arguments[group["id"]]
            owner=group
            visited=set()
            while owner and owner["kind"]!="CLAUSE" and owner["id"] not in visited:
                visited.add(owner["id"])
                owner=nodes.get(owner.get("parent"))
            clause_ref=owner["id"] if owner and owner["kind"]=="CLAUSE" else None
            inventory.append(dict(turn_id=turn_id,mention_ref=group["id"],span=group["span"],
                                  clause_ref=clause_ref,
                                  relations=[dict(source_ref=e["head"],target_ref=e["dependent"],role=e["relation"],
                                                  provenance=e["source_rule"]) for e in governor_edges],
                                  roles=sorted({e["relation"] for e in governor_edges}),entity_ref=mention["entity_ref"],
                                  features=mention.get("features",{}),forms=mention.get("pronoun_forms"),
                                  provenance=mention["provenance"]))

    current=parse_utterance(current_text,language=language).structural_analysis

    current = dict(current)
    if "antecedent_candidates" not in current:
        from .x68_reference_candidates import antecedent_candidates
        current["antecedent_candidates"] = antecedent_candidates(current_text, current)
    answer=[]
    for binding in current.get("antecedent_candidates",[]):
        a,b=binding["span"]
        surface=current_text[a:b].casefold()
        candidates={}
        for evidence in inventory:
            forms=evidence["forms"]
            if forms is not None and surface not in {form.casefold() for form in forms}:
                continue
            if any(wanted and actual and actual not in {wanted,"inv"}
                   for key,wanted in binding["constraints"].items()
                   if (actual:=evidence["features"].get(key))):
                continue
            candidates.setdefault(evidence["entity_ref"],[]).append(evidence)
        # Context closes only the supplied discourse inventory, not later
        # references or unannotated local candidates in the current turn.
        later_nominal=any(g["kind"]=="NP" and g["span"][0]>=b for g in current["groups"])
        exhaustive=(inventory_complete and not rejected and not binding["candidates"]
                    and not later_nominal)
        refs=sorted(candidates)
        answer.append(dict(mention_ref=binding["mention_ref"],span=binding["span"],clause_ref=binding["clause_ref"],
                           candidates=[dict(entity_ref=ref,mentions=candidates[ref]) for ref in refs],
                           local_candidates=binding["candidates"],constraints=binding["constraints"],
                           exhaustive=exhaustive,
                           selected=refs[0] if exhaustive and len(refs)==1 else None,
                           external_reference_possible=not exhaustive,verified_fact=False,
                           source_rule="explicit_scoped_discourse_inventory",semantic_resolution=False))
    return dict(bindings=answer,rejected=rejected,authority="KX108_ONLY",memory_write=False,verified_fact=False)
