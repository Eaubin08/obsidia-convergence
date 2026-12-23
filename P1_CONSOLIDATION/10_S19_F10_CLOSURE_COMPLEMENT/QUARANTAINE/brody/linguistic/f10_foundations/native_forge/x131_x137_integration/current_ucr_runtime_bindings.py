
"""Current X138 adapter resolution.

Only explicitly registered adapters are available.
Historical path injection is not used.
"""

from pathlib import Path
from importlib import import_module
import hashlib
import json


CONTRACT_SHA256 = "9282041d03d509e7cf18a87b51501060bf3cff198f7c0a9aed4c5bc7737a5371"


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def repository_root():

    for parent in Path(__file__).resolve().parents:

        if (
            parent
            / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def load_current_bindings():

    path = (
        Path(__file__).parent
        / "CURRENT_UCR_RUNTIME_BINDINGS.json"
    )

    raw = path.read_bytes()

    if _sha(raw) != CONTRACT_SHA256:
        raise ValueError("UCR_BINDING_INTEGRITY_FAILURE")

    return json.loads(raw)


def resolve_current_adapter(module_name):

    contract = load_current_bindings()

    record = contract["adapters"].get(module_name)

    if record is None:
        raise ValueError("ADAPTER_NOT_REGISTERED")

    root = repository_root()

    expected = root / record["path"]

    if _sha(expected.read_bytes()) != record["sha256"]:
        raise RuntimeError("ADAPTER_SOURCE_CHANGED")

    module = import_module(module_name)

    if Path(module.__file__).resolve() != expected.resolve():
        raise RuntimeError("ADAPTER_IMPORT_ORIGIN_DIVERGENCE")

    symbol = getattr(module, record["symbol"])

    if not callable(symbol):
        raise TypeError("ADAPTER_SYMBOL_NOT_CALLABLE")

    return symbol


def procedural_adapter():

    cls = resolve_current_adapter(
        "brody.adapters.x120_procedural_adapter"
    )

    contract = load_current_bindings()

    registry = (
        repository_root()
        / contract["procedural_registry_path"]
    )

    if _sha(registry.read_bytes()) != (
        contract["procedural_registry_sha256"]
    ):
        raise RuntimeError("G18_REGISTRY_CHANGED")

    return cls(str(registry))


def multimodal_adapter():

    cls = resolve_current_adapter(
        "brody.adapters.x120_multimodal_context"
    )

    return cls()


def spatial_query_adapter():

    return resolve_current_adapter(
        "brody.adapters.g8_world_image_bridge"
    )
