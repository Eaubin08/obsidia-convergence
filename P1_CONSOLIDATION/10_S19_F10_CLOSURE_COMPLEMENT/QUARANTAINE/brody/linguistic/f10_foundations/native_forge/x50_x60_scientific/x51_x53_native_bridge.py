
from pathlib import Path
import hashlib
import json

from .. import construction
from .. import x36_cross_scorer

from .x51_transformations import outcome
from .x52_relational_sidecar import describe

from ..x46_x48_scientific.scientific_bridge import (
    _compile_oracles,
    _jsonable,
)

from ..x46_x48_scientific.evaluate_x48 import (
    build_evaluator,
)

REF = Path(__file__).with_name("x51_x53_reference")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _reference(name, digest):

    raw = (REF / name).read_bytes()

    if _sha(raw) != digest:
        raise ValueError("REFERENCE_HASH_MISMATCH:" + name)

    return json.loads(raw)


def _transformations():

    rows = _reference(
        "transformations_reference.json",
        "7c5a9a1b9a877e039933f53f3b64767954e9bb3cd349067a5562beb6c28fa1b6",
    )

    return {r["id"]: r for r in rows}


def _held_properties():

    return _reference(
        "held_properties_reference.json",
        "9b50db1fffcaf194952f4ad9d695dcd53178b4b32dfdb33f2f1ec9982dcac388",
    )


def _parse(text, language):

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 65536
    ):
        raise ValueError("SOURCE_TEXT_INVALID")

    from brody.linguistic.french_grammar import (
        parse_utterance,
    )

    return parse_utterance(
        text,
        language=language,
    )


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        _jsonable({
            **payload,
            "global_certification": "HOLD",
            "semantic_resolution": False,
            "causal_fact_verified": False,
            "method_promoted": False,
            "parser_mutation": False,
        }),
    )


def _frames(row):

    return {
        "source": _parse(
            row["source"],
            row["language"],
        ),
        "target": _parse(
            row["target"],
            row.get(
                "target_language",
                row["language"],
            ),
        ),
    }


def _boundary_trace(frame):

    from brody.linguistic.ir_projection import (
        governable_summary,
    )

    analysis = frame.structural_analysis
    ir = governable_summary(frame)

    return {
        "p1_edges":
            len(analysis.get("dependencies", [])),
        "native_relations":
            len(frame.relations),
        "native_units":
            len(frame.units),
        "ir_units":
            len(ir["units"]),
        "ir_relations":
            len(ir["relations"]),
        "p3_embedded":
            bool(analysis.get("communication")),
    }


def x51_transformation_evaluate(contract_id):

    contracts = _transformations()

    if contract_id not in contracts:
        raise ValueError("X51_UNKNOWN_CONTRACT")

    row = contracts[contract_id]

    frames = _frames(row)

    checks = [
        {
            "side": side,
            "kind": kind,
            "expected": expected,
            "matched": outcome(
                frames[side], kind, expected
            ),
        }
        for side, kind, expected in row["checks"]
    ]

    matched = sum(
        bool(c["matched"]) for c in checks
    )

    status = (
        "HOLD" if not checks
        else "PASS" if matched == len(checks)
        else "PARTIAL" if matched
        else "FAIL"
    )

    return _envelope(
        "X51_TRANSFORMATION_EVALUATE",
        {
            "contract_id": contract_id,
            "kind": row["kind"],
            "status": status,
            "checks": checks,
            "matched": matched,
            "expected": len(checks),
            "hold_reason": row.get("hold", ""),
            "reference_provenance":
                "HISTORICAL_SHA256_PINNED",
            "boundary_trace": {
                side: _boundary_trace(frame)
                for side, frame in frames.items()
            },
            "full_semantic_equivalence_verified":
                False,
        },
    )


def x52_relational_sidecar(
    text,
    language,
    context=None,
):

    if context is not None:

        if not isinstance(context, dict):
            raise TypeError("X52_CONTEXT_INVALID")

    frame = _parse(text, language)

    from brody.linguistic.ir_projection import (
        governable_summary,
    )

    from copy import deepcopy

    before_graph = deepcopy(
        frame.structural_analysis
    )

    before_ir = deepcopy(
        governable_summary(frame)
    )

    sidecar = describe(
        frame,
        context=context,
    )

    if frame.structural_analysis != before_graph:
        raise ValueError("X52_P1_MUTATED")

    if sidecar["p1"] != before_graph:
        raise ValueError("X52_P1_TRANSPORT_DIVERGENCE")

    if governable_summary(frame) != before_ir:
        raise ValueError("X52_IR_MUTATED")

    return _envelope(
        "X52_RELATIONAL_SIDECAR",
        {
            "sidecar": sidecar,
            "ir_projection": before_ir,
            "p1_preserved": True,
            "ir_preserved": True,
            "native_unit_synthesis": False,
            "context_provenance":
                "CALLER_DECLARED",
        },
    )


