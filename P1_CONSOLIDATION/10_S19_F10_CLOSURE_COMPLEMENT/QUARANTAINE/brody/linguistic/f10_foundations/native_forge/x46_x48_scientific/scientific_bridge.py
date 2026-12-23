
from pathlib import Path
from types import SimpleNamespace
import hashlib
import sqlite3

from .. import construction
from .. import x36_cross_scorer

from .contracts import (
    load_family_contracts,
    resolve_family_contract,
)

from .compile_x47_oracles import build_compiler

from .evaluate_x47_v2 import (
    build_evaluator as build_x47_evaluator,
)

from .evaluate_x48 import (
    build_evaluator as build_x48_evaluator,
)

from .x48_relation_candidates import (
    predicate_anchor_candidates,
    passive_patient_candidate,
)

from .x48_source_provenance import (
    validate_source_bound_clause,
    construction_rule_state,
    classify_adjective_evidence,
)


def _jsonable(value):
    if isinstance(value, dict):
        return {
            k: _jsonable(v)
            for k, v in value.items()
        }

    if isinstance(value, set):
        return [
            _jsonable(v)
            for v in sorted(value, key=repr)
        ]

    if isinstance(value, (tuple, list)):
        return [_jsonable(v) for v in value]

    return value


def _envelope(operation, payload):
    return construction._envelope(
        operation, _jsonable(payload)
    )


def x46_family_contracts():
    rows = load_family_contracts()

    if len(rows) != 36:
        raise ValueError("X46_CONTRACT_COUNT_INVALID")

    return _envelope("X46_FAMILY_CONTRACTS", {
        "contracts": rows,
        "family_language_count": len(rows),
        "family_count": len({
            row["family"] for row in rows
        }),
        "global_certification": "HOLD",
    })


def _validate_row(row):
    if not isinstance(row, dict):
        raise TypeError("AST_ROW_REQUIRED")

    required = {
        "id", "family", "language",
        "series", "text", "tree", "oracle",
    }

    if required - set(row):
        raise ValueError("AST_ROW_INCOMPLETE")

    if row["language"] not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")

    if not isinstance(row["text"], str):
        raise TypeError("SOURCE_TEXT_REQUIRED")

    if len(row["text"]) > 65536:
        raise ValueError("SOURCE_TEXT_LIMIT")

    if not isinstance(row["tree"], dict):
        raise TypeError("AST_TREE_REQUIRED")

    if not isinstance(row["oracle"], dict):
        raise TypeError("AST_ORACLE_REQUIRED")

    return row


def _lexicon_path():
    for parent in Path(__file__).resolve().parents:
        if not (parent / "brody").is_dir():
            continue

        candidate = (
            parent / "data"
            / "linguistic_corpus"
            / "lexicon.db"
        )

        if candidate.is_file():
            return candidate

    raise FileNotFoundError(
        "NATIVE_LEXICON_DB_UNRESOLVED"
    )


def _compile_oracles(row):
    row = _validate_row(row)

    path = _lexicon_path()

    uri = path.resolve().as_uri() + "?mode=ro"

    connection = sqlite3.connect(uri, uri=True)

    try:
        connection.execute("PRAGMA query_only=ON")

        compiler = build_compiler(connection)

        nominal = compiler["compile_nominal"](row)

        arguments = compiler["compile_arguments"](
            row, "X45R"
        )

    finally:
        connection.close()

    return {
        "case_id": row["id"],
        "nominal": nominal,
        "arguments": arguments,
        "source_text_sha256": hashlib.sha256(
            row["text"].encode("utf-8")
        ).hexdigest(),
        "lexical_dependency": "NATIVE_SQLITE_READ_ONLY",
        "parser_output_consumed": False,
        "ast_provenance": "CALLER_SUPPLIED",
        "global_certification": "HOLD",
    }


def x47_independent_oracle(row):
    return _envelope(
        "X47_INDEPENDENT_ORACLE",
        _compile_oracles(row)
    )


def _frame_from_analysis(analysis):
    if not isinstance(analysis, dict):
        raise TypeError("STRUCTURAL_ANALYSIS_REQUIRED")

    for key in ("groups", "tokens", "dependencies"):
        if not isinstance(analysis.get(key), list):
            raise TypeError(
                "STRUCTURAL_ANALYSIS_INVALID:" + key
            )

    return SimpleNamespace(
        structural_analysis=analysis
    )


def _evaluate(row, analysis, version):
    row = _validate_row(row)

    # Expectations compiled without parser output.
    oracles = _compile_oracles(row)

    frame = _frame_from_analysis(analysis)

    if version == "X48":
        evaluator = build_x48_evaluator(
            x36_cross_scorer
        )

        nominal = [
            evaluator["eval_np"](
                o, frame, row["text"]
            )
            for o in oracles["nominal"]
        ]

    else:
        evaluator = build_x47_evaluator(
            x36_cross_scorer
        )

        nominal = [
            evaluator["eval_np"](o, frame)
            for o in oracles["nominal"]
        ]

    arguments = (
        evaluator["eval_args"](
            oracles["arguments"], frame
        )
        if oracles["arguments"]
        else {"status": "NOT_APPLICABLE"}
    )

    return {
        "case_id": row["id"],
        "evaluation_version": version,
        "oracles": oracles,
        "nominal_evidence": nominal,
        "argument_evidence": arguments,
        "analysis_provenance": "CALLER_SUPPLIED",
        "global_certification": "HOLD",
        "full_interaction_status": "HOLD",
        "parser_mutation": False,
    }


def x47_v2_local_evaluation(row, analysis):
    return _envelope(
        "X47_V2_LOCAL_EVALUATION",
        _evaluate(row, analysis, "X47_V2")
    )


def x48_source_bound_evaluation(row, analysis):
    return _envelope(
        "X48_SOURCE_BOUND_EVALUATION",
        _evaluate(row, analysis, "X48")
    )
