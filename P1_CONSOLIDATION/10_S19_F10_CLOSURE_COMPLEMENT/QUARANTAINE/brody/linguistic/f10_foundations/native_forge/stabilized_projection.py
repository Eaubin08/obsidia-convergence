"""Original F10 structural projection functions."""
ROLES = {"DIRECT_OBJECT", "INDIRECT_OBJECT", "RECIPIENT"}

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

def predicted(frame, scope, scorer, features):
    tokens = {token["id"]:token for token in frame.get("tokens",[])}
    groups = {group["id"]:group for group in frame.get("groups",[])}
    edges = frame.get("dependencies",[])
    if scope == "MONOTRANSITIVE_OBJECT_ROLES":
        out = set()
        for edge in edges:
            relation = edge["relation"]
            if relation not in ROLES:
                continue
            head = scorer._predicate_head(groups.get(edge["head"], {}),tokens) or (-1,-1)
            dep = groups.get(edge["dependent"],{}).get("span",(-1,-1))
            out.add((relation,*head,*dep))
        return out
    out = set()
    subjects = {tuple(f["subject_span"]) for f in features if f["noun_kind"] == "NP"}
    for edge in edges:
        if edge["relation"] != "SUBJECT":
            continue
        group = groups.get(edge["dependent"],{})
        span = tuple(group.get("span",()))
        head = tokens.get(group.get("head_token_ref"),{})
        head_span = head.get("span")
        if span not in subjects or not head_span:
            continue
        if scope == "NOMINAL_NUMBER_READING":
            for morph in head.get("nature_analyses",[]):
                if morph.get("pos") == "noun" and morph.get("number") in {"sg","pl"}:
                    out.add(("NOUN_NUMBER",*head_span,morph["number"]))
            continue
        out.add(("SUBJECT_NP_HEAD",*span,*head_span))
        for tok in tokens.values():
            a,b = tok["span"]
            if span[0] <= a < b <= span[1] and tok.get("selected_nature") in {"DETERMINER","ADJECTIVE"}:
                out.add((tok["selected_nature"],a,b,*head_span))
    return out
