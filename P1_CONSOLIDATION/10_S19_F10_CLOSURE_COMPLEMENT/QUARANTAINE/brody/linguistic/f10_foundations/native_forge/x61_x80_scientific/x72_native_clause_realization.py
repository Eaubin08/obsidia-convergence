"""Realize a bounded clause tree using the native proposition realizer."""
from brody.linguistic.lexical_corpus import realize_inflection
from brody.linguistic.native_realization import realize_semantic_relation

_CONNECTORS = {"en": {"and": "and", "but": "but", "because": "because", "when": "when"},
               "fr": {"and": "et", "but": "mais", "because": "parce que", "when": "quand"}}
_FIELDS = {"subject", "verb_lemma", "obj", "number", "person", "polarity", "tense", "aspect"}


def realize_clause_tree(tree: dict, *, language: str) -> dict:
    """Realize active declaratives. Return no sentence for unsupported input."""
    leaves = []

    def visit(node, depth):
        if depth > 16 or not isinstance(node, dict):
            raise ValueError("INVALID_CLAUSE_TREE")
        if "connector" in node:
            if set(node) != {"connector", "left", "right"}:
                raise ValueError("INVALID_BINARY_CLAUSE")
            word = _CONNECTORS[language].get(node["connector"])
            if not word:
                raise ValueError("UNSUPPORTED_CONNECTOR")
            left = visit(node["left"], depth+1)
            right = visit(node["right"], depth+1)
            if node["connector"] == "when":
                return f"{word} {left}, {right}"
            if language == "fr" and word == "parce que" and right.lower().startswith(("il ", "ils ", "elle ", "elles ", "on ")):
                return f"{left} parce qu'{right}"
            return f"{left} {word} {right}"
        if not {"subject", "verb_lemma"} <= node.keys() or node.keys() - _FIELDS:
            raise ValueError("UNSUPPORTED_PROPOSITION_FIELDS")
        subject = node["subject"]
        if not isinstance(subject, str) or not subject.strip() or any(c in subject for c in ".?!;"):
            raise ValueError("INVALID_SUBJECT")
        if any(not isinstance(value,str) for value in node.values()):
            raise ValueError("INVALID_PROPOSITION_VALUE")
        if any(c in node.get("obj","") for c in ".?!;"):
            raise ValueError("INVALID_COMPLEMENT")
        tense = node.get("tense", "present")
        aspect = node.get("aspect", "simple")
        if (node.get("polarity", "affirmative") not in {"affirmative", "negative"}
                or node.get("person", "3") not in {"1", "2", "3"}
                or node.get("number", "sg") not in {"sg", "pl"}
                or (tense, aspect) not in ({("present","simple"),("past","simple"),
                                            ("present","progressive"),("present","perfect")} if language == "en"
                                           else {("present","simple"),("imperfect","simple"),
                                                 ("present","progressive"),("present","perfect")})):
            raise ValueError("UNSUPPORTED_CLAUSE_CONSTRAINT")
        if language == "en" and aspect in {"perfect", "progressive"}:
            participle_tense = "past" if aspect == "perfect" else "present"
            if not realize_inflection(node["verb_lemma"], pos="verb", mood="participle",
                                      tense=participle_tense, lang=language):
                raise ValueError("UNATTESTED_ENGLISH_PARTICIPLE")
        if language == "fr" and aspect == "progressive":
            if not realize_inflection(node["verb_lemma"], pos="verb", mood="infinitive", tense="", lang=language):
                raise ValueError("UNATTESTED_FRENCH_INFINITIVE")
        leaf = realize_semantic_relation(**node, lang=language)
        if leaf["has_linguistic_limitations"] or not leaf["text"].endswith("."):
            raise ValueError(leaf.get("limitation_reason") or "UNSUPPORTED_REALIZATION")
        text = leaf["text"][:-1]
        lowered = subject[0].lower() + subject[1:]
        if subject == lowered and text[0].upper() == subject[0].upper():
            text = subject[0] + text[1:]
        leaves.append(leaf)
        return text

    result = {"text": "", "clauses": [], "decision_authority":"KX108_ONLY",
              "is_world_fact_established":False}
    if language not in _CONNECTORS:
        return {**result, "limitation_reason":"UNSUPPORTED_LANGUAGE"}
    try:
        text = visit(tree, 1)
    except ValueError as error:
        return {**result, "limitation_reason":str(error)}
    return {**result, "text":text[:1].upper()+text[1:]+".", "clauses":leaves, "limitation_reason":None}


