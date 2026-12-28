
from collections import defaultdict

from .x69_complete_scorer import gold_facts

def branch_gold(row):
    f=gold_facts(row)
    for n in row["nominal_contracts"]:
        span=tuple(n["span"])
        f={t for t in f if not(t[0] in {"np_head","modifier"} and t[1]==span)}
        f.add(("nominal_open",span))
        for b in n["branches"]:
            f.add(("nominal_reading",span,tuple(b["head"]),tuple(map(tuple,b["modifiers"])),
                   b["number"],b["gender"],tuple(b["sources"])))
    return f

def branch_observed(row,a,f):
    if not row["nominal_contracts"]:
        return
    nodes={g["id"]:g for g in a["groups"]}
    tokens={t["id"]:t for t in a["tokens"]}
    for n in row["nominal_contracts"]:
        span=tuple(n["span"])
        np=[g for g in nodes.values() if g["kind"]=="NP" and tuple(g["span"])==span]
        if len(np)!=1:
            continue
        g=np[0]
        # Suppress only the legacy projection's explicit unresolved
        # sentinel, retaining any actual head or modifier commitment.
        if not g.get("head_token_ref"):
            f.discard(("np_head",span,span))
        else:
            f.add(("nominal_committed",span,tuple(tokens[g["head_token_ref"]]["span"])))
        if "nominal_readings" not in g:
            continue
        if g.get("nominal_reading_selected") is None and not g.get("head_token_ref"):
            f.add(("nominal_open",span))
        for b in g["nominal_readings"]:
            if b["status"]!="ATTESTED" or not b.get("source_rule"):
                continue
            h=tokens.get(b["head_ref"],{}).get("span")
            mods=[tokens.get(ref,{}).get("span") for ref in b["modifier_refs"]]
            if h!=b["head_span"] or mods!=b["modifier_spans"]:
                f.add(("nominal_anchor_mismatch",span));continue
            variants=defaultdict(set)
            for proof in b["morphology"]:
                variants[proof["number"],proof["gender"]].add(proof["source_id"])
            for (number,gender),sources in variants.items():
                f.add(("nominal_reading",span,tuple(h),tuple(map(tuple,mods)),number,gender,tuple(sorted(sources))))
