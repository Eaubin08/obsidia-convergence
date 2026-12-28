
from copy import deepcopy
import hashlib

from .. import construction

from .x66_clause_scope import (
    temporal_host_domains,
    coordination_groupings,
)

from .x66_scope_contract import (
    written_scope,
    scope_expected,
    scope_actual,
)

from .x68_reference_candidates import (
    antecedent_candidates,
    anchor_voice_alternatives,
)

from .x68_discourse_references import (
    resolve_contextual_antecedents,
)

from .x68_independent_contract import (
    evaluate_context,
    evaluate_voice,
)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "memory_write": False,
            "execution_authorized": False,
        }
    )


def _text(text, language):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise ValueError("SOURCE_TEXT_INVALID")


def _span(span, length):

    if (
        not isinstance(span, (list, tuple))
        or len(span) != 2
        or any(type(v) is not int for v in span)
        or not 0 <= span[0] < span[1] <= length
    ):
        raise ValueError("SOURCE_SPAN_INVALID")


def _parse(text, language):

    _text(text, language)

    from brody.linguistic.french_grammar import (
        parse_utterance,
    )

    frame = parse_utterance(
        text,
        language=language,
    )

    analysis = frame.structural_analysis

    if not isinstance(analysis, dict):
        raise TypeError("NATIVE_P1_REQUIRED")

    return analysis


def _facts(values):

    def convert(item):

        if isinstance(item, tuple):
            return [convert(v) for v in item]

        return item

    return [
        convert(item)
        for item in sorted(values, key=repr)
    ]


def _unselected(items):

    for item in items:

        if item.get("selected") is not None:

            raise ValueError(
                "UNEXPECTED_CANDIDATE_SELECTION"
            )

        if item.get("verified_fact") is True:

            raise ValueError(
                "WORLD_FACT_BOUNDARY_INVALID"
            )


def x66_temporal_host_domains(hosts):

    if (
        not isinstance(hosts, list)
        or not 1 <= len(hosts) <= 32
        or any(
            not isinstance(ref, str) or not ref
            for ref in hosts
        )
        or len(set(hosts)) != len(hosts)
    ):
        raise ValueError("HOST_INVENTORY_INVALID")

    domains = temporal_host_domains(
        deepcopy(hosts)
    )

    return _envelope(
        "X66_TEMPORAL_HOST_DOMAINS",
        {
            "host_refs": hosts,
            "candidate_domains": domains,
            "candidate_count": len(domains),
            "selected": None,
            "host_connectivity_provenance":
                "CALLER_SUPPLIED",
            "semantic_resolution": False,
        }
    )


def x66_coordination_groupings(
    text,
    language,
):

    analysis = _parse(text, language)

    before = construction._digest(
        analysis
    )

    clauses = [
        item for item in analysis.get("groups", [])
        if item.get("kind") == "CLAUSE"
    ]

    if len(clauses) > 32:
        raise ValueError("CLAUSE_BUDGET_EXCEEDED")

    candidates = analysis.get("coordination_groupings")

    if candidates is None:
        candidates = coordination_groupings(
            text,
            deepcopy(analysis.get("groups", [])),
            deepcopy(analysis.get("dependencies", [])),
        )

    candidates = deepcopy(candidates)

    _unselected(candidates)

    if construction._digest(analysis) != before:
        raise ValueError("P1_MUTATION")

    return _envelope(
        "X66_COORDINATION_GROUPINGS",
        {
            "source_text": text,
            "alternatives": candidates,
            "alternative_count": len(candidates),
            "p1_sha256": before,
            "p1_mutation": False,
            "selected": None,
            "semantic_resolution": False,
        }
    )


