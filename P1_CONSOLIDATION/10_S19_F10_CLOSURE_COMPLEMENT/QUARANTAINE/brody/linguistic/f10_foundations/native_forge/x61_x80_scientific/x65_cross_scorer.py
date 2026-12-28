import re

COMP={
    "DIRECT_OBJECT":"OBJECT","OBLIQUE":"PP","SUBJECT_ATTRIBUTE":"PREDICATIVE",
    "PREDICATIVE_COMPLEMENT":"PREDICATIVE","ATTRIBUTE":"PREDICATIVE",
    "RECIPIENT":"RECIPIENT","INDIRECT_OBJECT":"INDIRECT_OBJECT","TRANSFERRED_THEME":"THEME",
}

NP_ROLE={"GRAMMATICAL_SUBJECT":"SUBJECT","NOMINAL_COMPLEMENT_HEAD":"OBLIQUE_COMPLEMENT"}

ASPECT={
    "en":{"SIMPLE":"PRESENT","PAST":"PAST","PERFECT":"PERFECT","PROGRESSIVE":"PROGRESSIVE"},
    "fr":{"SIMPLE":"PRESENT","PAST":"COMPOUND_PAST","PERFECT":"COMPOUND_PAST","PROGRESSIVE":"PROGRESSIVE"},
}

def expected_facts(r):
    facts=set()
    for i,c in enumerate(r["clauses"]):
        facts.add(("clause",i,*c["span"]))
        p=tuple(c["predicate"])
        facts.add(("predicate",i,p))
        facts.add(("subject",p,tuple(c["subject"])))
        if c["complement_span"]:
            facts.add(("complement",p,c["complement"],tuple(c["complement_span"])))
        facts.add(("polarity",p,c["negative"]))
        aspect=ASPECT[r["language"]][c["aspect"]]
        if r["language"]=="fr" and c["complement"]=="PREDICATIVE" and c["aspect"]=="PAST":
            aspect="IMPERFECT"
        facts.add(("aspect",p,aspect))
        facts.add(("agreement",p,"3",c["number"]))
        tail=r["text"][c["subject"][1]:c["span"][1]].lstrip()
        finite=re.match(r"(?:(?:ne )|(?:n['’]))?([^\W\d_]+)",tail,re.I)
        assert finite,r["id"]
        facts.add(("finite",p,finite[1].casefold()))
        for n in c["nominals"]:
            span=tuple(n["span"])
            facts.add(("np",i,span,n["role"]))
            facts.add(("np_head",span,tuple(n["head"])))
            facts.add(("det",span,tuple(n["determiner"])))
            facts.update(("modifier",span,tuple(m)) for m in n["modifiers"])
            if n["role"]=="OBLIQUE_COMPLEMENT":
                facts.add(("pp_object",tuple(n["governor"]),span))
    facts.update(("clause_link",*link) for link in r["geometry"]["links"])
    return facts

