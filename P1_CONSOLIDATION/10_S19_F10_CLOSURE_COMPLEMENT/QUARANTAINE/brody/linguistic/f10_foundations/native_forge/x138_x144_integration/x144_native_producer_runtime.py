
"""Source-bound final F10 producers.

Native phonetics, event semantics and symbolic IR.
No synthetic phonetic dictionary.
No fabricated semantic certainty.
"""

from pathlib import Path
from importlib import import_module
from dataclasses import fields, is_dataclass
from collections.abc import Mapping
from enum import Enum
from copy import deepcopy
import inspect
import hashlib
import json
import math

from .. import construction


HERE = Path(__file__).resolve().parent

BINDING_HASH = "69630e29662eeef833955cccc1bf7bb9d4979052e91644ded0981700ad955ca2"


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    return construction._digest(value)


def _root():

    for parent in HERE.parents:

        if (
            parent
            / "brody/learning/native_grammar_construction.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def _resolve(module_name, function_name):

    raw = (
        HERE / "X144_NATIVE_PRODUCER_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != BINDING_HASH:
        raise ValueError("NATIVE_BINDING_INTEGRITY_FAILURE")

    registry = json.loads(raw)

    record = registry[module_name]

    if function_name not in record["interfaces"]:
        raise ValueError("NATIVE_INTERFACE_NOT_REGISTERED")

    path = _root() / record["path"]

    if _sha(path.read_bytes()) != record["source_sha256"]:
        raise RuntimeError("NATIVE_PRODUCER_SOURCE_CHANGED")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != path.resolve():

        raise RuntimeError(
            "NATIVE_PRODUCER_IMPORT_ORIGIN_DIVERGENCE"
        )

    function = getattr(module, function_name)

    if not callable(function):
        raise TypeError("NATIVE_CALLABLE_REQUIRED")

    return function


def _plain(value, depth=0):

    if depth > 64:
        raise ValueError("NATIVE_RESULT_DEPTH_LIMIT")

    def child(item):
        return _plain(item, depth + 1)

    if isinstance(value, Enum):
        return child(value.value)

    if is_dataclass(value):

        return {
            field.name: child(
                getattr(value, field.name)
            )

            for field in fields(value)
        }

    if isinstance(value, Mapping):

        if any(not isinstance(key, str) for key in value):
            raise TypeError("NON_STRING_RESULT_KEY")

        return {
            key: child(item)

            for key, item in value.items()
        }

    if isinstance(value, (tuple, list)):

        return [child(item) for item in value]

    if isinstance(value, (set, frozenset)):

        items = [child(item) for item in value]

        return sorted(
            items,
            key=lambda item: json.dumps(
                item,
                sort_keys=True,
                ensure_ascii=False,
            ),
        )

    if isinstance(value, float):

        if not math.isfinite(value):
            raise ValueError("NONFINITE_NATIVE_RESULT")

        return value

    if value is None or isinstance(value, (str, int, bool)):
        return value

    if hasattr(value, "to_dict"):

        return child(value.to_dict())

    raise TypeError(
        "NATIVE_SERIALIZATION_UNSUPPORTED:"
        + type(value).__name__
    )


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,

            "decision_authority": "KX108_ONLY",

            "global_certification": "HOLD",

            "execution_authorized": False,

            "memory_write": False,

            "method_promoted": False,

            "verified_fact": False,
        }
    )


def _hold(operation, reason, **payload):

    return _envelope(
        operation,
        {
            "status": "HOLD",

            "reason": reason,

            **payload,
        }
    )


def _surface(text, language):

    if (
        not isinstance(text, str)
        or not 1 <= len(text) <= 8192
    ):
        raise ValueError("TEXT_SIZE_INVALID")

    if language not in {"fr", "en"}:
        raise ValueError("LANGUAGE_UNSUPPORTED")


def _check_boundaries(value):

    if isinstance(value, dict):

        for key in (
            "execution_authorized",
            "allowed_to_act",
            "allowed_to_decide",
            "emits_act",
            "kernel_mutation",
            "canonical_write",
            "memory_write",
            "auto_promotion",
        ):

            if value.get(key) is True:

                raise ValueError(
                    "NATIVE_RESULT_BOUNDARY_CONFLICT:"
                    + key
                )

        authority = value.get("decision_authority")

        if authority is not None:

            if authority != "KX108_ONLY":

                raise ValueError(
                    "NATIVE_RESULT_AUTHORITY_DIVERGENCE"
                )


# ==================================================
# X144 - ACTUAL F9 NATIVE PHONETICS
# ==================================================

