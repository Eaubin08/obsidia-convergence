from collections import defaultdict
import re

def expected(row):
    text = row["text"]
    tree = row["tree"]
    features = row["oracle"]["features"]
    spans = []
    links = []
    prefixes = []
    start = 0
    if tree["type"] == "SUBORD_CHAIN":
        introducer = "When " if row["language"] == "en" else "Quand "
        assert text.startswith(introducer), row["id"]
        start = len(introducer)
    prefixes.append([0, start])
    for i, joiner in enumerate(tree["connectors"]):
        lower = max(features[i]["subject_span"][1], features[i]["head_span"][1])
        upper = min(features[i+1]["subject_span"][0], features[i+1]["head_span"][0])
        found = list(re.finditer(re.escape(joiner), text[lower:upper]))
        assert len(found) == 1, (row["id"], joiner, text[lower:upper])
        cut = lower + found[0].start()
        spans.append([start, cut])
        start = cut + len(joiner)
        prefixes.append([cut, start])
        links.append(["SUBORDINATION", i+1, i] if i == 0 and tree["type"] == "SUBORD_CHAIN"
                     else ["COORDINATION", i, i+1])
    assert text[-1] == "."
    spans.append([start, len(text)-1])
    assert len(spans) == len(features)
    for span, feature in zip(spans, features, strict=True):
        assert all(span[0] <= a < b <= span[1] for a, b in (feature["subject_span"], feature["head_span"]))
    return {"clause_content_spans": spans, "connector_spans": prefixes,
            "predicate_head_spans": [f["head_span"] for f in features], "links": links,
            "local_polarity": [bool(f["negated"]) for f in features],
            "passive_candidates": [{"head": f["head_span"], "patient": f["patient_span"],
                                     "par_object": f["agent_span"]}
                                    for f in features if f.get("voice") == "PASSIVE"],
            "preposed_host_window": (spans[1:] if row["language"] == "fr"
                                      and tree["type"] == "SUBORD_CHAIN" and len(spans) > 2 else None)}

def check_boundaries(reference, text, analysis):
    clauses = [g for g in analysis.get("groups", []) if g["kind"] == "CLAUSE"]
    observed = sorted(g.get("local_span", g["span"]) for g in clauses)
    if len(observed) != len(reference["clause_content_spans"]):
        return False
    for (start, end), (left, right), (marker, boundary) in zip(
            observed, reference["clause_content_spans"], reference["connector_spans"], strict=True):
        assert left == boundary
        # Producers differ in whether the explicit connector is included.
        # Accept exactly the annotated content or its written connector,
        # with identical extent after trimming adjacent separators.
        if start < marker or start > left:
            return False
        if start < left and any(c.isalnum() for c in text[marker:start]):
            return False
        if end != right:
            return False
    return True

def scope_checks(reference, text, analysis, scorer):
    nodes = {g["id"]: g for g in analysis["groups"]}
    tokens = {t["id"]: t for t in analysis["tokens"]}
    heads = defaultdict(list)
    for group in analysis["groups"]:
        chain = group.get("verbal_chain") or {}
        if chain:
            head = scorer._predicate_head(group, tokens)
            if head:
                heads[head].append(chain)
    polarities = all(len(heads[tuple(head)]) == 1 and heads[tuple(head)][0].get("negative") is negative
                     for head, negative in zip(reference["predicate_head_spans"], reference["local_polarity"], strict=True))
    host_window = reference["preposed_host_window"]
    host_ok = None
    if host_window:
        candidates = [a for a in analysis["alternatives"] if a.get("kind") == "PREPOSED_TEMPORAL_SCOPE"]
        if len(candidates) != 1:
            host_ok = False
        else:
            candidate = candidates[0]
            subordinate = nodes[candidate["subordinate_clause_ref"]]
            observed_hosts = [nodes[ref].get("local_span", nodes[ref]["span"])
                              for ref in candidate["host_clause_refs"]]
            host_ok = (candidate["selected"] is None
                       and not any(r["kind"] == "TEMPORAL_ANCHOR" for r in analysis.get("clause_relations", ()))
                       and subordinate["id"] not in candidate["host_clause_refs"]
                       and subordinate.get("local_span", subordinate["span"])[1] == reference["clause_content_spans"][0][1]
                       and [span[1] for span in observed_hosts] == [span[1] for span in host_window]
                       and all(marker[0] <= observed[0] <= expected[0]
                               for observed, expected, marker in
                               zip(observed_hosts, host_window, reference["connector_spans"][1:], strict=True)))
    passive = reference["passive_candidates"]
    passive_ok = None
    if passive:
        if analysis.get("language") == "fr":
            candidates = defaultdict(list)
            for a in analysis["alternatives"]:
                if a.get("kind") == "PASSIVE_EVENT_OR_RESULT_STATE" and a.get("selected") is None:
                    candidates[tuple(a["evidence_refs"]["lexical_participle_span"])].append(a)
            def exact(candidate):
                options = candidates[tuple(candidate["head"])]
                if len(options) != 1:
                    return False
                branch, = [a for a in options[0]["interpretations"] if a["kind"] == "PASSIVE_EVENT_CANDIDATE"]
                patient = nodes.get(branch["patient_group_ref"], {}).get("span")
                complements = [nodes.get(item["complement_group_ref"], {}).get("span")
                               for key in ("agent_candidates", "unresolved_par_complements")
                               for item in branch[key]]
                return patient == candidate["patient"] and complements == [candidate["par_object"]]
        else:
            def exact(candidate):
                chains = heads[tuple(candidate["head"])]
                return (len(chains) == 1 and (chains[0].get("patient") or {}).get("span") == candidate["patient"]
                        and (chains[0].get("agent") or {}).get("span") == candidate["par_object"])
        passive_ok = all(exact(candidate) for candidate in passive)
    return polarities, host_ok, passive_ok
