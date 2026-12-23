"""Read-only connection between historical contracts
and existing native scientific source declarations.

No dynamic import from memory.
No execution authorization or automatic promotion.
"""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BINDINGS = Path(__file__).with_name(
    "scientific_callable_bindings.json"
)


def load_bindings():

    data = json.loads(
        BINDINGS.read_text(encoding="utf-8")
    )

    if data.get("schema") != "OBSIDIA_SCIENTIFIC_BINDINGS_V1":
        raise ValueError("SCIENTIFIC_BINDINGS_SCHEMA_INVALID")

    return data


def resolve_method_contract(method_id, *, registry_sha256=None):

    matches = [
        item
        for item in load_bindings()["bindings"]
        if item["method_id"] == method_id
        and (
            registry_sha256 is None
            or item["registry_sha256"] == registry_sha256
        )
    ]

    if not matches:
        return {
            "status": "HOLD_METHOD_NOT_RESOLVED",
            "method_id": method_id,
            "execution_authorized": False,
        }

    explicit_version = registry_sha256 is not None

    distinct_contracts = {
        json.dumps(
            item["historical_contract"],
            sort_keys=True,
            ensure_ascii=False,
        )
        for item in matches
    }

    distinct_callables = {
        item["resolved_callable"]
        for item in matches
    }

    version_isolated = (
        explicit_version
        and len(distinct_contracts) == 1
        and len(distinct_callables) == 1
    )

    blocking_statuses = [
        item["status"]
        for item in matches
        if item["status"].startswith("HOLD")
        and not (
            version_isolated
            and item["status"]
                == "HOLD_HISTORICAL_CONTRACT_DIVERGENCE"
        )
    ]

    if blocking_statuses:
        return {
            "status": "HOLD_CONTRACT_DIVERGENCE",
            "method_id": method_id,
            "candidates": matches,
            "execution_authorized": False,
        }

    verified = []

    for item in matches:

        from .scientific_registry_reader import read_registry

        historical = read_registry(
            item["registry_sha256"]
        )

        expected_contract = item["historical_contract"]

        stack = [historical]
        found = False

        while stack:
            node = stack.pop()

            if isinstance(node, dict):
                if node == expected_contract:
                    found = True
                    break
                stack.extend(node.values())

            elif isinstance(node, list):
                stack.extend(node)

        if not found:
            return {
                "status": "HOLD_HISTORICAL_CONTRACT_NOT_FOUND",
                "method_id": method_id,
                "execution_authorized": False,
            }

        source = item["local_source"]

        p = (
            ROOT / source["source_path"]
        ).resolve(strict=True)

        if ROOT not in p.parents:
            raise ValueError("LOCAL_SOURCE_PATH_ESCAPE")

        actual = hashlib.sha256(
            p.read_bytes()
        ).hexdigest()

        if actual != source["source_sha256"]:
            return {
                "status": "HOLD_LOCAL_SOURCE_CHANGED",
                "method_id": method_id,
                "execution_authorized": False,
            }

        verified.append(item)

    return {
        "status": (
            "EXPLICIT_HISTORICAL_VERSION_RESOLVED"
            if version_isolated
            else "LOCAL_SOURCE_RESOLVED"
        ),
        "method_id": method_id,
        "registry_sha256": registry_sha256,
        "historical_equivalence_proven": False,
        "contracts": verified,
        "runtime_verified": False,
        "preconditions_satisfied": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
    }


def scientific_binding_summary():

    data = load_bindings()

    return {
        "native_source_functions": len(data["catalog"]),
        "historical_bindings": len(data["bindings"]),
        "unresolved": len(data["unresolved"]),
        "runtime_execution_proven": False,
        "decision_authority": "KX108_ONLY",
    }


