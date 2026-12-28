from __future__ import annotations

HOLD_FAMILIES = {'vocabulary', 'morphology', 'noun_groups', 'objects_recipients', 'pronouns_coreference', 'grammatical_ambiguity', 'grammar_correction', 'idioms', 'discourse_context', 'native_generation'}

FULL_HOLD_REASON = {'vocabulary': 'No token-to-lexeme expectation/source identity for all lexical content; predicate lemma alone is incomplete.', 'morphology': 'No complete token-level POS/feature/alternative oracle; available predicate and subject traits are a subset.', 'noun_groups': 'Only subject NP outer-edge span is independently specified; internal determiner/adjective/head relations are not fully annotated.', 'objects_recipients': 'Direct-object extent is scoped, but recipient/theme/indirect-object spans and valence evidence are absent.', 'pronouns_coreference': 'No independent referent IDs or antecedent links in these cases; surface pronoun detection cannot certify coreference.', 'grammatical_ambiguity': 'No independent set of admissible competing readings/conditions is supplied.', 'grammar_correction': 'Inputs are generated grammatical examples; no erroneous source, target edits, or accepted correction alternatives are supplied.', 'idioms': 'No idiom IDs, spans, senses, or lexical source is supplied for these cases.', 'discourse_context': 'AST gives local connector/clause topology only; discourse referents, context and coherence expectations are absent.', 'native_generation': 'The expected text comes from the exam generator; no full recursive Brody AST-to-text producer contract is supplied.'}


from copy import deepcopy
from dataclasses import asdict
import hashlib

from .. import construction
from .. import x36_cross_scorer as scorer

from ..x46_x48_scientific.scientific_bridge import (
    _jsonable,
)

from .x54_x57_native_bridge import _parse

from .x58_feature_helpers import (
    chains_by_head,
    candidate_lemmas,
)

from .x58_contract_adapters import (
    lemma_evidence,
    time_aspect_evidence,
)

from .x58_native_feature_checks import (
    _feature_checks_v3,
)

from brody.linguistic.native_grammar_correction import (
    build_grammar_correction_advisory,
)


def _valid_span(value, text):

    return (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and all(type(v) is int for v in value)
        and 0 <= value[0] < value[1] <= len(text)
    )


def _dimension(checks, expected_count):

    evaluated = len(checks)

    correct = sum(
        bool(v) for v in checks
    )

    return {
        "evaluated": evaluated,
        "expected": expected_count,
        "pass": correct,
        "all_supported": (
            expected_count > 0
            and evaluated == expected_count
            and correct == expected_count
        ),
    }


def _feature_evidence(row, analysis):

    text = row["text"]
    language = row["language"]

    features = row["oracle"].get(
        "features", []
    )

    if (
        not isinstance(features, list)
        or len(features) > 256
    ):

        raise ValueError(
            "X58_FEATURE_LIMIT"
        )

    for feature in features:

        if not isinstance(feature, dict):

            raise TypeError(
                "X58_FEATURE_INVALID"
            )

        for field in (
            "head_span",
            "subject_span",
        ):

            if not _valid_span(
                feature.get(field), text
            ):

                raise ValueError(
                    "X58_INVALID_ORACLE_SPAN:"
                    + field
                )

    raw_checks = _feature_checks_v3(
        row,
        analysis,
        features,
    )

    checks = {
        key: list(values)
        for key, values in raw_checks.items()
    }

    groups = chains_by_head(analysis)

    lemma_items = []
    temporal_items = []

    for index, feature in enumerate(features):

        head = tuple(
            feature["head_span"]
        )

        chains = groups.get(head, [])

        evidence = []

        for chain in chains:

            item = lemma_evidence(
                language=language,
                expected=str(
                    feature.get("lemma") or ""
                ),
                candidates=candidate_lemmas(chain),
                analysis=analysis,
                head_span=head,
            )

            evidence.append(
                asdict(item)
            )

        matched = any(
            item["matched"]
            for item in evidence
        )

        lemma_checks = checks.get(
            "lexical_lemma", []
        )

        if index < len(lemma_checks):

            if matched:

                lemma_checks[index] = True

        lemma_items.append({
            "head_span": list(head),
            "candidate_count": len(chains),
            "supported": matched,
            "evidence": evidence,
            "selected": None,
        })

        temporal_items.append({
            "head_span": list(head),
            "candidate_count": len(chains),
            "evidence": [
                time_aspect_evidence(
                    feature,
                    chain,
                )
                for chain in chains
            ],
            "selected": None,
        })

    count = len(features)

    dimensions = {}

    for name, values in checks.items():

        expected = (
            1 if name in {
                "source_preservation",
                "authority_boundary",
            }
            else count
        )

        dimensions[name] = _dimension(
            values,
            expected,
        )

    return {
        "features": features,
        "dimensions": dimensions,
        "lemma_evidence": lemma_items,
        "separate_tense_aspect_evidence":
            temporal_items,
        "candidate_selection": None,
    }


