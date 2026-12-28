
"""Source-bound access to existing canonical engines.

No dynamic module names from conversation input.
No invocation of arbitrary functions.
No historical launcher execution.
"""

from pathlib import Path
from importlib import import_module
from copy import deepcopy
import hashlib
import json
import inspect


REGISTRY_SHA256 = "eb0e9209e5dd652d9ed63169c94e70ab6e0f4f5e61c3878d1df9bc448f1f84f5"

def _repository_root():
    for parent in Path(__file__).resolve().parents:
        if (
            parent / "brody"
            / "learning"
            / "native_grammar_construction.py"
        ).is_file():
            return parent
    raise RuntimeError("CANONICAL_REPOSITORY_ROOT_UNRESOLVED")


ROOT = _repository_root()


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_registry():

    path = (
        Path(__file__).parent
        / "UCR_NATIVE_BINDINGS.json"
    )

    raw = path.read_bytes()

    if _sha(raw) != REGISTRY_SHA256:
        raise ValueError("UCR_REGISTRY_INTEGRITY_FAILURE")

    return json.loads(raw)


def binding_record(module_name):

    registry = load_registry()

    matches = [
        row for row in registry["bindings"]
        if row["module"] == module_name
    ]

    if len(matches) != 1:
        raise ValueError("MODULE_NOT_IN_UCR_REGISTRY")

    return deepcopy(matches[0])


def resolve_native_module(module_name):

    record = binding_record(module_name)

    if not record["canonical_present"]:
        raise RuntimeError("CANONICAL_MODULE_MISSING")

    expected = ROOT / record["canonical_path"]

    if not expected.is_file():
        raise RuntimeError("CANONICAL_SOURCE_UNAVAILABLE")

    if _sha(expected.read_bytes()) != record["canonical_sha256"]:
        raise RuntimeError("CANONICAL_SOURCE_CHANGED")

    module = import_module(record["module"])

    actual = Path(module.__file__).resolve()

    if actual != expected.resolve():
        raise RuntimeError("NATIVE_IMPORT_ORIGIN_DIVERGENCE")

    return module


def resolve_native_definition(module_name, definition_name):

    record = binding_record(module_name)

    if definition_name not in record["canonical_definitions"]:
        raise ValueError("DEFINITION_NOT_IN_PINNED_CONTRACT")

    module = resolve_native_module(module_name)

    definition = getattr(module, definition_name)

    if not (
        inspect.isclass(definition)
        or inspect.isfunction(definition)
    ):
        raise TypeError("NATIVE_DEFINITION_KIND_DIVERGENCE")

    if definition.__module__ != module.__name__:
        raise RuntimeError("NATIVE_DEFINITION_ORIGIN_DIVERGENCE")

    return definition