def x53_bounded_relational_evaluate(row):

    if not isinstance(row, dict):
        raise TypeError("X53_AST_ROW_REQUIRED")

    family = row.get("family")

    if family not in {
        "noun_groups",
        "objects_recipients",
    }:
        raise ValueError("X53_CONTRACT_SCOPE_UNSUPPORTED")

    # Independent compilation BEFORE parser observation.

    oracles = _compile_oracles(row)

    features = row["oracle"]["features"]

    if family == "objects_recipients":

        oracle = oracles["arguments"]

        required_status = (
            "COMPLETE_MONOTRANSITIVE_ROLE_CONTRAST"
        )

        contract = "MONOTRANSITIVE_WRITTEN_ROLES"

    else:

        oracle = oracles["nominal"]

        required_status = (
            "COMPLETE_BOUNDED_SUBJECT_NP"
        )

        contract = "BOUNDED_SUBJECT_NP"

    complete = (
        bool(features)
        and len(oracle) == len(features)
        and all(
            o.get("oracle_status") == required_status
            for o in oracle
        )
    )

    evidence = None

    if not complete:

        status = "HOLD"

        causes = sorted({
            str(o["hold_reasons"])
            for o in oracle
            if o.get("hold_reasons")
        })

        if not causes:
            causes = [
                "INCOMPLETE_CLAUSE_COVERAGE"
            ]

    else:

        frame = _parse(
            row["text"],
            row["language"],
        )

        evaluator = build_evaluator(
            x36_cross_scorer
        )

        if family == "objects_recipients":

            evidence = evaluator["eval_args"](
                oracle, frame
            )

            status = evidence["status"]

            causes = evidence.get("errors", [])

        else:

            evidence = [
                evaluator["eval_np"](
                    o, frame, row["text"]
                )
                for o in oracle
            ]

            vals = [
                item["status"]
                for item in evidence
            ]

            status = (
                "PASS"
                if all(v == "PASS" for v in vals)
                else "HOLD"
                if "HOLD" in vals
                else "PARTIAL"
                if any(
                    v in {"PASS", "PARTIAL"}
                    for v in vals
                )
                else "FAIL"
            )

            causes = []

    return _envelope(
        "X53_BOUNDED_RELATIONAL_EVALUATE",
        {
            "case_id": row["id"],
            "family": family,
            "contract": contract,
            "oracle_complete": complete,
            "oracle": oracle,
            "status": status,
            "evidence": evidence,
            "causes": causes,
            "independent_oracle_before_parser": True,
            "ast_provenance": "CALLER_SUPPLIED",
            "full_interaction_status": "HOLD",
        },
    )


def x53_held_properties(contract_id):

    rows = _transformations()

    if contract_id not in {"T14", "T15", "T16"}:
        raise ValueError("X53_HELD_CONTRACT_REQUIRED")

    row = rows[contract_id]

    references = [
        p for p in _held_properties()
        if p["id"] == contract_id
    ]

    frames = _frames(row)

    from brody.linguistic.communication import (
        project_communication,
    )

    results = []

    for p in references:

        f = frames[p["side"]]
        g = f.structural_analysis
        k = p["property"]

        if k == "FR_OPEN_MODALITY":

            actual = next(
                (
                    u.modality for u in f.units
                    if u.modality
                ),
                None,
            )

        elif k == "EN_WRITTEN_MODAL":

            actual = next(
                (
                    c["finite_auxiliary"]["lemma"]
                    for node in g["groups"]
                    if (
                        c := node.get("verbal_chain")
                    )
                    and c.get("aspect") == "MODAL"
                ),
                None,
            )

        elif k == "SUBORDINATE_CLAUSE_COUNT":

            actual = sum(
                node["kind"] == "CLAUSE"
                for node in g["groups"]
            )

        elif k == "UNSELECTED_ANAPHOR":

            communication = project_communication(f)

            start = f.raw.index(p["expected"])

            rid = (
                f"mention:{start}:"
                f"{start + len(p['expected'])}"
            )

            actual = next(
                (
                    p["expected"]
                    for v in communication["references"]
                    if v["mention_ref"] == rid
                    and v.get("selected_ref") is None
                    and len(v["candidate_refs"]) >= 2
                ),
                None,
            )

        else:

            raise ValueError(
                "X53_UNKNOWN_HELD_PROPERTY"
            )

        results.append({
            **p,
            "observed": actual,
            "property_status":
                "PASS"
                if actual == p["expected"]
                else "FAIL",
            "full_transformation_status": "HOLD",
        })

    hold_causes = {
        "T14": "CONTRAT_INCOMPLET",
        "T15": "PREUVE_ABSENTE",
        "T16": "AMBIGUITE_REFERENCE",
    }

    return _envelope(
        "X53_HELD_PROPERTIES",
        {
            "contract_id": contract_id,
            "properties": results,
            "full_transformation_status": "HOLD",
            "hold_cause": hold_causes[contract_id],
            "local_property_pass_promotes_hold": False,
            "reference_selection": None,
        },
    )
