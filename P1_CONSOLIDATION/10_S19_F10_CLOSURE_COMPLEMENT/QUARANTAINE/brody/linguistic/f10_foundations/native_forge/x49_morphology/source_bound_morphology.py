
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import sqlite3

from .. import construction

from .source_candidates import (
    EXPECTED_CORPUS_SHA,
    bind_lexical_candidates,
    check_source_text,
    span,
)

from .morph_constraint_engine import (
    rules_for,
    compose_constraints,
)

from ..x46_x48_scientific.scientific_bridge import (
    _lexicon_path,
)


def _file_sha256(path):

    h = hashlib.sha256()

    with path.open("rb") as stream:

        for chunk in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            h.update(chunk)

    return h.hexdigest()


@contextmanager
def _lexical_context():

    path = _lexicon_path()
    actual_sha = _file_sha256(path)

    if actual_sha != EXPECTED_CORPUS_SHA:
        raise ValueError("X49_CORPUS_PIN_MISMATCH")

    conn = sqlite3.connect(
        path.resolve().as_uri() + "?mode=ro",
        uri=True,
    )

    try:
        conn.execute("PRAGMA query_only=ON")

        yield bind_lexical_candidates(
            conn, actual_sha
        )

    finally:
        conn.close()


def _validate_input(
    language,
    source_text,
    analysis,
    source_text_sha256,
):

    if language not in {"fr", "en"}:
        raise ValueError("X49_LANGUAGE_UNSUPPORTED")

    if (
        not isinstance(source_text, str)
        or len(source_text) > 65536
    ):
        raise ValueError("X49_SOURCE_TEXT_INVALID")

    if not isinstance(analysis, dict):
        raise TypeError("X49_ANALYSIS_REQUIRED")

    tokens = analysis.get("tokens")

    if not isinstance(tokens, list):
        raise TypeError("X49_TOKENS_REQUIRED")

    if len(tokens) > 8192:
        raise ValueError("X49_TOKEN_LIMIT")

    ok, reason = check_source_text(
        source_text, source_text_sha256
    )

    if not ok:
        raise ValueError(reason)

    return tokens


def x49_source_candidates(
    language,
    source_text,
    source_text_sha256,
    analysis,
    role,
    source_span,
):

    tokens = _validate_input(
        language,
        source_text,
        analysis,
        source_text_sha256,
    )

    if role not in {"noun", "determiner", "verb"}:
        if (
            not isinstance(role, str)
            or not role.startswith("adjective")
        ):
            raise ValueError("X49_ROLE_UNSUPPORTED")

    sp = span(source_span)

    with _lexical_context() as lexical:

        candidates, evidence = lexical[
            "make_candidates"
        ](
            role,
            sp,
            source_text,
            language,
            tokens,
        )

    return construction._envelope(
        "X49_SOURCE_CANDIDATES",
        {
            "role": role,
            "language": language,
            "source_span": sp,
            "source_text_sha256":
                source_text_sha256,
            "corpus_sha256":
                EXPECTED_CORPUS_SHA,
            "candidates": candidates,
            "evidence": evidence,
            "analysis_provenance":
                "CALLER_SUPPLIED_P1",
            "selected": None,
            "global_certification": "HOLD",
        },
    )


