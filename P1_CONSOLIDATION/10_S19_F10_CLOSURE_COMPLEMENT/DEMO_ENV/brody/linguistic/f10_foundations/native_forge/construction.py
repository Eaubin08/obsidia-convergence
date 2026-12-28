
"""Native structural construction using recovered X5/X6 engines."""

from copy import deepcopy
from pathlib import Path
import hashlib
import json

from ..unicode_integrity import (
    normalize_and_verify,
    verify_dataset_texts,
)

from . import grammar_forge_v1 as x5
from . import forge_x6 as x6


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def _envelope(operation, result):

    return {
        "schema": "F10_NATIVE_CONSTRUCTION_V1",
        "operation": operation,
        "status": "STRUCTURAL_RESULT_AVAILABLE",
        "result": result,
        "result_sha256": _digest(result),
        "verified_fact": False,
        "oracle_human_validated": False,
        "memory_write": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def _validate_config(config):

    if not isinstance(config, dict):
        raise ValueError("CONFIG_REQUIRED")

    profile = config.get("profile")

    if profile not in x6.PROFILE_SPECS:
        raise ValueError("UNKNOWN_NATIVE_PROFILE")

    # Exact membership in the historical compatible
    # configuration space, including ambiguity records.
    for candidate in x6._config_iter(profile):

        if candidate == config:
            return deepcopy(candidate)

    raise ValueError("CONFIG_NOT_NATIVE_COMPATIBLE")


def describe_native_profiles():

    return _envelope(
        "PROFILE_CONTRACTS",
        deepcopy(x6.PROFILE_SPECS),
    )


def native_compatible_configurations(profile, *, limit=64):

    if profile not in x6.PROFILE_SPECS:
        raise ValueError("UNKNOWN_NATIVE_PROFILE")

    if type(limit) is not int or not 1 <= limit <= 256:
        raise ValueError("CONFIG_LIMIT_INVALID")

    result = []

    for config in x6._config_iter(profile):

        if len(result) >= limit:
            break

        result.append(deepcopy(config))

    return _envelope(
        "COMPATIBLE_CONFIGURATIONS",
        {
            "profile": profile,
            "configurations": result,
            "enumeration_limit": limit,
            "exhaustive_coverage_claim": False,
        },
    )


def native_config_mutations(config):

    validated = _validate_config(config)

    raw = list(x6._mutations(validated))

    return _envelope(
        "NATIVE_CONFIG_MUTATIONS",
        {
            "parent_config": validated,
            "parent_sha256": _digest(validated),
            "native_mutations": raw,
            "mutation_semantics_verified": False,
        },
    )


def verify_native_corpus():

    path = x5.DB

    if not path.is_file():

        return {
            "status": "HOLD",
            "reason": "PINNED_LEXICON_MISSING",
            "path": str(path),
        }

    digest = x5.sha(path)

    if digest != x5.DB_SHA256:

        return {
            "status": "HOLD",
            "reason": "PINNED_LEXICON_HASH_MISMATCH",
            "expected_sha256": x5.DB_SHA256,
            "actual_sha256": digest,
            "path": str(path),
        }

    return {
        "status": "PINNED_CORPUS_AVAILABLE",
        "path": str(path),
        "sha256": digest,
    }


def realize_native_structure(config, *, seed, case_id):

    validated = _validate_config(config)

    if type(seed) is not int:
        raise ValueError("INTEGER_SEED_REQUIRED")

    if not isinstance(case_id, str) or not 1 <= len(case_id) <= 128:
        raise ValueError("CASE_ID_INVALID")


    suffix = case_id.rsplit("-", 1)[-1]

    if not suffix.isascii() or not suffix.isdecimal():
        raise ValueError("NATIVE_CASE_NUMERIC_SUFFIX_REQUIRED")


    corpus = verify_native_corpus()

    if corpus["status"] != "PINNED_CORPUS_AVAILABLE":

        return {
            "schema": "F10_NATIVE_CONSTRUCTION_V1",
            "status": "HOLD",
            "corpus": corpus,
            "verified_fact": False,
            "memory_write": False,
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY",
        }

    lex = x5.Lexicon(
        Path(corpus["path"]),
        seed,
    )

    try:

        case = x6.realize(
            validated,
            lex,
            case_id=case_id,
            seed=seed,
        )

        if not isinstance(case, dict):
            raise ValueError("NATIVE_CASE_INVALID")

        verify_dataset_texts([case])

        for relation in case["oracle"]["scored_relations"]:

            a, b = relation["span"]

            if not 0 <= a <= b <= len(case["text"]):
                raise ValueError("NATIVE_ORACLE_SPAN_INVALID")

            if case["text"][a:b] != relation["surface"]:
                raise ValueError("NATIVE_ORACLE_SURFACE_MISMATCH")

        if x5.sha(Path(corpus["path"])) != corpus["sha256"]:
            raise ValueError("CORPUS_CHANGED")

        return _envelope(
            "NATIVE_STRUCTURAL_REALIZATION",
            {
                "case": case,
                "configuration": validated,
                "corpus_sha256": corpus["sha256"],
                "oracle_independent_of_parser": True,
                "offset_integrity": True,
            },
        )

    finally:
        lex.close()


def verify_generated_corpus(rows):

    # Never normalize silently: original offsets
    # must remain attached to the original text.
    verify_dataset_texts(rows)

    return _envelope(
        "UNICODE_CORPUS_INTEGRITY",
        {
            "row_count": len(rows),
            "nfc": True,
            "unique_texts": True,
            "text_mutation": False,
        },
    )


def native_pairwise_construction(
    *,
    seed,
    budget_seconds=120,
    budget_mib=512,
):

    if type(seed) is not int:
        raise ValueError("INTEGER_SEED_REQUIRED")

    if type(budget_seconds) is not int:
        raise ValueError("TIME_BUDGET_INVALID")

    if not 1 <= budget_seconds <= 300:
        raise ValueError("TIME_BUDGET_OUT_OF_RANGE")

    if type(budget_mib) is not int:
        raise ValueError("MEMORY_BUDGET_INVALID")

    if not 64 <= budget_mib <= 2048:
        raise ValueError("MEMORY_BUDGET_OUT_OF_RANGE")

    result = x6.pairwise_configs(
        seed,
        budget_seconds=float(budget_seconds),
        budget_mib=float(budget_mib),
    )

    if not isinstance(result, dict):
        raise ValueError("NATIVE_PAIRWISE_RESULT_INVALID")

    return _envelope(
        "NATIVE_PAIRWISE_CONSTRUCTION",
        result,
    )
