
from copy import deepcopy
from collections import defaultdict
from pathlib import Path

import hashlib
import json
import re
import sqlite3

from .. import construction

from .x62_native_bridge import (
    _corpus_path,
    _file_sha,
    CORPUS_SHA256,
)

from .x75_experience_mechanisms import (
    BOUNDARY,
    _sha,
    create_grammatical_experience,
    validate_experience,
)

from .x76_expanded_nominal import (
    _expanded_en,
    _expanded_fr,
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


def _language(language):

    if language not in {"fr", "en"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )


def _text(text, limit=65536):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= limit
    ):

        raise ValueError("TEXT_INVALID")


def _corpus():

    path = _corpus_path()

    if _file_sha(path) != CORPUS_SHA256:

        raise ValueError(
            "HISTORICAL_CORPUS_HASH_DIVERGENCE"
        )

    return sqlite3.connect(
        path.as_uri() + "?mode=ro&immutable=1",
        uri=True,
    )


# ==================================================
# X73 - SOURCE-BOUND MULTIWORD EXPRESSIONS
# ==================================================

def x73_multiword_reference(
    language,
    offset=0,
    limit=128,
):

    _language(language)

    if (
        type(offset) is not int
        or not 0 <= offset <= 100000
        or type(limit) is not int
        or not 1 <= limit <= 512
    ):

        raise ValueError(
            "MULTIWORD_WINDOW_INVALID"
        )

    connection = _corpus()

    try:

        rows = connection.execute(
            """
            SELECT lemma,
                   GROUP_CONCAT(DISTINCT source_id)
            FROM senses
            WHERE lang=?
              AND lemma LIKE '% %'
              AND length(lemma) BETWEEN 6 AND 28
            GROUP BY lemma
            ORDER BY lemma
            """,
            (language,),
        )

        valid = []

        for lemma, sources in rows:

            parts = lemma.split(" ")

            if not 2 <= len(parts) <= 3:
                continue

            if any(
                not p.isalpha()
                or not p.islower()
                for p in parts
            ):

                continue

            if (
                language == "fr"
                and len(parts) == 2
                and any(
                    p in {"ou", "et", "de"}
                    for p in parts
                )
            ):

                continue

            source_ids = sorted({
                item
                for item in (sources or "").split(",")
                if item
            })

            if not source_ids:
                continue

            valid.append({
                "expression": lemma,
                "language": language,
                "word_count": len(parts),
                "source_ids": source_ids,
                "idiomatic_meaning_verified": False,
                "sense_selected": None,
            })

        selected = valid[
            offset:offset + limit
        ]

    finally:

        connection.close()

    return _envelope(
        "X73_MULTIWORD_REFERENCE",
        {
            "status": (
                "REFERENCE_AVAILABLE"
                if selected else "HOLD"
            ),
            "expressions": selected,
            "returned_count": len(selected),
            "available_count": len(valid),
            "offset": offset,
            "limit": limit,
            "corpus_sha256": CORPUS_SHA256,
            "corpus_mutation": False,
            "multiword_attestation_is_not_idiom_resolution": True,
        }
    )


# ==================================================
# X74 - HISTORICAL LINEAGE
# ==================================================

def x74_source_lineage(filename=None):

    path = (
        Path(__file__).parent
        / "X74_HISTORICAL_LINEAGE.json"
    )

    lineage = json.loads(
        path.read_text(encoding="utf-8")
    )

    entries = lineage["admission"]["entries"]

    if filename is not None:

        _text(filename, 512)

        entries = [
            entry for entry in entries
            if entry["file"] == filename
            or Path(entry["file"]).name == filename
        ]

    return _envelope(
        "X74_SOURCE_LINEAGE",
        {
            "status": (
                "REFERENCE_AVAILABLE"
                if entries else "HOLD"
            ),
            "historical_entries": entries,
            "entry_count": len(entries),
            "historical_admission_sha256":
                lineage["admission_sha256"],
            "historical_freeze_sha256":
                lineage["freeze_sha256"],
            "current_release_authorization": False,
            "current_source_equivalence_verified": False,
            "historical_admission_is_not_current_approval": True,
        }
    )


# ==================================================
# X75 - EXPERIENCE CANDIDATE CONSTRUCTION
# ==================================================

