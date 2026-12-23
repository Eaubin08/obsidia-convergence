
from copy import deepcopy
import hashlib

from .. import construction

from .x60_native.native_bridge import (
    x60_analyze_lexical_text,
)

from .x51_x53_native_bridge import (
    x52_relational_sidecar,
)

from .x58_native_bridge import (
    x58_lemma_evidence,
    x58_time_aspect_evidence,
)

from .x50_native_bridge import (
    x50_joint_morphology,
)

from ..x49_morphology.source_bound_morphology import (
    _lexical_context,
    compose_nominal_dossier,
)

from ..x46_x48_scientific.scientific_bridge import (
    _compile_oracles,
    _jsonable,
)

from ..x46_x48_scientific.evaluate_x48 import (
    build_evaluator,
)

from .. import x36_cross_scorer


def _stage(operation, callback):

    try:

        result = callback()

        if not isinstance(result, dict):
            raise TypeError("STAGE_RESULT_INVALID")

        if result.get("status") == "HOLD":

            return {
                "operation": operation,
                "status": "HOLD",
                "native_result": result,
            }

        if result.get("schema") != "F10_NATIVE_CONSTRUCTION_V1":
            raise ValueError("STAGE_SCHEMA_INVALID")

        if result.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
            raise ValueError("STAGE_STATUS_INVALID")

        if result.get("decision_authority") != "KX108_ONLY":
            raise ValueError("STAGE_AUTHORITY_INVALID")

        for key in (
            "verified_fact",
            "memory_write",
            "execution_authorized",
        ):

            if result.get(key) is not False:
                raise ValueError(
                    "STAGE_BOUNDARY_INVALID:" + key
                )

        actual = construction._digest(
            result["result"]
        )

        if actual != result.get("result_sha256"):
            raise ValueError("STAGE_HASH_MISMATCH")

        return {
            "operation": operation,
            "status": "EVIDENCE_AVAILABLE",
            "native_result": result,
        }

    except Exception as exc:

        return {
            "operation": operation,
            "status": "HOLD",
            "error_type": type(exc).__name__,
            "reason": str(exc)[:500],
        }


def _local(operation, callback):

    return _stage(
        operation,
        lambda: construction._envelope(
            operation,
            _jsonable(callback()),
        ),
    )


