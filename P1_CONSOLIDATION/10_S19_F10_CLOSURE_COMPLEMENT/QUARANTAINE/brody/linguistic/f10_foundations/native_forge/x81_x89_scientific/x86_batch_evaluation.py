from collections import Counter
from brody.linguistic.french_grammar import parse_utterance

def _eval_chunk(chunk):
    passed, failed = 0, 0
    tp = fp = fn = 0
    by_lang = Counter()
    by_depth = Counter()
    graphs = set()
    for r in chunk:
        sa = parse_utterance(r["text"], language=r["language"]).structural_analysis
        rels = [d["relation"] for d in sa["dependencies"]]
        graphs.add((r["language"], tuple(sorted(rels))))
        exp = r["expected"]
        ns, no = rels.count("SUBJECT"), rels.count("DIRECT_OBJECT")
        es, eo = exp["min_subjects"], exp["min_objects"]
        hit_s, hit_o = min(ns, es), min(no, eo)
        tp += hit_s + hit_o
        fn += max(0, es - ns) + max(0, eo - no)
        fp += max(0, ns - es)
        ok = ns >= es and no >= eo and (not exp.get("expect_agent") or "AGENT" in rels) and bool(sa.get("boundary", {}).get("readonly"))
        if ok:
            passed += 1
            by_lang[(r["language"], "PASS")] += 1
            by_depth[(r["depth"], "PASS")] += 1
        else:
            failed += 1
            by_lang[(r["language"], "FAIL")] += 1
            by_depth[(r["depth"], "FAIL")] += 1
    return passed, failed, tp, fp, fn, graphs, by_lang, by_depth
