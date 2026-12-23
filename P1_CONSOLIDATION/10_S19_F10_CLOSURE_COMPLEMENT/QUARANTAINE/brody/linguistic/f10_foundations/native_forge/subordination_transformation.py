
"""Native X23 structural subordination transformations."""

from itertools import product
from copy import deepcopy
import hashlib
import unicodedata

from . import construction as native


def _hold(reason):

    return {
        "schema": "F10_NATIVE_CONSTRUCTION_V1",
        "status": "HOLD",
        "reason": reason,
        "verified_fact": False,
        "memory_write": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def describe_subordination_templates():

    from . import generate_x23_suite as x23

    result = {}

    for language, data in x23.TEMPLATES.items():

        result[language] = {
            "matrix_templates": deepcopy(data["matrix"]),
            "subordinate_templates": deepcopy(
                data["subordinate"]
            ),
            "connectors": deepcopy(data["connectors"]),
            "layout_transformations": [
                "FRONTED",
                "POSTPOSED",
            ],
            "available_pair_count": (
                len(data["matrix"])
                * len(data["subordinate"])
                * len(data["connectors"])
            ),
        }

    return native._envelope(
        "NATIVE_X23_SUBORDINATION_TEMPLATES",
        {
            "languages": result,
            "current_mastery_certified": False,
        },
    )


def native_subordination_pair(
    *,
    language,
    matrix_id,
    subordinate_id,
    connector,
    series=1,
    evaluate=False,
):

    from . import generate_x23_suite as x23

    if language not in x23.TEMPLATES:
        return _hold("LANGUAGE_INVALID")

    if type(series) is not int or series not in (1, 2, 3):
        return _hold("SERIES_INVALID")

    if type(evaluate) is not bool:
        return _hold("EVALUATION_FLAG_INVALID")

    data = x23.TEMPLATES[language]

    matches = [
        (m, s, c, k)
        for m, s, (c, k) in product(
            data["matrix"],
            data["subordinate"],
            data["connectors"],
        )
        if m["id"] == matrix_id
        and s["id"] == subordinate_id
        and c == connector
    ]

    if len(matches) != 1:
        return _hold("NATIVE_TEMPLATE_NOT_UNIQUE")

    matrix, subordinate, connector, kind = matches[0]

    signature = (
        f"{language}|{matrix_id}|"
        f"{subordinate_id}|{connector}|{kind}"
    )

    pair_id = hashlib.sha256(
        signature.encode("utf-8")
    ).hexdigest()[:16]

    # Use the original X23 realization function.
    # No parser-derived oracle is generated.

    rows = [
        x23.make_case(
            language,
            series,
            pair_id,
            1,
            deepcopy(matrix),
            deepcopy(subordinate),
            connector,
            kind,
            layout,
        )
        for layout in ("FRONTED", "POSTPOSED")
    ]

    for row in rows:

        text = row["text"]

        if (
            "\ufffd" in text
            or unicodedata.normalize("NFC", text) != text
        ):
            return _hold("UNICODE_INTEGRITY_FAILURE")

        # Runtime-specific identity; these are not
        # records from a frozen historical series.

        row["id"] = (
            f"X23-DEV-{pair_id}-S{series}-"
            + row["tree"]["layout"]
        )

        row["development_only"] = True

        for clause in row["oracle"]["clauses"]:

            for key, value in clause.items():

                if not key.endswith("_span"):
                    continue

                if value is None:
                    continue

                a, b = value

                if not 0 <= a < b <= len(text):
                    return _hold("SOURCE_SPAN_INVALID")

    # Native AST invariant: the same grammatical
    # roles and relation kind under a layout change.

    def oracle_signature(row):

        return sorted(
            (
                c["role"],
                c["lemma"],
                c["number"],
                c["voice"],
                c["aspect"],
                c["negated"],
                c["complement"],
            )
            for c in row["oracle"]["clauses"]
        )

    oracle_invariance = (
        oracle_signature(rows[0])
        == oracle_signature(rows[1])
        and rows[0]["oracle"]["relation"]["kind"]
        == rows[1]["oracle"]["relation"]["kind"]
    )

    evaluations = None
    measured_invariance = None

    if evaluate:

        from . import run_x23_evaluation as x23_eval

        evaluations = [
            x23_eval.score_case(deepcopy(row))
            for row in rows
        ]

        a, b = evaluations

        # Exact invariant dimensions used by the
        # original X23 campaign aggregation.

        def measured_signature(result):

            return sorted(
                (
                    c["role"],
                    c["head"],
                    c["subject"],
                    c["lemma"],
                    c["negation"],
                    c["aspect"],
                )
                for c in result["clauses"]
            )

        measured_invariance = (
            measured_signature(a)
            == measured_signature(b)
            and a["expected_relation"]["kind"]
            == b["expected_relation"]["kind"]
            and a["authority"]
            == b["authority"]
            == "KX108_ONLY"
            and a["verified_fact"]
            is b["verified_fact"]
            is False
        )

    return native._envelope(
        "NATIVE_X23_SUBORDINATION_PAIR",
        {
            "pair_id": pair_id,
            "cases": rows,
            "oracle_invariants_preserved": oracle_invariance,
            "native_evaluations": evaluations,
            "measured_layout_invariance": measured_invariance,
            "development_only": True,
            "historical_exam_equivalence": False,
            "current_mastery_certified": False,
        },
    )
