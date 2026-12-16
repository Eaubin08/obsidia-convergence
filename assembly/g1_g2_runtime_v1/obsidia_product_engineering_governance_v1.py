"""BUILD09 governance over existing Obsidure engineering components.

This module validates engineering contracts and qualifies candidate artifacts.
It does not synthesize authority, write repositories, or apply patches.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

RUNTIME_ROOT = Path(__file__).resolve().parent
if str(RUNTIME_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNTIME_ROOT))

CONTRACT_SCHEMA = "P1_ENGINEERING_CONTRACT_V1"
OPERATION_TYPES = {"CONSTRUCT", "ADAPT", "REPAIR", "EXTEND", "INTEGRATE", "TRANSFORM", "MIGRATE", "OPTIMIZE", "REUNIFY"}
PROHIBITED_PREFIXES = (
    "apps/p1_governance_console/", "brody/", "sigma/", "universal_translator/",
)
FORBIDDEN_EFFECTS = {"CLIENT_REAL_EFFECT", "AUTO_APPLY", "AUTO_COMMIT", "AUTO_PUSH", "AUTO_MERGE", "SOVEREIGN_ACT"}


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def make_engineering_contract(**fields: Any) -> dict[str, Any]:
    contract = {"schema": CONTRACT_SCHEMA, "revision": 1, **copy.deepcopy(fields)}
    contract["contract_sha256"] = canonical_sha256(contract)
    return contract


def validate_engineering_contract(contract: Any) -> dict[str, Any]:
    required = {
        "engineering_id", "mission_id", "task_id", "source_contract", "objective", "operation_type",
        "reference_heritage", "authorized_sources", "protected_sources", "expected_features",
        "preserve_features", "constraints", "dependencies", "target_language", "target_environment",
        "validation_criteria", "conservation_criteria", "proposed_allowed_effects", "forbidden_effects",
        "resume_conditions", "rollback_conditions", "expected_evidence", "build08_provenance", "build07_restrictions",
    }
    if not isinstance(contract, dict):
        return {"valid": False, "reason": "ENGINEERING_CONTRACT_NOT_OBJECT"}
    missing = sorted(required - contract.keys())
    if missing:
        return {"valid": False, "reason": "ENGINEERING_CONTRACT_FIELDS_MISSING", "missing": missing}
    if contract.get("schema") != CONTRACT_SCHEMA or type(contract.get("revision")) is not int or contract["revision"] < 1:
        return {"valid": False, "reason": "ENGINEERING_CONTRACT_VERSION_INVALID"}
    if contract.get("operation_type") not in OPERATION_TYPES:
        return {"valid": False, "reason": "ENGINEERING_OPERATION_UNSUPPORTED"}
    forbidden = FORBIDDEN_EFFECTS.intersection(contract.get("proposed_allowed_effects", []))
    if forbidden or FORBIDDEN_EFFECTS - set(contract.get("forbidden_effects", [])):
        return {"valid": False, "reason": "ENGINEERING_EFFECT_POLICY_NOT_FAIL_CLOSED", "forbidden_allowed": sorted(forbidden)}
    claimed = contract.get("contract_sha256")
    material = {k: v for k, v in contract.items() if k != "contract_sha256"}
    if not isinstance(claimed, str) or claimed != canonical_sha256(material):
        return {"valid": False, "reason": "ENGINEERING_CONTRACT_HASH_MISMATCH"}
    return {"valid": True, "contract_sha256": claimed, "revision": contract["revision"], "authority": "NON_SOVEREIGN"}


def revise_engineering_contract(contract: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    verified = validate_engineering_contract(contract)
    if not verified["valid"]:
        return {"status": "REJECTED", "reason": verified["reason"]}
    prior_hash = contract["contract_sha256"]
    revised = {**{k: copy.deepcopy(v) for k, v in contract.items() if k != "contract_sha256"}, **copy.deepcopy(changes)}
    revised["revision"] = contract["revision"] + 1
    revised["parent_contract_sha256"] = prior_hash
    revised.pop("contract_sha256", None)
    revised["contract_sha256"] = canonical_sha256(revised)
    checked = validate_engineering_contract(revised)
    return {"status": "CANDIDATE_REVISION" if checked["valid"] else "REJECTED", "contract": revised, "validation": checked}


def check_patch_candidate(spec: Any, repo_root: str | Path) -> dict[str, Any]:
    """Use native CandidatePatchSpec check-only path. Never apply the patch."""
    from scripts.obsidia_candidate_patch_v1 import check_candidate_patch
    root = Path(repo_root).resolve()
    files = list(getattr(spec, "files", ()))
    escaped = []
    prohibited = []
    for rel in files:
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            escaped.append(rel)
        if rel.replace("\\", "/").startswith(PROHIBITED_PREFIXES):
            prohibited.append(rel)
    if escaped or prohibited:
        return {"status": "REJECTED", "reason": "PATCH_SCOPE_REJECTED", "escaped": escaped, "prohibited": prohibited, "applied": False}
    ok, detail = check_candidate_patch(spec, root)
    return {"status": "CANDIDATE_PATCH_CHECKED" if ok else "PATCH_CHECK_FAILED", "detail": detail,
            "files": files, "sha256": getattr(spec, "sha256", None), "applied": False, "decision_authority": "KX108_ONLY"}


def source_inventory(paths: list[str], root: str | Path) -> dict[str, Any]:
    base = Path(root).resolve()
    files = {}
    for rel in sorted(set(paths)):
        path = (base / rel).resolve()
        try:
            path.relative_to(base)
        except ValueError:
            files[rel] = {"status": "OUT_OF_ROOT", "sha256": None}
            continue
        if not path.is_file():
            files[rel] = {"status": "MISSING", "sha256": None}
            continue
        files[rel] = {"status": "OBSERVED", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    return {"files": files, "inventory_sha256": canonical_sha256(files)}


def compare_conservation(reference: dict[str, Any], candidate: dict[str, Any], *, protected: list[str]) -> dict[str, Any]:
    ref = reference.get("features", {})
    cand = candidate.get("features", {})
    rows = []
    for feature in sorted(set(ref) | set(cand)):
        present_ref, present_cand = feature in ref, feature in cand
        rows.append({"reference": feature, "candidate": cand.get(feature),
                     "correspondence": "SAME_IDENTIFIER" if present_ref and present_cand else "MISSING" if present_ref else "ADDED",
                     "preserved": bool(present_ref and present_cand and ref[feature] == cand[feature]),
                     "equivalence": "NOT_DEMONSTRATED"})
    missing_protected = sorted(feature for feature in protected if feature not in cand)
    return {"schema": "P1_ENGINEERING_CONSERVATION_V1", "matrix": rows,
            "missing_protected_features": missing_protected,
            "status": "REJECTED_CONSERVATION_LOSS" if missing_protected else "PRESERVATION_CHECK_PASS",
            "behavioral_equivalence": "NOT_DEMONSTRATED", "authorizing": False}


def qualify_candidate(*, contract: dict[str, Any], candidate_files: dict[str, str], tests: list[dict[str, Any]],
                      dependency_status: dict[str, str], conservation: dict[str, Any], expected_scope: list[str]) -> dict[str, Any]:
    checked = validate_engineering_contract(contract)
    actual_scope = sorted(candidate_files)
    out_of_scope = sorted(set(actual_scope) - set(expected_scope))
    missing_dependencies = sorted(name for name, state in dependency_status.items() if state != "AVAILABLE")
    syntax = {}
    for name, content in candidate_files.items():
        try:
            compile(content, name, "exec")
            syntax[name] = "SYNTAX_VERIFIED"
        except (SyntaxError, ValueError, TypeError) as exc:
            syntax[name] = f"SYNTAX_FAILED:{type(exc).__name__}"
    tests_pass = bool(tests) and all(t.get("status") == "PASS" for t in tests)
    conservation_ok = conservation.get("status") == "PRESERVATION_CHECK_PASS"
    problems = []
    if not checked["valid"]: problems.append("CONTRACT_INVALID")
    if out_of_scope: problems.append("PATCH_OUT_OF_SCOPE")
    if missing_dependencies: problems.append("DEPENDENCY_UNAVAILABLE")
    if any(v != "SYNTAX_VERIFIED" for v in syntax.values()): problems.append("SYNTAX_FAILED")
    if not tests_pass: problems.append("TESTS_NOT_PASSED_OR_EMPTY")
    if not conservation_ok: problems.append("CONSERVATION_NOT_PASSED")
    return {"schema":"P1_ENGINEERING_CANDIDATE_QUALIFICATION_V1","contract":checked,"scope":actual_scope,
            "out_of_scope":out_of_scope,"syntax":syntax,"dependencies":dependency_status,"missing_dependencies":missing_dependencies,
            "tests":tests,"tests_passed":tests_pass,"conservation":conservation,"status":"TECHNICAL_CANDIDATE_READY_FOR_REVIEW" if not problems else "TECHNICAL_HOLD",
            "reasons":problems,"independent_validation":"NOT_DEMONSTRATED","authorization":"NOT_GRANTED","integration":"NOT_APPLIED",
            "decision_authority":"KX108_ONLY","client_effect":False}


def qualify_c132_bundle(measurement: Any, challenge: dict[str, Any], bundle: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    """Delegate to native C132 verifier and retain its status verbatim."""
    from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_measurement_attestation
    result = verify_c132_measurement_attestation(measurement, challenge=challenge, bundle=bundle, **kwargs)
    return {"native_result": result, "independent_attestation": bool(result.get("independent_attestation")),
            "authorizing": False, "decision_authority": "KX108_ONLY"}


def precondition_status(*, measurement: dict[str, Any] | None = None, eah: dict[str, Any] | None = None,
                        binder: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"C132": "READY" if measurement and measurement.get("independent_attestation") is True else "HOLD_MEASUREMENT_NOT_AUTHENTICATED",
            "EAH": "READY" if eah and eah.get("exact_authorization_verified") is True else "HOLD_EXACT_AUTHORIZATION_ABSENT",
            "BINDER": "READY" if binder and binder.get("canonical_receipt_verified") is True else "HOLD_CANONICAL_RECEIPT_ABSENT",
            "authority_mutation": False}
