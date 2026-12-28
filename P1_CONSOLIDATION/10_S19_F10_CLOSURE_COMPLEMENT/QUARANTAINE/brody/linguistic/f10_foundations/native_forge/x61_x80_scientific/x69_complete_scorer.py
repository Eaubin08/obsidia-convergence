
import json

from .x65_cross_scorer import (
    expected_facts,
    observed_facts,
)

from .x66_scope_contract import (
    scope_expected,
    scope_actual,
)

def gold_facts(row):
    facts=expected_facts(row)|scope_expected(row)
    if row["scope_extension"].get("temporal"):
        facts.remove(("clause_link","SUBORDINATION",1,0))
    for c in row["clauses"]:
        predicate=tuple(c["predicate"])
        # The oracle's explicit written finite anchor supersedes the legacy
        # inference from the source substring after the subject.
        facts={f for f in facts if not (f[0]=="finite" and f[1]==predicate)}
        facts.add(("finite",predicate,c["finite"]))
        if c["voice"].startswith("PASSIVE"):
            facts.update(("voice_option",predicate,v) for v in c["expected_voices"])
            facts.add(("voice_patient",predicate,tuple(c["subject"])))
            if c["agent_span"]:
                facts.add(("voice_agent",predicate,tuple(c["agent_span"])))
            if row["language"]=="fr":
                facts.add(("passive_auxiliary",predicate,"été"))
    q=row["context"]["oracle"]
    facts.update(("context_candidate",c) for c in q["candidates"])
    facts.add(("context_selection",q["selected"],q["exhaustive"],tuple(q["mention_span"])))
    return facts

def voice_details(row,a,observed):
    # Compare reading sets, preserving the producer's distinctions between
    # unselected candidates and asserted dependency endpoints.
    groups={g["id"]:g for g in a.get("groups",[])}
    chains={}
    for g in groups.values():
        chain=g.get("verbal_chain") or {}
        lexical=chain.get("lexical_part") or {}
        if lexical.get("span"):
            chains[tuple(lexical["span"])]=(g,chain)
    for p,(g,chain) in chains.items():
        if chain.get("voice")!="PASSIVE":
            continue
        observed.discard(("unsupported_committed_reading",p))
        observed.add(("voice_option",p,"PASSIVE"))
        if ("aspect",p,"SIMPLE_PASSIVE") in observed:
            observed.remove(("aspect",p,"SIMPLE_PASSIVE"));observed.add(("aspect",p,chain.get("tense")))
        for edge in a["dependencies"]:
            role=edge["relation"].lower()
            if edge["head"]==g["id"] and role in {"agent","patient"} and edge.get("source_rule"):
                span=tuple(groups.get(edge["dependent"],{}).get("span",()))
                candidate=tuple((chain.get(role) or {}).get("span",()))
                if span and span==candidate:
                    observed.add(("voice_"+role,p,span))
    for option in a.get("alternatives",[]):
        if option.get("kind")!="PASSIVE_EVENT_OR_RESULT_STATE":
            continue
        if row["language"]=="en":
            p=tuple(option.get("span",()))
            if option.get("selected") is not None or p not in chains:
                observed.add(("unsupported_committed_reading",p));continue
            g,chain=chains[p]
            observed.discard(("unsupported_committed_reading",p))
            if ("aspect",p,"AMBIGUOUS") in observed and chain.get("tense"):
                observed.remove(("aspect",p,"AMBIGUOUS"));observed.add(("aspect",p,chain["tense"]))
            for c in option["candidates"]:
                voice=c.get("voice")
                observed.add(("voice_option",p,"RESULT_STATE" if voice=="COPULAR" else voice))
                if c.get("agent"):
                    observed.add(("unexpected_selected_agent",p))
                patient=(c.get("patient_candidate") or {}).get("span")
                binding=groups.get(option.get("grammatical_subject_ref"),{}).get("span")
                if patient and patient==binding:
                    observed.add(("voice_patient",p,tuple(patient)))
        else:
            e=option.get("evidence_refs") or {}
            p=tuple(e.get("lexical_participle_span",()))
            if option.get("selected") is not None or p not in chains:
                observed.add(("unsupported_committed_reading",p));continue
            _,chain=chains[p]
            for c in option.get("interpretations",[]):
                if c["kind"]=="PASSIVE_EVENT_CANDIDATE":
                    observed.add(("voice_option",p,"PASSIVE"))
                    patient=groups.get(c.get("patient_group_ref"),{}).get("span")
                    if patient and not c.get("patient_role_selected"):
                        observed.add(("voice_patient",p,tuple(patient)))
                    if c.get("agent_role_selected"):
                        observed.add(("unexpected_selected_agent",p))
                elif c["kind"]=="RESULT_STATE_OR_ATTRIBUTE_CANDIDATE":
                    observed.add(("voice_option",p,"RESULT_STATE"))
            for s in e.get("intermediate_auxiliary_spans",[]):
                observed.add(("passive_auxiliary",p,row["text"][slice(*s)].casefold()))

def context_details(row,resolve,cache):
    c=row["context"]
    key=json.dumps({k:v for k,v in c.items() if k!="oracle"},sort_keys=True)
    if key not in cache:
        cache[key]=resolve(c["turns"],current_text=c["query"],language=row["language"],
                           scope_id=c["scope_id"],inventory_complete=c["inventory_complete"])
    out=cache[key]
    facts=set()
    valid=out["authority"]=="KX108_ONLY" and not out["memory_write"] and not out["verified_fact"] and not out["rejected"]
    for b in out["bindings"]:
        if not valid or b["semantic_resolution"] or b["verified_fact"]:
            facts.add(("invalid_context_authority",))
            continue
        for cand in b["candidates"]:
            if all(m["provenance"] and m["clause_ref"] and m["relations"] for m in cand["mentions"]):
                facts.add(("context_candidate",cand["entity_ref"]))
        facts.add(("context_selection",b["selected"],b["exhaustive"],tuple(b["span"])))
    return facts

FIRST={
    "clause":"PROPOSITION","predicate":"GROUPE_VERBAL","np":"GROUPE_NOMINAL","np_head":"GROUPE_NOMINAL",
    "det":"RELATIONS_NOMINALES","modifier":"RELATIONS_NOMINALES","agreement":"MORPHOLOGIE_ACCORD",
    "finite":"MORPHOLOGIE_FINIE","aspect":"CHAINE_VERBALE","polarity":"PORTEE_LOCALE",
    "clause_link":"COMPOSITION","coord_members":"COMPOSITION","coord_marker":"COMPOSITION",
    "coord_split":"COMPOSITION","temporal_marker":"PORTEE","temporal_host_domain":"PORTEE",
    "context_candidate":"INTERPRETATION","context_selection":"INTERPRETATION",
}