def compose_nominal_dossier(
    oracle,
    source_text,
    analysis,
    lexical,
    candidate_budget=512,
):

    if not isinstance(oracle, dict):
        raise TypeError("X49_ORACLE_REQUIRED")

    language = oracle["language"]

    tokens = _validate_input(
        language,
        source_text,
        analysis,
        oracle["source_text_sha256"],
    )

    if (
        type(candidate_budget) is not int
        or not 1 <= candidate_budget <= 512
    ):
        raise ValueError("X49_DOSSIER_BUDGET_INVALID")

    slots = {}
    evidence = {}
    role_spans = {}

    def add_role(role, sp):

        values, ev = lexical["make_candidates"](
            role,
            sp,
            source_text,
            language,
            tokens,
        )

        slots[role] = values
        evidence[role] = ev
        role_spans[role] = sp

    head = span(oracle.get("head_span"))
    determiner = span(oracle.get("determiner_span"))
    predicate = span(
        oracle.get("expected_predicate_span")
    )

    # Missing noun evidence must remain explicit.

    add_role("noun", head)

    if determiner:
        add_role("determiner", determiner)

    modifiers = oracle.get("modifier_spans", [])

    if isinstance(modifiers, str):
        modifiers = json.loads(modifiers)

    if not isinstance(modifiers, list):
        raise TypeError("X49_MODIFIER_SPANS_INVALID")

    if len(modifiers) > 32:
        raise ValueError("X49_MODIFIER_LIMIT")

    parsed_modifiers = [span(v) for v in modifiers]

    if any(v is None for v in parsed_modifiers):
        raise ValueError("X49_MODIFIER_SPAN_INVALID")

    modifier_roles = []

    for index, sp in enumerate(
        sorted(parsed_modifiers, key=lambda x: x[0])
    ):

        role = "adjective_" + str(index)

        add_role(role, sp)
        modifier_roles.append(role)

    # Independent AST constraints, never parser guesses.

    target = {}

    if oracle.get("expected_number"):
        target["number"] = oracle["expected_number"]

    if oracle.get("expected_gender"):
        target["gender"] = oracle["expected_gender"]

    expected = {}

    if target:
        expected["noun"] = target

    if language == "fr":

        for role in modifier_roles:

            if target:
                expected[role] = dict(target)

    rules = rules_for(language, slots)

    nominal = compose_constraints(
        slots,
        rules,
        expected,
        candidate_budget=candidate_budget,
    )

    # Separate nominal-subject / verb agreement.
    # Preserve the historical syntactic third-person rule.

    subject_candidates = []

    for cand in slots["noun"]:

        cid = hashlib.sha256(
            lexical["j"]({
                "subject": cand["candidate_id"]
            }).encode("utf-8")
        ).hexdigest()[:20]

        subject_candidates.append({
            **cand,
            "candidate_id": cid,
            "role": "subject",
            "noun_candidate_id": cand["candidate_id"],
            "person": cand.get("person") or "3",
            "person_derivation":
                "GRAMMAR_RULE_NOMINAL_SUBJECT_THIRD_PERSON",
        })

    verbs, verb_evidence = lexical[
        "make_candidates"
    ](
        "verb",
        predicate,
        source_text,
        language,
        tokens,
    )

    sv_slots = {
        "subject": subject_candidates,
        "verb": verbs,
    }

    sv_rules = rules_for(language, sv_slots)

    sv_result = compose_constraints(
        sv_slots,
        sv_rules,
        {
            "subject": {
                "number":
                    oracle.get("expected_number", ""),
                "person": "3",
            }
        },
        candidate_budget=candidate_budget,
    )

    if (
        nominal.get("selected") is not None
        or sv_result.get("selected") is not None
    ):
        raise ValueError("X49_SELECTION_BOUNDARY")

    return {
        "case_id": oracle["case_id"],
        "clause_index": oracle["clause_index"],
        "language": language,
        "source_text_sha256":
            oracle["source_text_sha256"],
        "corpus_sha256":
            EXPECTED_CORPUS_SHA,
        "oracle_status":
            oracle.get("oracle_status", "HOLD"),
        "role_spans": role_spans,
        "slots": slots,
        "slot_evidence": evidence,
        "expected": expected,
        "rules": rules,
        "nominal_composition": nominal,
        "subject_verb_slots": sv_slots,
        "subject_verb_rules": sv_rules,
        "subject_verb_composition": sv_result,
        "verb_evidence": verb_evidence,
        "selected": None,
        "x48_status_modified": False,
        "global_certification": "HOLD",
    }


def x49_nominal_morphology(
    oracle,
    source_text,
    analysis,
    candidate_budget=512,
):

    with _lexical_context() as lexical:

        result = compose_nominal_dossier(
            oracle,
            source_text,
            analysis,
            lexical,
            candidate_budget,
        )

    result["analysis_provenance"] = (
        "CALLER_SUPPLIED_P1"
    )

    result["oracle_provenance"] = (
        "CALLER_SUPPLIED_X47"
    )

    return construction._envelope(
        "X49_NOMINAL_MORPHOLOGY",
        result,
    )