_EXT_FIELDS = _FIELDS | {"surface_act", "voice", "agent", "gender"}


def _realize_extended_leaf(node: dict, language: str) -> tuple[str, dict]:
    if not {"subject", "verb_lemma"} <= node.keys() or node.keys() - _EXT_FIELDS:
        raise ValueError("UNSUPPORTED_PROPOSITION_FIELDS")
    subject = node["subject"]
    if not isinstance(subject, str) or not subject.strip() or any(c in subject for c in ".?!;"):
        raise ValueError("INVALID_SUBJECT")
    if any(not isinstance(value, str) for value in node.values()):
        raise ValueError("INVALID_PROPOSITION_VALUE")
    obj = node.get("obj", "")
    agent = node.get("agent", "")
    if any(c in obj for c in ".?!;") or any(c in agent for c in ".?!;"):
        raise ValueError("INVALID_COMPLEMENT")
    voice = node.get("voice", "active")
    surface_act = node.get("surface_act", "declarative")
    polarity = node.get("polarity", "affirmative")
    person = node.get("person", "3")
    number = node.get("number", "sg")
    gender = node.get("gender", "masc")
    tense = node.get("tense", "present")
    aspect = node.get("aspect", "simple")
    if (voice not in {"active", "passive"} or surface_act not in {"declarative", "interrogative"}
            or polarity not in {"affirmative", "negative"} or person not in {"1", "2", "3"}
            or number not in {"sg", "pl"} or gender not in {"masc", "fem"}):
        raise ValueError("UNSUPPORTED_CLAUSE_CONSTRAINT")

    if voice == "active" and surface_act == "declarative":
        base_node = {k: v for k, v in node.items() if k in _FIELDS}
        leaf = realize_semantic_relation(**base_node, lang=language)
        if leaf["has_linguistic_limitations"] or not leaf["text"].endswith("."):
            raise ValueError(leaf.get("limitation_reason") or "UNSUPPORTED_REALIZATION")
        text = leaf["text"][:-1]
        lowered = subject[0].lower() + subject[1:]
        if subject == lowered and text[0].upper() == subject[0].upper():
            text = subject[0] + text[1:]
        return text, leaf

    lemma = node["verb_lemma"]
    if language == "en":
        if voice == "passive":
            pp = realize_inflection(lemma, pos="verb", mood="participle", tense="past", lang="en")
            if not pp:
                raise ValueError("UNATTESTED_ENGLISH_PARTICIPLE")
            if (tense, aspect) == ("present", "simple"):
                aux = "is" if number == "sg" else "are"
                middle = ""
            elif (tense, aspect) == ("past", "simple"):
                aux = "was" if number == "sg" else "were"
                middle = ""
            elif (tense, aspect) == ("present", "perfect"):
                aux = "has" if number == "sg" else "have"
                middle = "been "
            elif (tense, aspect) == ("present", "progressive"):
                aux = "is" if number == "sg" else "are"
                middle = "being "
            else:
                raise ValueError("UNSUPPORTED_CLAUSE_CONSTRAINT")
            neg = "not " if polarity == "negative" else ""
            tail = f" by {agent}" if agent else ""
            if surface_act == "interrogative":
                text = f"{aux} {subject} {neg}{middle}{pp}{tail}"
            else:
                text = f"{subject} {aux} {neg}{middle}{pp}{tail}"
            return text, {"text": text, "voice": "passive", "surface_act": surface_act, "lemma": lemma}

        # Active interrogative EN
        neg = "not " if polarity == "negative" else ""
        tail = f" {obj}" if obj else ""
        if (tense, aspect) == ("present", "perfect"):
            pp = realize_inflection(lemma, pos="verb", mood="participle", tense="past", lang="en")
            if not pp:
                raise ValueError("UNATTESTED_ENGLISH_PARTICIPLE")
            aux = "has" if (person, number) == ("3", "sg") else "have"
            text = f"{aux} {subject} {neg}{pp}{tail}"
        elif (tense, aspect) == ("present", "progressive"):
            ing = realize_inflection(lemma, pos="verb", mood="participle", tense="present", lang="en")
            if not ing:
                raise ValueError("UNATTESTED_ENGLISH_PARTICIPLE")
            aux = "is" if (person, number) == ("3", "sg") else "are"
            text = f"{aux} {subject} {neg}{ing}{tail}"
        elif (tense, aspect) == ("past", "simple"):
            text = f"did {subject} {neg}{lemma}{tail}"
        elif (tense, aspect) == ("present", "simple"):
            aux = "does" if (person, number) == ("3", "sg") else "do"
            text = f"{aux} {subject} {neg}{lemma}{tail}"
        else:
            raise ValueError("UNSUPPORTED_CLAUSE_CONSTRAINT")
        return text, {"text": text, "voice": "active", "surface_act": "interrogative", "lemma": lemma}

    # French
    if voice == "passive":
        pp = realize_inflection(lemma, pos="verb", mood="participle", tense="past",
                                number=number, gender=gender, lang="fr")
        if not pp:
            raise ValueError("UNATTESTED_FRENCH_PARTICIPLE")
        if (tense, aspect) == ("present", "simple"):
            aux = "est" if number == "sg" else "sont"
            middle = ""
        elif (tense, aspect) == ("imperfect", "simple"):
            aux = "était" if number == "sg" else "étaient"
            middle = ""
        elif (tense, aspect) == ("present", "perfect"):
            aux = "a" if number == "sg" else "ont"
            middle = "été "
        else:
            raise ValueError("UNSUPPORTED_CLAUSE_CONSTRAINT")
        tail = f" par {agent}" if agent else ""
        if polarity == "negative":
            ne = "n'" if aux[0] in "aeéêiouy" else "ne "
            core = f"{subject} {ne}{aux} pas {middle}{pp}{tail}"
        else:
            core = f"{subject} {aux} {middle}{pp}{tail}"
        text = f"est-ce que {core}" if surface_act == "interrogative" else core
        return text, {"text": text, "voice": "passive", "surface_act": surface_act, "lemma": lemma}

    # Active interrogative FR
    base_node = {k: v for k, v in node.items() if k in _FIELDS}
    leaf = realize_semantic_relation(**base_node, lang="fr")
    if leaf["has_linguistic_limitations"] or not leaf["text"].endswith("."):
        raise ValueError(leaf.get("limitation_reason") or "UNSUPPORTED_REALIZATION")
    decl = leaf["text"][:-1]
    lowered = subject[0].lower() + subject[1:]
    if subject == lowered and decl[0].upper() == subject[0].upper():
        decl = subject[0] + decl[1:]
    prefix = "est-ce qu'" if decl.lower().startswith(("il ", "ils ", "elle ", "elles ", "on ")) else "est-ce que "
    text = f"{prefix}{decl}"
    return text, {**leaf, "surface_act": "interrogative"}


