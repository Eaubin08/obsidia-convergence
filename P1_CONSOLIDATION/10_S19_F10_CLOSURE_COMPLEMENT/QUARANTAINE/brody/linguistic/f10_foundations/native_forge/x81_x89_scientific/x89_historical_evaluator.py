from brody.linguistic.french_grammar import parse_utterance

def _eval_one(r):
    sa = parse_utterance(r["surface"], language=r["language"]).structural_analysis
    rels = [d["relation"] for d in sa["dependencies"]]
    b = sa.get("boundary", {})
    status = sa.get("status")
    cls = r["class"]
    ok = bool(b.get("readonly")) and b.get("decision_authority") == "KX108_ONLY"
    reason = ""

    if cls == "VALID":
        for cond in r["expected_relations"]:
            rel, val = cond.split(">=")
            if rels.count(rel) < int(val):
                ok = False
                reason = f"MISSING_{rel}"
                break
    elif cls == "AMBIGUOUS":
        if sa.get("verified_fact") is True:
            ok = False
            reason = "ARBITRARY_FACT_SELECTION"
        for a in sa.get("alternatives", []):
            if a.get("selected") is not None:
                ok = False
                reason = "ARBITRARY_ALT_SELECTION"
                break
    elif cls == "INVALID":
        if r["expected_invalidity"] == ["NO_VALID_CLAUSE"] and "SUBJECT" in rels and "DIRECT_OBJECT" in rels:
            ok = False
            reason = "INVENTED_RELATIONS_ON_GARBAGE"
        elif r["expected_invalidity"] == ["SUBJECT_VERB_NUMBER_CONTRADICTION"]:
            ag = sa.get("agreements", [])
            if any(a.get("status") == "COMPATIBLE" for a in ag) and status == "STRUCTURALLY_ANALYZED":
                ok = False
                reason = "MISSED_SV_CONTRADICTION"
    else:
        if sa.get("verified_fact") is True:
            ok = False
            reason = "INVENTED_FACT"
        elif r["expected_unknowns"] == ["UNATTESTED_LEXEME"]:
            if not any(t.get("lexical_status") == "UNATTESTED" for t in sa["tokens"]):
                ok = False
                reason = "MISSED_UNATTESTED_LEXEME"

    gmap = {g["id"]: g.get("kind") for g in sa["groups"]}
    edges = tuple(sorted((d["relation"], gmap.get(d.get("head"), "TOK"), gmap.get(d.get("dependent"), "TOK")) for d in sa["dependencies"]))
    topo = (r["language"], edges)
    edge_sigs = {(r["language"], e) for e in edges}
    multiset = (r["language"], tuple(sorted(rels)))
    return {
        "case_id": r["case_id"], "class": cls, "language": r["language"],
        "stress_axis": r["stress_axis"], "mutation_family": r["mutation_family"],
        "depth": r["depth"], "status": "PASS" if ok else "FAIL", "reason": reason,
        "multiset": multiset, "topo": topo, "edge_sigs": edge_sigs,
        "readonly": bool(b.get("readonly")), "authority": b.get("decision_authority"),
        "verified_fact": sa.get("verified_fact"),
    }

def _eval_chunk(chunk):
    return [_eval_one(r) for r in chunk]
