"""Original X38 V2 in-memory role realization and observation; no campaign runner."""

LEX = {
    "en": dict(subject=["The baker","The doctor","The teacher","The farmer"],
               theme=["the album","the map","the book","the letter"],
               goal=["the guard","the musician","the visitor","the clerk"],
               transfer=["gave","showed","offered"], direct=["opened","closed"],
               place="near the window", wait="waited", prep="to", by="by", relative="who",
               nominal="of the village", aux="was", participle="opened", join=" and "),
    "fr": dict(subject=["Le boulanger","Le médecin","Le professeur","Le fermier"],
               theme=["la carte","la lettre","la revue","la page"],
               goal=["la gardienne","la musicienne","la visiteuse","la secrétaire"],
               transfer=["a prêté","a montré","a donné"], direct=["a ouvert","a fermé"],
               place="près de la fenêtre", wait="attendait", prep="à", by="par", relative="qui",
               nominal="du village", aux="a été", participle="ouverte", join=" et "),
}

KINDS = ("TRANSFER_PP","TRANSFER_INDIRECT","DIRECT_PP","PASSIVE","NESTED_NP","RELATIVE_ARGUMENTS")

ROLE_NAMES = {"DIRECT_OBJECT","INDIRECT_OBJECT","RECIPIENT","THEME","OBLIQUE","PATIENT","AGENT",
              "NOMINAL_COMPLEMENT","RELATIVE_MODIFIER"}

def realize(lang, ast):
    lex = LEX[lang]
    text = ""
    expected = set()
    def add(s):
        nonlocal text
        if text and not text.endswith(" "):
            text += " "
        span = (len(text), len(text)+len(s))
        text += s
        return span
    def verb(s):
        a,b = add(s)
        return (b-len(s.split()[-1]),b)
    for clause in ast:
        kind,i,j,k,form = clause
        if text:
            text += lex["join"]
        subj,theme,goal = lex["subject"][i],lex["theme"][j],lex["goal"][k]
        if kind == "PASSIVE":
            patient = add(theme.capitalize() if not text else theme)
            add(lex["aux"])
            head = verb(lex["participle"])
            add(lex["by"])
            expected.update({("PATIENT",head,patient),("AGENT",head,add(goal))})
        elif kind == "NESTED_NP":
            a,_ = add(subj)
            start,stop = add(lex["nominal"])
            target = (start+3,stop) if lang == "en" else (start+3,stop)
            expected.add(("NOMINAL_COMPLEMENT",(a,stop),target))
            verb(lex["wait"])
        else:
            nominal = add(subj)
            if kind == "RELATIVE_ARGUMENTS":
                marker = add(lex["relative"])
            if kind in {"DIRECT_PP","RELATIVE_ARGUMENTS"}:
                head = verb(lex["direct"][form%2])
                expected.add(("DIRECT_OBJECT",head,add(theme)))
                expected.add(("OBLIQUE",head,add(lex["place"])))
                if kind == "RELATIVE_ARGUMENTS":
                    expected.add(("RELATIVE_MODIFIER",nominal,marker))
                    verb(lex["wait"])
            else:
                head = verb(lex["transfer"][form])
                if lang == "en" and kind == "TRANSFER_INDIRECT":
                    recipient, obj = add(goal),add(theme)
                else:
                    obj = add(theme)
                    add(lex["prep"])
                    recipient = add(goal)
                expected.update({("DIRECT_OBJECT",head,obj),("RECIPIENT",head,recipient)})
                if (lang == "en" and form == 0) or (lang == "fr" and form in {0,2}):
                    expected.add(("THEME",head,obj))
                if lang == "fr" or kind == "TRANSFER_INDIRECT":
                    expected.add(("INDIRECT_OBJECT",head,recipient))
    return text+".",sorted(expected)

