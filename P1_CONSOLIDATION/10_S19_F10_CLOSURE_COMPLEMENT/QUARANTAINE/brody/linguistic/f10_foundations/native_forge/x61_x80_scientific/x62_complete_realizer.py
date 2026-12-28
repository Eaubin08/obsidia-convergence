
from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific.x60_native.native_realization import (
    realize_semantic_relation,
)

CONNECTORS = {
    "en": {
        "and": "and",
        "but": "but",
        "because": "because",
        "when": "when",
    },
    "fr": {
        "and": "et",
        "but": "mais",
        "because": "parce que",
        "when": "quand",
    },
}

FIELDS = {
    "subject",
    "verb_lemma",
    "obj",
    "number",
    "person",
    "polarity",
    "tense",
    "aspect",
}

TENSES = {
    "present",
    "past",
    "imperfect",
}

ASPECTS = {
    "simple",
    "progressive",
    "perfect",
}


def realize_complete_tree(tree, *, language):

    leaves = []
    node_count = 0

    result = {
        "text": "",
        "clauses": [],
        "decision_authority": "KX108_ONLY",
        "is_world_fact_established": False,
    }

    if language not in CONNECTORS:

        return {
            **result,
            "limitation_reason": "UNSUPPORTED_LANGUAGE",
        }

    def visit(node, depth):

        nonlocal node_count

        node_count += 1

        if (
            depth > 16
            or node_count > 256
            or not isinstance(node, dict)
        ):

            raise ValueError("CLAUSE_TREE_LIMIT")

        if "connector" in node:

            if set(node) != {
                "connector", "left", "right"
            }:

                raise ValueError("INVALID_BINARY_CLAUSE")

            connector = node["connector"]

            word = CONNECTORS[language].get(
                connector
            )

            if not word:

                raise ValueError("UNSUPPORTED_CONNECTOR")

            left = visit(
                node["left"], depth + 1
            )

            right = visit(
                node["right"], depth + 1
            )

            if connector == "when":

                return (
                    word + " " + left
                    + ", " + right
                )

            if (
                language == "fr"
                and connector == "because"
                and right.lower().startswith(
                    ("il ", "ils ", "elle ",
                     "elles ", "on ")
                )
            ):

                return (
                    left + " parce qu'" + right
                )

            return left + " " + word + " " + right

        if (
            not {"subject", "verb_lemma"} <= node.keys()
            or node.keys() - FIELDS
        ):

            raise ValueError(
                "UNSUPPORTED_PROPOSITION_FIELDS"
            )

        if any(
            not isinstance(value, str)
            for value in node.values()
        ):

            raise ValueError(
                "INVALID_PROPOSITION_VALUE"
            )

        if any(
            len(value) > 8192
            for value in node.values()
        ):

            raise ValueError(
                "PROPOSITION_VALUE_LIMIT"
            )

        subject = node["subject"]

        if (
            not subject.strip()
            or any(c in subject for c in ".?!;")
        ):

            raise ValueError("INVALID_SUBJECT")

        if any(
            c in node.get("obj", "")
            for c in ".?!;"
        ):

            raise ValueError("INVALID_COMPLEMENT")

        if node.get("number", "sg") not in {"sg", "pl"}:

            raise ValueError("UNSUPPORTED_NUMBER")

        if node.get("person", "3") not in {"1", "2", "3"}:

            raise ValueError("UNSUPPORTED_PERSON")

        if node.get("polarity", "affirmative") not in {
            "affirmative", "negative"
        }:

            raise ValueError("UNSUPPORTED_POLARITY")

        if node.get("tense", "present") not in TENSES:

            raise ValueError("UNSUPPORTED_TENSE")

        if node.get("aspect", "simple") not in ASPECTS:

            raise ValueError("UNSUPPORTED_ASPECT")

        # Use the actual X60 native realizer.
        # No expected output is passed to the producer.

        leaf = realize_semantic_relation(
            **node,
            lang=language,
        )

        if not isinstance(leaf, dict):

            raise ValueError("INVALID_NATIVE_REALIZATION")

        if leaf.get("has_linguistic_limitations"):

            raise ValueError(
                leaf.get("limitation_reason")
                or "UNSUPPORTED_REALIZATION"
            )

        text = leaf.get("text")

        if (
            not isinstance(text, str)
            or not text.endswith(".")
        ):

            raise ValueError("INVALID_REALIZED_SENTENCE")

        text = text[:-1]

        if not text:

            raise ValueError("EMPTY_REALIZED_SENTENCE")

        if (
            subject[0].islower()
            and text[0].casefold()
                == subject[0].casefold()
        ):

            text = subject[0] + text[1:]

        leaves.append(leaf)

        return text

    try:

        text = visit(tree, 1)

    except ValueError as exc:

        return {
            **result,
            "limitation_reason": str(exc),
        }

    return {
        **result,
        "text": text[0].upper() + text[1:] + ".",
        "clauses": leaves,
        "limitation_reason": None,
        "node_count": node_count,
    }
