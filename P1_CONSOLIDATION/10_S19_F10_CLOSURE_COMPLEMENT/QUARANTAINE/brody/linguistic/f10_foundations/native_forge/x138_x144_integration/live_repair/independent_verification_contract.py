
"""Independent candidate verification contract.

Structural conformity is not behavioral proof.
External verification evidence remains untrusted
until independently authenticated.
"""

from copy import deepcopy
import hashlib
import json

from .generic_native_obsidure import snapshot_target


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def _sha_text(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def _hold(reason, **details):
    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "canonical_write": False,
        "candidate_source_applied": False,
        "method_promotion": False,
        "memory_write": False,
    }


def build_independent_verification_request(
    construction,
    oracle_contract,
):
    try:

        if not isinstance(construction, dict):
            return _hold("CONSTRUCTION_REQUIRED")

        if construction.get("status") == (
            "STRUCTURALLY_CONFORMING_REPAIR_CANDIDATE"
        ):

            native = construction["native_construction"]

            structural_match = (
                construction.get(
                    "selected_symbols_exact_ast_match"
                ) is True
            )

        elif construction.get("status") == (
            "NATIVE_REPAIR_CANDIDATE_AVAILABLE"
        ):

            native = construction
            structural_match = None

        else:
            return _hold("CANDIDATE_NOT_AVAILABLE")

        if native.get("decision_authority") != "KX108_ONLY":
            return _hold("CANDIDATE_AUTHORITY_INVALID")

        if native.get("candidate_source_applied") is not False:
            return _hold("CANDIDATE_APPLICATION_BOUNDARY_INVALID")

        if not isinstance(oracle_contract, dict):
            return _hold("INDEPENDENT_ORACLE_CONTRACT_REQUIRED")

        required = {
            "oracle_id",
            "oracle_source_sha256",
            "reference_sha256",
            "case_ids",
        }

        if not required <= set(oracle_contract):
            return _hold("ORACLE_CONTRACT_INCOMPLETE")

        for key in (
            "oracle_source_sha256",
            "reference_sha256",
        ):

            digest = oracle_contract[key]

            if (
                not isinstance(digest, str)
                or len(digest) != 64
                or any(c not in "0123456789abcdef" for c in digest)
            ):
                return _hold("ORACLE_DIGEST_INVALID")

        oracle_id = oracle_contract["oracle_id"]

        if not isinstance(oracle_id, str) or not oracle_id:
            return _hold("ORACLE_ID_INVALID")

        case_ids = oracle_contract["case_ids"]

        if (
            not isinstance(case_ids, list)
            or not 1 <= len(case_ids) <= 1024
            or any(
                not isinstance(case, str) or not case
                for case in case_ids
            )
            or len(case_ids) != len(set(case_ids))
        ):
            return _hold("ORACLE_CASE_INVENTORY_INVALID")

        candidates = native["candidate_files"]

        if not isinstance(candidates, list):
            return _hold("CANDIDATE_LIST_INVALID")

        if not 1 <= len(candidates) <= 16:
            return _hold("CANDIDATE_COUNT_INVALID")

        files = {}
        total_bytes = 0

        for candidate in candidates:

            target = candidate["path"]
            source = candidate["full_content"]

            if target in files:
                return _hold("DUPLICATE_CANDIDATE_TARGET")

            if not isinstance(source, str):
                return _hold("CANDIDATE_SOURCE_INVALID")

            total_bytes += len(source.encode("utf-8"))

            if total_bytes > 4 * 1024 * 1024:
                return _hold("CANDIDATE_BUDGET_EXCEEDED")

            current = snapshot_target(target)

            expected = candidate[
                "canonical_base_bytes_sha256"
            ]

            if current["sha256"] != expected:
                return _hold(
                    "CANONICAL_SOURCE_CHANGED",
                    target=target,
                )

            if _sha_text(source) != candidate["candidate_sha256"]:
                return _hold("CANDIDATE_HASH_INVALID")

            files[target] = {
                "baseline_source": current["source"],
                "baseline_sha256": expected,
                "candidate_source": source,
                "candidate_sha256": _sha_text(source),
            }

        body = {
            "schema": "F10_INDEPENDENT_VERIFICATION_REQUEST_V1",

            "files": files,

            "oracle_contract": deepcopy(oracle_contract),

            "oracle_contract_sha256":
                _digest(oracle_contract),

            "construction_sha256":
                _digest(construction),

            "selected_symbols_exact_ast_match":
                structural_match,

            "required_comparison":
                "BASELINE_VERSUS_CANDIDATE",

            "same_oracle_required": True,

            "same_cases_required": True,

            "baseline_failure_required": True,

            "candidate_success_required": True,

            "regression_preservation_required": True,

            "reference_independence_certified": False,

            "execution_authorized": False,

            "canonical_write": False,

            "decision_authority": "KX108_ONLY",
        }

        return {
            "status": "INDEPENDENT_VERIFICATION_REQUEST_AVAILABLE",
            "body": body,
            "request_sha256": _digest(body),
            "candidate_code_executed": False,
            "behavioral_verification_performed": False,
            "decision_authority": "KX108_ONLY",
            "execution_authorized": False,
            "memory_write": False,
            "method_promotion": False,
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


def reconcile_independent_verification_receipt(
    request,
    receipt,
):

    try:

        if request.get("status") != (
            "INDEPENDENT_VERIFICATION_REQUEST_AVAILABLE"
        ):
            return _hold("VERIFICATION_REQUEST_REQUIRED")

        body = request["body"]

        if _digest(body) != request["request_sha256"]:
            return _hold("VERIFICATION_REQUEST_HASH_INVALID")

        if not isinstance(receipt, dict):
            return _hold("VERIFICATION_RECEIPT_REQUIRED")

        if receipt.get("request_sha256") != request["request_sha256"]:
            return _hold("RECEIPT_REQUEST_HASH_DIVERGENCE")

        if receipt.get("oracle_contract_sha256") != (
            body["oracle_contract_sha256"]
        ):
            return _hold("RECEIPT_ORACLE_DIVERGENCE")

        for field in (
            "canonical_write",
            "candidate_source_applied",
            "method_promotion",
        ):

            if receipt.get(field) is not False:
                return _hold(
                    "VERIFICATION_BOUNDARY_INVALID",
                    field=field,
                )

        expected_baselines = {}
        expected_candidates = {}

        for target, sources in body["files"].items():

            actual = snapshot_target(target)

            if actual["sha256"] != sources["baseline_sha256"]:
                return _hold(
                    "CANONICAL_SOURCE_CHANGED",
                    target=target,
                )

            expected_baselines[target] = sources["baseline_sha256"]

            expected_candidates[target] = sources["candidate_sha256"]

        if receipt.get("baseline_source_hashes") != expected_baselines:
            return _hold("RECEIPT_BASELINE_HASH_DIVERGENCE")

        if receipt.get("candidate_source_hashes") != expected_candidates:
            return _hold("RECEIPT_CANDIDATE_HASH_DIVERGENCE")

        baseline = receipt.get("baseline_cases")
        candidate = receipt.get("candidate_cases")

        if not isinstance(baseline, dict):
            return _hold("BASELINE_CASE_RESULTS_REQUIRED")

        if not isinstance(candidate, dict):
            return _hold("CANDIDATE_CASE_RESULTS_REQUIRED")

        expected = set(
            body["oracle_contract"]["case_ids"]
        )

        if set(baseline) != expected:
            return _hold("BASELINE_CASE_COVERAGE_INVALID")

        if set(candidate) != expected:
            return _hold("CANDIDATE_CASE_COVERAGE_INVALID")

        allowed = {"PASS", "FAIL", "HOLD", "ERROR"}

        if any(
            result not in allowed
            for result in list(baseline.values()) +
                          list(candidate.values())
        ):
            return _hold("UNKNOWN_VERIFICATION_CASE_STATUS")

        corrected = []
        regressions = []
        remaining = []
        unresolved = []

        for case in sorted(expected):

            before = baseline[case]
            after = candidate[case]

            if before == "FAIL" and after == "PASS":
                corrected.append(case)

            if before == "PASS" and after != "PASS":
                regressions.append(case)

            if after == "FAIL":
                remaining.append(case)

            if before in {"HOLD", "ERROR"} or after in {
                "HOLD", "ERROR"
            }:
                unresolved.append(case)

        consistent_red_green = (
            bool(corrected)
            and not regressions
            and not remaining
            and not unresolved
        )

        evidence = {
            "request_sha256": request["request_sha256"],
            "receipt_sha256": _digest(receipt),
            "corrected_case_ids": corrected,
            "regression_case_ids": regressions,
            "remaining_failure_case_ids": remaining,
            "unresolved_case_ids": unresolved,
            "reported_red_green_consistent": consistent_red_green,
        }

        return {
            "status": (
                "REPORTED_RED_GREEN_CONSISTENT_UNAUTHENTICATED"
                if consistent_red_green
                else "HOLD"
            ),

            "evidence": evidence,

            "evidence_sha256": _digest(evidence),

            "native_receipt": deepcopy(receipt),

            "canonical_source_integrity_checked": True,

            "receipt_content_consistency_checked": True,

            "receipt_execution_authenticated": False,

            "reference_independence_certified": False,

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