def x66_written_scope_evaluate(
    text,
    language,
    geometry,
    connectors,
    topology,
):

    _text(text, language)

    if not isinstance(geometry, dict):
        raise TypeError("GEOMETRY_REQUIRED")

    geometry = deepcopy(geometry)

    bounds = geometry.get(
        "clause_content_spans"
    )

    markers = geometry.get(
        "connector_spans"
    )

    if (
        not isinstance(bounds, list)
        or not 3 <= len(bounds) <= 32
        or not isinstance(markers, list)
        or len(markers) != len(bounds)
        or not isinstance(connectors, list)
        or len(connectors) != len(bounds) - 1
        or any(
            not isinstance(c, str)
            for c in connectors
        )
    ):
        raise ValueError("SCOPE_GEOMETRY_INVALID")

    previous_end = 0

    for bound, marker in zip(bounds, markers):

        _span(bound, len(text))

        if bound[0] < previous_end:
            raise ValueError("CLAUSE_OVERLAP")

        previous_end = bound[1]

        if (
            not isinstance(marker, (list, tuple))
            or len(marker) != 2
            or any(type(v) is not int for v in marker)
            or not 0 <= marker[0] <= marker[1] <= bound[0]
        ):
            raise ValueError("CONNECTOR_GEOMETRY_INVALID")

    # Independent reference, before parser observation.

    try:

        extension = written_scope(
            text,
            geometry,
            connectors,
            topology,
        )

    except ValueError as exc:

        return _envelope(
            "X66_WRITTEN_SCOPE_EVALUATE",
            {
                "status": "HOLD",
                "reason": str(exc),
                "producer_executed": False,
            }
        )

    reference = {
        "geometry": geometry,
        "scope_extension": extension,
    }

    expected = scope_expected(
        reference
    )

    if not expected:

        return _envelope(
            "X66_WRITTEN_SCOPE_EVALUATE",
            {
                "status": "HOLD",
                "reason": "EMPTY_SCOPE_CONTRACT",
                "producer_executed": False,
            }
        )

    digest = construction._digest(
        reference
    )

    analysis = _parse(
        text, language
    )

    actual = scope_actual(
        reference,
        analysis,
    )

    matched = expected & actual
    missing = expected - actual
    unexpected = actual - expected

    if construction._digest(reference) != digest:
        raise ValueError("REFERENCE_MUTATION")

    status = (
        "PASS"
        if not missing and not unexpected
        else "PARTIAL"
        if matched
        else "FAIL"
    )

    return _envelope(
        "X66_WRITTEN_SCOPE_EVALUATE",
        {
            "status": status,
            "reference": reference,
            "reference_sha256": digest,
            "expected_facts": _facts(expected),
            "observed_facts": _facts(actual),
            "missing_facts": _facts(missing),
            "unexpected_facts": _facts(unexpected),
            "matched_count": len(matched),
            "oracle_before_producer": True,
            "producer_executed": True,
        }
    )


def x67_antecedent_candidates(
    text,
    language,
):

    analysis = _parse(
        text, language
    )

    digest = construction._digest(
        analysis
    )

    candidates = analysis.get("antecedent_candidates")

    if candidates is None:
        candidates = antecedent_candidates(
            text,
            deepcopy(analysis),
        )

    candidates = deepcopy(candidates)

    _unselected(candidates)

    if construction._digest(analysis) != digest:
        raise ValueError("P1_MUTATION")

    return _envelope(
        "X67_ANTECEDENT_CANDIDATES",
        {
            "source_text": text,
            "language": language,
            "bindings": candidates,
            "binding_count": len(candidates),
            "p1_sha256": digest,
            "p1_mutation": False,
            "referent_selected": None,
            "semantic_resolution": False,
        }
    )


def x67_voice_alternatives(
    text,
    language,
):

    analysis = _parse(
        text, language
    )

    digest = construction._digest(
        analysis
    )

    projection = analysis.get("x66_x68_projection", {})

    voice_stage = projection.get(
        "stages", {}
    ).get("X67_VOICE_ANCHORING", {})

    if voice_stage.get("status") == "AVAILABLE":

        alternatives = deepcopy(
            analysis.get("alternatives", [])
        )

    else:

        alternatives = anchor_voice_alternatives(
            text,
            deepcopy(analysis),
        )

    voice = [
        item for item in alternatives
        if item.get("kind")
            == "PASSIVE_EVENT_OR_RESULT_STATE"
    ]

    _unselected(voice)

    passive_chains = [
        deepcopy(group["verbal_chain"])
        for group in analysis.get("groups", [])
        if (group.get("verbal_chain") or {}).get("voice")
            == "PASSIVE"
    ]

    if construction._digest(analysis) != digest:
        raise ValueError("P1_MUTATION")

    return _envelope(
        "X67_VOICE_ALTERNATIVES",
        {
            "source_text": text,
            "language": language,
            "voice_alternatives": voice,
            "passive_chains": passive_chains,
            "alternative_count": len(voice),
            "p1_sha256": digest,
            "p1_mutation": False,
            "selected": None,
            "semantic_resolution": False,
        }
    )