def resolve_obsidure_scientific_inputs(
    method_requests,
    *,
    scientific_context=None,
):
    """Prepare source-bound scientific inputs for engineering.

    This function does not execute historical methods,
    create patches, authorize actions or promote memory.
    """

    if not isinstance(method_requests, (list, tuple)):
        raise ValueError("METHOD_REQUESTS_REQUIRED")

    if len(method_requests) > 32:
        raise ValueError("METHOD_REQUEST_BOUND_EXCEEDED")

    if scientific_context is not None:

        if not isinstance(scientific_context, dict):
            raise ValueError("SCIENTIFIC_CONTEXT_INVALID")

        if (
            scientific_context.get("advisory_only") is not True
            or scientific_context.get("decision_authority")
                != "KX108_ONLY"
            or scientific_context.get("memory_write") is not False
            or scientific_context.get("emits_act") is not False
        ):
            raise ValueError("SCIENTIFIC_CONTEXT_AUTHORITY_INVALID")

    resolved = []
    held = []

    for request in method_requests:

        if isinstance(request, str):

            method_id = request
            registry_sha256 = None

        elif isinstance(request, dict):

            method_id = request.get("method_id")
            registry_sha256 = request.get("registry_sha256")

        else:

            held.append({
                "status": "HOLD_INVALID_METHOD_REQUEST",
            })
            continue

        if not isinstance(method_id, str) or not method_id.strip():

            held.append({
                "status": "HOLD_METHOD_ID_REQUIRED",
            })
            continue

        try:

            result = resolve_method_contract(
                method_id,
                registry_sha256=registry_sha256,
            )

        except (ValueError, OSError, KeyError) as exc:

            held.append({
                "method_id": method_id,
                "status": "HOLD_SOURCE_RESOLUTION_ERROR",
                "reason": str(exc),
            })
            continue

        if result.get("status") not in (
            "LOCAL_SOURCE_RESOLVED",
            "EXPLICIT_HISTORICAL_VERSION_RESOLVED",
        ):

            held.append(result)
            continue

        resolved.append({
            "method_id": method_id,
            "resolution": result,
            "source_available": True,
            "preconditions_satisfied": False,
            "runtime_verified": False,
            "execution_authorized": False,
        })

    return {
        "schema_version": "OBSIDURE_SCIENTIFIC_INPUTS_V1",
        "status": (
            "SCIENTIFIC_INPUT_CANDIDATES_AVAILABLE"
            if resolved
            else "HOLD_NO_RESOLVED_SCIENTIFIC_INPUT"
        ),
        "resolved_methods": resolved,
        "held_methods": held,
        "scientific_context": scientific_context,
        "resolved_count": len(resolved),
        "held_count": len(held),
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "emits_act": False,
        "patch_created": False,
        "execution_authorized": False,
        "auto_promotion": False,
    }


# COG-03B2: bind a selected G18 record to the exact X115 record and the
# current native advisory callable declaration. This is not an AST parent.
_G18_SOURCE_PINS = {'brody/linguistic/grammar_methods.py': '9dba2d36b8f829d6b6dcb8f4264b1d28adfa1e29906a8ff92811ca73193cc49e', 'brody/memory/method_contract_registry.py': 'fd8f2b0f5e6142bafb6e4d02ee791084f35e11c856e1da1b095b9d8e8ceba208', 'brody/math/scientific_registry_reader.py': 'bf4339146f17098f3f6c763facf19787c5176ab3919b30897e6913a72a1e578e', 'brody/memory/G18_PROCEDURAL_MEMORY_ADAPTER.jsonl': 'cf2dda91eb8fbf108a7bd65890955fddef6fd6404bd9b21a110e6b13084e54d4', 'brody/math/scientific_registries/METHODS/6468c3ea4f634e88__X115_GENERALIZED_METHOD_MEMORY.jsonl': '6468c3ea4f634e88a81af54561ad25056b4daac6d664bad768c404d5a7690fd5', 'brody/math/scientific_registries/MANIFEST.json': 'ef40b19349ee2ded0f8731302c0825d11af92d08cc56c18e353d68081713c2f4', 'brody/adapters/method_registries/FORMULAS_CONTRACTS.jsonl': '744d3e91437f3c06ec008e53dd8534097a4b438aef87233b12bf040525b5515a', 'brody/adapters/method_registries/GM_GRAMMAR_CONTRACTS.jsonl': '7fbcab84b804c79f01caf69c91ae2ad9094ceea48cb5a8a6b3e5fd131026926f', 'brody/adapters/method_registries/MATH_CORE_CONTRACTS.jsonl': '6777c9e21f8a6cc0919d41485e1e0d3d0c85e807a81e601ac5b55cb2398e15b9', 'brody/adapters/method_registries/R23_METHOD_CONTRACTS.jsonl': 'a70cfa54c4103c9c1b6dd92d502a1c5d3ed2f7e44c4e37c4d6307f16666114b0', 'brody/adapters/method_registries/X115_GENERALIZED_METHOD_MEMORY.jsonl': '5b2d06bd826e6fbba502797969a8f9bbe624d09eae8db3108c65d3dd4c7478fe', 'brody/adapters/method_registries/Z_GM_GRAMMAR_CONTRACTS.jsonl': '7fbcab84b804c79f01caf69c91ae2ad9094ceea48cb5a8a6b3e5fd131026926f'}
_G18_X115_SHA = '6468c3ea4f634e88a81af54561ad25056b4daac6d664bad768c404d5a7690fd5'