def observe(a, scorer):
    nodes = {g["id"]:g for g in a["groups"]}
    tokens = {t["id"]:t for t in a["tokens"]}
    result = set()
    for e in a["dependencies"]:
        role = e["relation"]
        h,d = nodes.get(e["head"]),nodes.get(e["dependent"])
        if role not in ROLE_NAMES or not h or not d or role == "RELATIVE_MODIFIER":
            continue
        chain = h.get("verbal_chain",{})
        head = scorer._predicate_head(h,tokens) if chain else tuple(h["span"])
        if not head or role in {"AGENT","PATIENT"} and chain.get("voice") != "PASSIVE":
            continue
        pair = (head,tuple(d["span"]))
        result.add((role,*pair))
        if role == "INDIRECT_OBJECT" and (d.get("semantic_role_candidate")=="RECIPIENT"
                                         or chain.get("recipient")):
            result.add(("RECIPIENT",*pair))
        if role == "DIRECT_OBJECT" and chain.get("transferred_object"):
            result.add(("THEME",*pair))
    for link in a.get("structural_clause_relations",[]):
        token = tokens.get(link.get("relative_marker_ref"))
        if link["kind"]=="RELATIVE_MODIFIES_NOMINAL" and token and link.get("antecedent_span"):
            result.add(("RELATIVE_MODIFIER",tuple(link["antecedent_span"]),tuple(token["span"])))
    return result

def _predicate_head(group, tokens):
    chain = group.get("verbal_chain") or {}
    return (_head_span(chain) or
            tuple(tokens.get(group.get("head_token_ref"), {}).get("span", ())) or None)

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

from . import construction as native
from types import SimpleNamespace

def evaluate_roles(*, language, clauses):
    if language not in LEX or not isinstance(clauses,list) or not 1 <= len(clauses) <= 5:
        raise ValueError("INVALID_ROLE_REQUEST")
    for c in clauses:
        if not isinstance(c,list) or len(c)!=5 or c[0] not in KINDS or any(type(v) is not int or not 0<=v<4 for v in c[1:4]) or type(c[4]) is not int or not 0<=c[4]<3:
            raise ValueError("INVALID_ROLE_CLAUSE")
        if language=="fr" and c[0]=="TRANSFER_INDIRECT":
            raise ValueError("FRENCH_DOUBLE_OBJECT_OUTSIDE_HISTORICAL_CONTRACT")
    text, gold = realize(language, clauses)
    want=set(gold)
    for role,h,d in list(want):
        if role=="INDIRECT_OBJECT" and language=="fr":
            if text[d[0]-2:d[0]].casefold()!="à ":
                raise ValueError("ROLE_ANCHOR_MISMATCH")
            want.add(("OBLIQUE",h,(d[0]-2,d[1])))
    from brody.linguistic.french_grammar import parse_utterance
    analysis=parse_utterance(text,language=language).structural_analysis
    if analysis.get("original")!=text or analysis.get("verified_fact") is not False or analysis.get("boundary",{}).get("decision_authority")!="KX108_ONLY":
        raise ValueError("NATIVE_SOURCE_OR_AUTHORITY_MISMATCH")
    seen=observe(analysis,SimpleNamespace(_predicate_head=_predicate_head))
    match=want & seen
    unresolved=any(c[0] in {"DIRECT_PP","RELATIVE_ARGUMENTS"} for c in clauses)
    status="HOLD" if unresolved else "PASS" if want==seen else "PARTIAL" if match else "FAIL"
    from .x20_metrics import _prf
    return native._envelope("NATIVE_X38_ROLE_EVALUATION",{
        "text":text,"ast":clauses,"expected_roles":sorted(want),"observed_roles":sorted(seen),
        "missing":sorted(want-seen),"unexpected":sorted(seen-want),"development_case_status":status,
        "relation_metrics":_prf(len(match),len(seen-want),len(want-seen)),
        "unresolved_pp":unresolved,"historical_exam_equivalence":False,"current_mastery_certified":False,
        "complete_interaction_certified":False})
