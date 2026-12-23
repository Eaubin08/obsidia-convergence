
"""Source-bound F9 and event semantic convergence."""

from pathlib import Path
from importlib import import_module
from copy import deepcopy
from functools import lru_cache
import hashlib
import inspect
import json

from .x144_native_producer_runtime import (
    _plain,
    _digest,
    _envelope,
    _surface,
    _hold,
)

HERE = Path(__file__).resolve().parent

BINDING_HASH = "266248ded464e5f2f9c2fce30d1e9913fcfe65009217d84ed824ef6a42522208"

FREEDICT_SHA256 = (
    "de9eb6e5756d994bca9bdb2a91bfc2bb"
    "8d8822d3387f5a3b586acc8d42133114"
)

FREEDICT_URL = (
    "https://raw.githubusercontent.com/"
    "freedict/fd-dictionaries/master/"
    "fra-eng/fra-eng.tei"
)

FREEDICT = "brody.linguistic.freedict_phonetics"

F9 = "brody.linguistic.native_phonetics_f9"

AVAILABLE_PHONETIC_STATUS = (
    "SOURCE_ATTESTED_NOTATION_UNVALIDATED"
)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _file_sha(path):

    h = hashlib.sha256()

    with path.open("rb") as stream:

        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):

            h.update(block)

    return h.hexdigest()


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/learning/native_grammar_construction.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _resolve(module_name, name):

    raw = (
        HERE / "C07_5B_NATIVE_CHAIN_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != BINDING_HASH:
        raise ValueError("CHAIN_BINDING_HASH_FAILURE")

    registry = json.loads(raw)

    record = registry[module_name]

    if name not in record["definitions"]:
        raise ValueError("NATIVE_FUNCTION_UNREGISTERED")

    path = _root() / record["path"]

    if _file_sha(path) != record["source_sha256"]:
        raise RuntimeError("NATIVE_CHAIN_SOURCE_CHANGED")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != path.resolve():

        raise RuntimeError(
            "NATIVE_CHAIN_IMPORT_ORIGIN_DIVERGENCE"
        )

    fn = getattr(module, name)

    if not callable(fn):
        raise TypeError("NATIVE_FUNCTION_REQUIRED")

    return fn


def _invoke(module, name, *args, **kwargs):

    fn = _resolve(module, name)

    inspect.signature(fn).bind(
        *args,
        **kwargs,
    )

    return fn(*args, **kwargs)


# ==================================================
# 3. BOUNDED FREEDICT SOURCE RESOLUTION
# ==================================================

def _resolve_corpus(corpus_path=None):

    from .portable_native_data import freedict_corpus

    rejected = []

    if corpus_path is None:

        try:
            return freedict_corpus(), rejected

        except Exception as exc:

            return None, [{
                "reason": type(exc).__name__,
                "detail": str(exc)[:1024],
            }]

    if not isinstance(corpus_path, str) or not corpus_path:

        raise ValueError("CORPUS_PATH_INVALID")

    path = Path(corpus_path)

    if not path.is_absolute():
        path = _root() / path

    path = path.resolve()

    if not path.is_file():

        return None, [{
            "reason": "CORPUS_NOT_FOUND",
        }]

    if not 1 <= path.stat().st_size <= 100 * 1024 * 1024:

        return None, [{
            "reason": "CORPUS_SIZE_OUTSIDE_BOUNDARY",
        }]

    observed = _file_sha(path)

    if observed != FREEDICT_SHA256:

        return None, [{
            "reason": "HISTORICAL_HASH_MISMATCH",
            "observed_sha256": observed,
        }]

    return path, rejected


@lru_cache(maxsize=1)
def _extract_cached(path_string, source_hash):

    path = Path(path_string)

    if _file_sha(path) != source_hash:

        raise ValueError(
            "FREEDICT_SOURCE_CHANGED"
        )

    metadata = {

        "id": "freedict_fra_eng",

        "lang": "fr",

        "url": FREEDICT_URL,

        "filename": "freedict_fra_eng.tei",

        "bytes": path.stat().st_size,

        "sha256": source_hash,

        "license": "GPL v2+",

        "source": "FreeDict fra-eng historical TEI",
    }

    extraction = _invoke(

        FREEDICT,

        "extract_freedict_pronunciations",

        path,

        metadata,
    )

    if not isinstance(extraction, dict):

        raise TypeError(
            "FREEDICT_EXTRACTION_INVALID"
        )

    if extraction.get("schema") != (
        "BRODY_P6_FREEDICT_PRONUNCIATIONS_V1"
    ):

        raise ValueError(
            "FREEDICT_SCHEMA_DIVERGENCE"
        )

    if extraction.get("integrity_status") != (
        "SOURCE_SHA256_VERIFIED"
    ):

        raise ValueError(
            "FREEDICT_SOURCE_INTEGRITY_UNVERIFIED"
        )

    if extraction.get("source", {}).get(
        "sha256_observed"
    ) != source_hash:

        raise ValueError(
            "FREEDICT_SOURCE_HASH_DIVERGENCE"
        )

    if _file_sha(path) != source_hash:

        raise ValueError(
            "FREEDICT_SOURCE_CHANGED_DURING_EXTRACTION"
        )

    return extraction


def _extraction(corpus_path=None):

    path, rejected = _resolve_corpus(
        corpus_path
    )

    if path is None:

        return None, {

            "status": "HOLD",

            "reason": "PINNED_FREEDICT_CORPUS_MISSING",

            "required_sha256":
                FREEDICT_SHA256,

            "rejected_sources":
                rejected,

            "external_download_performed": False,

            "synthetic_corpus_created": False,
        }

    extraction = _extract_cached(

        str(path),

        FREEDICT_SHA256,
    )

    return extraction, {

        "status": "CORPUS_SOURCE_VERIFIED",

        "corpus_path": str(path),

        "source_sha256": FREEDICT_SHA256,

        "source_bytes": path.stat().st_size,

        "record_count": len(
            extraction.get("records", [])
        ),

        "native_extractor_invoked_or_cached":
            True,

        "source_notation_independently_validated":
            False,
    }


def x144_freedict_native_extraction(
    corpus_path=None,
):

    operation = "X144_FREEDICT_NATIVE_EXTRACTION"

    extraction, evidence = _extraction(
        corpus_path
    )

    if extraction is None:

        return _envelope(
            operation,
            evidence,
        )

    return _envelope(
        operation,
        {
            **evidence,

            "status": "NATIVE_FREEDICT_EXTRACTION_AVAILABLE",

            "source": _plain(
                extraction["source"]
            ),

            "extraction_sha256":
                _digest(_plain(extraction)),

            "corpus_records_retained_in_process":
                True,

            "full_corpus_returned_in_response":
                False,

            "phonetic_truth_certified":
                False,
        }
    )


# ==================================================
# 4. NATIVE PHONETIC ROUNDTRIP
# ==================================================

def x144_native_phonetic_roundtrip(
    lemma,
    language="fr",
    corpus_path=None,
    candidate_budget=8,
):

    operation = "X144_NATIVE_PHONETIC_ROUNDTRIP"

    _surface(lemma, language)

    if (
        len(lemma) > 256

        or lemma != lemma.strip()
    ):

        raise ValueError("LEXICAL_FORM_INVALID")

    if (
        type(candidate_budget) is not int

        or not 1 <= candidate_budget <= 32
    ):

        raise ValueError(
            "PHONETIC_CANDIDATE_BUDGET_INVALID"
        )

    if language != "fr":

        return _hold(
            operation,

            "PINNED_SOURCE_LANGUAGE_UNAVAILABLE",

            language=language,

            synthetic_pronunciation=False,
        )

    extraction, evidence = _extraction(
        corpus_path
    )

    if extraction is None:

        return _envelope(
            operation,
            evidence,
        )

    # The producer performs exact lexical lookup.
    # This is not a general grapheme-to-phoneme model.

    forward = _invoke(

        F9,

        "text_to_phonemes",

        extraction,

        original_text=lemma,

        language=language,
    )

    forward = _plain(forward)

    if forward.get("status") != (
        AVAILABLE_PHONETIC_STATUS
    ):

        return _hold(
            operation,

            "NATIVE_FORWARD_PROJECTION_UNAVAILABLE",

            native_forward_status=forward.get(
                "status"
            ),

            native_forward_result=forward,

            corpus_evidence=evidence,

            reverse_invoked=False,
        )

    candidates = forward.get(
        "candidates", []
    )

    if not isinstance(candidates, list):

        raise TypeError(
            "PHONETIC_CANDIDATES_INVALID"
        )

    reverse_results = []

    for index, candidate in enumerate(
        candidates[:candidate_budget]
    ):

        decoded = candidate.get(
            "decoded_candidate", {}
        )

        if decoded.get("status") != (
            "DECODED_CANDIDATE"
        ):

            reverse_results.append({

                "forward_candidate_index": index,

                "status": "HOLD",

                "reason":
                    "CONDITIONAL_DECODE_INCOMPLETE",

                "native_reverse_invoked": False,
            })

            continue

        reverse = _invoke(

            F9,

            "phonemes_to_candidates",

            extraction,

            phonetic_candidate=deepcopy(candidate),

            language=language,
        )

        reverse = _plain(reverse)

        matches = reverse.get(
            "candidates", []
        )

        original_ref = candidate.get(
            "provenance", {}
        ).get("variant_ref")

        source_variant_recovered = bool(

            original_ref

            and any(

                item.get("provenance", {}).get(
                    "variant_ref"
                ) == original_ref

                for item in matches
            )
        )

        reverse_results.append({

            "forward_candidate_index": index,

            "status": reverse.get("status"),

            "native_reverse_invoked": True,

            "source_variant_recovered":
                source_variant_recovered,

            "native_reverse_result": reverse,
        })

    completed = [

        item for item in reverse_results

        if item.get("native_reverse_invoked") is True

        and item.get("status") == (
            "CONDITIONAL_EXACT_SEQUENCE_MATCHES"
        )
    ]

    return _envelope(
        operation,
        {

            "status": (

                "CONDITIONAL_PHONETIC_ROUNDTRIP_AVAILABLE"

                if completed

                else "HOLD"
            ),

            "lemma": lemma,

            "language": language,

            "corpus_evidence": evidence,

            "native_forward_result": forward,

            "native_reverse_results":
                reverse_results,

            "forward_candidate_count":
                len(candidates),

            "reverse_completed_count":
                len(completed),

            "candidate_budget":
                candidate_budget,

            "unprocessed_candidate_count":
                max(0, len(candidates) - candidate_budget),

            "source_notation_attested":
                True,

            "ipa_validation":
                "NOT_VALIDATED",

            "audio_recognition_performed":
                False,

            "candidate_selected":
                None,

            "general_grapheme_to_phoneme_inference":
                False,

            "semantic_equivalence_certified":
                False,

            "external_model_called":
                False,
        }
    )


# ==================================================
# 5. SHARED NATIVE FRAME AND EVENT INDEX
# ==================================================

def x144_native_event_semantic_chain(
    text,
    language="fr",
    *,
    existing_frame=None,
):

    operation = "X144_NATIVE_EVENT_SEMANTIC_CHAIN"

    _surface(text, language)

    if existing_frame is None:
        frame = _invoke(

            "brody.linguistic.french_grammar",

            "parse_utterance",

            text,

            language=language,
        )
    else:
        # Preserve the registered parser binding even on the reuse path.
        _resolve("brody.linguistic.french_grammar", "parse_utterance")
        from brody.linguistic.primitives import UtteranceFrame

        if not isinstance(existing_frame, UtteranceFrame):
            raise TypeError("NATIVE_FRAME_TYPE_DIVERGENCE")
        if existing_frame.raw != text:
            raise ValueError("NATIVE_FRAME_SOURCE_DIVERGENCE")
        frame = existing_frame

    frame_payload = _plain(frame)

    frame_before = _digest(
        frame_payload
    )

    index = _invoke(

        "brody.linguistic.event_index",

        "build_frame_event_index",

        frame,
    )

    events = index.events()

    events_payload = _plain(events)

    conflicts = _plain(
        index.conflicts
    )

    references = _invoke(

        "brody.linguistic.event_reference_resolution",

        "resolve_explicit_event_references",

        frame,

        events,
    )

    reports = _invoke(

        "brody.linguistic.meta_event_relations",

        "extract_report_event_relations",

        frame,

        index,
    )

    beliefs = _invoke(

        "brody.linguistic.meta_event_relations",

        "extract_belief_event_relations",

        frame,

        index,
    )

    closure = _invoke(

        "brody.linguistic.semantic_closure",

        "semantic_closure",

        frame,

        event_index=index,
    )

    ir = _invoke(

        "brody.linguistic.ir_projection",

        "governable_summary",

        frame,
    )

    frame_after = _digest(
        _plain(frame)
    )

    if frame_before != frame_after:

        raise ValueError(
            "SHARED_NATIVE_FRAME_MUTATED"
        )

    closure_payload = _plain(
        closure
    )

    if type(
        closure_payload.get("closed")
    ) is not bool:

        raise TypeError(
            "NATIVE_CLOSURE_CONTRACT_INVALID"
        )

    ir_payload = _plain(ir)

    # The IR is retained as advisory evidence.
    # Its historical relaxation indicator is never
    # interpreted as an authorization by this bridge.

    payload = {

        "status": (

            "NATIVE_SEMANTIC_CHAIN_CLOSED"

            if closure_payload["closed"]

            else "NATIVE_SEMANTIC_CHAIN_OPEN"
        ),

        "source_text": text,

        "source_sha256":
            _sha(text.encode("utf-8")),

        "language": language,

        "native_frame":
            frame_payload,

        "native_frame_sha256":
            frame_before,

        "events":
            events_payload,

        "event_index_conflicts":
            conflicts,

        "explicit_event_references":
            _plain(references),

        "report_event_relations":
            _plain(reports),

        "belief_event_relations":
            _plain(beliefs),

        "semantic_closure":
            closure_payload,

        "governable_ir":
            ir_payload,

        "native_semantic_closed":
            closure_payload["closed"],

        "open_reasons":
            closure_payload.get("reasons", []),

        "shared_native_frame":
            True,

        "shared_native_event_index":
            True,

        "native_parser_invocations":
            0 if existing_frame is not None else 1,

        "existing_turn_frame_reused":
            existing_frame is not None,

        "native_event_index_builds":
            1,

        "original_frame_preserved":
            True,

        "historical_ir_relaxation_indicator":
            ir_payload.get(
                "execution_hold_relaxable",
                False,
            ),

        "effective_execution_gate":
            "HOLD",

        "semantic_closure_is_verified_truth":
            False,

        "ambiguous_references_forcibly_resolved":
            False,

        "independent_semantic_oracle_supplied":
            False,

        "normal_turn_consumption":
            "PENDING",

        "external_model_called":
            False,
    }

    payload["chain_sha256"] = _digest(
        payload
    )

    return _envelope(
        operation,
        payload,
    )