def x75_grammatical_experience(
    source_text,
    language,
    observed_error,
    rule_id,
    target_surface,
    attested_lemma,
    attested_pos,
    corpus_source_id,
):

    _language(language)
    _text(source_text)

    for value in (
        observed_error,
        rule_id,
        target_surface,
        attested_lemma,
        attested_pos,
        corpus_source_id,
    ):

        _text(value, 8192)

    # A caller cannot declare its own experience
    # independently tested or authorized.

    record = create_grammatical_experience(
        source_text=source_text,
        language=language,
        observed_error=observed_error,
        rule_id=rule_id,
        target_surface=target_surface,
        attested_lemma=attested_lemma,
        attested_pos=attested_pos,
        corpus_source_id=corpus_source_id,
        independent_test_passed=False,
    )

    if (
        record.get("reuse_authorized") is not False
        or record["core"].get(
            "independent_test_passed"
        ) is not False
        or record.get("boundary") != BOUNDARY
    ):

        raise ValueError(
            "EXPERIENCE_BOUNDARY_INVALID"
        )

    if record.get("integrity_sha256") != _sha(
        record["core"]
    ):

        raise ValueError(
            "EXPERIENCE_INTEGRITY_INVALID"
        )

    return _envelope(
        "X75_GRAMMATICAL_EXPERIENCE",
        {
            "status": "CANDIDATE_AVAILABLE",
            "experience": record,
            "experience_sha256":
                construction._digest(record),
            "independent_test_verified": False,
            "reuse_authorized": False,
            "native_memory_written": False,
            "learning_completed": False,
        }
    )


# ==================================================
# X75 - INTEGRITY AND LEXICAL ATTESTATION
# ==================================================

def attest_record(record, connection):

    if not isinstance(record, dict):

        return {
            "status": "REJECTED",
            "reason": "EXPERIENCE_OBJECT_REQUIRED",
        }

    if record.get("schema") != (
        "F10_X75_GRAMMATICAL_EXPERIENCE_V1"
    ):

        return {
            "status": "REJECTED",
            "reason": "EXPERIENCE_SCHEMA_INVALID",
        }

    core = record.get("core")

    if not isinstance(core, dict):

        return {
            "status": "REJECTED",
            "reason": "MISSING_CORE",
        }

    if record.get("integrity_sha256") != _sha(core):

        return {
            "status": "REJECTED",
            "reason": "INTEGRITY_SHA256_MISMATCH",
        }

    required = {
        "source_text",
        "source_sha256",
        "language",
        "observed_error",
        "rule_id",
        "target_surface",
        "attested_lemma",
        "attested_pos",
        "corpus_source_id",
        "analysis_groups_sha256",
    }

    if not required <= core.keys():

        return {
            "status": "REJECTED",
            "reason": "EXPERIENCE_FIELDS_MISSING",
        }

    if any(
        not isinstance(core[key], str)
        or not core[key]
        for key in required
    ):

        return {
            "status": "REJECTED",
            "reason": "EXPERIENCE_FIELD_INVALID",
        }

    if core["language"] not in {"fr", "en"}:

        return {
            "status": "REJECTED",
            "reason": "LANGUAGE_UNSUPPORTED",
        }

    source_digest = hashlib.sha256(
        core["source_text"].encode("utf-8")
    ).hexdigest()

    if source_digest != core["source_sha256"]:

        return {
            "status": "REJECTED",
            "reason": "SOURCE_SHA256_MISMATCH",
        }

    expected_id = (
        "x75-exp:"
        + core["language"]
        + ":"
        + _sha(core)[:16]
    )

    if record.get("experience_id") != expected_id:

        return {
            "status": "REJECTED",
            "reason": "EXPERIENCE_ID_MISMATCH",
        }

    if record.get("boundary") != BOUNDARY:

        return {
            "status": "REJECTED",
            "reason": "EXPERIENCE_BOUNDARY_INVALID",
        }

    rows = connection.execute(
        """
        SELECT DISTINCT
               surface_form, lemma, pos, source_id
        FROM inflections
        WHERE lang=?
          AND surface_form IN (?, ?)
          AND lemma=?
          AND lower(pos)=lower(?)
          AND source_id=?
        """,
        (
            core["language"],
            core["target_surface"],
            core["target_surface"].lower(),
            core["attested_lemma"],
            core["attested_pos"],
            core["corpus_source_id"],
        ),
    ).fetchall()

    return {
        "status": (
            "LEXICALLY_ATTESTED"
            if rows else "REJECTED"
        ),
        "reason": (
            "PINNED_CORPUS_ATTESTATION"
            if rows
            else "UNATTESTED_IN_PINNED_CORPUS"
        ),
        "experience_id": expected_id,
        "integrity_valid": True,
        "lexical_attestation": bool(rows),
        "matching_lexical_rows": [
            {
                "surface_form": row[0],
                "lemma": row[1],
                "pos": row[2],
                "source_id": row[3],
            }
            for row in rows
        ],
        "claimed_independent_test_passed":
            core.get("independent_test_passed"),
        "independent_test_verified": False,
        "reuse_authorized": False,
        "causal_mechanism_verified": False,
    }