def x60_unified_linguistic_pipeline(
    text,
    language,
    row=None,
    context=None,
    include_senses=True,
    candidate_budget=512,
):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise ValueError("SOURCE_TEXT_INVALID")

    if type(include_senses) is not bool:
        raise TypeError("INCLUDE_SENSES_INVALID")

    if (
        type(candidate_budget) is not int
        or not 1 <= candidate_budget <= 512
    ):
        raise ValueError("CANDIDATE_BUDGET_INVALID")

    if context is not None and not isinstance(context, dict):
        raise TypeError("CONTEXT_INVALID")

    source_sha = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()

    stages = {}
    dossiers = []

    # Independent AST expectations before parser observation.

    oracles = None

    if row is not None:

        if not isinstance(row, dict):
            raise TypeError("AST_ROW_INVALID")

        if row.get("text") != text:
            raise ValueError("AST_SOURCE_DIVERGENCE")

        if row.get("language") != language:
            raise ValueError("AST_LANGUAGE_DIVERGENCE")

        row = deepcopy(row)

        stages["X47"] = _local(
            "X47_INDEPENDENT_ORACLE",
            lambda: _compile_oracles(row),
        )

        if stages["X47"]["status"] == "EVIDENCE_AVAILABLE":

            oracles = stages["X47"][
                "native_result"
            ]["result"]

    else:

        stages["X47"] = {
            "status": "HOLD",
            "reason": "INDEPENDENT_AST_NOT_SUPPLIED",
        }

    oracle_digest = (
        construction._digest(oracles)
        if oracles is not None
        else None
    )

    # X60 - lexical observation, not sense selection.

    stages["X60_LEXICAL"] = _stage(
        "X60_ANALYZE_LEXICAL_TEXT",
        lambda: x60_analyze_lexical_text(
            text=text,
            language=language,
            include_senses=include_senses,
        ),
    )

    # X52 - existing relational transport.

    stages["X52"] = _stage(
        "X52_RELATIONAL_SIDECAR",
        lambda: x52_relational_sidecar(
            text=text,
            language=language,
            context=context,
        ),
    )

    # Existing native parser. No historical import bootstrap.

    frame = None
    analysis = None

    try:

        from brody.linguistic.french_grammar import (
            parse_utterance,
        )

        frame = parse_utterance(
            text,
            language=language,
        )

        analysis = frame.structural_analysis

        if not isinstance(analysis, dict):
            raise TypeError("P1_ANALYSIS_INVALID")

        stages["P1"] = {
            "status": "EVIDENCE_AVAILABLE",
            "analysis_sha256":
                construction._digest(analysis),
        }

    except Exception as exc:

        stages["P1"] = {
            "status": "HOLD",
            "error_type": type(exc).__name__,
            "reason": str(exc)[:500],
        }

    # X48 - consume independent oracles.

    if analysis is not None and oracles is not None:

        def evaluate_x48():

            evaluator = build_evaluator(
                x36_cross_scorer
            )

            nominal = [
                evaluator["eval_np"](
                    oracle, frame, text
                )
                for oracle in oracles["nominal"]
            ]

            arguments = (
                evaluator["eval_args"](
                    oracles["arguments"], frame
                )
                if oracles["arguments"]
                else {"status": "NOT_APPLICABLE"}
            )

            return {
                "nominal": nominal,
                "arguments": arguments,
                "global_certification": "HOLD",
            }

        stages["X48"] = _local(
            "X48_UNIFIED_EVALUATION",
            evaluate_x48,
        )

        # X49 - shared P1 analysis and independent oracle.

        def evaluate_x49():

            with _lexical_context() as lexical:

                for oracle in oracles["nominal"]:

                    dossier = compose_nominal_dossier(
                        oracle,
                        text,
                        analysis,
                        lexical,
                        candidate_budget,
                    )

                    dossiers.append({
                        "oracle": deepcopy(oracle),
                        "dossier": dossier,
                    })

            return {
                "dossiers": dossiers,
                "selected": None,
                "global_certification": "HOLD",
            }

        stages["X49"] = _local(
            "X49_UNIFIED_MORPHOLOGY",
            evaluate_x49,
        )

        # X50 - reuse X49 candidate identities.

        joint_results = []

        if stages["X49"]["status"] == "EVIDENCE_AVAILABLE":

            for item in dossiers:

                oracle = item["oracle"]
                dossier = item["dossier"]

                np_span = (
                    oracle.get("np_span")
                    or oracle.get("nominal_span")
                )

                predicate = oracle.get(
                    "expected_predicate_span"
                )

                # Do not substitute the noun span for
                # an unproven complete nominal span.

                if isinstance(np_span, str):

                    import json
                    np_span = json.loads(np_span)

                if isinstance(predicate, str):

                    import json
                    predicate = json.loads(predicate)

                if not np_span or not predicate:

                    joint_results.append({
                        "status": "HOLD",
                        "reason":
                            "INDEPENDENT_RELATION_SPAN_MISSING",
                        "case_id":
                            oracle.get("case_id"),
                    })

                    continue

                joint = _stage(
                    "X50_JOINT_MORPHOLOGY",

                    lambda: x50_joint_morphology(
                        language=language,
                        source_text=text,
                        analysis=analysis,
                        np_span=np_span,
                        predicate_span=predicate,
                        nominal_slots=dossier["slots"],
                        expected=dossier["expected"],
                    ),
                )

                joint_results.append(joint)

        stages["X50"] = {
            "status": (
                "EVIDENCE_AVAILABLE"
                if joint_results
                else "HOLD"
            ),
            "results": joint_results,
            "global_certification": "HOLD",
            "x48_promotion": False,
        }

    else:

        for name in ("X48", "X49", "X50"):

            stages[name] = {
                "status": "HOLD",
                "reason":
                    "REQUIRED_ORACLE_OR_ANALYSIS_UNAVAILABLE",
            }

    # X58 - lexical and temporal predicate evidence.

    predicate_results = []

    if analysis is not None and row is not None:

        features = row.get(
            "oracle", {}
        ).get("features", [])

        groups = analysis.get("groups", [])

        tokens = {
            token["id"]: token
            for token in analysis.get("tokens", [])
            if token.get("id")
        }

        for feature in features:

            span = feature.get("head_span")

            if not isinstance(span, (list, tuple)):
                continue

            matches = []

            for group in groups:

                chain = group.get("verbal_chain")

                if not chain:
                    continue

                head = x36_cross_scorer._predicate_head(
                    group, tokens
                )

                if head and tuple(head) == tuple(span):
                    matches.append(chain)

            if len(matches) != 1:

                predicate_results.append({
                    "head_span": span,
                    "status": "HOLD",
                    "reason": "PREDICATE_ANCHOR_AMBIGUOUS",
                    "matching_chains": len(matches),
                })

                continue

            chain = matches[0]

            expected = feature.get("lemma") or feature.get(
                "verb_lemma"
            )

            candidates = sorted({
                part["lemma"]
                for key in (
                    "lexical_part",
                    "finite_verb",
                    "finite_auxiliary",
                )
                if isinstance(
                    part := chain.get(key), dict
                )
                and isinstance(part.get("lemma"), str)
            })

            temporal = _stage(
                "X58_TIME_ASPECT_EVIDENCE",

                lambda: x58_time_aspect_evidence(
                    feature=feature,
                    chain=chain,
                ),
            )

            if expected:

                lexical = _stage(
                    "X58_LEMMA_EVIDENCE",

                    lambda: x58_lemma_evidence(
                        language=language,
                        expected=expected,
                        candidates=candidates,
                        analysis=analysis,
                        head_span=span,
                    ),
                )

            else:

                lexical = {
                    "status": "HOLD",
                    "reason": "EXPECTED_LEMMA_MISSING",
                }

            predicate_results.append({
                "head_span": span,
                "lexical_evidence": lexical,
                "temporal_evidence": temporal,
                "global_certification": "HOLD",
            })

    stages["X58"] = {
        "status": (
            "EVIDENCE_AVAILABLE"
            if predicate_results
            else "HOLD"
        ),
        "predicates": predicate_results,
        "full_family_reconciliation": "BOUND_SEPARATE_STAGE",
    }


    from .x58_family_runtime import evaluate_family

    if row is not None and analysis is not None:

        stages["X58_FAMILY"] = _local(
            "X58_FAMILY_RECONCILIATION",
            lambda: evaluate_family(
                deepcopy(row),
                analysis,
            ),
        )

    else:

        stages["X58_FAMILY"] = {
            "status": "HOLD",
            "reason": "ROW_OR_ANALYSIS_UNAVAILABLE",
        }

    if oracles is not None:

        if construction._digest(oracles) != oracle_digest:
            raise ValueError(
                "INDEPENDENT_ORACLE_MUTATED"
            )

    # Outstanding functional integration stays explicit.

    stages["X54_X57_PRODUCERS"] = {
        "status": "HOLD",
        "reason": "FUNCTIONAL_VALIDATION_PENDING",
        "structural_corrections_integrated": 6,
        "structural_conflicts_remaining": 0,
        "producer_namespace": "brody.linguistic",
        "behavioral_certification": False,
    }

    stages["X59"] = {
        "status": "BOUND_TO_X60_CORRECTION",
        "producer": "BRODY_NATIVE_GRAMMAR_CORRECTION",
        "automatic_application": False,
    }

    from .x60_correction_runtime import (
        x60_whole_message_correction,
    )

    stages["X60_CORRECTION"] = _stage(
        "X60_WHOLE_MESSAGE_CORRECTION",
        lambda: x60_whole_message_correction(
            text=text,
            language=language,
        ),
    )

    return construction._envelope(
        "X60_UNIFIED_LINGUISTIC_PIPELINE",

        _jsonable({
            "schema": "X60_UNIFIED_LINGUISTIC_PIPELINE_V1",
            "language": language,
            "source_text": text,
            "source_text_sha256": source_sha,
            "independent_oracle_sha256": oracle_digest,
            "stages": stages,
            "stage_count": len(stages),
            "hold_stages": [
                name for name, result in stages.items()
                if result["status"] == "HOLD"
            ],
            "full_interaction_status": "HOLD",
            "global_certification": "HOLD",
            "learning_candidate_only": True,
            "sense_selected": None,
            "method_promoted": False,
            "parser_mutation": False,
            "execution_authorized": False,
            "memory_write": False,
        }),
    )
