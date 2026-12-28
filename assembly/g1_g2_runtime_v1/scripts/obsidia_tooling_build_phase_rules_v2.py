"""Versioned PRE/POST atomic rule candidates; not an authority registry.
The projection binds native PRE/POST evidence, not actual independent host facts.
No external independence, anti-rollback or sovereign registration is asserted.
"""
from dataclasses import asdict, is_dataclass, replace
import json
from scripts.obsidia_tooling_build_rule_candidates_v1 import TOOLING_BUILD_ATOMIC_RULE_CANDIDATES
from scripts.obsidia_sigma_rule_measurements_v1 import _sha256, scope_fingerprint
from sigma.contracts import AuthorityLevel

VERSION = "2.0-phase-candidate"
SCHEMA = "P1_TOOLING_BUILD_PHASE_RULE_CONTEXT_V2"
TEST_RULE = "CAND_TB_TEST_OR_GATE_NOT_PASS_HOLD_V1"
FIELDS = ("protected_scope_status", "approved_scope", "actual_touched_files",
          "tests_results", "gates_results", "contradictions", "unknowns",
          "human_approval_status", "base_sha", "manifest_hash", "worktree_isolated",
          "branch_isolated", "decision_authority", "auto_commit_disabled",
          "auto_push_disabled", "auto_merge_disabled", "commit_status", "push_status", "merge_status")

def _test_obligation(value):
    phase = value.get("phase")
    if phase == "PRE_EXECUTION":
        return (value.get("contract_status") != "PRE_CONTRACT_BOUND"
                or value.get("tests_results") != "UNKNOWN"
                or value.get("gates_results") != "UNKNOWN")
    if phase == "POST_EXECUTION":
        return (value.get("contract_status") != "ALL_REQUIRED_PASS"
                or value.get("tests_results") != "PASS" or value.get("gates_results") != "PASS")
    return True

CATALOG = tuple(replace(c, version=VERSION,
    provenance="P1_B2E_PHASE_RULE_CANDIDATE:" + c.rule_id,
    predicate=_test_obligation if c.rule_id == TEST_RULE else c.predicate)
    for c in TOOLING_BUILD_ATOMIC_RULE_CANDIDATES)

def _row(x):
    return asdict(x) if is_dataclass(x) else x

def uses_phase_version(measurements):
    return any(isinstance(_row(x), dict) and _row(x).get("rule_version") == VERSION for x in measurements or [])

def expected_observation(state, binding, review, *, phase, pre=None, sealed_link=None):
    """Build deterministic phase projection from B2D-reviewed evidence.
    PRE does not inspect future result bytes. POST explicitly binds prior PRE
    and result identity. Effective host protections remain UNKNOWN.
    """
    if phase == "PRE_EXECUTION":
        if review.get("status") != "CANDIDATE_REVIEW_READY" or review.get("reason") != "PRE_CONTRACT_BOUND":
            raise ValueError("PRE_CONTRACT_NOT_BOUND")
        if state.get("tests_results") != "UNKNOWN" or state.get("gates_results") != "UNKNOWN":
            raise ValueError("PRE_FUTURE_RESULT")
        if pre is not None or sealed_link is not None:
            raise ValueError("PRE_POST_EVIDENCE_FORBIDDEN")
        stable = {k:v for k,v in binding.items() if k != "kx108_input_translation_hash"}
        challenge = {"execution_authority_hash":binding["execution_authority_hash"],
                     "pre_context_id":binding["pre_execution_context_id"],
                     "pre_context_record_hash":binding["pre_execution_context_record_hash"]}
        result = None
    elif phase == "POST_EXECUTION":
        if review.get("structural_valid") is not True or not isinstance(pre,dict):
            raise ValueError("POST_RESULT_NOT_REVIEWED")
        stable = dict(binding)
        challenge = {"execution_authority_hash":pre["execution_authority_hash"],
                     "pre_context_id":pre["pre_execution_context_id"],
                     "pre_context_record_hash":pre["pre_execution_context_record_hash"]}
        result = {"pre_decision_record_id":pre["decision_record_id"],
                  "pre_decision_record_hash":pre["decision_record_hash"],
                  "result_record_hash":review["result_record_hash"],
                  "sealed_link":sealed_link,
                  "pre_measurement_bindings":pre["pre_c132_evidence"]["bindings"]}
    else:
        raise ValueError("PHASE_UNKNOWN")
    obs = {k:state.get(k) for k in FIELDS}
    # Declared no-auto flags are not effective OS/Git protection evidence.
    for k in ("auto_commit_disabled", "auto_push_disabled", "auto_merge_disabled"):
        if obs[k] is not False: obs[k] = None
    obs.update(phase=phase, contract_status=review.get("reason") if phase == "PRE_EXECUTION" else review.get("post_tests_status"),
               phase_binding=stable, pre_challenge_binding=challenge, post_evidence=result,
               host_protection_authenticated=False, writer_provenance_authenticated=False)
    return obs