def x75_experience_attestation(record):

    connection = _corpus()

    try:

        result = attest_record(
            deepcopy(record),
            connection,
        )

    finally:

        connection.close()

    return _envelope(
        "X75_EXPERIENCE_ATTESTATION",
        {
            **result,
            "corpus_sha256": CORPUS_SHA256,
            "cryptographic_identity_is_not_causal_proof": True,
        }
    )


# ==================================================
# X75 - GUARDED EXPERIENCE CONSULTATION
# ==================================================

def consult_experiences(
    text,
    language,
    experiences,
):

    _text(text)
    _language(language)

    if (
        not isinstance(experiences, list)
        or len(experiences) > 256
    ):

        raise ValueError(
            "EXPERIENCE_INVENTORY_LIMIT"
        )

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

    analysis_digest = construction._digest(
        analysis
    )

    tokens = defaultdict(list)

    for token in analysis.get("tokens", []):

        normalized = token.get("normalized")

        if isinstance(normalized, str):

            tokens[
                normalized.casefold()
            ].append(token)

    potential = defaultdict(list)
    rejected = []
    not_applicable = []

    connection = _corpus()

    try:

        for record in experiences:

            if not isinstance(record, dict):

                rejected.append({
                    "reason": "EXPERIENCE_INVALID"
                })

                continue

            result = attest_record(
                record,
                connection,
            )

            if result["status"] != (
                "LEXICALLY_ATTESTED"
            ):

                rejected.append({
                    "experience_id":
                        record.get("experience_id"),
                    "reason": result["reason"],
                })

                continue

            core = record["core"]

            surface = core[
                "target_surface"
            ].casefold()

            if (
                core["language"] != language
                or surface not in tokens
            ):

                not_applicable.append(
                    record["experience_id"]
                )

                continue

            potential[surface].append(
                deepcopy(record)
            )

    finally:

        connection.close()

    hints = []
    contradictions = []

    for surface, records in sorted(
        potential.items()
    ):

        lemmas = {
            r["core"]["attested_lemma"]
            for r in records
        }

        rules = {
            r["core"]["rule_id"]
            for r in records
        }

        ids = sorted({
            r["experience_id"]
            for r in records
        })

        if len(lemmas) > 1 or len(rules) > 1:

            contradictions.append({
                "surface": surface,
                "reason":
                    "CONTRADICTORY_EXPERIENCES_KEPT_OPEN",
                "competing_experience_ids": ids,
                "lemma_candidates": sorted(lemmas),
                "rule_candidates": sorted(rules),
                "selected": None,
            })

            continue

        # Do not silently choose the first record.
        # Preserve every supporting experience.

        hints.append({
            "surface": surface,
            "experience_ids": ids,
            "lemma_candidates": sorted(lemmas),
            "rule_candidates": sorted(rules),
            "observed_token_spans": [
                token.get("span")
                for token in tokens[surface]
            ],
            "lexically_attested": True,
            "source_applicability":
                "SURFACE_MATCH_ONLY",
            "structural_applicability_verified": False,
            "reuse_authorized": False,
            "selected": None,
            "overwrote_native_analysis": False,
        })

    if construction._digest(
        analysis
    ) != analysis_digest:

        raise ValueError(
            "NATIVE_ANALYSIS_MUTATION"
        )

    return {
        "text": text,
        "language": language,
        "native_analysis_sha256": analysis_digest,
        "native_status": analysis.get("status"),
        "native_alternatives_count": len(
            analysis.get("alternatives", [])
        ),
        "candidate_experience_hints": hints,
        "rejected_experiences": rejected,
        "non_applicable_experiences": not_applicable,
        "contradictions": contradictions,
        "candidate_hint_count": len(hints),
        "authorized_hint_count": 0,
        "native_analysis_mutated": False,
        "memory_write": False,
        "learning_completed": False,
    }


