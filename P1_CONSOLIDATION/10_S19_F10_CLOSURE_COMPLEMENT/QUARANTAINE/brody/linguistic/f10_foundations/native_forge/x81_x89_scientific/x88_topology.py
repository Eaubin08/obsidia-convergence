def _extract_topo_and_edges(sa, lang):
    gmap = {g["id"]: g.get("kind") for g in sa.get("groups", [])}
    edges = tuple(sorted(
        (d["relation"], gmap.get(d.get("head"), "TOK"), gmap.get(d.get("dependent"), "TOK"))
        for d in sa.get("dependencies", [])
    ))
    return (lang, edges), set((lang, e) for e in edges)
