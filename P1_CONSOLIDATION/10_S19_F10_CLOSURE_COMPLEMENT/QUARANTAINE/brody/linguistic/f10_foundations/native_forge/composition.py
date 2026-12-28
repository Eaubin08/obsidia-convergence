
"""Source-bound native F10 structural composition.

Only development constructions are exposed.
Historical final-blind campaign runners remain inactive.
"""

from copy import deepcopy
import hashlib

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


def describe_composition_families():

    from . import grammar_test_forge as x11
    from . import grammar_forge_x12c_v2 as x12
    from . import grammar_forge_x13 as x13

    return native._envelope(
        "NATIVE_COMPOSITION_FAMILIES",
        {
            "x11c_families": list(x11.FAMILIES),
            "x12c_sampling_plan": deepcopy(x12.PLAN),
            "x13_templates": deepcopy(x13.TEMPLATES),
            "languages": list(x13.LANGS),
            "x13_structural_transformations": [
                "WHOLE_PP_FRONTING_WITH_COMMA",
                "TERMINAL_INTONATION_QUESTION",
                "CORPUS_ATTESTED_TENSE_VARIANT",
                "CORPUS_BACKED_DID_INVERSION",
            ],
            "human_adjudication": False,
        },
    )


def native_x11c_construction(
    *,
    seed,
    count_per_family=1,
):

    if type(seed) is not int:
        return _hold("INTEGER_SEED_REQUIRED")

    if type(count_per_family) is not int:
        return _hold("COUNT_INVALID")

    if not 1 <= count_per_family <= 16:
        return _hold("COUNT_OUT_OF_RANGE")

    from . import grammar_test_forge as x11

    corpus = native.verify_native_corpus()

    if corpus["status"] != "PINNED_CORPUS_AVAILABLE":
        return _hold("PINNED_CORPUS_UNAVAILABLE")

    if x11.DB_PATH.resolve() != native.x5.DB.resolve():
        return _hold("X11C_CORPUS_PATH_DIVERGENCE")

    records = x11.generate_cases(
        split="TRAIN",
        seed=seed,
        count_per_family=count_per_family,
    )

    if not isinstance(records, list):
        return _hold("X11C_RESULT_INVALID")

    if native.x5.sha(native.x5.DB) != corpus["sha256"]:
        return _hold("CORPUS_CHANGED")

    return native._envelope(
        "NATIVE_X11C_STRUCTURE_CONSTRUCTION",
        {
            "cases": records,
            "case_count": len(records),
            "corpus_sha256": corpus["sha256"],
            "historical_final_exam_executed": False,
        },
    )


def native_x12c_construction(
    *,
    seed,
    per_family=1,
):

    if type(seed) is not int:
        return _hold("INTEGER_SEED_REQUIRED")

    if type(per_family) is not int:
        return _hold("QUOTA_INVALID")

    if not 1 <= per_family <= 8:
        return _hold("QUOTA_OUT_OF_RANGE")

    from . import grammar_forge_x12c_v2 as x12

    corpus = native.verify_native_corpus()

    if corpus["status"] != "PINNED_CORPUS_AVAILABLE":
        return _hold("PINNED_CORPUS_UNAVAILABLE")

    result = x12.generate(
        seed,
        per_family,
        split="train",
        budget_seconds=300,
        budget_mib=1024,
    )

    if not isinstance(result, dict):
        return _hold("X12C_RESULT_INVALID")

    if result.get("schema") != "F10_X12C_QUOTA_FORGE_V2":
        return _hold("X12C_SCHEMA_INVALID")

    if result.get("lexicon_sha256") != corpus["sha256"]:
        return _hold("X12C_CORPUS_HASH_MISMATCH")

    return native._envelope(
        "NATIVE_X12C_QUOTA_COMPOSITION",
        result,
    )


def native_x13_composition(
    *,
    per_family_language=1,
):

    if type(per_family_language) is not int:
        return _hold("QUOTA_INVALID")

    if not 1 <= per_family_language <= 8:
        return _hold("QUOTA_OUT_OF_RANGE")

    from . import grammar_forge_x13 as x13

    corpus = native.verify_native_corpus()

    if corpus["status"] != "PINNED_CORPUS_AVAILABLE":
        return _hold("PINNED_CORPUS_UNAVAILABLE")

    result = x13.generate(
        split="train",
        per_family_language=per_family_language,
        budget_seconds=300,
        budget_mib=1024,
        trace_memory=False,
    )

    if not isinstance(result, dict):
        return _hold("X13_RESULT_INVALID")

    if result.get("schema") != "F10_X13_GENERATED_TEST_SET_V1":
        return _hold("X13_SCHEMA_INVALID")

    if result.get("lexicon_sha256") != corpus["sha256"]:
        return _hold("X13_CORPUS_HASH_MISMATCH")

    return native._envelope(
        "NATIVE_X13_STRUCTURAL_COMPOSITION",
        result,
    )
