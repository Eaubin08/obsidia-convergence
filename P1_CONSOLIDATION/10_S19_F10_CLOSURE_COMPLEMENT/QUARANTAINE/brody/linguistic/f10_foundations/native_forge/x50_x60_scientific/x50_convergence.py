
from ..x49_morphology.morph_constraint_engine import (
    compose_constraints,
    rules_for,
    norm_feature,
)


def finite_subject_anchor(analysis, np_span, predicate_span, anchor_candidates, predicate_head):
    """Require one explicit subject edge and one finite form in that chain."""
    if not np_span or not predicate_span:
        return None,"MISSING_ORACLE_ANCHOR"
    nodes={g["id"]:g for g in analysis.get("groups",())}
    tokens={t["id"]:t for t in analysis.get("tokens",())}
    subject={g["id"] for g in nodes.values() if g["kind"]=="NP" and tuple(g["span"])==np_span}
    matches={}
    clause_refs=set()
    for e in analysis.get("dependencies",()):
        if e["relation"]!="SUBJECT" or e["dependent"] not in subject:
            continue
        head=nodes.get(e["head"],{})
        if predicate_span not in anchor_candidates(head,predicate_head,tokens):
            continue
        matches[head["id"]]=head
        if e.get("source_clause_ref"):
            clause_refs.add(e["source_clause_ref"])
    if len(matches)!=1:
        return None,"NO_UNIQUE_EXPLICIT_SUBJECT_EDGE"
    head=next(iter(matches.values()))
    chain=head.get("verbal_chain") or {}
    records=[d for name in ("finite_auxiliary","finite_verb") if (d:=chain.get(name))]
    spans={tuple(d["span"]) for d in records if d.get("span")}
    if len(spans)!=1:
        return None,"NO_UNIQUE_FINITE_FORM"
    finite=next(iter(spans))
    if sum(tuple(t["span"])==finite for t in tokens.values())!=1:
        return None,"FINITE_TOKEN_NOT_UNIQUE"
    if len(clause_refs)>1:
        return None,"CONFLICTING_SOURCE_CLAUSES"
    clause=nodes.get(next(iter(clause_refs),head.get("parent")),{})
    while clause and clause.get("kind")!="CLAUSE":
        clause=nodes.get(clause.get("parent"),{})
    if clause.get("kind")!="CLAUSE":
        return None,"NO_BOUND_CLAUSE"
    if not clause["span"][0]<=finite[0]<finite[1]<=clause["span"][1]:
        return None,"FINITE_FORM_OUTSIDE_CLAUSE"
    return finite,"FINITE_FORM_FROM_EXPLICIT_SUBJECT_CHAIN"


def couple_nominal_subject(nominal, slots, subject_result):
    """Join independently viable assignments on the original noun identity."""
    if not subject_result["compatible_configurations"]:
        return {"status":"INSUFFICIENT_SUBJECT_EVIDENCE" if not subject_result.get("rejected_configurations")
                else "SUBJECT_CONTRADICTION","configurations":[]}
    if not nominal["compatible_configurations"]:
        return {"status":"NO_VIABLE_NOMINAL_ASSIGNMENT","configurations":[]}
    subject=subject_result["compatible_configurations"]
    by_id={n["candidate_id"]:n["noun_candidate_id"] for n in slots}
    by_noun={}
    for item in subject:
        by_noun.setdefault(by_id[item["configuration"]["subject"]],[]).append(item)
    out=[]
    for assignment in nominal["compatible_configurations"]:
        for matching in by_noun.get(assignment["configuration"].get("noun"),[]):
            if len(out)>=512:
                return {"status":"JOINT_BUDGET_HOLD","configurations":[]}
            out.append({"configuration":{**assignment["configuration"],"verb":matching["configuration"]["verb"]},
                        "unresolved":[*assignment["unresolved"],*matching["unresolved"]]})
    if not out:
        status="NO_SHARED_WITNESS"
    elif any(item["unresolved"] for item in out):
        status="COMPATIBLE_UNDERDETERMINED"
    elif len(out)==1:
        status="COMPATIBLE_UNIQUE_CONFIGURATION"
    else:
        status="AMBIGUOUS_COMPATIBLE"
    return {"status":status,"configurations":out}


def finite_agreement_candidates(language, span, surface, role_candidates):
    """Use the producer's closed paradigm as paired person/number evidence."""
    if language != "en":
        return role_candidates
    from brody.linguistic.english_grammar import _BE, _HAVE, _DO
    written=surface.casefold()
    for lemma, paradigm in (("be",_BE),("have",_HAVE),("do",_DO)):
        if written not in paradigm:
            continue
        return [{"candidate_id":f"closed:{span[0]}:{span[1]}:{person}:{number}",
                 "role":"verb","lemma":lemma,"number":number,"person":person,
                 "span":list(span),"surface_form":surface,
                 "evidence_basis":"P1_FINITE_CHAIN_CLOSED_ENGLISH_PARADIGM",
                 "source_id":"closed_english_auxiliary_paradigm"}
                for person,number in sorted(paradigm[written])]
    return role_candidates


