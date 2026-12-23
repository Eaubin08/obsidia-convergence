"""Consultative, source-bound candidate links from the native P1 graph."""
import re


def _features(token, category):
    rows=token.get("nature_analyses",[])
    aliases={"noun":{"noun","nom"},"pronoun":{"pronoun","pro","pron"}}
    return [r for r in rows if str(r.get("pos","")).lower() in aliases[category]]


def _compatible(expected, rows):
    """Incomplete evidence cannot exclude an otherwise accessible mention."""
    if not rows:
        return True
    for item in rows:
        if all(not wanted or not item.get(key) or item[key] in {wanted,"inv"}
               for key,wanted in expected.items()):
            return True
    return False


def antecedent_candidates(text, analysis):
    """Project earlier subject/object mentions in one written sentence.

    The result preserves exophora and leaves contextual and later references
    unresolved. Candidate inclusion is evidence of compatibility only.
    """
    groups={g["id"]:g for g in analysis.get("groups",[])}
    tokens={t["id"]:t for t in analysis.get("tokens",[])}
    edges=analysis.get("dependencies",[])
    clauses=[g for g in groups.values() if g["kind"]=="CLAUSE"]

    def location(span):
        parents=[g for g in clauses if g["span"][0]<=span[0]<span[1]<=g["span"][1]]
        if not parents:
            return None
        smallest=min(g["span"][1]-g["span"][0] for g in parents)
        matches=[g for g in parents if g["span"][1]-g["span"][0]==smallest]
        return matches[0]["id"] if len(matches)==1 else None

    def anchor(group):
        return group["span"],location(group["span"])

    nominals={}
    for edge in edges:
        group=groups.get(edge.get("dependent"),{})
        if edge["relation"] in {"SUBJECT","DIRECT_OBJECT"} and group.get("kind")=="NP" and edge.get("source_rule"):
            tok=tokens.get(group.get("head_token_ref"),{})
            if tok:
                nominals.setdefault(group["id"],(group,tok,set()))[2].add(edge["relation"])

    out=[]
    seen=set()
    for edge in edges:
        if edge["relation"]!="SUBJECT" or not edge.get("source_rule"):
            continue
        ref=edge["dependent"]
        mention=groups.get(ref) or tokens.get(ref)
        if not mention:
            continue
        tok=tokens.get(mention.get("head_token_ref",ref),{})
        if mention.get("kind")!="PRONOUN" and str(tok.get("selected_nature","")).upper()!="PRONOUN":
            continue
        target,clause=anchor(mention)
        if not clause or ref in seen:
            continue
        seen.add(ref)
        agreement=[a for a in analysis.get("agreements",[]) if a.get("kind") in {"SUBJECT_VERB","SUBJECT_AUXILIARY"}
                   and (a.get("predicate_ref")==edge["head"] or a.get("dependent")==edge["head"])
                   and a.get("status")=="COMPATIBLE"]
        persons={a.get("expected_person") for a in agreement if a.get("expected_person")}
        if persons and persons!={"3"}:
            continue
        # In the absence of person evidence, this path cannot decide whether
        # a pronoun refers to a participant in the current exchange.
        if persons!={"3"}:
            continue
        forms=_features(tok,"pronoun")
        nums={a.get("expected_number") for a in agreement if a.get("expected_number")}
        gender={r.get("gender") for r in forms if r.get("gender")}
        # Agreement number is not referent number (e.g. English singular they).
        # Use a separately attested lexical number only when unambiguous and
        # morphologically distinct from a merely finite agreement feature.
        lexical_numbers={r.get("number") for r in forms if r.get("number")}
        number=next(iter(lexical_numbers)) if len(lexical_numbers)==1 else None
        constraints={"number":number,"gender":next(iter(gender)) if len(gender)==1 else None}
        candidates=[]
        for g,n,roles in sorted(nominals.values(),key=lambda x:(x[0]["span"],x[0]["id"])):
            span,host=anchor(g)
            if not host or span[1]>target[0] or re.search(r"[.!?]",text[span[1]:target[0]]):
                continue
            if _compatible(constraints,_features(n,"noun")):
                candidates.append(dict(group_ref=g["id"],head_token_ref=n["id"],span=span,
                                       clause_ref=host,roles=sorted(roles)))
        out.append(dict(mention_ref=ref,span=target,clause_ref=clause,candidates=candidates,
                        agreement_numbers=sorted(nums),constraints=constraints,
                        selected=None,external_reference_possible=True,exhaustive=False,
                        source_rule="preceding_source_bound_nominal_arguments",
                        semantic_resolution=False,verified_fact=False))
    return out


def anchor_voice_alternatives(text, analysis):
    """Bind an existing ambiguous reading to its unique native predicate and clause."""
    chains={}
    groups={g["id"]:g for g in analysis.get("groups",[])}
    for group in groups.values():
        chain=group.get("verbal_chain") or {}
        lexical=chain.get("lexical_part") or {}
        clause=groups.get(group.get("parent"),{})
        if chain.get("voice")=="AMBIGUOUS" and lexical.get("span") and clause.get("kind")=="CLAUSE":
            chains.setdefault(tuple(lexical["span"]),[]).append((group,clause))
    alternatives=[]
    for alt in analysis.get("alternatives",[]):
        if alt.get("kind")!="PASSIVE_EVENT_OR_RESULT_STATE":
            alternatives.append(alt)
            continue
        choices=chains.get(tuple(alt.get("span",[])),[])
        if len(choices)==1:
            predicate,clause=choices[0]
            subjects={d["dependent"] for d in analysis["dependencies"]
                      if d["head"]==predicate["id"] and d["relation"]=="SUBJECT" and d.get("source_rule")}
            if len(subjects)==1:
                subject_ref=next(iter(subjects))
                subject=groups.get(subject_ref) or next(
                    (t for t in analysis.get("tokens",[]) if t["id"]==subject_ref),None)
                chain=predicate["verbal_chain"]
                finite=(chain.get("finite_auxiliary") or {}).get("span")
                bridge=text[subject["span"][1]:finite[0]] if subject and finite else ""
                if subject and finite and not re.search(r"[.!?;]|\b(and|but)\b",bridge,re.I):
                    alt={**alt,"predicate_group_ref":predicate["id"],"source_clause_ref":clause["id"],
                         "grammatical_subject_ref":subject_ref,
                         "source_rule":"existing_voice_candidate_and_local_subject"}
                elif subject and finite:
                    # The left-clause nominal is not evidence for the patient
                    # of an unsegmented right clause. Keep the voice readings.
                    alt={**alt,"patient_attachment":"UNRESOLVED",
                         "candidates":[{**c,"patient_candidate":None} if c.get("voice")=="PASSIVE" else c
                                       for c in alt.get("candidates",[])]}
        alternatives.append(alt)
    return alternatives
