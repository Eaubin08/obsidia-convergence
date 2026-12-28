from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass

try:
    from .contracts import (
        CanonicalDecisionEnvelope, DomainAggregate, Severity, X108Gate, SourceTag,
        AuthorityLevel, ObligationDirective, RULE_CONTRACT_REGISTRY, RuleContract
    )
except ImportError:
    from .contracts import (
        CanonicalDecisionEnvelope, DomainAggregate, Severity, X108Gate, SourceTag
    )
    from enum import Enum
    class AuthorityLevel(str, Enum):
        MANDATORY_VETO = "MANDATORY_VETO"
        CONTRACT_UNRESOLVED = "CONTRACT_UNRESOLVED"
        ADVISORY = "ADVISORY"
    class ObligationDirective(str, Enum):
        MUST_BLOCK = "MUST_BLOCK"
        MUST_HOLD = "MUST_HOLD"
        EVALUATE = "EVALUATE"
    RULE_CONTRACT_REGISTRY = {}
    RuleContract = None


@dataclass
class GuardConfig:
    min_confidence_allow: float = 0.72
    hold_confidence_floor: float = 0.45
    max_unknowns_before_hold: int = 1
    max_contradictions_before_block: int = 2




# --- P3I_MAX_CONSENSUS_SURFACE_HELPERS_START ---
def _x108_safe_attr(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _x108_safe_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _x108_severity_value(value):
    try:
        return value.value
    except Exception:
        return str(value) if value is not None else None




def _x108_json_scalar(value):
    """
    Convertit les Enum / Domain / Severity / objets simples en valeurs JSON-safe.
    Ne modifie aucune d?cision.
    """
    if value is None:
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    if hasattr(value, "value"):
        try:
            inner = value.value
            if isinstance(inner, (str, int, float, bool)):
                return inner
        except Exception:
            pass

    if hasattr(value, "name"):
        try:
            return str(value.name)
        except Exception:
            pass

    return str(value)


def _x108_is_domain_like(value):
    s = str(value or "").upper()
    return s.startswith("DOMAIN.") or s in {
        "BANK",
        "TRADING",
        "ECOM",
        "GPS_DEFENSE_AVIATION",
        "GPS",
        "AVIATION",
    }


def _x108_is_trusted_act_source(layer_raw) -> bool:
    """
    True only if vote layer is KERNEL (6) or higher (PROOF=7, SCELLAGE=8).
    Votes from OBSERVATION/INTERPRETATION/CONTRADICTION/PERIPHERAL/SIGMA
    are NOT trusted to produce ACT on the aggregate4 proof surface.
    DECISION_AUTHORITY=KX108_ONLY  ACT=NO  PROOF_SURFACE_ONLY
    """
    if layer_raw is None:
        return False
    try:
        layer_int = int(layer_raw)
        return layer_int >= 6
    except (ValueError, TypeError):
        pass
    s = str(layer_raw).upper()
    return s in ("KERNEL", "PROOF", "SCELLAGE", "6", "7", "8")


def _x108_pick_vote(raw_vote, proposed_verdict):
    """
    Certains agents legacy passent Domain en deuxi?me argument.
    Dans ce cas, Domain peut se retrouver dans vote.
    On ne l'interpr?te pas comme d?cision.
    """
    candidates = [raw_vote, proposed_verdict, "HOLD"]

    for c in candidates:
        if c is None:
            continue
        if _x108_is_domain_like(c):
            continue
        normalized = _x108_normalize_vote_for_aggregate4(c)
        if normalized not in ("ERROR", "UNKNOWN"):
            return c

    return "HOLD"


def _x108_normalize_vote_for_aggregate4(value):
    """
    Normalisation strictement destin?e ? la surface de preuve.
    Ne modifie pas la d?cision Kernel/X108.
    """
    s = str(value or "").upper().strip()

    if s in ("ACT", "ALLOW", "AUTHORIZE", "AUTHORIZED", "VALID", "PASS", "PAY", "TRAJECTORY_VALID"):
        return "ACT"

    if s in ("HOLD", "ANALYZE", "REVIEW", "RECALC", "RECALC_TRAJECTORY", "WAIT", "DEFER"):
        return "HOLD"

    if s in ("BLOCK", "DENY", "REFUSE", "ABORT", "ABORT_TRAJECTORY", "REJECT"):
        return "BLOCK"

    if s in ("ERROR", "UNKNOWN", "", "NONE"):
        return "ERROR"

    return "UNKNOWN"


def _x108_count_values(values):
    counts = {}
    for v in values:
        key = str(v or "UNKNOWN")
        counts[key] = counts.get(key, 0) + 1
    return counts


def _x108_agent_vote_detail(v):
    raw_vote_raw = _x108_safe_attr(v, "vote", None)
    proposed_verdict_raw = _x108_safe_attr(v, "proposed_verdict", None)
    layer_raw = _x108_safe_attr(v, "layer", None)
    selected_vote_raw = _x108_pick_vote(raw_vote_raw, proposed_verdict_raw)

    raw_vote = _x108_json_scalar(raw_vote_raw)
    proposed_verdict = _x108_json_scalar(proposed_verdict_raw)
    selected_vote = _x108_json_scalar(selected_vote_raw)

    # V3: Validate ACT source trust before exposing on aggregate4 surface.
    # ACT-class votes from non-kernel layers are blocked; fallback is HOLD.
    # DECISION_AUTHORITY=KX108_ONLY  ACT=NO  PROOF_SURFACE_ONLY
    _normalized_raw = _x108_normalize_vote_for_aggregate4(selected_vote)
    _is_trusted = _x108_is_trusted_act_source(layer_raw)
    _is_domain_rejected = (
        _x108_is_domain_like(raw_vote_raw) or _x108_is_domain_like(proposed_verdict_raw)
    )

    if _normalized_raw == "ACT" and not _is_trusted:
        _normalized_final = "HOLD"
        _false_act_blocked = True
        _invalid_legacy = True
    else:
        _normalized_final = _normalized_raw
        _false_act_blocked = False
        _invalid_legacy = False

    detail = {
        "agent_id": _x108_json_scalar(_x108_safe_attr(v, "agent_id", "UNKNOWN_AGENT")),
        "vote": raw_vote,
        "proposed_verdict": proposed_verdict,
        "selected_vote": selected_vote,
        "normalized_vote_for_aggregate4": _normalized_final,
        "confidence": _x108_safe_attr(v, "confidence", None),
        "domain": _x108_json_scalar(_x108_safe_attr(v, "domain", "unknown")),
        "layer": _x108_json_scalar(layer_raw),
        "claim": _x108_json_scalar(_x108_safe_attr(v, "claim", None)),
        "severity_hint": _x108_json_scalar(_x108_safe_attr(v, "severity_hint", None)),
        "contradictions": [_x108_json_scalar(x) for x in _x108_safe_list(_x108_safe_attr(v, "contradictions", []))],
        "unknowns": [_x108_json_scalar(x) for x in _x108_safe_list(_x108_safe_attr(v, "unknowns", []))],
        "risk_flags": [_x108_json_scalar(x) for x in _x108_safe_list(_x108_safe_attr(v, "risk_flags", []))],
        "evidence_refs": [_x108_json_scalar(x) for x in _x108_safe_list(_x108_safe_attr(v, "evidence_refs", []))],
        "serialization_note": "json_safe_p3i7",
        # V3 audit flags — aggregate4 surface hardening
        "aggregate4_invalid_legacy_vote": _invalid_legacy,
        "aggregate4_domain_enum_rejected": _is_domain_rejected,
        "aggregate4_false_act_surface_blocked": _false_act_blocked,
        "aggregate4_selected_vote_source": "trusted_kernel" if _is_trusted else "non_trusted_peripheral",
        "aggregate4_proof_surface_only": True,
        "aggregate4_does_not_authorize_action": True,
    }

    try:
        detail["confidence"] = float(detail["confidence"]) if detail["confidence"] is not None else None
    except Exception:
        detail["confidence"] = None

    return detail


def _x108_aggregate4_result(normalized_votes):
    counts = _x108_count_values(normalized_votes)

    for decision in ("ACT", "HOLD", "BLOCK"):
        if counts.get(decision, 0) >= 3:
            return {
                "final_decision": decision,
                "votes": counts,
                "supermajority": True,
                "threshold": "3/4",
                "fail_closed": False,
                "reason": "3/4 supermajority reached",
            }

    return {
        "final_decision": "BLOCK",
        "votes": counts,
        "supermajority": False,
        "threshold": "3/4",
        "fail_closed": True,
        "reason": "No 3/4 supermajority ? fail-closed applies",
    }


def _x108_consensus_surface(agent_votes, *, proof_domain=None):
    # Keep every participant visible in the envelope, but feed the formal
    # aggregate4 contract only votes belonging to the domain aggregate. Meta
    # agents are legitimate cross-domain reviewers; they are not additional
    # TOOLING_BUILD voters and must not change aggregate4's four-voter input.
    details = [_x108_agent_vote_detail(v) for v in _x108_safe_list(agent_votes)]
    proof_details = details
    if proof_domain is not None:
        expected = str(proof_domain).upper().removeprefix("DOMAIN.")
        proof_details = [
            d for d in details
            if str(d.get("domain", "")).upper().removeprefix("DOMAIN.") == expected
        ]
    proof_agent_ids = {d.get("agent_id") for d in proof_details}
    non_proof_details = [d for d in details if d.get("agent_id") not in proof_agent_ids]
    normalized_votes = [d["normalized_vote_for_aggregate4"] for d in proof_details]
    observed_count = len(proof_details)

    raw_vote_counts = _x108_count_values([d.get("vote") for d in proof_details])
    proposed_verdict_counts = _x108_count_values([d.get("proposed_verdict") for d in proof_details])
    normalized_vote_counts = _x108_count_values(normalized_votes)

    observation = {
        "display_only": True,
        "authority": "NONE",
        "warning": "Observation ratio is not a Kernel decision and not a Lean aggregate4 proof.",
        "threshold_ratio": 0.75,
        "voters_observed": observed_count,
        "max_decision": None,
        "max_count": 0,
        "ratio": None,
        "ratio_threshold_met": False,
    }

    if observed_count:
        best_decision, best_count = max(normalized_vote_counts.items(), key=lambda item: item[1])
        observation.update({
            "max_decision": best_decision,
            "max_count": best_count,
            "ratio": round(best_count / observed_count, 4),
            "ratio_threshold_met": (best_count / observed_count) >= 0.75,
        })

    consensus = {
        "rule": "aggregate4",
        "threshold": "3/4",
        "voters_expected": 4,
        "supermajority_min": 3,
        "source": "P3G_MAX_CONSENSUS_SCORE_CONTRACT",
        "proof_scope": "aggregate4 over exactly 4 voters",
        "authority": "PROOF_SURFACE_ONLY",
        "does_not_override_x108_gate": True,
        "does_not_authorize_action": True,
        "agent_vote_details_exposed": True,
        "agent_vote_source": "AgentVote.vote / AgentVote.proposed_verdict / AgentVote.confidence",
        "voters_observed": observed_count,
        "participant_scope_domain": str(proof_domain) if proof_domain is not None else None,
        "proof_surface_agent_ids": [d.get("agent_id") for d in proof_details],
        "non_proof_participant_count": len(non_proof_details),
        "non_proof_participant_ids": [d.get("agent_id") for d in non_proof_details],
        "raw_vote_counts": raw_vote_counts,
        "proposed_verdict_counts": proposed_verdict_counts,
        "normalized_vote_counts": normalized_vote_counts,
        "observation_ratio": observation,
    }

    if observed_count == 4:
        formal_result = _x108_aggregate4_result(normalized_votes)
        consensus.update({
            "formal_result_status": "APPLIED_EXACTLY_4_VOTERS",
            "formal_result": formal_result,
        })
    else:
        consensus.update({
            "formal_result_status": "NOT_APPLIED_REQUIRES_4_VOTERS",
            "formal_result": None,
            "reason": "aggregate4 proof scope is exactly 4 voters; live agent count differs.",
        })

    # V3: aggregate4 surface hardening — collect per-vote audit counts
    _v3_blocked = sum(1 for d in proof_details if d.get("aggregate4_false_act_surface_blocked"))
    _v3_invalid = sum(1 for d in proof_details if d.get("aggregate4_invalid_legacy_vote"))
    _v3_domain_rej = sum(1 for d in proof_details if d.get("aggregate4_domain_enum_rejected"))
    consensus["aggregate4_proof_surface_only"] = True
    consensus["aggregate4_does_not_authorize_action"] = True
    consensus["aggregate4_false_act_surface_blocked_count"] = _v3_blocked
    consensus["aggregate4_invalid_legacy_votes_count"] = _v3_invalid
    consensus["aggregate4_domain_enum_rejected_count"] = _v3_domain_rej
    consensus["all_participant_false_act_surface_blocked_count"] = sum(
        1 for d in details if d.get("aggregate4_false_act_surface_blocked")
    )
    consensus["all_participant_invalid_legacy_votes_count"] = sum(
        1 for d in details if d.get("aggregate4_invalid_legacy_vote")
    )

    return {
        # All votes remain exposed. The separately identified proof-surface
        # subset is the only input to the exactly-four formal rule.
        "agent_vote_details": details,
        "proof_surface_agent_vote_details": proof_details,
        "non_proof_participant_details": non_proof_details,
        "consensus": consensus,
    }
# --- P3I_MAX_CONSENSUS_SURFACE_HELPERS_END ---


class GuardX108:
    def __init__(self, config: GuardConfig | None = None, *, c132_replay_store=None,
                 c132_expected_policy_sha256=None, c132_policy_predecessors=None) -> None:
        self.config = config or GuardConfig()
        # Explicit runtime dependency; never derived from an aggregate or attestation.
        self._c132_replay_store = c132_replay_store
        self._c132_expected_policy_sha256 = c132_expected_policy_sha256
        # Snapshot caller-owned lineage, never envelope-controlled configuration.
        from copy import deepcopy
        self._c132_policy_predecessors = deepcopy(c132_policy_predecessors)

    @staticmethod
    def _c132_independence_gate(attestation_result):
        """Return a fail-closed C132 decision for the candidate measure channel."""
        if type(attestation_result) is not dict or attestation_result.get("verified") is not True:
            return False, "INDEPENDENT_ATTESTATION_INVALID"
        if (attestation_result.get("independent_attestation") is not True
                or attestation_result.get("independence_claims_authenticated") is not True):
            return False, "C132_INDEPENDENCE_CLAIMS_NOT_AUTHENTICATED"
        if attestation_result.get("rollback_resistance_proven") is not True:
            return False, "C132_ANTI_ROLLBACK_NOT_PROVEN"
        return True, None

    @staticmethod
    def validate_candidate_rule_measurements(
        measurements, *, expected_bindings, attestation_verifier=None, now=None, phase_rule_context=None,
    ):
        """Validate the isolated P1 RuleMeasurement candidate channel.

        This method does not consult or mutate RULE_CONTRACT_REGISTRY, does
        not append measurements to agent_votes, and cannot produce an X108
        decision. Missing/unknown, stale, malformed, unbound, duplicate, or
        unattested measurements fail closed as HOLD.
        """
        from datetime import datetime, timezone
        from dataclasses import asdict, is_dataclass
        import hashlib
        import json
        from sigma.contracts import ObligationDirective
        from scripts.obsidia_tooling_build_rule_candidates_v1 import TOOLING_BUILD_ATOMIC_RULE_CANDIDATES

        from scripts.obsidia_tooling_build_phase_rules_v2 import (CATALOG as PHASE_CATALOG,
            uses_phase_version, validate_lot, candidate_crypto_verified)
        phase_mode = uses_phase_version(measurements) or phase_rule_context is not None
        expected = {c.rule_id: c for c in (PHASE_CATALOG if phase_mode else TOOLING_BUILD_ATOMIC_RULE_CANDIDATES)}
        if phase_mode:
            phase_error = validate_lot(measurements, phase_rule_context, expected_bindings)
            if phase_error:
                return {"status":"HOLD", "measurement_count":len(measurements or []),
                        "required_measurement_count":len(expected), "results":[{"status":"HOLD","reason":phase_error}],
                        "missing_rule_ids":sorted(expected), "agent_votes_mutated":False,
                        "registry_consulted_or_mutated":False, "kx108_decision_emitted":False,
                        "sovereign_allow":False, "phase_candidate_only":True}
        now = now or datetime.now(timezone.utc)
        seen = set()
        results = []

        def hold(reason, rule_id=None):
            results.append({"rule_id": rule_id, "status": "HOLD", "reason": reason})

        for item in measurements or []:
            if is_dataclass(item):
                value = asdict(item)
            elif isinstance(item, dict):
                value = dict(item)
            else:
                hold("MEASUREMENT_SHAPE_INVALID")
                continue
            rule_id = value.get("rule_id")
            contract = expected.get(rule_id)
            if contract is None:
                hold("UNKNOWN_CANDIDATE_RULE", rule_id)
                continue
            if rule_id in seen:
                hold("DUPLICATE_RULE_MEASUREMENT", rule_id)
                continue
            seen.add(rule_id)
            if value.get("domain") != "tooling_build" or value.get("rule_version") != contract.version:
                hold("WRONG_DOMAIN_OR_VERSION", rule_id)
                continue
            if value.get("producer_id") != "P1_NATIVE_PRE_GIT_OBSERVER_V1":
                hold("PRODUCER_ID_UNRECOGNIZED", rule_id)
                continue
            binding_names = ("proposal_id", "batch_execution_id", "proposal_hash",
                             "candidate_patch_hash", "scope_hash")
            if any(not expected_bindings.get(name) or value.get(name) != expected_bindings.get(name)
                   for name in binding_names):
                hold("PROPOSAL_BATCH_HASH_OR_SCOPE_BINDING_MISMATCH", rule_id)
                continue
            provenance = value.get("provenance")
            if (not isinstance(provenance, dict) or not provenance.get("source")
                    or not provenance.get("sha256") or provenance.get("status") != "OBSERVED_SOURCE_BYTES"):
                hold("PROVENANCE_MISSING_OR_UNVERIFIED", rule_id)
                continue
            try:
                from pathlib import Path
                source_bytes = Path(str(provenance["source"])).read_bytes()
                if hashlib.sha256(source_bytes).hexdigest() != provenance["sha256"]:
                    hold("PROVENANCE_SOURCE_HASH_MISMATCH", rule_id)
                    continue
            except Exception:
                hold("PROVENANCE_SOURCE_UNREADABLE", rule_id)
                continue
            refs = provenance.get("input_evidence_refs")
            proposal_binding = provenance.get("proposal_binding")
            if not isinstance(refs, list) or not refs or not isinstance(proposal_binding, dict):
                hold("INPUT_EVIDENCE_REFERENCES_MISSING", rule_id)
                continue
            try:
                ref_ids = [r["evidence_id"] for r in refs]
                if len(ref_ids) != len(set(ref_ids)):
                    hold("DUPLICATE_INPUT_EVIDENCE_REFERENCE", rule_id)
                    continue
                for ref in refs:
                    ref_path = Path(str(ref["source"]))
                    ref_sha = hashlib.sha256(ref_path.read_bytes()).hexdigest()
                    if ref_sha != ref.get("sha256"):
                        raise ValueError("evidence file hash mismatch")
                if any(proposal_binding.get(name) != value.get(name) for name in binding_names):
                    hold("PROVENANCE_BINDING_MISMATCH", rule_id)
                    continue
                scope_bytes = json.dumps(sorted(str(p).replace("\\", "/") for p in (value["observed_value"].get("approved_scope") or [])),
                                         sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                if hashlib.sha256(scope_bytes).hexdigest() != value.get("scope_hash"):
                    hold("MEASURED_SCOPE_HASH_MISMATCH", rule_id)
                    continue
                proposed_paths = proposal_binding.get("proposed_touched_files") or []
                if not set(proposed_paths).issubset(set(value["observed_value"].get("approved_scope") or [])):
                    hold("PROPOSAL_PATH_OUTSIDE_MEASURED_SCOPE", rule_id)
                    continue
            except Exception:
                hold("INPUT_EVIDENCE_REFERENCE_INVALID", rule_id)
                continue
            payload = dict(value)
            claimed_integrity = payload.pop("integrity_sha256", None)
            encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            if not isinstance(claimed_integrity, str) or hashlib.sha256(encoded).hexdigest() != claimed_integrity:
                hold("MEASUREMENT_INTEGRITY_MISMATCH", rule_id)
                continue
            try:
                measured_at = datetime.fromisoformat(str(value.get("measured_at")).replace("Z", "+00:00"))
                if measured_at.tzinfo is None:
                    raise ValueError("timestamp lacks timezone")
                age = (now - measured_at.astimezone(timezone.utc)).total_seconds()
            except Exception:
                hold("MEASUREMENT_TIME_UNKNOWN", rule_id)
                continue
            if age < 0 or age > contract.max_allowed_age_s:
                hold("MEASUREMENT_STALE_OR_FUTURE", rule_id)
                continue
            if value.get("measure_valid") is not True or value.get("observed_value") is None:
                hold("MEASUREMENT_UNKNOWN_OR_INSUFFICIENT", rule_id)
                continue
            attestation = value.get("independent_attestation")
            if not attestation or attestation_verifier is None:
                hold("INDEPENDENT_ATTESTATION_UNAVAILABLE", rule_id)
                continue
            try:
                attestation_result = attestation_verifier(value, attestation)
            except Exception:
                attestation_result = False
            attested, attestation_reason = GuardX108._c132_independence_gate(attestation_result)
            if phase_mode:
                if not candidate_crypto_verified(attestation_result):
                    hold(attestation_reason or "PHASE_CRYPTOGRAPHIC_QUALIFICATION_FAILED", rule_id)
                    continue
                try:
                    violated = bool(contract.predicate(value["observed_value"]))
                except Exception:
                    hold("PREDICATE_EVALUATION_UNKNOWN", rule_id)
                    continue
                results.append({"rule_id":rule_id, "status":"HOLD",
                    "reason":"PHASE_RULE_NOT_SOVEREIGNLY_REGISTERED",
                    "candidate_predicate_triggered":violated,
                    "candidate_obligation":contract.obligation.value,
                    "cryptographic_candidate_verified":True,
                    "independent_attestation":False, "authorizing":False})
                continue
            if not attested:
                hold(attestation_reason, rule_id)
                continue
            try:
                violated = bool(contract.predicate(value["observed_value"]))
            except Exception:
                hold("PREDICATE_EVALUATION_UNKNOWN", rule_id)
                continue
            if violated:
                result = "BLOCK" if contract.obligation == ObligationDirective.MUST_BLOCK else "HOLD"
                results.append({"rule_id": rule_id, "status": result, "reason": "CANDIDATE_PREDICATE_TRIGGERED"})
            else:
                results.append({"rule_id": rule_id, "status": "MEASURED_NO_REFUSAL", "reason": "CANDIDATE_PREDICATE_FALSE"})

        missing = sorted(set(expected) - seen)
        for rule_id in missing:
            hold("REQUIRED_RULE_MEASUREMENT_MISSING", rule_id)
        overall = "BLOCK" if any(r["status"] == "BLOCK" for r in results) else (
            "HOLD" if any(r["status"] == "HOLD" for r in results) or missing else "CANDIDATE_REVIEW_ONLY"
        )
        return {
            "status": overall,
            "measurement_count": len(measurements or []),
            "required_measurement_count": len(expected),
            "results": results,
            "missing_rule_ids": missing,
            "agent_votes_mutated": False,
            "registry_consulted_or_mutated": False,
            "kx108_decision_emitted": False,
            "sovereign_allow": False,
            **({"phase_candidate_only":True} if phase_mode else {}),
        }

    def decide(self, aggregate: DomainAggregate) -> CanonicalDecisionEnvelope:
        contradiction_count = len(aggregate.contradictions)
        unknown_count = len(aggregate.unknowns)
        risk_count = len(aggregate.risk_flags)
        market_v = str(getattr(aggregate, "market_verdict", "HOLD")).upper()
        domain_val = aggregate.domain.value if hasattr(aggregate.domain, "value") else str(aggregate.domain)

        candidate_rule_measurement_validation = None
        candidate_measurements = list(getattr(aggregate, "rule_measurements", []) or [])
        if domain_val.lower() == "tooling_build" and candidate_measurements:
            expected_bindings = (getattr(aggregate, "extra_metrics", {}) or {}).get(
                "tooling_build_measurement_bindings", {}
            )
            from functools import partial
            from scripts.obsidia_sigma_rule_measurements_v1 import native_c132_attestation_verifier
            candidate_rule_measurement_validation = self.validate_candidate_rule_measurements(
                candidate_measurements,
                expected_bindings=expected_bindings if isinstance(expected_bindings, dict) else {},
                phase_rule_context=(getattr(aggregate,"extra_metrics",{}) or {}).get("tooling_build_phase_rule_context"),
                # The native C132 adapter verifies signed bindings and freshness;
                # trust remains HOLD until its issuer/revocation registry exists.
                attestation_verifier=partial(native_c132_attestation_verifier,
                    replay_store=self._c132_replay_store,
                    require_policy_lineage=True,
                    expected_policy_sha256=self._c132_expected_policy_sha256,
                    policy_predecessors=self._c132_policy_predecessors),
            )

        # 1. Validation des mesures et qualification des règles contractuelles
        stale_or_invalid_measures = []
        mandatory_vetoes = []
        unresolved_blocks = []
        advisory_blocks = []
        falsified_alerts_rejected = []

        for v in getattr(aggregate, "agent_votes", []):
            rule_id = getattr(v, "rule_id", "") or ""
            if not rule_id:
                # Vote sans règle contractuelle : purement consultatif / d'observation
                # S'il a proposé BLOCK ou ABORT_TRAJECTORY, c'est consultatif (ne peut pas être un veto souverain)
                if v.proposed_verdict in ("BLOCK", "ABORT_TRAJECTORY"):
                    advisory_blocks.append((v, None))
                continue

            contract = RULE_CONTRACT_REGISTRY.get(rule_id)
            if contract is None:
                # Règle inconnue ou usurpée : ne peut conférer d'autorité impérative
                stale_or_invalid_measures.append((v, f"UNKNOWN_RULE_{rule_id}"))
                continue

            # Vérification de scope domaine (DOIT être faite AVANT l'évaluation de la mesure)
            rule_domain = contract.domain.value if hasattr(contract.domain, "value") else str(contract.domain)
            if rule_domain.lower() not in (domain_val.lower(), "meta", "cross_domain"):
                # Règle hors périmètre : ignorée pour la décision de ce domaine
                continue

            # Vérification de révocation ou version de règle
            if contract.is_revoked or getattr(v, "rule_version", "1.0") != contract.version:
                stale_or_invalid_measures.append((v, f"REVOKED_OR_WRONG_VERSION_{rule_id}"))
                continue

            # Vérification de qualification de la mesure (provenance, horodatage, validité, valeur observée)
            val = getattr(v, "observed_value", None)
            prov = getattr(v, "measure_provenance", None)
            age = getattr(v, "measure_age_s", None)
            is_valid = getattr(v, "measure_valid", None)

            is_qualified = (
                is_valid is True
                and prov is not None and len(str(prov).strip()) > 0
                and age is not None and 0.0 <= float(age) <= contract.max_allowed_age_s
                and val is not None
            )

            if not is_qualified:
                # Une mesure absente ou non qualifiée doit conserver explicitement son statut UNKNOWN
                # Elle ne peut pas satisfaire une contrainte
                stale_or_invalid_measures.append((v, f"UNQUALIFIED_MEASURE_{rule_id}"))
                continue

            # Si la règle est purement ADVISORY : elle ne peut jamais être souveraine
            if contract.authority_level == AuthorityLevel.ADVISORY:
                if v.proposed_verdict in ("BLOCK", "ABORT_TRAJECTORY"):
                    advisory_blocks.append((v, contract))
                continue

            # VÉRIFICATION INDÉPENDANTE DU PRÉDICAT DÉTERMINISTE PAR KX108 (MANDATORY & CONTRACT_UNRESOLVED)
            if contract.predicate is not None:
                try:
                    predicate_violated = bool(contract.predicate(val))
                except Exception:
                    predicate_violated = True
            else:
                predicate_violated = False

            # Détection d'alerte falsifiée : l'agent déclare une violation alors que le prédicat est nominal
            agent_claimed_violation = (
                getattr(v, "predicate_violated", None) is True
                or v.proposed_verdict in ("BLOCK", "ABORT_TRAJECTORY")
            )

            if agent_claimed_violation and not predicate_violated:
                # Alerte falsifiée rejetée par KX108 !
                falsified_alerts_rejected.append((v, contract))
                continue

            # Prédicat déterministe violé (indépendamment du signal déclaré par l'agent)
            if predicate_violated:
                if contract.authority_level == AuthorityLevel.MANDATORY_VETO:
                    mandatory_vetoes.append((v, contract))
                elif contract.authority_level == AuthorityLevel.CONTRACT_UNRESOLVED:
                    if contract.obligation == ObligationDirective.MUST_BLOCK:
                        unresolved_blocks.append((v, contract))
                    else:
                        advisory_blocks.append((v, contract))

        # 2. Arbitrage souverain KX108
        canonical_market_verdict = aggregate.market_verdict

        if mandatory_vetoes:
            # Obligation souveraine absolue : s'applique indépendamment de la gravité (même S1) et des scores
            v_mand, c_mand = mandatory_vetoes[0]
            gate = X108Gate.BLOCK
            reason = f"MANDATORY_RULE_VIOLATION_{c_mand.rule_id}"
            severity = Severity.S4
            if canonical_market_verdict in ("TRAJECTORY_VALID", "AUTHORIZE", "ALLOW"):
                canonical_market_verdict = v_mand.proposed_verdict if v_mand.proposed_verdict in ("BLOCK", "ABORT_TRAJECTORY") else "BLOCK"
        elif unresolved_blocks:
            # Traitement conservatoire fail-closed des règles non résolues (interdit ALLOW)
            v_unres, c_unres = unresolved_blocks[0]
            gate = X108Gate.BLOCK
            reason = f"CONSERVATIVE_UNRESOLVED_RULE_BLOCK_{c_unres.rule_id}"
            severity = Severity.S4
            if canonical_market_verdict in ("TRAJECTORY_VALID", "AUTHORIZE", "ALLOW"):
                canonical_market_verdict = v_unres.proposed_verdict if v_unres.proposed_verdict in ("BLOCK", "ABORT_TRAJECTORY") else "BLOCK"
        elif stale_or_invalid_measures:
            # Mesure absente, périmée, corrompue ou règle révoquée -> jamais ALLOW
            v_inv, r_code = stale_or_invalid_measures[0]
            gate = X108Gate.HOLD
            reason = f"INVALID_OR_STALE_MEASURE_{r_code}"
            severity = Severity.S2
            if canonical_market_verdict in ("TRAJECTORY_VALID", "AUTHORIZE", "ALLOW"):
                canonical_market_verdict = "HOLD"
        elif contradiction_count >= self.config.max_contradictions_before_block or "FRAUD_PATTERN" in aggregate.risk_flags:
            gate = X108Gate.BLOCK
            reason = "CONTRADICTION_THRESHOLD_REACHED"
            severity = Severity.S4
            if canonical_market_verdict not in ("BLOCK", "ABORT_TRAJECTORY"):
                canonical_market_verdict = "BLOCK"
        elif advisory_blocks:
            # RÈGLE FONDAMENTALE : un agent ADVISORY ne produit JAMAIS un BLOCK souverain
            gate = X108Gate.HOLD
            rule_id_tag = advisory_blocks[0][1].rule_id if advisory_blocks[0][1] else advisory_blocks[0][0].agent_id
            reason = f"ADVISORY_ALERT_HOLD_{rule_id_tag}"
            severity = Severity.S2
            if canonical_market_verdict in ("TRAJECTORY_VALID", "AUTHORIZE", "ALLOW"):
                canonical_market_verdict = "HOLD"
        elif market_v in ("BLOCK", "ABORT_TRAJECTORY", "REFUSE", "DENY", "BUILD_BLOCK"):
            falsified_votes = [f[0] for f in falsified_alerts_rejected]
            has_other_blocking_votes = any(
                v for v in getattr(aggregate, "agent_votes", [])
                if v not in falsified_votes and v.proposed_verdict in ("BLOCK", "ABORT_TRAJECTORY", "REFUSE", "DENY", "BUILD_BLOCK")
            )
            if falsified_alerts_rejected and not has_other_blocking_votes:
                # Les seuls votes de blocage étaient falsifiés et ont été formellement réfutés par vérification indépendante
                gate = X108Gate.ALLOW if (unknown_count <= self.config.max_unknowns_before_hold and aggregate.confidence >= self.config.hold_confidence_floor) else X108Gate.HOLD
                reason = "FALSIFIED_ALERTS_DISMISSED_ALLOW" if gate == X108Gate.ALLOW else "FALSIFIED_ALERTS_DISMISSED_HOLD"
                severity = Severity.S0 if gate == X108Gate.ALLOW else Severity.S2
                canonical_market_verdict = "TRAJECTORY_VALID" if "TRAJECTORY" in market_v else "AUTHORIZE"
            else:
                gate = X108Gate.BLOCK
                reason = f"MARKET_CONSENSUS_REJECT_{market_v}"
                severity = Severity.S4
        elif market_v in ("HOLD", "RECALC_TRAJECTORY", "DEGRADED_NAVIGATION", "DELAY", "BUILD_HOLD"):
            gate = X108Gate.HOLD
            reason = f"MARKET_VERDICT_REQUIRES_HOLD_{market_v}"
            severity = Severity.S2
        elif unknown_count > self.config.max_unknowns_before_hold or aggregate.confidence < self.config.hold_confidence_floor:
            gate = X108Gate.HOLD
            reason = "UNKNOWNS_OR_CONFIDENCE_LOW"
            severity = Severity.S2
        elif risk_count >= 2:
            # Séparation stricte : un score élevé ne neutralise jamais deux alertes de risque
            gate = X108Gate.HOLD
            reason = "RISK_FLAGS_REQUIRE_DELAY"
            severity = Severity.S2
        elif market_v in ("AUTHORIZE", "TRAJECTORY_VALID", "ALLOW", "PAY", "EXECUTE_LONG", "EXECUTE_SHORT", "READY_FOR_COMMIT_REVIEW"):
            gate = X108Gate.ALLOW
            reason = "GUARD_ALLOW"
            severity = Severity.S0 if aggregate.confidence >= self.config.min_confidence_allow else Severity.S1
        else:
            gate = X108Gate.HOLD
            reason = f"CONSERVATIVE_HOLD_{market_v}"
            severity = Severity.S2

        # P1-C128 : les votes sans r?gle restent consultatifs.
        # Leur pr?sence ne peut satisfaire une autorisation.
        if (
            gate == X108Gate.ALLOW
            and any(
                not (getattr(v, "rule_id", "") or "")
                for v in getattr(aggregate, "agent_votes", [])
            )
        ):
            gate = X108Gate.HOLD
            reason = "RULELESS_VOTE_CANNOT_AUTHORIZE"
            severity = Severity.S2
            canonical_market_verdict = "HOLD"

        # Invariant P0 : aucun vote ne peut justifier une porte ALLOW.
        # Conserver les decisions HOLD/BLOCK deja produites.
        no_votes_promoted_to_allow = (
            not bool(getattr(aggregate, "agent_votes", []))
            and gate == X108Gate.ALLOW
        )
        if no_votes_promoted_to_allow:
            gate = X108Gate.HOLD
            reason = "NO_AGENT_VOTES_FAIL_CLOSED"
            severity = Severity.S2
            canonical_market_verdict = "HOLD"

        effective_integrity_confidence = (
            0.0 if no_votes_promoted_to_allow else aggregate.confidence
        )

        domain_str = aggregate.domain.value if hasattr(aggregate.domain, "value") else str(aggregate.domain)
        decision_id = f"{domain_str}-{uuid.uuid4().hex[:12]}"
        trace_id = str(uuid.uuid4())
        # C132 cannot be bypassed by omitting the separate measurement channel.
        # TOOLING_BUILD requires both its candidate measurements and valid
        # independent verification before any ALLOW can survive this gate.
        c132_required = True
        if (gate == X108Gate.ALLOW and c132_required
                and (not candidate_rule_measurement_validation
                     or candidate_rule_measurement_validation.get("status") != "CANDIDATE_REVIEW_ONLY")):
            gate = X108Gate.HOLD
            reason = "INDEPENDENT_MEASURE_ATTESTATION_REQUIRED"
            severity = Severity.S2
            canonical_market_verdict = "HOLD"

        ticket_required = gate == X108Gate.ALLOW
        ticket_id = uuid.uuid4().hex[:16] if ticket_required else None
        attestation_ref = hashlib.sha256("|".join(aggregate.evidence_refs).encode("utf-8")).hexdigest()[:24] if aggregate.evidence_refs else None

        consensus_surface = _x108_consensus_surface(
            aggregate.agent_votes,
            proof_domain=domain_str if domain_str.upper() == "TOOLING_BUILD" else None,
        )

        return CanonicalDecisionEnvelope(
            domain=domain_str,
            market_verdict=canonical_market_verdict,
            confidence=effective_integrity_confidence,
            contradictions=aggregate.contradictions,
            unknowns=aggregate.unknowns,
            risk_flags=aggregate.risk_flags,
            x108_gate=gate.value,
            reason_code=reason,
            severity=severity.value,
            decision_id=decision_id,
            trace_id=trace_id,
            ticket_required=ticket_required,
            ticket_id=ticket_id,
            attestation_ref=attestation_ref,
            source=SourceTag.CANONICAL_FRAMEWORK.value,
            evidence_refs=aggregate.evidence_refs,
            metrics=aggregate.extra_metrics,
            raw_engine={
                "domain": domain_str,
                "agent_votes": [v.agent_id for v in aggregate.agent_votes],
                "vote_count": len(aggregate.agent_votes),
                "agent_vote_details": consensus_surface["agent_vote_details"],
                "proof_surface_agent_vote_details": consensus_surface["proof_surface_agent_vote_details"],
                "non_proof_participant_details": consensus_surface["non_proof_participant_details"],
                "consensus": consensus_surface["consensus"],
                "rule_measurement_channel": {
                    "status": "NOT_PROVIDED" if not candidate_measurements else candidate_rule_measurement_validation["status"],
                    "measurement_count": len(candidate_measurements),
                    "validation": candidate_rule_measurement_validation,
                    "separate_from_agent_votes": True,
                    "changes_aggregate4_denominator": False,
                    "authorizes_execution": False,
                },
            },
        )
