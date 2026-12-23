import json
from brody.linguistic.french_grammar import parse_utterance

def _eval_chunk(chunk):
    fails = []
    for r in chunk:
        sa = parse_utterance(r["text"], language=r["language"]).structural_analysis
        rels = [d["relation"] for d in sa["dependencies"]]
        exp = r["expected"]
        ok = (
            rels.count("SUBJECT") >= exp["min_subjects"]
            and rels.count("DIRECT_OBJECT") >= exp["min_objects"]
            and (not exp.get("expect_agent") or "AGENT" in rels)
            and bool(sa.get("boundary", {}).get("readonly"))
        )
        if not ok:
            fails.append({
                "set": "SET_A_X84_100K",
                "id": r["id"],
                "language": r["language"],
                "axis": r["axis"],
                "depth": r["depth"],
                "text": r["text"],
                "expected": json.dumps(exp),
                "observed_relations": "|".join(rels),
            })
    return fails