def _validate_turns(
    turns,
    language,
    scope_id,
):

    if (
        not isinstance(scope_id, str)
        or not scope_id
        or len(scope_id) > 256
    ):
        raise ValueError("SCOPE_ID_INVALID")

    if (
        not isinstance(turns, list)
        or len(turns) > 128
    ):
        raise ValueError("TURN_INVENTORY_LIMIT")

    seen = set()
    mention_count = 0
    source_length = 0

    for turn in turns:

        if not isinstance(turn, dict):
            raise TypeError("TURN_INVALID")

        if not isinstance(
            turn.get("scope_id"), str
        ):
            raise ValueError("TURN_SCOPE_INVALID")

        if turn["scope_id"] != scope_id:
            continue

        turn_id = turn.get("id")

        if (
            not isinstance(turn_id, str)
            or not turn_id
            or turn_id in seen
        ):
            raise ValueError("TURN_ID_INVALID")

        seen.add(turn_id)

        _text(turn.get("text"), language)

        source_length += len(turn["text"])

        if source_length > 262144:
            raise ValueError("CONTEXT_TEXT_BUDGET")

        mentions = turn.get("mentions", [])

        if not isinstance(mentions, list):
            raise TypeError("MENTIONS_INVALID")

        mention_count += len(mentions)

        if mention_count > 1024:
            raise ValueError("MENTION_BUDGET")

        for mention in mentions:

            if not isinstance(mention, dict):
                raise TypeError("MENTION_INVALID")

            _span(
                mention.get("span"),
                len(turn["text"]),
            )

            for field in (
                "entity_ref",
                "provenance",
            ):

                if (
                    not isinstance(
                        mention.get(field), str
                    )
                    or not mention[field]
                ):
                    raise ValueError(
                        "MENTION_FIELD_INVALID:"
                        + field
                    )

            features = mention.get(
                "features", {}
            )

            if (
                not isinstance(features, dict)
                or set(features) - {
                    "number", "gender", "person"
                }
                or any(
                    not isinstance(v, str)
                    for v in features.values()
                )
            ):
                raise ValueError("MENTION_FEATURE_INVALID")

            forms = mention.get("pronoun_forms")

            if forms is not None:

                if (
                    not isinstance(forms, list)
                    or len(forms) > 64
                    or any(
                        not isinstance(v, str)
                        or not v
                        for v in forms
                    )
                ):
                    raise ValueError(
                        "PRONOUN_FORMS_INVALID"
                    )


def x68_contextual_antecedents(
    turns,
    current_text,
    language,
    scope_id,
    inventory_complete=False,
):

    _text(current_text, language)

    if type(inventory_complete) is not bool:
        raise TypeError("INVENTORY_FLAG_INVALID")

    _validate_turns(
        turns,
        language,
        scope_id,
    )

    turns = deepcopy(turns)

    digest = construction._digest(turns)

    result = resolve_contextual_antecedents(
        turns,
        current_text=current_text,
        language=language,
        scope_id=scope_id,
        inventory_complete=inventory_complete,
    )

    if (
        result.get("authority") != "KX108_ONLY"
        or result.get("memory_write") is not False
        or result.get("verified_fact") is not False
    ):
        raise ValueError(
            "CONTEXT_AUTHORITY_BOUNDARY_INVALID"
        )

    for binding in result["bindings"]:

        selected = binding.get("selected")

        if binding.get("semantic_resolution"):
            raise ValueError(
                "SEMANTIC_RESOLUTION_FORBIDDEN"
            )

        if selected is not None:

            refs = {
                item["entity_ref"]
                for item in binding["candidates"]
            }

            if (
                not inventory_complete
                or not binding.get("exhaustive")
                or refs != {selected}
                or result.get("rejected")
                or binding.get("local_candidates")
            ):
                raise ValueError(
                    "UNSUPPORTED_CONTEXTUAL_BINDING"
                )

    if construction._digest(turns) != digest:
        raise ValueError("CONTEXT_INVENTORY_MUTATED")

    return _envelope(
        "X68_CONTEXTUAL_ANTECEDENTS",
        {
            "source_text": current_text,
            "language": language,
            "scope_id": scope_id,
            "context_inventory_sha256": digest,
            "inventory_complete_declared":
                inventory_complete,
            "result": result,
            "context_provenance":
                "CALLER_SUPPLIED",
            "world_fact_established": False,
            "persistent_reference_written": False,
            "semantic_resolution": False,
        }
    )


def x68_independent_contract_evaluate(case):

    if not isinstance(case, dict):
        raise TypeError("CASE_REQUIRED")

    case = deepcopy(case)

    kind = case.get("kind")
    language = case.get("language")
    text = case.get("text")

    _text(text, language)

    if not isinstance(case.get("oracle"), dict):
        raise TypeError("INDEPENDENT_ORACLE_REQUIRED")

    digest = construction._digest(
        case["oracle"]
    )

    if kind == "context":

        if type(case.get("inventory_complete")) is not bool:
            raise TypeError("INVENTORY_FLAG_INVALID")

        _validate_turns(
            case["turns"],
            language,
            "scene",
        )

        status, cause = evaluate_context(
            case,
            resolve_contextual_antecedents,
        )

    elif kind == "voice":

        from brody.linguistic.french_grammar import (
            parse_utterance,
        )

        status, cause = evaluate_voice(
            case,
            parse_utterance,
        )

    else:

        raise ValueError(
            "X68_CONTRACT_KIND_UNSUPPORTED"
        )

    if construction._digest(case["oracle"]) != digest:
        raise ValueError("INDEPENDENT_ORACLE_MUTATED")

    return _envelope(
        "X68_INDEPENDENT_CONTRACT_EVALUATE",
        {
            "case_id": case.get("id"),
            "kind": kind,
            "language": language,
            "status": status,
            "cause": cause,
            "oracle_sha256": digest,
            "oracle_provenance":
                "CALLER_SUPPLIED",
            "historical_evaluator": True,
            "full_family_certification": "HOLD",
            "semantic_resolution": False,
        }
    )
