"""Realize a bounded clause tree using the native proposition realizer."""
from .native_realization import realize_semantic_relation

_CONNECTORS = {"en": {"and": "and", "but": "but", "because": "because"},
               "fr": {"and": "et", "but": "mais", "because": "parce que"}}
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
        if (node.get("polarity", "affirmative") not in {"affirmative", "negative"}
                or node.get("person", "3") not in {"1", "2", "3"}
                or node.get("number", "sg") not in {"sg", "pl"}
                or node.get("tense", "present") != "present"
                or node.get("aspect", "simple") != "simple"):
            raise ValueError("UNSUPPORTED_CLAUSE_CONSTRAINT")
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
