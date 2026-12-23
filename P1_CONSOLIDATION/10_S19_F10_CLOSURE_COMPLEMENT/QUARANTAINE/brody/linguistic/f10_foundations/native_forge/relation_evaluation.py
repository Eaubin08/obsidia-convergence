
"""Native X18-X19-X20 relation evaluation.

Development candidates only.
No promotion or historical exam replay.
"""

from collections import Counter, defaultdict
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


def evaluate_native_relations(
    *,
    family,
    language,
    seed,
    count=1,
):

    from . import ast_first
    from . import x19_evaluate as x19
    from . import x20_metrics as x20

    if family not in x19.FAMILIES:
        return _hold("UNKNOWN_HISTORICAL_FAMILY")

    if language not in {"fr", "en"}:
        return _hold("LANGUAGE_INVALID")

    if type(seed) is not int:
        return _hold("SEED_INVALID")

    if type(count) is not int or not 1 <= count <= 32:
        return _hold("COUNT_OUT_OF_RANGE")

    generated = ast_first.native_ast_first_construction(
        family=family,
        language=language,
        seed=seed,
        version="X18",
        count=count,
    )

    if generated.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        return _hold("X18_CONSTRUCTION_UNAVAILABLE")

    if generated.get("decision_authority") != "KX108_ONLY":
        return _hold("X18_AUTHORITY_BOUNDARY_INVALID")

    if any(
        generated.get(k) is not False
        for k in (
            "verified_fact",
            "memory_write",
            "execution_authorized",
        )
    ):
        return _hold("X18_BOUNDARY_INVALID")

    payload = generated["result"]

    if native._digest(payload) != generated.get("result_sha256"):
        return _hold("X18_RESULT_HASH_MISMATCH")

    rows = payload["cases"]

    if not isinstance(rows, list) or len(rows) != count:
        return _hold("X18_CASE_COUNT_INVALID")

    details = []
    statuses = Counter()
    dimensions = defaultdict(Counter)

    tp = fp = fn = relation_cases = 0

    for original in rows:

        row = deepcopy(original)

        if row.get("family") != family:
            return _hold("FAMILY_PROVENANCE_MISMATCH")

        if row.get("language") != language:
            return _hold("LANGUAGE_PROVENANCE_MISMATCH")

        text = row["text"]

        if (
            "\ufffd" in text
            or unicodedata.normalize("NFC", text) != text
        ):
            return _hold("UNICODE_INTEGRITY_FAILURE")

        # X19 historical oracle reanchoring.
        anchored, anchor_status = x19.reanchor(row)

        # Real current native parser.
        frame = x19.parse_utterance(
            text,
            language=language,
        )

        analysis = frame.structural_analysis or {}

        if analysis.get("original") != text:
            return _hold("PARSER_SOURCE_DIVERGENCE")

        boundary = analysis.get("boundary") or {}

        authority = boundary.get(
            "decision_authority",
            analysis.get("authority"),
        )

        verified = boundary.get(
            "verified_fact",
            analysis.get("verified_fact"),
        )

        if authority != "KX108_ONLY" or verified is not False:
            return _hold("PARSER_AUTHORITY_BOUNDARY_INVALID")

        # Original X19 relation extraction.
        predicted = x19.parse_relations(analysis)

        gold = (
            {
                (
                    tuple(f["subject_span"]),
                    tuple(f["head_span"]),
                )
                for f in anchored
            }
            if anchored is not None
            else set()
        )

        # Preserve the original X19 eligibility rule.
        eligible = (
            anchored is not None
            and row.get("oracle", {}).get("status") == "SCORABLE"
            and row.get("family_status") != "HOLD"
            and family not in x19.LEGACY_PROXY_EXCLUDE
            and analysis.get("status") in {
                "STRUCTURALLY_ANALYZED",
                "GROUNDED_IN_PARSE",
            }
        )

        measured = None

        if eligible:

            local_tp = len(gold & predicted)
            local_fp = len(predicted - gold)
            local_fn = len(gold - predicted)

            tp += local_tp
            fp += local_fp
            fn += local_fn
            relation_cases += 1

            measured = x20._prf(
                local_tp,
                local_fp,
                local_fn,
            )

        # Restore the historical multidimensional checks.
        checks = x19.check_features(
            row,
            frame,
            anchored or [],
        )

        for name, values in checks.items():

            dimensions[name].update({
                "evaluated": len(values),
                "correct": sum(values),
                "errors": len(values) - sum(values),
            })

        contract = x19.CONTRACT.get(
            family,
            "HOLD",
        )

        required = x19.CERT_REQUIRED.get(
            family,
            (),
        )

        outcomes = [
            checks.get(name, [])
            for name in required
        ]

        if (
            anchored is None
            or contract != "SCORABLE"
            or row.get("oracle", {}).get("status") != "SCORABLE"
        ):
            status = "HOLD"

        elif not required or any(
            not values for values in outcomes
        ):
            status = "HOLD"

        elif all(
            all(values) for values in outcomes
        ):
            status = "PASS"

        elif any(
            any(values) for values in outcomes
        ):
            status = "PARTIAL"

        else:
            status = "FAIL"

        statuses[status] += 1

        details.append({
            "case_id": row["id"],
            "text": text,
            "source_sha256": hashlib.sha256(
                text.encode("utf-8")
            ).hexdigest(),
            "oracle_anchor_status": anchor_status,
            "oracle_relations": (
                sorted(gold)
                if anchored is not None
                else None
            ),
            "predicted_relations": sorted(predicted),
            "relation_scored": eligible,
            "relation_metrics": measured,
            "feature_checks": dict(checks),
            "historical_contract": contract,
            "development_case_status": status,
            "current_mastery_certified": False,
        })

    # Reuse the native X20 aggregation algorithm.
    # This is one development group, not a historical
    # examination cell or a frozen benchmark.

    cell = {
        "family": family,
        "language": language,
        "cases": len(rows),
        "relation_cases": relation_cases,
        "relation": x20._prf(tp, fp, fn),
        "certification": dict(statuses),
    }

    aggregated = x20._aggregate(
        [cell],
        len(rows),
        1,
    )

    return native._envelope(
        "NATIVE_X19_X20_RELATION_EVALUATION",
        {
            "family": family,
            "language": language,
            "construction_sha256": generated["result_sha256"],
            "case_count": len(rows),
            "scored_relation_cases": relation_cases,
            "unscored_relation_cases": len(rows) - relation_cases,
            "metrics": aggregated,
            "feature_dimensions": {
                name: dict(values)
                for name, values in dimensions.items()
            },
            "cases": details,
            "development_only": True,
            "historical_exam_equivalence": False,
            "current_mastery_certified": False,
            "method_promotion": False,
        },
    )