def realize_extended_clause_tree(tree: dict, *, language: str) -> dict:
    """Realize declarative/interrogative and active/passive clause trees from corpus inflections."""
    leaves = []
    acts = []

    def visit(node, depth):
        if depth > 16 or not isinstance(node, dict):
            raise ValueError("INVALID_CLAUSE_TREE")
        if "connector" in node:
            if set(node) != {"connector", "left", "right"}:
                raise ValueError("INVALID_BINARY_CLAUSE")
            word = _CONNECTORS[language].get(node["connector"])
            if not word:
                raise ValueError("UNSUPPORTED_CONNECTOR")
            left = visit(node["left"], depth + 1)
            right = visit(node["right"], depth + 1)
            if node["connector"] == "when":
                return f"{word} {left}, {right}"
            if language == "fr" and word == "parce que" and right.lower().startswith(("il ", "ils ", "elle ", "elles ", "on ")):
                return f"{left} parce qu'{right}"
            return f"{left} {word} {right}"
        acts.append(node.get("surface_act", "declarative"))
        text, leaf = _realize_extended_leaf(node, language)
        leaves.append(leaf)
        return text

    result = {"text": "", "clauses": [], "decision_authority": "KX108_ONLY",
              "is_world_fact_established": False}
    if language not in _CONNECTORS:
        return {**result, "limitation_reason": "UNSUPPORTED_LANGUAGE"}
    try:
        text = visit(tree, 1)
    except ValueError as error:
        return {**result, "limitation_reason": str(error)}
    punct = "?" if any(a == "interrogative" for a in acts) else "."
    return {**result, "text": text[:1].upper() + text[1:] + punct, "clauses": leaves, "limitation_reason": None}