def observed_facts(r,a):
    facts=set()
    nodes={g["id"]:g for g in a.get("groups",[])}
    tokens={t["id"]:t for t in a.get("tokens",[])}
    index={**nodes,**tokens}
    gold=[tuple(c["span"]) for c in r["clauses"]]
    scopes={}

    def span(ref):
        return tuple(index.get(ref,{}).get("span",[]))

    def containing(site):
        choices=[i for i,(start,end) in enumerate(gold) if site and start<=site[0]<site[1]<=end]
        return choices[0] if len(choices)==1 else -1

    def head(g):
        return span(g.get("head_token_ref")) or tuple(g.get("span",[]))

    for g in nodes.values():
        if g["kind"]!="CLAUSE":
            continue
        left,right=g.get("local_span",g["span"])
        # A clause can include its written introducer, but not neighboring content.
        m=[i for i,(start,end) in enumerate(gold)
           if right==end and r["geometry"]["connector_spans"][i][0]<=left<=start]
        i=m[0] if len(m)==1 else -1
        scopes[g["id"]]=i
        facts.add(("clause",i,*(gold[i] if i>=0 else (left,right))))
    predicates={}
    for g in nodes.values():
        g_id=g["id"]
        if g["kind"]=="NP":
            extent=span(g_id)
            role=NP_ROLE.get(g.get("function"),g.get("function"))
            facts.add(("np",containing(extent),extent,role))
            facts.add(("np_head",extent,head(g)))
            if any(child not in nodes or nodes[child].get("parent")!=g_id for child in g.get("children",[])):
                facts.add(("child_link_invalid",extent))
        if g["kind"]=="PP" and any(child not in nodes or nodes[child].get("parent")!=g_id for child in g.get("children",[])):
            facts.add(("child_link_invalid",span(g_id)))
        chain=g.get("verbal_chain") or {}
        if not chain:
            continue
        lexical=chain.get("lexical_part") or {}
        copula=chain.get("voice")=="COPULAR"
        order=("finite_auxiliary","finite_verb","lexical_part") if (
            copula and lexical.get("surface") not in {"been","being"}
        ) else ("lexical_part","finite_verb","finite_auxiliary")
        predicate=next((tuple(chain[k]["span"]) for k in order if chain.get(k) and chain[k].get("span")),head(g))
        predicates[g_id]=predicate
        i=containing(predicate)
        facts.add(("predicate",i,predicate))
        # The observed parent must still own the predicate after remapping.
        parent=g.get("parent")
        if nodes.get(parent,{}).get("kind")=="COPULAR_CONSTRUCTION":
            parent=nodes[parent].get("parent")
        if scopes.get(parent,-1)!=i:
            facts.add(("predicate_clause_parent_invalid",predicate))
        if chain.get("voice") in {"PASSIVE","AMBIGUOUS"} or chain.get("selected_referent"):
            facts.add(("unsupported_committed_reading",predicate))
        if "negative" in chain:
            facts.add(("polarity",predicate,chain["negative"]))
        aspect=chain.get("aspect") or chain.get("tense_aspect")
        if r["language"]=="en" and aspect in {"SIMPLE","COPULAR"}:
            aspect=chain.get("tense")
        pred_token=tokens.get(g.get("head_token_ref"),{})
        if r["language"]=="fr" and copula and aspect=="PAST" and any(
             v.get("tense")=="imperfect" and v.get("mood")=="indicative"
             for v in pred_token.get("nature_analyses",[])):
            aspect="IMPERFECT"
        if aspect:
            facts.add(("aspect",predicate,aspect))
        finite=chain.get("finite_auxiliary") or chain.get("finite_verb")
        if not finite and chain.get("lexical_part",{}).get("form") in {"finite","FINITE","finite_verb","present","past"}:
            finite=chain["lexical_part"]
        if finite and finite.get("span"):
            written=r["text"][slice(*finite["span"])]
            facts.add(("finite",predicate,re.sub(r"^n['’]","",written.casefold())))
    for ag in a.get("agreements",[]):
        if ag.get("kind") not in {"SUBJECT_VERB","SUBJECT_AUXILIARY"}:
            if ag.get("status")=="INCOMPATIBLE":
                facts.add(("nominal_disagreement",span(ag.get("head")),span(ag.get("dependent"))))
            continue
        ref=ag.get("predicate_ref")
        if ref not in predicates:
            ref=ag.get("dependent")
        p=predicates.get(ref)
        if p and ag.get("status")=="COMPATIBLE":
            facts.add(("agreement",p,ag.get("expected_person"),ag.get("expected_number")))
        elif ag.get("status")=="INCOMPATIBLE":
            facts.add(("verb_disagreement",p))
    for edge in a.get("dependencies",[]):
        h,d,rel=(edge.get(k) for k in ("head","dependent","relation"))
        if rel=="SUBJECT" or rel in COMP:
            if h not in predicates:
                facts.add(("unbound_argument",rel,span(h),span(d)))
                continue
            if rel=="SUBJECT":
                facts.add(("subject",predicates[h],span(d)))
            else:
                ds=head(nodes.get(d,{})) if COMP[rel]=="PREDICATIVE" else span(d)
                facts.add(("complement",predicates[h],COMP[rel],ds))
        elif rel=="OBLIQUE_COMPLEMENT":
            facts.add(("pp_object",span(h),span(d)))
        elif rel=="DETERMINER" or (rel=="MODIFIER" and nodes.get(h,{}).get("kind")=="NP"):
            facts.add(("det" if rel=="DETERMINER" else "modifier",span(h),span(d)))
        elif rel in {"RELATIVE_CLAUSE","RELATIVE_ATTACHMENT","COREFERENCE","PASSIVE_AGENT","PASSIVE_PATIENT"}:
            facts.add(("unexpected_relation",rel,span(h),span(d)))
        elif rel in {"COORDINATION","SUBORDINATION"}:
            facts.add(("clause_link",rel,scopes.get(h,-1),scopes.get(d,-1)))
    return facts

def metrics(tp,fp,fn):
    def ratio(n,d):
        return round(n/d,6) if d else None
    return dict(precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),
                **{f"F{b:g}":ratio((1+b*b)*tp,(1+b*b)*tp+fp+b*b*fn) for b in (.5,1,2,3)})
