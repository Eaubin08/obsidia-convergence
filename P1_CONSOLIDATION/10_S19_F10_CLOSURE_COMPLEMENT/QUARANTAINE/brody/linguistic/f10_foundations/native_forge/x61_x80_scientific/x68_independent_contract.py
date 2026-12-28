def evaluate_context(case,method):
    if method is None:
        return "FAIL","CONTEXT_ROUTE_ABSENT"
    args=dict(current_text=case["text"],language=case["language"],scope_id="scene",
              inventory_complete=case["inventory_complete"])
    result=method(case["turns"],**args)
    links=result["bindings"]
    if len(links)!=1:
        return "FAIL","MISSING_OR_MULTIPLICATE_PRONOUN"
    binding=links[0]
    gold=case["oracle"]
    actual={"candidate_refs":[d["entity_ref"] for d in binding["candidates"]],
            "mention_span":binding["span"],"selected":binding["selected"],"exhaustive":binding["exhaustive"]}
    valid=all(m["turn_id"]=="origin" and m["provenance"].startswith("independent_scene:") and m["clause_ref"]
              and all(e["source_ref"] and e["target_ref"]==m["mention_ref"] and e["provenance"] for e in m["relations"])
              for c in binding["candidates"] for m in c["mentions"])
    if not valid or result["memory_write"] or result["verified_fact"] or binding["semantic_resolution"]:
        return "FAIL","INVALID_PROVENANCE_OR_AUTHORITY"
    if actual!=gold or result["rejected"]:
        return "PARTIAL","DIFFERENT_CANDIDATES_OR_SCOPE"
    reordered=method(list(reversed(case["turns"])),**args)
    if reordered!=result:
        return "PARTIAL","OUT_OF_SCOPE_ORDER_CHANGED_RESULT"
    return "PASS",""

def evaluate_voice(case, parse):
    a=parse(case["text"],language=case["language"]).structural_analysis
    gold=case["oracle"]
    if gold["voice"]=="PASSIVE":
        matched=[g["verbal_chain"] for g in a["groups"] if g.get("verbal_chain",{}).get("voice")=="PASSIVE"]
        if len(matched)!=1:
            return "FAIL","PASSIVE_MISSING"
        c=matched[0]
        actual=((c.get("patient") or {}).get("text"),(c.get("agent") or {}).get("text"),c["lexical_part"]["surface"])
        passed=actual==(gold["subject"],gold["agent"],gold["participle"])
        return ("PASS","") if passed else ("PARTIAL","ROLE_OR_PARTICIPLE")
    reading=[r for r in a["alternatives"] if r.get("kind")=="PASSIVE_EVENT_OR_RESULT_STATE"]
    if len(reading)!=1 or reading[0].get("selected") is not None:
        return "FAIL","VOICE_ALTERNATIVES_LOST"
    candidate=reading[0]
    if {r["voice"] for r in candidate["candidates"]}!={"PASSIVE","COPULAR"}:
        return "FAIL","VOICE_OPTION_MISSING"
    passive=next(r for r in candidate["candidates"] if r["voice"]=="PASSIVE")
    actual=(passive.get("patient_candidate") or {}).get("text")
    if passive.get("agent") or (actual and actual.casefold()!=gold["subject"]):
        return "FAIL","FALSE_PATIENT_OR_AGENT"
    if gold.get("negative_control"):
        return "PASS",""
    by_id={g["id"]:g for g in a["groups"]}
    bound=by_id.get(candidate.get("grammatical_subject_ref"),{})
    return ("PASS","") if actual==gold["subject"] and bound.get("raw")==gold["subject"] else (
        "PARTIAL","LOCAL_PATIENT_ANCHOR_MISSING")