def nominal_context(slots):
    """Constrain blank noun gender only from explicitly agreeing adjectives."""
    result=compose_constraints(slots,rules_for("fr",slots),candidate_budget=512)
    if not result["compatible_configurations"]:
        return [],"NO_WITNESS"
    by_id={c["candidate_id"]:c for values in slots.values() for c in values}
    derived=[]
    for viable in result["compatible_configurations"]:
        cfg=viable["configuration"]
        noun=by_id[cfg["noun"]]
        value,knowledge=norm_feature(noun.get("gender"))
        if value is not None or knowledge not in {"MISSING","OPAQUE:blank"}:
            return [],"LEXICAL_OR_OPAQUE_NOMINAL_VALUE"
        witnessed={}
        for role,cid in cfg.items():
            if role.startswith("adjective"):
                a=by_id[cid]
                val,_=norm_feature(a.get("gender"))
                if val:
                    witnessed[cid]={"gender":val,"source_id":a["source_id"],"span":a["span"]}
        genders={w["gender"] for w in witnessed.values()}
        if len(genders)!=1:
            return [],"NO_UNIQUE_CONTEXTUAL_GENDER"
        derived.append({"noun_candidate":cfg["noun"],"nominal_span":noun["span"],"witnesses":witnessed,
                        "value":next(iter(genders))})
    if len({v["value"] for v in derived})!=1:
        return [],"CONFLICTING_CONTEXTUAL_GENDERS"
    return derived,"UNIQUE_CONTEXTUAL_GENDER_ACROSS_VIABLE_CONFIGURATIONS"


def copular_clause(tree, clause, rng, base):
    aspect = tree["aspect"]
    seed = dict(tree, aspect="SIMPLE", question=False, polarity="POSITIVE")
    affirmative, feature = base(seed, clause, rng)
    subject = feature["subject_text"]
    attribute = affirmative.rsplit(" ", 1)[-1]
    singular = feature["number"] == "sg"
    negative = tree["polarity"] == "NEGATIVE"
    question = tree["question"]
    lang = tree["lang"]
    forms = {
        "en": {
            "SIMPLE": ("is" if singular else "are", ""),
            "PAST": ("was" if singular else "were", ""),
            "PERFECT": ("has" if singular else "have", "been"),
            "PROGRESSIVE": ("is" if singular else "are", "being"),
        },
        "fr": {
            "SIMPLE": ("est" if singular else "sont", ""),
            "PAST": ("était" if singular else "étaient", ""),
            "PERFECT": ("a" if singular else "ont", "été"),
            "PROGRESSIVE": ("est" if singular else "sont", "en train d'être"),
        },
    }
    finite, tail = forms[lang][aspect]
    if lang == "en" and question:
        prefix = finite.capitalize() + " "
        subject_start = len(prefix)
        text = prefix + subject
        finite_start = 0
    else:
        prefix = "Est-ce que " if question else ""
        subject_start = len(prefix)
        text = prefix + subject + " "
        if lang == "fr" and negative:
            text += "n'" if finite[0] in "aeéêiouy" else "ne "
        finite_start = len(text)
        text += finite
    if negative:
        text += " not" if lang == "en" else " pas"
    head = finite
    start = finite_start
    if tail:
        text += " " + tail
        head = tail.split()[-1].removeprefix("d'")
        start = len(text)-len(head)
    text += " " + attribute
    return text, dict(feature, subject_span=[subject_start, subject_start+len(subject)],
                      head_span=[start,start+len(head)], head_text=text[start:start+len(head)],
                      finite_auxiliary_span=[finite_start,finite_start+len(finite)],
                      finite_auxiliary_text=text[finite_start:finite_start+len(finite)],
                      aspect=aspect, requested_aspect=aspect, realized_aspect=aspect, negated=negative)


def analyze_surface(text, feature, language):
    a,b = feature["finite_auxiliary_span"]
    c,d = feature["head_span"]
    finite, head = text[a:b].casefold(),text[c:d].casefold()
    if head in {"been","été"} and finite in {"has","have","a","ont"}:
        return "PERFECT"
    if head in {"being","être"} and finite in {"is","are","est","sont"}:
        return "PROGRESSIVE"
    if head == finite and finite in {"was","were","était","étaient"}:
        return "PAST"
    if head == finite and finite in {"is","are","est","sont"}:
        return "SIMPLE"
    raise ValueError((text, finite, head, language))