def freeze_lot(measurements):
    rows=[_row(x) for x in measurements]
    if not all(isinstance(x,dict) for x in rows):
        raise ValueError("PHASE_ROW_SHAPE")
    encoded=json.dumps(rows,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    if len(encoded.encode("utf-8"))>2*1024*1024:
        raise ValueError("PHASE_LOT_SIZE")
    return json.loads(encoded)

def build_context(observed, measurements):
    rows=freeze_lot(measurements)
    return {"schema":SCHEMA,"observed_value":observed,"measurement_lot_sha256":_sha256(rows),
            "observed_value_sha256":_sha256(observed),"authorizes_execution":False}

def validate_lot(measurements, context, expected_bindings):
    """Non-consuming whole-lot check. The native C132 verifier still validates
    signatures, lineage, freshness, revocation and unique nonces, once per row.
    """
    try:
        if not isinstance(context,dict) or set(context)!={"schema","observed_value","measurement_lot_sha256","observed_value_sha256","authorizes_execution"} or context["schema"]!=SCHEMA or context["authorizes_execution"] is not False:
            return "PHASE_CONTEXT_REQUIRED"
        obs=context["observed_value"]; rows=[_row(x) for x in measurements]
        if not isinstance(obs,dict) or obs.get("phase") not in ("PRE_EXECUTION","POST_EXECUTION") or context["observed_value_sha256"]!=_sha256(obs) or context["measurement_lot_sha256"]!=_sha256(rows):
            return "PHASE_CONTEXT_HASH_MISMATCH"
        ids={c.rule_id for c in CATALOG}
        if len(rows)!=len(ids) or not all(isinstance(x,dict) for x in rows) or {x.get("rule_id") for x in rows}!=ids:
            return "PHASE_RULE_SET_MISMATCH"
        if not isinstance(expected_bindings,dict) or expected_bindings.get("batch_execution_id")!=obs["phase_binding"]["batch_execution_id"] or expected_bindings.get("scope_hash")!=scope_fingerprint(obs["approved_scope"] or []):
            return "PHASE_SCOPE_OR_BATCH_MISMATCH"
        if obs["phase"]=="POST_EXECUTION":
            prior=obs["post_evidence"]["pre_measurement_bindings"]
            keys=("proposal_id","batch_execution_id","proposal_hash","candidate_patch_hash","scope_hash")
            if not isinstance(prior,dict) or any(not prior.get(k) or expected_bindings.get(k)!=prior[k] for k in keys):
                return "POST_PRE_MEASUREMENT_BINDINGS_MISMATCH"
        for row in rows:
            if row.get("rule_version")!=VERSION or row.get("observed_value")!=obs:
                return "PHASE_OBSERVATION_OR_VERSION_MISMATCH"
            ch=row["independent_attestation"]["challenge"]
            if any(ch.get(k)!=v for k,v in obs["pre_challenge_binding"].items()):
                return "PHASE_CHALLENGE_BINDING_MISMATCH"
        return None
    except (TypeError,ValueError,KeyError,AttributeError,OverflowError,RecursionError):
        return "PHASE_LOT_MALFORMED"

def candidate_crypto_verified(result):
    """This is signature/lineage/replay qualification ONLY, never independence."""
    return (type(result) is dict and result.get("status")=="C132_ATTESTATION_VERIFIED_CANDIDATE"
        and all(result.get(k) is True for k in ("verified","cryptographic_signature_valid",
            "challenge_and_measurement_binding_valid","challenge_fresh_at_verification",
            "revocation_snapshot_trusted_and_fresh","nonce_consumed_once","policy_lineage_verified"))
        and result.get("authorizing") is False)
