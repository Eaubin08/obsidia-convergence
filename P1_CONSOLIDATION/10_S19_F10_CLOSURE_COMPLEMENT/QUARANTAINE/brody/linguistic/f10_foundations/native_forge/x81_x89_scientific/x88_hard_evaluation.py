from brody.linguistic.french_grammar import parse_utterance

def _eval_one(r):
    sa = parse_utterance(r["surface"], language=r["language"]).structural_analysis
    rels = [d["relation"] for d in sa["dependencies"]]
    b = sa.get("boundary", {})
    alts = [str(a.get("kind") or a.get("relation") or a.get("type") or "") for a in sa.get("alternatives", [])]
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
        # Must NOT arbitrarily select; alternatives or open/verified_fact=False preserved
        if sa.get("verified_fact") is True:
            ok = False
            reason = "ARBITRARY_FACT_SELECTION"
        for a in sa.get("alternatives", []):
            if a.get("selected") is not None:
                ok = False
                reason = "ARBITRARY_ALT_SELECTION"
                break
    elif cls == "INVALID":
        # Must NOT report clean STRUCTURALLY_ANALYZED with COMPATIBLE agreement when S-V contradicts
        if r["expected_invalidity"] == ["NO_VALID_CLAUSE"] and "SUBJECT" in rels and "DIRECT_OBJECT" in rels:
            ok = False
            reason = "INVENTED_RELATIONS_ON_GARBAGE"
        elif r["expected_invalidity"] == ["SUBJECT_VERB_NUMBER_CONTRADICTION"]:
            ag = sa.get("agreements", [])
            if any(a.get("status") == "COMPATIBLE" for a in ag) and status == "STRUCTURALLY_ANALYZED":
                ok = False
                reason = "MISSED_SV_CONTRADICTION"
    else:  # INSUFFICIENT_EVIDENCE
        # Must NOT invent verified_fact or complete clean parse on nonce/truncated input
        if sa.get("verified_fact") is True:
            ok = False
            reason = "INVENTED_FACT"
        elif r["expected_unknowns"] == ["UNATTESTED_LEXEME"]:
            if not any(t.get("lexical_status") == "UNATTESTED" for t in sa["tokens"]):
                ok = False
                reason = "MISSED_UNATTESTED_LEXEME"

    gmap = {g["id"]: g.get("kind") for g in sa["groups"]}
    topo = (r["language"], tuple(sorted((d["relation"], gmap.get(d.get("head"), "TOK"), gmap.get(d.get("dependent"), "TOK")) for d in sa["dependencies"])))
    multiset = (r["language"], tuple(sorted(rels)))
    return {
        "case_id": r["case_id"], "class": cls, "language": r["language"],
        "stress_axis": r["stress_axis"], "depth": r["depth"],
        "status": "PASS" if ok else "FAIL", "reason": reason,
        "multiset": multiset, "topo": topo, "alts": tuple(sorted(alts)),
        "surface": r["surface"],
    }