def _nominal_outer_edge(
    features,
    dimensions,
):

    if not features:

        return "HOLD", {
            "reason": "FEATURES_MISSING"
        }

    if not all(
        feature.get("noun_kind") == "NP"
        for feature in features
    ):

        return "HOLD", {
            "reason": "NP_ORACLE_INCOMPLETE"
        }

    required = (
        "subject_span",
        "predicate_head_span",
    )

    evidence = {
        name: dimensions.get(name, {})
        for name in required
    }

    if not all(
        item.get("evaluated") == len(features)
        for item in evidence.values()
    ):

        return "HOLD", evidence

    status = (
        "PASS"
        if all(
            item.get("all_supported")
            for item in evidence.values()
        )
        else "FAIL"
    )

    return status, evidence


def _direct_objects(
    row,
    analysis,
    features,
):

    if not features:

        return "HOLD", {
            "reason": "FEATURES_MISSING"
        }

    text = row["text"]

    # Explicit caller-provided spans are required.
    # No hard-coded historical generated sentences.

    if not all(
        f.get("complement") == "OBJECT"
        and _valid_span(
            f.get("complement_span"),
            text,
        )
        for f in features
    ):

        return "HOLD", {
            "reason":
                "INDEPENDENT_OBJECT_SPANS_INCOMPLETE"
        }

    groups = analysis.get("groups", [])
    tokens = analysis.get("tokens", [])
    deps = analysis.get("dependencies", [])

    groups_by_id = {
        item["id"]: item
        for item in groups
        if item.get("id")
    }

    tokens_by_id = {
        item["id"]: item
        for item in tokens
        if item.get("id")
    }

    evidence = []

    for feature in features:

        head = tuple(
            feature["head_span"]
        )

        expected_object = tuple(
            feature["complement_span"]
        )

        matching_groups = [
            group
            for group in groups
            if group.get("kind") in {
                "VP", "VERBAL_CHAIN"
            }
            and scorer._predicate_head(
                group,
                tokens_by_id,
            ) == head
        ]

        if len(matching_groups) != 1:

            evidence.append({
                "head_span": list(head),
                "status": "HOLD",
                "reason":
                    "PREDICATE_ANCHOR_NOT_UNIQUE",
            })

            continue

        group = matching_groups[0]

        observed = []

        for dep in deps:

            if dep.get("relation") != "DIRECT_OBJECT":
                continue

            if dep.get("head") != group.get("id"):
                continue

            dependent = (
                groups_by_id.get(
                    dep.get("dependent")
                )
                or tokens_by_id.get(
                    dep.get("dependent")
                )
                or {}
            )

            span = (
                dependent.get("span")
                or dep.get("dependent_span")
            )

            if _valid_span(span, text):

                observed.append(
                    tuple(span)
                )

        evidence.append({
            "head_span": list(head),
            "expected_object_span":
                list(expected_object),
            "observed_object_spans":
                observed,
            "status": (
                "PASS"
                if expected_object in observed
                else "FAIL"
            ),
        })

    statuses = [
        item["status"]
        for item in evidence
    ]

    if "HOLD" in statuses:

        status = "HOLD"

    elif all(
        item == "PASS"
        for item in statuses
    ):

        status = "PASS"

    elif "PASS" in statuses:

        status = "PARTIAL"

    else:

        status = "FAIL"

    return status, {
        "objects": evidence
    }


