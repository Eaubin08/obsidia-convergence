def build(row,geometry,rules):
    tree=row["tree"]
    text=row["text"]
    lang=row["language"]
    blocks=[]
    if tree["type"]=="SUBORD_CHAIN" and tree["clause_count"]>2:
        blocks.append("TEMPORAL_HOST_ALTERNATIVES_NOT_ADJUDICATED")
    if tree["type"]=="COORD_CHAIN" and tree["clause_count"]>2 and any(j.strip() in {"but","mais"} for j in tree["connectors"]):
        blocks.append("ADVERSATIVE_GROUPING_NOT_ADJUDICATED")
    clauses=[]
    for child,feat,bounds in zip(tree["clauses"],row["oracle"]["features"],geometry["clause_content_spans"],strict=True):
        spec=child["clauses"][0]
        if spec["subject"]["number"]!=feat["number"] or any(spec["predicate"][k]!=feat[k] for k in ("voice","complement","aspect")):
            blocks.append("AST_FEATURE_MISMATCH")
        if (spec["predicate"]["polarity"]=="NEGATIVE")!=feat["negated"]:
            blocks.append("AST_POLARITY_MISMATCH")
        if spec["subject"]["shape"]=="PRONOUN":
            blocks.append("REFERENT_OR_ADMISSIBLE_ANTECEDENTS_MISSING")
        if feat["voice"]=="PASSIVE":
            blocks.append("PASSIVE_EVENT_RESULT_AND_AGENT_ALTERNATIVES_NOT_ADJUDICATED")
        a,b=bounds
        local_text=text[a:b]
        modified={**feat}
        for key in ("subject_span","head_span"):
            modified[key]=[v-a for v in feat[key]]
        request=None
        try:
            canonical=local_text[:1].upper()+local_text[1:]+"."
            request=rules.generation_reference(canonical, child, [modified])["leaves"][0]
            if text[slice(*feat["subject_span"])].casefold()!=feat["subject_text"].casefold():
                raise ValueError("INDEPENDENT_SUBJECT_MISMATCH")
            if text[slice(*feat["head_span"])].casefold()!=feat["head_text"].casefold():
                raise ValueError("INDEPENDENT_PREDICATE_MISMATCH")
        except ValueError as error:
            blocks.append(str(error))
        try:
            nominals=rules.role_reference(text,child,[feat],[bounds])
        except ValueError as error:
            nominals=[]
            blocks.append(str(error))
        if any(n["role"]=="SUBJECT" and n["head"][1]!=feat["subject_span"][1] for n in nominals):
            blocks.append("SUBJECT_HEAD_NOT_DETERMINED")
        comp=feat["complement"]
        cspan=None
        if comp=="OBJECT":
            cspan=rules.lexical_span(text,bounds,rules.OBJECT[lang])
        if comp=="PP":
            cspan=rules.lexical_span(text,bounds,rules.PP[lang]+rules.OBJECT[lang])
        if comp=="PREDICATIVE" and request and request["obj"]:
            cspan=rules.lexical_span(text,bounds,request["obj"])
        if feat["complement"]=="PREDICATIVE" and child.get("predicate_form")!="ADJECTIVE":
            blocks.append("PARTICIPIAL_ALTERNATIVES_NOT_ADJUDICATED")
        clauses.append(dict(span=bounds,subject=feat["subject_span"],predicate=feat["head_span"],
                            complement=comp,complement_span=cspan,nominals=nominals,
                            realized_request=request,aspect=feat["aspect"],negative=feat["negated"],
                            voice=feat["voice"],number=feat["number"],lemma=feat["lemma"]))
    return dict(**{k:row[k] for k in ("id","family","language","series","text")}, clauses=clauses,
                geometry=geometry, connectors=tree["connectors"], topology=tree["type"],
                blockers=sorted(set(blocks)))