def x144_native_phonetic_projection(
    text,
    language,
    extraction,
):

    operation = "X144_NATIVE_PHONETIC_PROJECTION"

    _surface(text, language)

    if not isinstance(extraction, dict):

        raise TypeError(
            "FREEDICT_EXTRACTION_REQUIRED"
        )

    raw = json.dumps(
        extraction,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    if len(raw) > 1024 * 1024:

        raise ValueError(
            "FREEDICT_REQUEST_SIZE_LIMIT"
        )

    encode = _resolve(

        "brody.linguistic.native_phonetics_f9",

        "text_to_phonemes",
    )

    decode = _resolve(

        "brody.linguistic.native_phonetics_f9",

        "phonemes_to_candidates",
    )

    source = deepcopy(extraction)

    before = _digest(source)

    encoded = encode(

        source,

        original_text=text,

        language=language,
    )

    if _digest(source) != before:

        raise ValueError(
            "FREEDICT_EXTRACTION_MUTATED"
        )

    encoded = _plain(encoded)

    _check_boundaries(encoded)

    # Preserve the actual F9 output.
    # Do not invent a reverse candidate when the
    # historical contract does not expose one.

    return _envelope(
        operation,
        {
            "status": (

                ("NATIVE_PHONETIC_RESULT_RETURNED" if isinstance(encoded, dict) and encoded.get("status") == "SOURCE_ATTESTED_NOTATION_UNVALIDATED" and bool(encoded.get("candidates")) else "HOLD")
            ),

            "language": language,

            "source_text": text,

            "source_text_sha256":
                _sha(text.encode("utf-8")),

            "freedict_extraction_sha256":
                before,

            "native_phonetic_result":
                encoded,

            "native_phonetic_result_sha256":
                _digest(encoded),

            "native_text_to_phonemes_invoked":
                True,

            "reverse_interface_bound":
                callable(decode),

            "reverse_interface_invoked":
                False,

            "extraction_origin":
                "CALLER_SUPPLIED",

            "synthetic_phonemes_generated":
                False,

            "independent_phonetic_correctness_verified":
                False,
        }
    )


# ==================================================
# X144 - NATIVE EVENT SEMANTIC CLOSURE
# ==================================================

def _parse(text, language):

    _surface(text, language)

    parser = _resolve(

        "brody.linguistic.french_grammar",

        "parse_utterance",
    )

    return parser(
        text,
        language=language,
    )


def x144_native_semantic_closure(
    text,
    language,
):

    operation = "X144_NATIVE_SEMANTIC_CLOSURE"

    frame = _parse(
        text,
        language,
    )

    closure = _resolve(

        "brody.linguistic.semantic_closure",

        "semantic_closure",
    )

    # Let the original producer construct its event
    # index and perform its own resolution rules.

    result = closure(frame)

    native_result = _plain(result)

    _check_boundaries(native_result)

    return _envelope(
        operation,
        {
            "status": "NATIVE_SEMANTIC_RESULT_RETURNED",

            "source_text": text,

            "language": language,

            "source_sha256":
                _sha(text.encode("utf-8")),

            "native_semantic_closure":
                native_result,

            "native_semantic_closure_sha256":
                _digest(native_result),

            "native_parser_invoked":
                True,

            "historical_semantic_closure_invoked":
                True,

            "event_relations_preserved":
                True,

            "external_model_called":
                False,

            "semantic_truth_certified":
                False,

            "independent_oracle_supplied":
                False,
        }
    )


# ==================================================
# X144 - GOVERNABLE SYMBOLIC IR
# ==================================================

def x144_native_semantic_ir(
    text,
    language,
):

    operation = "X144_NATIVE_SEMANTIC_IR"

    frame = _parse(
        text,
        language,
    )

    projection = _resolve(

        "brody.linguistic.ir_projection",

        "governable_summary",
    )

    closure = _resolve(

        "brody.linguistic.semantic_closure",

        "semantic_closure",
    )

    native_ir = _plain(
        projection(frame)
    )

    native_closure = _plain(
        closure(frame)
    )

    _check_boundaries(native_ir)

    _check_boundaries(native_closure)

    return _envelope(
        operation,
        {
            "status": "NATIVE_SEMANTIC_IR_RETURNED",

            "source_text": text,

            "source_sha256":
                _sha(text.encode("utf-8")),

            "language": language,

            "native_ir":
                native_ir,

            "native_ir_sha256":
                _digest(native_ir),

            "native_semantic_closure":
                native_closure,

            "native_semantic_closure_sha256":
                _digest(native_closure),

            "shared_native_frame":
                True,

            "native_parser_invoked":
                True,

            "native_ir_projection_invoked":
                True,

            "native_semantic_closure_invoked":
                True,

            "semantic_certainty_injected":
                False,

            "normal_turn_consumer":
                "PENDING",

            "independent_semantic_validation":
                False,
        }
    )
