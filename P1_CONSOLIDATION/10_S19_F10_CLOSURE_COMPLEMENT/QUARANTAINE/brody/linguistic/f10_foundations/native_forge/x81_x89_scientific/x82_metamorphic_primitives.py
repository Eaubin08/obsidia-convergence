from brody.linguistic.french_grammar import parse_utterance

def _parse(text: str, lang: str):
    return parse_utterance(text, language=lang).structural_analysis

def _dep_texts(sa, relation: str):
    gmap = {g["id"]: g for g in sa["groups"]}
    tmap = {t["id"]: t for t in sa["tokens"]}
    out = []
    for d in sa["dependencies"]:
        if d["relation"] != relation:
            continue
        if "dependent_span" in d:
            s, e = d["dependent_span"]
            out.append(sa["original"][s:e].lower())
        else:
            node = gmap.get(d["dependent"]) or tmap.get(d["dependent"])
            if node and "span" in node:
                s, e = node["span"]
                out.append(sa["original"][s:e].lower())
    return out