def x75_experience_consultation(
    text,
    language,
    experiences,
):

    result = consult_experiences(
        text,
        language,
        deepcopy(experiences),
    )

    return _envelope(
        "X75_EXPERIENCE_CONSULTATION",
        {
            **result,
            "experience_provenance":
                "CALLER_SUPPLIED",
            "selection": None,
            "causal_reuse_verified": False,
        }
    )


# ==================================================
# X76 - EXPANDED NOMINAL CONSTRUCTION
# ==================================================

def x76_expanded_nominal_construction(
    nouns,
    language,
    gender="masc",
    number="sg",
):

    _language(language)

    if gender not in {"masc", "fem"}:

        raise ValueError("GENDER_UNSUPPORTED")

    if number not in {"sg", "pl"}:

        raise ValueError("NUMBER_UNSUPPORTED")

    if (
        not isinstance(nouns, list)
        or not 1 <= len(nouns) <= 64
    ):

        raise ValueError("NOUN_INVENTORY_LIMIT")

    for noun in nouns:

        _text(noun, 128)

        if not noun.replace(
            "-", ""
        ).replace(
            "'", ""
        ).isalpha():

            raise ValueError(
                "NOUN_SURFACE_UNSUPPORTED"
            )

    nouns = list(dict.fromkeys(nouns))

    if language == "en":

        candidates = _expanded_en(
            nouns,
            pl=number == "pl",
        )

    else:

        candidates = _expanded_fr(
            nouns,
            fem=gender == "fem",
            pl=number == "pl",
        )

    candidates = list(
        dict.fromkeys(candidates)
    )

    return _envelope(
        "X76_EXPANDED_NOMINAL_CONSTRUCTION",
        {
            "status": "CANDIDATES_AVAILABLE",
            "language": language,
            "gender": gender,
            "number": number,
            "noun_inventory": nouns,
            "nominal_candidates": candidates,
            "candidate_count": len(candidates),
            "historical_combinatorial_mechanism": True,
            "all_candidates_grammatically_verified": False,
            "all_candidates_lexically_attested": False,
            "selected": None,
        }
    )


# ==================================================
# X76 - EXPERIENCE TRANSFER CANDIDATES
# ==================================================

def x76_experience_transfer(
    text,
    language,
    experiences,
):

    result = consult_experiences(
        text,
        language,
        deepcopy(experiences),
    )

    source_digest = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()

    previous = {
        record.get("experience_id"): record
        for record in experiences
        if isinstance(record, dict)
        and isinstance(record.get("core"), dict)
    }

    transfers = []

    for hint in result[
        "candidate_experience_hints"
    ]:

        distinct = []

        for experience_id in hint[
            "experience_ids"
        ]:

            record = previous[experience_id]

            if record["core"].get(
                "source_sha256"
            ) != source_digest:

                distinct.append(
                    experience_id
                )

        if distinct:

            transfers.append({
                **hint,
                "transfer_experience_ids": distinct,
                "new_source_sha256": source_digest,
                "distinct_source_observation": True,
                "transfer_verified": False,
                "causal_improvement_verified": False,
                "selected": None,
            })

    return _envelope(
        "X76_EXPERIENCE_TRANSFER",
        {
            "status": (
                "TRANSFER_CANDIDATES_AVAILABLE"
                if transfers else "HOLD"
            ),
            "consultation": result,
            "transfer_candidates": transfers,
            "transfer_candidate_count": len(transfers),
            "native_method_modified": False,
            "native_analysis_modified": False,
            "causal_improvement_verified": False,
            "learning_completed": False,
            "reuse_authorized": False,
        }
    )
