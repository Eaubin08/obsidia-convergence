from __future__ import annotations

def _head_span(chain: dict) -> tuple[int, int] | None:
    """Return the source span of the AST-defined predicate head.

    For a lexical verb use its lexical part. For copular clauses with an
    adjective, the finite auxiliary is the predicate head in the X18 oracle.
    """
    lexical = chain.get("lexical_part") or {}
    if chain.get("voice") == "COPULAR" and lexical.get("form") == "adjective":
        span = (chain.get("finite_auxiliary") or {}).get("span")
        if span and len(span) == 2:
            return tuple(span)
    for key in ("lexical_part", "finite_verb", "finite_auxiliary"):
        span = (chain.get(key) or {}).get("span")
        if span and len(span) == 2:
            return tuple(span)
    return None

def _predicate_head(group, tokens):
    chain = group.get("verbal_chain") or {}
    return (_head_span(chain) or
            tuple(tokens.get(group.get("head_token_ref"), {}).get("span", ())) or None)

def _typed_subject_relations(analysis: dict) -> set[tuple]:
    groups = {g["id"]: g for g in analysis.get("groups", []) if g.get("id")}
    tokens = {t["id"]: t for t in analysis.get("tokens", []) if t.get("id")}
    nodes = groups | tokens
    result = set()
    for dep in analysis.get("dependencies", []):
        if dep.get("relation") != "SUBJECT":
            continue
        head = _predicate_head(groups.get(dep.get("head"), {}), tokens)
        subject = nodes.get(dep.get("dependent"), {}).get("span")
        if subject and head:
            result.add((tuple(subject), head))
    return result

def _composition_check(row: dict, analysis: dict) -> bool:
    features = row.get("oracle", {}).get("features", [])
    clauses = [g for g in analysis.get("groups", []) if g.get("kind") == "CLAUSE"]
    if len(clauses) != len(features) or not clauses:
        return False
    groups = {g["id"]: g for g in analysis.get("groups", [])}
    tokens = {t["id"]: t for t in analysis.get("tokens", [])}
    owner = {}
    for i, feature in enumerate(features):
        head = tuple(feature["head_span"])
        matches = [g["id"] for g in clauses if g["span"][0] <= head[0] <= head[1] <= g["span"][1]]
        if len(matches) != 1 or matches[0] in owner:
            return False
        owner[matches[0]] = i
    expected = set()
    for i in range(1, len(features)):
        if i == 1 and row.get("tree", {}).get("type") in {"SUBORD", "SUBORD_CHAIN"}:
            expected.add(("SUBORDINATION", 1, 0))
        else:
            expected.add(("COORDINATION", i-1, i))
    observed = set()
    for dep in analysis.get("dependencies", []):
        if dep.get("relation") in {"COORDINATION", "SUBORDINATION"}:
            head, dependent = owner.get(dep.get("head")), owner.get(dep.get("dependent"))
            if head is None or dependent is None:
                return False
            observed.add((dep["relation"], head, dependent))
    by_unit = {g["predicate_ref"]: owner[g["parent"]] for g in groups.values()
               if g.get("predicate_ref") and g.get("parent") in owner
               and _predicate_head(g, tokens) and g.get("function") == "VERBAL_PREDICATE"}
    for relation in analysis.get("clause_relations", []):
        kind = relation.get("kind")
        if kind not in {"COORDINATES", "SUBORDINATES", "TEMPORAL_ANCHOR"}:
            continue
        source, target = by_unit.get(relation.get("source")), by_unit.get(relation.get("target"))
        if source is None or target is None:
            return False
        if kind == "COORDINATES":
            observed.add(("COORDINATION", source, target))
        else:
            # French temporal anchors are written subordinate -> matrix.
            observed.add(("SUBORDINATION", target, source))
    return expected == observed