def evaluate_family(
    row,
    analysis,
    run_advisory=True,
):

    family = row["family"]

    features = row["oracle"].get(
        "features", []
    )

    detail = {}
    evidence = {}

    if family in {
        "vocabulary",
        "morphology",
        "noun_groups",
        "objects_recipients",
    }:

        evidence = _feature_evidence(
            row,
            analysis,
        )

    dimensions = evidence.get(
        "dimensions", {}
    )

    if family in {
        "vocabulary",
        "morphology",
    }:

        if family == "vocabulary":

            keys = ("lexical_lemma",)

            contract = (
                "predicate_lemma_has_source_lexical_support"
            )

        else:

            keys = (
                "lexical_lemma",
                "agreement",
                "tense_aspect",
            )

            contract = (
                "predicate_morphology_and_subject_agreement_subset"
            )

        selected_dimensions = {
            key: dimensions.get(
                key,
                {
                    "evaluated": 0,
                    "pass": 0,
                    "all_supported": False,
                },
            )
            for key in keys
        }

        detail = {
            "dimensions": selected_dimensions
        }

        if all(
            value["all_supported"]
            for value in selected_dimensions.values()
        ):

            status = "PASS"

        elif any(
            value["evaluated"]
            for value in selected_dimensions.values()
        ):

            status = "PARTIAL"

        else:

            status = "HOLD"

    elif family == "noun_groups":

        contract = "subject_np_outer_edge"

        status, detail = _nominal_outer_edge(
            features,
            dimensions,
        )

    elif family == "objects_recipients":

        contract = "direct_object_governor_extent"

        status, detail = _direct_objects(
            row,
            analysis,
            features,
        )

    elif family == "grammar_correction":

        contract = (
            "valid_generated_input_no_change_advisory"
        )

        if (
            not run_advisory
            or row["oracle"].get(
                "grammatical_input_expected"
            ) is not True
        ):

            status = "HOLD"

            detail = {
                "reason":
                    "VALID_INPUT_EXPECTATION_NOT_DECLARED"
            }

        else:

            advisory = (
                build_grammar_correction_advisory(
                    row["text"],
                    language=row["language"],
                )
            )

            if advisory.get("applied") is not False:

                raise ValueError(
                    "ADVISORY_APPLICATION_FORBIDDEN"
                )

            proposals = advisory.get(
                "proposals", []
            )

            if (
                advisory.get("status") == "NO_CHANGE"
                and not proposals
            ):

                status = "PASS"

            elif advisory.get("status") == "PROPOSALS_AVAILABLE":

                status = "FAIL"

            else:

                status = "HOLD"

            detail = {
                "status": advisory.get("status"),
                "proposal_count": len(proposals),
                "advisory": advisory,
            }

    elif family == "discourse_context":

        contract = "local_clause_topology_from_ast"

        if (
            not isinstance(row.get("tree"), dict)
            or not row["oracle"].get("relations")
        ):

            status = "HOLD"

            detail = {
                "reason":
                    "INDEPENDENT_CLAUSE_TOPOLOGY_MISSING"
            }

        else:

            supported = scorer._composition_check(
                row,
                analysis,
            )

            status = (
                "PASS" if supported else "FAIL"
            )

            detail = {
                "composition": supported,
                "oracle_relation_count":
                    len(row["oracle"]["relations"]),
                "tree_connector":
                    row["tree"].get("connector"),
            }

    elif family in HOLD_FAMILIES:

        contract = (
            family
            + "_independent_expectations_unavailable"
        )

        status = "HOLD"

        detail = {
            "reason": FULL_HOLD_REASON[family],
            "oracle_keys":
                sorted(row["oracle"]),
        }

    else:

        contract = "historical_feature_diagnostic_only"

        status = "HOLD"

        detail = {
            "reason":
                "OUTSIDE_X58_HELD_FAMILY_SUBCONTRACTS"
        }

    return _jsonable({
        "family": family,
        "family_subcontract": contract,
        "family_subcontract_status": status,
        "family_subcontract_detail": detail,
        "feature_support": evidence,
        "full_family_status": "HOLD",
        "full_family_missing_evidence":
            FULL_HOLD_REASON.get(family),
        "historical_status_modified": False,
        "oracle_provenance": "CALLER_SUPPLIED",
        "candidate_selection": None,
        "global_certification": "HOLD",
    })


def x58_family_reconciliation(
    row,
    run_advisory=True,
):

    if not isinstance(row, dict):

        raise TypeError("ROW_REQUIRED")

    if row.get("language") not in {"fr", "en"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )

    if (
        not isinstance(row.get("text"), str)
        or not 1 <= len(row["text"]) <= 65536
    ):

        raise ValueError("SOURCE_INVALID")

    if not isinstance(row.get("oracle"), dict):

        raise TypeError("ORACLE_REQUIRED")

    if not isinstance(row.get("family"), str):

        raise TypeError("FAMILY_REQUIRED")

    if type(run_advisory) is not bool:

        raise TypeError(
            "ADVISORY_FLAG_INVALID"
        )

    row = deepcopy(row)

    digest = construction._digest(
        row["oracle"]
    )

    frame, origins = _parse(
        row["text"],
        row["language"],
    )

    result = evaluate_family(
        row,
        frame.structural_analysis or {},
        run_advisory=run_advisory,
    )

    if construction._digest(
        row["oracle"]
    ) != digest:

        raise ValueError(
            "ORACLE_MUTATION"
        )

    return construction._envelope(
        "X58_FAMILY_RECONCILIATION",
        _jsonable({
            **result,
            "producer_sha256": origins,
            "oracle_sha256": digest,
            "source_sha256": hashlib.sha256(
                row["text"].encode("utf-8")
            ).hexdigest(),
        }),
    )
