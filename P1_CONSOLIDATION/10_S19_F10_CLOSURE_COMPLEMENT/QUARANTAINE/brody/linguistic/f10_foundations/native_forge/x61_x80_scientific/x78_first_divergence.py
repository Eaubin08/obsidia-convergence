def noun_span(case):
    groups = {g["id"]:g for g in case.get("groups", [])}
    return [(edge["relation"],groups[edge["dependent"]]["span"])
            for edge in case.get("dependencies",[]) if edge["dependent"] in groups]

def referent(case):
    scene = case["contract"]["scene"]
    target = scene["oracle"]["mention_span"]
    result = case["reference"]
    bindings = [b for b in result["bindings"] if b["span"] == target]
    return bindings[0] if len(bindings)==1 else {}

def classify(a,b):
    """Locate the earliest evidenced discrepancy, leave undecided cases open."""
    c = a["contract"]
    if "scene" in c:
        old, new = referent(a), referent(b)
        expected = c["scene"]["oracle"]
        old_refs = {v["entity_ref"] for v in old.get("candidates",[])}
        later_nominals = [g for g in a["groups"] if g["kind"]=="NP"
                          and g["span"][0] >= expected["mention_span"][1]]
        if not old:
            return "PRONOMINAL_ANCHOR", "EXPECTED_PRONOUN_BINDING_ABSENT"
        if set(expected["candidates"]) != old_refs:
            return "CONTEXTUAL_ANTECEDENT_DOMAIN", "DECLARED_AND_OBSERVED_CANDIDATE_SETS_DIFFER"
        if expected["exhaustive"] and not old["exhaustive"] and later_nominals:
            return "LEXICON_TO_GROUP_OR_PREDICATE", "LATER_NOMINAL_BLOCKED_REFERENCE_EXHAUSTIVENESS"
        if new == old:
            return "CONTEXTUAL_CONTRACT", "REFERENCE_STATE_DIFFERS_UNADJUDICATED"
        return "CONTEXTUAL_CONTRACT", "REFERENCE_STATE_DIFFERS"
    if a["family"]=="objects_recipients":
        span = c.get("direct_object_span")
        if span and not any(g["kind"]=="NP" and g["span"]==span for g in a["groups"]):
            return "NOMINAL_GROUP_CONSTRUCTION", "EXPECTED_OBJECT_GROUP_SPAN_ABSENT"
        if span and ("DIRECT_OBJECT",span) not in noun_span(a):
            return "ARGUMENT_RELATION", "OBJECT_EDGE_SPAN_MISMATCH"
        return "ARGUMENT_OR_VOICE_SCOPE", "OBLIQUE_OR_PASSIVE_RELATION_MISMATCH"
    if a["family"]=="grammar_correction":
        for token in a["tokens"]:
            numbers={m.get("number") for m in token.get("nature_analyses",[]) if m.get("pos")=="noun"}
            if (a["language"]=="en" and token["raw"].casefold()=="letters" and
                a["text"].casefold().startswith("the ") and {"sg","pl"}<=numbers):
                return "ORACLE_INTENDED_NUMBER", "NOMINAL_NUMBER_AMBIGUITY_PRESERVED"
        return "GROUP_TO_AGREEMENT_OR_ADVICE", "ADVISORY_EXPECTATION_MISMATCH"
    return "VOICE_OR_LEXICAL_ALTERNATIVE", "ALTERNATIVE_EXPECTATION_MISMATCH"