def resolve_g18_advisory_method(method_id, selected_record, established_preconditions):
    """Resolve existing identities only; never call a method or promote it."""
    import inspect

    boundary = {"method_id": method_id, "advisory_only": True,
                "decision_authority": "KX108_ONLY", "memory_write": False,
                "emits_act": False, "execution_authorized": False,
                "runtime_execution_proven": False,
                "historical_equivalence_proven": False,
                "ast_parent_resolved": False}

    def hold(reason):
        return {**boundary, "status": "HOLD_G18_SOURCE_BINDING", "reason": reason}

    if not isinstance(method_id, str) or not isinstance(selected_record, dict):
        return hold("SELECTED_G18_RECORD_REQUIRED")
    if (selected_record.get("id") != method_id
            or selected_record.get("readonly") is not True
            or selected_record.get("decision_authority") != "KX108_ONLY"
            or selected_record.get("memory_write") is not False
            or selected_record.get("emits_act") is not False):
        return hold("G18_RECORD_BOUNDARY_INVALID")
    if (not isinstance(established_preconditions, (set, list, tuple))
            or not all(isinstance(item, str) for item in established_preconditions)):
        return hold("TYPED_PRECONDITIONS_REQUIRED")
    try:
        for relative, expected in _G18_SOURCE_PINS.items():
            path = (ROOT / relative).resolve(strict=True)
            if ROOT not in path.parents or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                return hold("SOURCE_PIN_MISMATCH:" + relative)

        def read_rows(relative):
            return [json.loads(line) for line in (ROOT / relative).read_text(encoding="utf-8-sig").splitlines() if line.strip()]

        def unique(rows, key):
            matches = [row for row in rows if isinstance(row, dict) and row.get(key) == method_id]
            if len(matches) != 1:
                raise ValueError("METHOD_ID_NOT_UNIQUE:" + key)
            return matches[0]

        original = unique(read_rows("brody/memory/G18_PROCEDURAL_MEMORY_ADAPTER.jsonl"), "id")
        if original != selected_record:
            return hold("SELECTED_G18_RECORD_DIVERGES")
        from . import scientific_registry_reader as historical_reader
        if Path(historical_reader.__file__).resolve() != (ROOT / "brody/math/scientific_registry_reader.py").resolve():
            return hold("HISTORICAL_READER_ORIGIN_DIVERGES")
        historical = unique(historical_reader.read_registry(_G18_X115_SHA), "method_id")
        local = unique(read_rows("brody/adapters/method_registries/X115_GENERALIZED_METHOD_MEMORY.jsonl"), "method_id")
        if local != historical:
            return hold("X115_LOCAL_HISTORICAL_DIVERGENCE")
        payload = original.get("method_payload")
        if not isinstance(payload, dict) or not payload or any(k not in historical or historical[k] != v for k,v in payload.items()):
            return hold("G18_X115_PAYLOAD_DIVERGENCE")
        required = historical.get("preconditions")
        if (not isinstance(required, list) or not required
                or not all(isinstance(item, str) for item in required)
                or not set(required).issubset(established_preconditions)):
            return hold("HISTORICAL_PRECONDITIONS_NOT_ESTABLISHED")

        declared = unique(read_rows("brody/adapters/method_registries/GM_GRAMMAR_CONTRACTS.jsonl"), "method_id")
        duplicate = unique(read_rows("brody/adapters/method_registries/Z_GM_GRAMMAR_CONTRACTS.jsonl"), "method_id")
        if declared != duplicate:
            return hold("GM_DECLARATIONS_DIVERGE")
        path = declared.get("callable_path")
        if (not isinstance(path, str) or path.rpartition(".")[0] != "brody.linguistic.grammar_methods"
                or declared.get("source_sha256") != _G18_SOURCE_PINS["brody/linguistic/grammar_methods.py"]
                or declared.get("decision_authority") != "KX108_ONLY"
                or declared.get("advisory_only") is not True
                or declared.get("emits_act") is not False
                or declared.get("kernel_mutation") is not False):
            return hold("GM_NATIVE_DECLARATION_INVALID")

        from brody.memory import method_contract_registry as contract_module
        if Path(contract_module.__file__).resolve() != (ROOT / "brody/memory/method_contract_registry.py").resolve():
            return hold("METHOD_CONTRACT_REGISTRY_ORIGIN_DIVERGES")
        # Read the same existing registry, with an explicit canonical directory.
        registry = contract_module.MethodContractRegistry(ROOT / "brody/adapters/method_registries")
        actual = dict(registry.contracts.get(method_id) or {})
        if actual.pop("_registry_file", None) not in ("GM_GRAMMAR_CONTRACTS.jsonl", "Z_GM_GRAMMAR_CONTRACTS.jsonl") or actual != declared:
            return hold("CURRENT_METHOD_DECLARATION_DIVERGES")
        verified = registry.verify(method_id)
        fn = verified.get("callable")
        if (verified.get("status") != contract_module.STATUS_VERIFIED
                or verified.get("callable_path") != path
                or verified.get("current_sha256") != declared["source_sha256"]
                or not callable(fn)
                or fn.__name__ != path.rpartition(".")[2]
                or Path(inspect.getfile(fn)).resolve() != (ROOT / "brody/linguistic/grammar_methods.py").resolve()):
            return hold("CURRENT_GM_CALLABLE_NOT_VERIFIED")
        return {**boundary, "status": "G18_X115_NATIVE_ADVISORY_SOURCE_RESOLVED",
                "source_ref": original["source_ref"], "registry_sha256": _G18_X115_SHA,
                "historical_preconditions": list(required), "preconditions_matched": True,
                "callable_path": path, "source_sha256": declared["source_sha256"],
                "native_advisory_callable_verified": True,
                "native_advisory_signature": str(inspect.signature(fn)),
                "historical_contract": historical,
                "current_callable_contract": declared,
                "method_executed": False, "transformation_executed": False}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError) as exc:
        return hold(type(exc).__name__ + ":" + str(exc))
