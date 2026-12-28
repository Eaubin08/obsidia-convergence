
"""Source-bound adapter to the historical Obsidure verifier.

Native static and conformity stages are preserved.

Behavioral execution requires independently established
isolation. Historical PYTHONPATH shadowing alone does
not constitute that isolation.
"""

from pathlib import Path
from copy import deepcopy
from importlib import import_module
from dataclasses import fields, is_dataclass, asdict

import hashlib
import inspect
import json
import tempfile

from .generic_native_obsidure import snapshot_target

from .independent_verification_contract import (
    build_independent_verification_request,
    reconcile_independent_verification_receipt,
)


HERE = Path(__file__).resolve().parent

BINDINGS_SHA256 = "19124611d37e6d6ae9af81e61cc0670b2e2139fbc6ea6830665516be7ebb7bdf"


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    return _sha(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    )


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "canonical_write": False,
        "candidate_source_applied": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _root():

    for parent in HERE.parents:

        if (
            parent / "brody/orchestration/session_orchestrator.py"
        ).is_file():

            return parent.resolve()

    raise RuntimeError("CANONICAL_ROOT_UNRESOLVED")


def load_native_verifier_bindings():

    raw = (
        HERE / "NATIVE_OBSIDURE_VERIFIER_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != BINDINGS_SHA256:
        raise ValueError("VERIFIER_BINDINGS_HASH_INVALID")

    return json.loads(raw)


def _resolve_module(relative, expected_hash):

    path = (_root() / relative).resolve()

    if not path.is_relative_to(_root()):
        raise ValueError("NATIVE_MODULE_OUTSIDE_ROOT")

    if _sha(path.read_bytes()) != expected_hash:
        raise ValueError("NATIVE_MODULE_SOURCE_CHANGED")

    name = relative.removesuffix(".py").replace("/", ".")

    module = import_module(name)

    if Path(module.__file__).resolve() != path:
        raise ValueError("NATIVE_MODULE_ORIGIN_DIVERGENCE")

    return module


def resolve_native_verifier():

    binding = load_native_verifier_bindings()

    bridge = _resolve_module(
        binding["verifier_path"],
        binding["verifier_sha256"],
    )

    contract = _resolve_module(
        binding["repair_contract_path"],
        binding["repair_contract_sha256"],
    )

    verifier = getattr(bridge, "test_repair_proposal")

    if not callable(verifier):
        raise TypeError("NATIVE_VERIFIER_NOT_CALLABLE")

    required = {
        "proposal",
        "request",
        "sandbox_root",
        "run_tests",
        "test_timeout",
        "repo_root",
    }

    actual = set(inspect.signature(verifier).parameters)

    if not required <= actual:
        raise ValueError("NATIVE_VERIFIER_SIGNATURE_DIVERGENCE")

    return bridge, contract, verifier


# ==================================================
# 4. REHYDRATE NATIVE REPAIR OBJECTS
# ==================================================

def _instantiate(cls, payload):

    if not isinstance(payload, dict):
        raise TypeError("NATIVE_CONTRACT_PAYLOAD_REQUIRED")

    signature = inspect.signature(cls)

    allowed = set(signature.parameters)

    extras = set(payload) - allowed

    if extras:
        raise ValueError(
            "NATIVE_CONTRACT_FIELDS_UNALIGNED:"
            + ",".join(sorted(extras))
        )

    signature.bind(**payload)

    return cls(**deepcopy(payload))


def _extract_native_construction(construction):

    if not isinstance(construction, dict):
        raise TypeError("CONSTRUCTION_MAPPING_REQUIRED")

    status = construction.get("status")

    if status == "STRUCTURALLY_CONFORMING_REPAIR_CANDIDATE":

        construction = construction["native_construction"]

    elif status != "NATIVE_REPAIR_CANDIDATE_AVAILABLE":

        raise ValueError("NATIVE_CONSTRUCTION_NOT_AVAILABLE")

    if construction.get("candidate_source_applied") is not False:
        raise ValueError("CANDIDATE_APPLICATION_BOUNDARY_INVALID")

    if construction.get("decision_authority") != "KX108_ONLY":
        raise ValueError("NATIVE_CONSTRUCTION_AUTHORITY_INVALID")

    return construction


def rehydrate_native_repair_objects(construction):

    native = _extract_native_construction(construction)

    bridge, contract, verifier = resolve_native_verifier()

    proposal_payload = deepcopy(native["native_proposal"])

    request_payload = deepcopy(native["native_request"])

    # Use the canonical deserializers when available.

    proposal_loader = getattr(
        contract.RepairProposal,
        "from_dict",
        None,
    )

    request_loader = getattr(
        contract.RepairRequest,
        "from_dict",
        None,
    )

    if callable(proposal_loader):

        proposal = proposal_loader(proposal_payload)

    else:

        # No guessing of candidate dataclass types.
        # Inspect the canonical proposal field annotation.

        from typing import get_type_hints, get_args

        annotation = get_type_hints(
            contract.RepairProposal
        ).get("candidate_files")

        arguments = get_args(annotation)

        if len(arguments) != 1:
            raise ValueError("CANDIDATE_NATIVE_TYPE_UNRESOLVED")

        candidate_type = arguments[0]

        if not is_dataclass(candidate_type):
            raise ValueError("CANDIDATE_NATIVE_TYPE_UNSUPPORTED")

        proposal_payload["candidate_files"] = [

            _instantiate(candidate_type, row)

            for row in proposal_payload["candidate_files"]
        ]

        signature = inspect.signature(contract.RepairProposal)

        signature.bind(**proposal_payload)

        proposal = contract.RepairProposal(**proposal_payload)

    if callable(request_loader):

        request = request_loader(request_payload)

    else:

        request = _instantiate(
            contract.RepairRequest,
            request_payload,
        )

    if not isinstance(proposal, contract.RepairProposal):
        raise TypeError("REHYDRATED_PROPOSAL_TYPE_INVALID")

    if not isinstance(request, contract.RepairRequest):
        raise TypeError("REHYDRATED_REQUEST_TYPE_INVALID")

    return bridge, contract, verifier, proposal, request


# ==================================================
# 5. CHECK THE CANDIDATE INVENTORY BEFORE VERIFICATION
# ==================================================

def _candidate_inventory(native):

    inventory = {}

    for row in native["candidate_files"]:

        path = row["path"]

        if path in inventory:
            raise ValueError("DUPLICATE_CANDIDATE_PATH")

        current = snapshot_target(path)

        if current["sha256"] != (
            row["canonical_base_bytes_sha256"]
        ):
            raise ValueError("CANONICAL_BASE_CHANGED:" + path)

        content = row["full_content"]

        if _sha(content.encode("utf-8")) != (
            row["candidate_sha256"]
        ):
            raise ValueError("CANDIDATE_CONTENT_HASH_INVALID")

        inventory[path] = {
            "source": content,
            "candidate_sha256": row["candidate_sha256"],
            "baseline_sha256": current["sha256"],
        }

    if not 1 <= len(inventory) <= 16:
        raise ValueError("CANDIDATE_INVENTORY_BUDGET")

    return inventory


# ==================================================
# 6. INVOKE EXISTING NATIVE STATIC VERIFIER
# ==================================================

def run_native_static_verification(construction):

    try:

        native = _extract_native_construction(construction)

        before = _candidate_inventory(native)

        (
            bridge,
            contract,
            verifier,
            proposal,
            request,
        ) = rehydrate_native_repair_objects(construction)

        proposal_paths = set()

        for row in proposal.candidate_files:

            if row.path in proposal_paths:
                return _hold("DUPLICATE_NATIVE_PROPOSAL_PATH")

            proposal_paths.add(row.path)

            if row.path not in before:
                return _hold("NATIVE_PROPOSAL_TARGET_DIVERGENCE")

            if row.full_content != before[row.path]["source"]:
                return _hold("NATIVE_PROPOSAL_CONTENT_DIVERGENCE")

        if proposal_paths != set(before):
            return _hold("NATIVE_PROPOSAL_COVERAGE_DIVERGENCE")

        # Keep the native verifier, but do not execute
        # arbitrary candidate code in the historical
        # PYTHONPATH-only environment.

        with tempfile.TemporaryDirectory(
            prefix="f10_obsidure_static_"
        ) as directory:

            sandbox = Path(directory).resolve()

            verdict = verifier(
                proposal=proposal,
                request=request,
                sandbox_root=sandbox,
                run_tests=False,
                test_timeout=180,
                repo_root=_root(),
            )

            if hasattr(verdict, "to_dict"):

                result = verdict.to_dict()

            elif is_dataclass(verdict):

                result = asdict(verdict)

            else:

                return _hold("NATIVE_VERDICT_SCHEMA_UNSUPPORTED")

            artifact_checks = []

            for path, item in before.items():

                file = (sandbox / path).resolve()

                if not file.is_relative_to(sandbox):
                    return _hold("SANDBOX_ARTIFACT_ESCAPE")

                exists = file.is_file()

                same_text = False

                if exists:

                    with file.open(
                        "r",
                        encoding="utf-8",
                        newline=None,
                    ) as handle:

                        observed = handle.read()

                    expected = item["source"].replace(
                        "\r\n", "\n"
                    ).replace("\r", "\n")

                    same_text = observed == expected

                artifact_checks.append({

                    "path": path,

                    "exists": exists,

                    "text_matches_candidate": same_text,
                })

        after = _candidate_inventory(native)

        if before != after:
            return _hold("CANONICAL_SOURCE_INTEGRITY_DIVERGENCE")

        compiled_files = set(
            result.get("compiled_files", [])
        )

        native_status = result.get("status")

        static_complete = (

            native_status in {"PARTIAL", "PASS"}

            and not result.get("errors")

            and compiled_files == set(before)

            and all(
                row["text_matches_candidate"]
                for row in artifact_checks
            )

            and not result.get("tests_executed")
        )

        evidence = {

            "native_verdict": result,

            "native_status": native_status,

            "artifact_checks": artifact_checks,

            "candidate_inventory_sha256":
                _digest(before),

            "canonical_targets_preserved": True,

            "native_static_verification_complete":
                static_complete,
        }

        return {

            "schema":
                "F10_NATIVE_OBSIDURE_STATIC_VERIFICATION_V1",

            "status": (

                "NATIVE_STATIC_VERIFICATION_AVAILABLE"

                if static_complete

                else "HOLD"
            ),

            "evidence": evidence,

            "evidence_sha256": _digest(evidence),

            "native_verifier_invoked": True,

            "native_static_checks_complete":
                static_complete,

            "temporary_artifact_scope_removed": True,

            "candidate_code_executed": False,

            "independent_behavior_verified": False,

            "candidate_source_applied": False,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "canonical_write": False,

            "memory_write": False,

            "method_promotion": False,
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 7. PREPARE BEHAVIORAL VERIFICATION HANDOFF
# ==================================================

def prepare_behavioral_verification(
    construction,
    oracle_contract,
):

    static = run_native_static_verification(
        construction
    )

    if static.get("status") != (
        "NATIVE_STATIC_VERIFICATION_AVAILABLE"
    ):

        return _hold(

            "NATIVE_STATIC_VERIFICATION_HELD",

            static_verification=static,
        )

    request = build_independent_verification_request(
        construction,
        oracle_contract,
    )

    if request.get("status") != (
        "INDEPENDENT_VERIFICATION_REQUEST_AVAILABLE"
    ):

        return request

    return {

        "status":
            "BEHAVIORAL_VERIFICATION_HANDOFF_AVAILABLE",

        "static_verification": static,

        "verification_request": request,

        "required_execution_properties": [

            "ISOLATED_BASELINE_ENVIRONMENT",

            "ISOLATED_CANDIDATE_ENVIRONMENT",

            "VERIFIED_CANDIDATE_IMPORT_ORIGIN",

            "SAME_ORACLE_AND_CASES",

            "READ_ONLY_CANONICAL_SOURCES",

            "INDEPENDENT_REFERENCE_PROVENANCE",

            "RESOURCE_LIMITS",

            "NO_CREDENTIAL_INHERITANCE",

            "AUTHENTICATED_EXECUTION_RECEIPT",
        ],

        "historical_pythonpath_isolation_sufficient":
            False,

        "behavioral_executor_connected":
            False,

        "candidate_code_executed":
            False,

        "independent_behavior_verified":
            False,

        "candidate_source_applied":
            False,

        "decision_authority":
            "KX108_ONLY",

        "execution_authorized":
            False,

        "memory_write":
            False,

        "method_promotion":
            False,
    }
